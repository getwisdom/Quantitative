"""
数据适配器基类

定义数据源适配器的标准接口。

Author: QuantTrader Team
Date: 2026-01-21
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Callable, Dict, List, Optional

import pandas as pd

from src.core.constants import Exchange, Interval
from src.core.data.models import BarData, TickData, ContractData, HistoryRequest


class DataAdapterBase(ABC):
    """
    数据源适配器基类
    
    所有数据源适配器都需要继承此类并实现相应的抽象方法。
    
    Attributes:
        name: 数据源名称
        connected: 连接状态
    """
    
    def __init__(self):
        """初始化适配器"""
        self._connected: bool = False
        self._callbacks: Dict[str, List[Callable]] = {
            "tick": [],
            "bar": [],
        }
    
    @property
    @abstractmethod
    def name(self) -> str:
        """
        数据源名称
        
        Returns:
            数据源的唯一标识名称
        """
        pass
    
    @property
    def connected(self) -> bool:
        """
        连接状态
        
        Returns:
            是否已连接到数据源
        """
        return self._connected
    
    @abstractmethod
    def connect(self, **kwargs) -> bool:
        """
        连接数据源
        
        Args:
            **kwargs: 连接参数（如API密钥等）
        
        Returns:
            连接是否成功
        """
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """断开数据源连接"""
        pass
    
    @abstractmethod
    def query_history(
        self,
        request: HistoryRequest
    ) -> List[BarData]:
        """
        查询历史K线数据
        
        Args:
            request: 历史数据请求对象
        
        Returns:
            K线数据列表
        """
        pass
    
    def query_history_df(
        self,
        symbol: str,
        exchange: Exchange,
        start: datetime,
        end: datetime,
        interval: Interval = Interval.DAILY
    ) -> pd.DataFrame:
        """
        查询历史K线数据（返回DataFrame）
        
        便捷方法，直接返回pandas DataFrame格式的数据。
        
        Args:
            symbol: 证券代码
            exchange: 交易所
            start: 开始时间
            end: 结束时间
            interval: K线周期
        
        Returns:
            包含OHLCV数据的DataFrame
        """
        request = HistoryRequest(
            symbol=symbol,
            exchange=exchange,
            start=start,
            end=end,
            interval=interval
        )
        bars = self.query_history(request)
        
        if not bars:
            return pd.DataFrame()
        
        data = []
        for bar in bars:
            data.append({
                "datetime": bar.datetime,
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume,
                "turnover": bar.turnover,
            })
        
        df = pd.DataFrame(data)
        df.set_index("datetime", inplace=True)
        return df
    
    @abstractmethod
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
            合约信息，如果不存在则返回None
        """
        pass
    
    @abstractmethod
    def query_contracts(
        self,
        exchange: Optional[Exchange] = None
    ) -> List[ContractData]:
        """
        查询所有合约
        
        Args:
            exchange: 交易所筛选，None表示查询所有
        
        Returns:
            合约列表
        """
        pass
    
    def subscribe(
        self,
        symbols: List[str],
        callback: Callable[[TickData], None]
    ) -> bool:
        """
        订阅实时行情
        
        Args:
            symbols: 证券代码列表
            callback: 行情回调函数
        
        Returns:
            订阅是否成功
        """
        # 默认不支持实时行情
        return False
    
    def unsubscribe(self, symbols: List[str]) -> bool:
        """
        取消订阅
        
        Args:
            symbols: 证券代码列表
        
        Returns:
            取消订阅是否成功
        """
        return False
    
    def register_tick_callback(self, callback: Callable[[TickData], None]) -> None:
        """注册Tick数据回调"""
        if callback not in self._callbacks["tick"]:
            self._callbacks["tick"].append(callback)
    
    def register_bar_callback(self, callback: Callable[[BarData], None]) -> None:
        """注册Bar数据回调"""
        if callback not in self._callbacks["bar"]:
            self._callbacks["bar"].append(callback)
    
    def _on_tick(self, tick: TickData) -> None:
        """触发Tick回调"""
        for callback in self._callbacks["tick"]:
            try:
                callback(tick)
            except Exception as e:
                print(f"[{self.name}] Tick回调异常: {e}")
    
    def _on_bar(self, bar: BarData) -> None:
        """触发Bar回调"""
        for callback in self._callbacks["bar"]:
            try:
                callback(bar)
            except Exception as e:
                print(f"[{self.name}] Bar回调异常: {e}")
