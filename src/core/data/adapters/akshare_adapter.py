"""
AKShare 数据适配器

基于AKShare的免费A股数据源适配器。
已集成重试机制和请求限速，防止因网络问题或请求过快导致连接被断开。

AKShare文档: https://akshare.akfamily.xyz/

Author: QuantTrader Team
Date: 2026-01-21
"""

import time
import logging
from datetime import datetime
from typing import List, Optional
from functools import wraps

import pandas as pd

from src.core.constants import Exchange, Interval
from src.core.data.models import BarData, TickData, ContractData, HistoryRequest
from src.core.data.adapters.base import DataAdapterBase

logger = logging.getLogger(__name__)


def retry_on_network_error(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    网络错误重试装饰器
    
    Args:
        max_retries: 最大重试次数
        delay: 初始延迟（秒）
        backoff: 延迟倍增因子
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries):
                try:
                    # 请求前添加小延迟防止请求过快
                    if attempt > 0:
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        time.sleep(0.3)  # 首次请求前的基础延迟
                    
                    return func(*args, **kwargs)
                    
                except Exception as e:
                    last_exception = e
                    error_msg = str(e).lower()
                    
                    # 检查是否是网络相关错误
                    network_errors = ['connection', 'timeout', 'remote', 'reset', 'refused', 'aborted']
                    is_network_error = any(err in error_msg for err in network_errors)
                    
                    if is_network_error and attempt < max_retries - 1:
                        logger.warning(f"[AKShare] {func.__name__} 网络错误 (尝试 {attempt + 1}/{max_retries}): {e}")
                        continue
                    else:
                        raise
            
            raise last_exception
        return wrapper
    return decorator


