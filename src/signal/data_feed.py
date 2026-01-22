# -*- coding: utf-8 -*-
"""
实时数据源模块

支持从多个数据源获取实时行情数据。

数据源支持:
1. AKShare - 免费开源数据接口
2. Tushare - 专业金融数据
3. 新浪/腾讯 - 实时行情
4. 东方财富 - 实时行情

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Callable, Any
import logging
import queue

logger = logging.getLogger(__name__)


class DataSource(Enum):
    """数据源枚举"""
    AKSHARE = "akshare"           # AKShare开源数据
    TUSHARE = "tushare"           # Tushare专业数据
    SINA = "sina"                 # 新浪财经
    TENCENT = "tencent"           # 腾讯财经
    EASTMONEY = "eastmoney"       # 东方财富


@dataclass
class RealtimeQuote:
    """
    实时行情数据
    """
    symbol: str                   # 股票代码
    name: str                     # 股票名称
    price: float                  # 当前价格
    open: float                   # 开盘价
    high: float                   # 最高价
    low: float                    # 最低价
    pre_close: float              # 昨收价
    volume: float                 # 成交量
    amount: float                 # 成交额
    bid_price: float = 0.0        # 买一价
    ask_price: float = 0.0        # 卖一价
    bid_volume: int = 0           # 买一量
    ask_volume: int = 0           # 卖一量
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def change(self) -> float:
        """涨跌额"""
        return self.price - self.pre_close
    
    @property
    def change_pct(self) -> float:
        """涨跌幅(%)"""
        if self.pre_close == 0:
            return 0.0
        return (self.price - self.pre_close) / self.pre_close * 100
    
    @property
    def amplitude(self) -> float:
        """振幅(%)"""
        if self.pre_close == 0:
            return 0.0
        return (self.high - self.low) / self.pre_close * 100
    
    def __repr__(self) -> str:
        sign = "+" if self.change >= 0 else ""
        return f"{self.symbol} {self.name}: {self.price:.2f} ({sign}{self.change_pct:.2f}%)"


class BaseDataFeed(ABC):
    """数据源基类"""
    
    @abstractmethod
    def get_realtime_quote(self, symbol: str) -> Optional[RealtimeQuote]:
        """获取单个股票实时行情"""
        pass
    
    @abstractmethod
    def get_realtime_quotes(self, symbols: List[str]) -> Dict[str, RealtimeQuote]:
        """批量获取实时行情"""
        pass


class AKShareDataFeed(BaseDataFeed):
    """
    AKShare数据源
    
    使用免费开源的AKShare库获取A股实时行情。
    已集成 DataManager 统一数据管理。
    """
    
    def __init__(self):
        self._initialized = False
        self._data_manager = None
        self._init_akshare()
    
    def _init_akshare(self):
        """初始化AKShare"""
        try:
            # 优先使用 DataManager
            from ..core.data_manager import get_data_manager
            self._data_manager = get_data_manager()
            self._initialized = True
            logger.info("AKShare数据源初始化成功 (使用 DataManager)")
        except ImportError:
            logger.warning("DataManager 不可用")
            self._initialized = False
    
    def get_realtime_quote(self, symbol: str) -> Optional[RealtimeQuote]:
        """获取单个股票实时行情"""
        quotes = self.get_realtime_quotes([symbol])
        return quotes.get(symbol)
    
    def get_realtime_quotes(self, symbols: List[str]) -> Dict[str, RealtimeQuote]:
        """
        批量获取实时行情
        
        统一通过 DataManager 获取，自动处理缓存和重试
        """
        if not self._initialized or not self._data_manager:
            logger.error("AKShare未初始化")
            return {}
        
        result = {}
        try:
            for symbol in symbols:
                # 标准化代码（去掉交易所后缀）
                clean_symbol = symbol.split('.')[0]
                
                # 从 DataManager 获取实时行情
                quote_data = self._data_manager.get_quote(clean_symbol)
                
                if quote_data is None:
                    continue
                
                # 转换为 RealtimeQuote 格式
                quote = RealtimeQuote(
                    symbol=symbol,
                    name=getattr(quote_data, 'name', ''),
                    price=getattr(quote_data, 'price', 0.0),
                    open=getattr(quote_data, 'open', 0.0),
                    high=getattr(quote_data, 'high', 0.0),
                    low=getattr(quote_data, 'low', 0.0),
                    pre_close=getattr(quote_data, 'pre_close', 0.0),
                    volume=getattr(quote_data, 'volume', 0),
                    amount=getattr(quote_data, 'amount', 0),
                    timestamp=datetime.now()
                )
                result[symbol] = quote
                
        except Exception as e:
            logger.error(f"获取实时行情失败: {e}")
        
        return result


class SinaDataFeed(BaseDataFeed):
    """
    新浪财经数据源
    
    通过新浪股票API获取实时行情，速度快，免费无限制。
    """
    
    def __init__(self):
        self._session = None
        self._init_session()
    
    def _init_session(self):
        """初始化HTTP会话"""
        try:
            import requests
            self._session = requests.Session()
            self._session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            logger.info("新浪数据源初始化成功")
        except ImportError:
            logger.warning("requests未安装，请执行: pip install requests")
    
    def _convert_symbol(self, symbol: str) -> str:
        """转换代码格式为新浪格式"""
        clean = symbol.split('.')[0]
        if symbol.endswith('.SH') or clean.startswith('6'):
            return f"sh{clean}"
        elif symbol.endswith('.SZ') or clean.startswith(('0', '3')):
            return f"sz{clean}"
        elif clean.startswith('8') or clean.startswith('4'):
            return f"bj{clean}"  # 北交所
        return f"sh{clean}"
    
    def get_realtime_quote(self, symbol: str) -> Optional[RealtimeQuote]:
        """获取单个股票实时行情"""
        quotes = self.get_realtime_quotes([symbol])
        return quotes.get(symbol)
    
    def get_realtime_quotes(self, symbols: List[str]) -> Dict[str, RealtimeQuote]:
        """批量获取实时行情"""
        if not self._session:
            return {}
        
        result = {}
        try:
            # 转换代码格式
            sina_symbols = [self._convert_symbol(s) for s in symbols]
            symbol_map = dict(zip(sina_symbols, symbols))
            
            # 新浪股票API
            url = f"http://hq.sinajs.cn/list={','.join(sina_symbols)}"
            response = self._session.get(url, timeout=5)
            response.encoding = 'gbk'
            
            # 解析响应
            for line in response.text.strip().split('\n'):
                if not line or '=' not in line:
                    continue
                
                # 解析: var hq_str_sh600000="浦发银行,12.35,..."
                parts = line.split('=')
                sina_code = parts[0].split('_')[-1]
                data_str = parts[1].strip('"').strip(';').strip('"')
                
                if not data_str:
                    continue
                
                fields = data_str.split(',')
                if len(fields) < 32:
                    continue
                
                original_symbol = symbol_map.get(sina_code, sina_code)
                
                quote = RealtimeQuote(
                    symbol=original_symbol,
                    name=fields[0],
                    open=float(fields[1] or 0),
                    pre_close=float(fields[2] or 0),
                    price=float(fields[3] or 0),
                    high=float(fields[4] or 0),
                    low=float(fields[5] or 0),
                    volume=float(fields[8] or 0),
                    amount=float(fields[9] or 0),
                    bid_price=float(fields[11] or 0),
                    ask_price=float(fields[21] or 0),
                    bid_volume=int(float(fields[10] or 0)),
                    ask_volume=int(float(fields[20] or 0)),
                    timestamp=datetime.now()
                )
                result[original_symbol] = quote
                
        except Exception as e:
            logger.error(f"新浪行情获取失败: {e}")
        
        return result


class RealtimeDataFeed:
    """
    实时数据订阅服务
    
    支持多股票订阅，定时刷新行情，通过回调推送数据。
    
    使用示例:
    ```python
    def on_quote(quote: RealtimeQuote):
        print(f"收到行情: {quote}")
    
    feed = RealtimeDataFeed(source=DataSource.SINA)
    feed.subscribe(['600000.SH', '000001.SZ'])
    feed.set_callback(on_quote)
    feed.start()
    ```
    """
    
    def __init__(
        self,
        source: DataSource = DataSource.SINA,
        refresh_interval: float = 3.0
    ):
        """
        初始化数据订阅服务
        
        Args:
            source: 数据源
            refresh_interval: 刷新间隔（秒）
        """
        self._source = source
        self._refresh_interval = refresh_interval
        self._subscribed_symbols: List[str] = []
        self._callbacks: List[Callable[[RealtimeQuote], None]] = []
        self._batch_callbacks: List[Callable[[Dict[str, RealtimeQuote]], None]] = []
        
        # 最新行情缓存
        self._latest_quotes: Dict[str, RealtimeQuote] = {}
        
        # 运行状态
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 初始化数据源
        self._data_feed = self._create_data_feed(source)
        
        logger.info(f"实时数据服务初始化完成，数据源: {source.value}")
    
    def _create_data_feed(self, source: DataSource) -> BaseDataFeed:
        """创建数据源实例"""
        if source == DataSource.AKSHARE:
            return AKShareDataFeed()
        elif source == DataSource.SINA:
            return SinaDataFeed()
        else:
            logger.warning(f"暂不支持的数据源: {source}, 使用新浪数据源")
            return SinaDataFeed()
    
    def subscribe(self, symbols: List[str]) -> None:
        """
        订阅股票
        
        Args:
            symbols: 股票代码列表，如 ['600000.SH', '000001.SZ']
        """
        for symbol in symbols:
            if symbol not in self._subscribed_symbols:
                self._subscribed_symbols.append(symbol)
                logger.info(f"订阅股票: {symbol}")
    
    def unsubscribe(self, symbols: List[str]) -> None:
        """取消订阅"""
        for symbol in symbols:
            if symbol in self._subscribed_symbols:
                self._subscribed_symbols.remove(symbol)
                logger.info(f"取消订阅: {symbol}")
    
    def set_callback(self, callback: Callable[[RealtimeQuote], None]) -> None:
        """设置单个行情回调"""
        self._callbacks.append(callback)
    
    def set_batch_callback(self, callback: Callable[[Dict[str, RealtimeQuote]], None]) -> None:
        """设置批量行情回调"""
        self._batch_callbacks.append(callback)
    
    def get_latest_quote(self, symbol: str) -> Optional[RealtimeQuote]:
        """获取最新行情"""
        return self._latest_quotes.get(symbol)
    
    def get_all_quotes(self) -> Dict[str, RealtimeQuote]:
        """获取所有订阅股票的最新行情"""
        return self._latest_quotes.copy()
    
    def start(self) -> None:
        """启动数据订阅"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("实时数据服务已启动")
    
    def stop(self) -> None:
        """停止数据订阅"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("实时数据服务已停止")
    
    def _run_loop(self) -> None:
        """数据刷新循环"""
        while self._running:
            try:
                if self._subscribed_symbols:
                    # 获取批量行情
                    quotes = self._data_feed.get_realtime_quotes(self._subscribed_symbols)
                    
                    if quotes:
                        # 更新缓存
                        self._latest_quotes.update(quotes)
                        
                        # 触发批量回调
                        for callback in self._batch_callbacks:
                            try:
                                callback(quotes)
                            except Exception as e:
                                logger.error(f"批量回调执行失败: {e}")
                        
                        # 触发单个回调
                        for symbol, quote in quotes.items():
                            for callback in self._callbacks:
                                try:
                                    callback(quote)
                                except Exception as e:
                                    logger.error(f"回调执行失败: {e}")
                
            except Exception as e:
                logger.error(f"数据刷新失败: {e}")
            
            time.sleep(self._refresh_interval)
    
    @property
    def is_running(self) -> bool:
        """是否正在运行"""
        return self._running
    
    @property
    def subscribed_symbols(self) -> List[str]:
        """已订阅的股票列表"""
        return self._subscribed_symbols.copy()


# ==================== 便捷函数 ====================

def get_realtime_quote(symbol: str, source: DataSource = DataSource.SINA) -> Optional[RealtimeQuote]:
    """
    快速获取单个股票实时行情
    
    Args:
        symbol: 股票代码，如 '600000.SH' 或 '600000'
        source: 数据源
        
    Returns:
        实时行情数据
    """
    feed = SinaDataFeed() if source == DataSource.SINA else AKShareDataFeed()
    return feed.get_realtime_quote(symbol)


def get_realtime_quotes(symbols: List[str], source: DataSource = DataSource.SINA) -> Dict[str, RealtimeQuote]:
    """
    快速批量获取实时行情
    
    Args:
        symbols: 股票代码列表
        source: 数据源
        
    Returns:
        股票代码到行情的字典
    """
    feed = SinaDataFeed() if source == DataSource.SINA else AKShareDataFeed()
    return feed.get_realtime_quotes(symbols)