class AKShareAdapter(DataAdapterBase):
    """
    AKShare 数据适配器
    
    使用AKShare获取A股历史行情数据。
    AKShare是免费的开源金融数据接口库。
    
    Features:
        - A股日K/周K/月K数据
        - 股票列表查询
        - 实时行情（有限支持）
    
    Example:
        >>> adapter = AKShareAdapter()
        >>> adapter.connect()
        >>> df = adapter.query_history_df(
        ...     symbol="600000",
        ...     exchange=Exchange.SH,
        ...     start=datetime(2024, 1, 1),
        ...     end=datetime(2024, 12, 31)
        ... )
    """
    
    # 周期映射
    INTERVAL_MAP = {
        Interval.DAILY: "daily",
        Interval.WEEKLY: "weekly",
        Interval.MONTHLY: "monthly",
    }
    
    def __init__(self):
        """初始化AKShare适配器"""
        super().__init__()
        self._ak = None
        self._stock_list_cache: Optional[pd.DataFrame] = None
    
    @property
    def name(self) -> str:
        """数据源名称"""
        return "akshare"
    
    def connect(self, **kwargs) -> bool:
        """
        连接AKShare
        
        AKShare不需要API密钥，直接导入即可使用。
        
        Returns:
            连接是否成功
        """
        try:
            import akshare as ak
            self._ak = ak
            self._connected = True
            print(f"[{self.name}] 连接成功")
            return True
        except ImportError:
            print(f"[{self.name}] 连接失败: 请安装akshare (pip install akshare)")
            self._connected = False
            return False
        except Exception as e:
            print(f"[{self.name}] 连接失败: {e}")
            self._connected = False
            return False
    
    def disconnect(self) -> None:
        """断开连接"""
        self._ak = None
        self._connected = False
        self._stock_list_cache = None
        print(f"[{self.name}] 已断开连接")
    
    @retry_on_network_error(max_retries=3, delay=1.0, backoff=2.0)
    def query_history(self, request: HistoryRequest) -> List[BarData]:
        """
        查询历史K线数据
        
        Args:
            request: 历史数据请求
        
        Returns:
            K线数据列表
        """
        if not self._connected or self._ak is None:
            print(f"[{self.name}] 未连接，请先调用connect()")
            return []
        
        try:
            # 获取周期
            adjust = "qfq"  # 前复权
            period = self.INTERVAL_MAP.get(request.interval, "daily")
            
            # 格式化日期
            start_date = request.start.strftime("%Y%m%d")
            end_date = request.end.strftime("%Y%m%d")
            
            # 构造完整代码
            if request.exchange == Exchange.SH:
                symbol = f"sh{request.symbol}"
            elif request.exchange == Exchange.SZ:
                symbol = f"sz{request.symbol}"
            else:
                symbol = request.symbol
            
            # 调用AKShare接口
            df = self._ak.stock_zh_a_hist(
                symbol=request.symbol,
                period=period,
                start_date=start_date,
                end_date=end_date,
                adjust=adjust
            )
            
            if df is None or df.empty:
                return []
            
            # 转换为BarData列表
            bars = []
            for _, row in df.iterrows():
                bar = BarData(
                    symbol=request.symbol,
                    exchange=request.exchange,
                    datetime=pd.to_datetime(row["日期"]),
                    interval=request.interval,
                    open=float(row["开盘"]),
                    high=float(row["最高"]),
                    low=float(row["最低"]),
                    close=float(row["收盘"]),
                    volume=int(row["成交量"]),
                    turnover=float(row["成交额"]) if "成交额" in row else 0.0,
                )
                bars.append(bar)
            
            return bars
            
        except Exception as e:
            print(f"[{self.name}] 查询历史数据失败: {e}")
            return []
    
    def query_contract(
        self,
        symbol: str,
        exchange: Exchange
    ) -> Optional[ContractData]:
        """
        查询合约信息
        
        Args:
            symbol: 证券代码
            exchange: 交易所
        
        Returns:
            合约信息
        """
        contracts = self.query_contracts(exchange)
        for contract in contracts:
            if contract.symbol == symbol:
                return contract
        return None
    
    def query_contracts(
        self,
        exchange: Optional[Exchange] = None
    ) -> List[ContractData]:
        """
        查询股票列表
        
        Args:
            exchange: 交易所筛选
        
        Returns:
            合约列表
        """
        if not self._connected or self._ak is None:
            print(f"[{self.name}] 未连接，请先调用connect()")
            return []
        
        try:
            # 使用缓存
            if self._stock_list_cache is None:
                self._stock_list_cache = self._ak.stock_info_a_code_name()
            
            df = self._stock_list_cache
            contracts = []
            
            for _, row in df.iterrows():
                code = str(row["code"])
                name = str(row["name"])
                
                # 判断交易所
                if code.startswith("6"):
                    ex = Exchange.SH
                elif code.startswith(("0", "3")):
                    ex = Exchange.SZ
                elif code.startswith(("4", "8")):
                    ex = Exchange.BJ
                else:
                    continue
                
                # 筛选交易所
                if exchange is not None and ex != exchange:
                    continue
                
                contract = ContractData(
                    symbol=code,
                    exchange=ex,
                    name=name,
                    product="stock",
                    size=1.0,
                    pricetick=0.01,
                    min_volume=100,
                )
                contracts.append(contract)
            
            return contracts
            
        except Exception as e:
            print(f"[{self.name}] 查询股票列表失败: {e}")
            return []
    
    @retry_on_network_error(max_retries=3, delay=1.0, backoff=2.0)
    def get_realtime_quote(self, symbols: List[str]) -> pd.DataFrame:
        """
        获取实时行情快照
        
        Args:
            symbols: 股票代码列表
        
        Returns:
            实时行情DataFrame
        """
        if not self._connected or self._ak is None:
            return pd.DataFrame()
        
        try:
            df = self._ak.stock_zh_a_spot_em()
            if symbols:
                df = df[df["代码"].isin(symbols)]
            return df
        except Exception as e:
            print(f"[{self.name}] 获取实时行情失败: {e}")
            return pd.DataFrame()
    
    @retry_on_network_error(max_retries=3, delay=1.0, backoff=2.0)
    def get_index_history(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: Interval = Interval.DAILY
    ) -> List[BarData]:
        """
        获取指数历史数据
        
        Args:
            symbol: 指数代码 (如 "000001" 上证指数)
            start: 开始时间
            end: 结束时间
            interval: K线周期
        
        Returns:
            K线数据列表
        """
        if not self._connected or self._ak is None:
            return []
        
        try:
            period = self.INTERVAL_MAP.get(interval, "daily")
            start_date = start.strftime("%Y%m%d")
            end_date = end.strftime("%Y%m%d")
            
            df = self._ak.stock_zh_index_daily_em(symbol=f"sh{symbol}")
            
            if df is None or df.empty:
                return []
            
            # 筛选日期范围
            df["date"] = pd.to_datetime(df["date"])
            df = df[(df["date"] >= start) & (df["date"] <= end)]
            
            bars = []
            for _, row in df.iterrows():
                bar = BarData(
                    symbol=symbol,
                    exchange=Exchange.SH,
                    datetime=row["date"],
                    interval=interval,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=int(row["volume"]),
                )
                bars.append(bar)
            
            return bars
            
        except Exception as e:
            print(f"[{self.name}] 获取指数数据失败: {e}")
            return []
