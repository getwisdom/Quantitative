"""
数据模型模块

定义行情数据的核心数据结构，包括Tick数据、K线数据等。

Author: QuantTrader Team
Date: 2026-01-21
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from src.core.constants import Exchange, Interval


@dataclass
class TickData:
    """
    Tick数据（逐笔数据）
    
    股票/期货的实时逐笔成交数据。
    
    Attributes:
        symbol: 证券代码
        exchange: 交易所
        datetime: 时间戳
        last_price: 最新价
        volume: 成交量
        turnover: 成交额
        open_interest: 持仓量（期货）
        bid_price_1~5: 买一~五价
        bid_volume_1~5: 买一~五量
        ask_price_1~5: 卖一~五价
        ask_volume_1~5: 卖一~五量
    
    Example:
        >>> tick = TickData(
        ...     symbol="600000",
        ...     exchange=Exchange.SH,
        ...     datetime=datetime.now(),
        ...     last_price=10.50,
        ...     volume=1000
        ... )
    """
    
    # 基本信息
    symbol: str                         # 证券代码
    exchange: Exchange                  # 交易所
    datetime: datetime                  # 时间戳
    
    # 成交信息
    last_price: float = 0.0            # 最新价
    volume: int = 0                     # 成交量
    turnover: float = 0.0              # 成交额
    open_interest: float = 0.0         # 持仓量（期货）
    
    # 盘口数据 - 买方
    bid_price_1: float = 0.0
    bid_price_2: float = 0.0
    bid_price_3: float = 0.0
    bid_price_4: float = 0.0
    bid_price_5: float = 0.0
    bid_volume_1: int = 0
    bid_volume_2: int = 0
    bid_volume_3: int = 0
    bid_volume_4: int = 0
    bid_volume_5: int = 0
    
    # 盘口数据 - 卖方
    ask_price_1: float = 0.0
    ask_price_2: float = 0.0
    ask_price_3: float = 0.0
    ask_price_4: float = 0.0
    ask_price_5: float = 0.0
    ask_volume_1: int = 0
    ask_volume_2: int = 0
    ask_volume_3: int = 0
    ask_volume_4: int = 0
    ask_volume_5: int = 0
    
    # 其他信息
    pre_close: float = 0.0             # 昨收价
    open_price: float = 0.0            # 开盘价
    high_price: float = 0.0            # 最高价
    low_price: float = 0.0             # 最低价
    
    @property
    def vt_symbol(self) -> str:
        """获取完整的证券代码（带交易所后缀）"""
        return f"{self.symbol}.{self.exchange.value}"
    
    def __repr__(self) -> str:
        return (
            f"TickData(symbol={self.vt_symbol}, "
            f"datetime={self.datetime}, "
            f"last_price={self.last_price}, "
            f"volume={self.volume})"
        )


@dataclass
class BarData:
    """
    K线数据
    
    股票/期货的K线（OHLCV）数据。
    
    Attributes:
        symbol: 证券代码
        exchange: 交易所
        datetime: 时间戳（K线的开始时间）
        interval: K线周期
        open: 开盘价
        high: 最高价
        low: 最低价
        close: 收盘价
        volume: 成交量
        turnover: 成交额
        open_interest: 持仓量（期货）
    
    Example:
        >>> bar = BarData(
        ...     symbol="600000",
        ...     exchange=Exchange.SH,
        ...     datetime=datetime.now(),
        ...     interval=Interval.DAILY,
        ...     open=10.40,
        ...     high=10.60,
        ...     low=10.35,
        ...     close=10.50,
        ...     volume=50000
        ... )
    """
    
    # 基本信息
    symbol: str                         # 证券代码
    exchange: Exchange                  # 交易所
    datetime: datetime                  # 时间戳
    interval: Interval = Interval.DAILY # K线周期
    
    # OHLCV数据
    open: float = 0.0                  # 开盘价
    high: float = 0.0                  # 最高价
    low: float = 0.0                   # 最低价
    close: float = 0.0                 # 收盘价
    volume: int = 0                     # 成交量
    turnover: float = 0.0              # 成交额
    open_interest: float = 0.0         # 持仓量（期货）
    
    # 兼容性别名
    @property
    def open_price(self) -> float:
        """开盘价别名"""
        return self.open
    
    @property
    def high_price(self) -> float:
        """最高价别名"""
        return self.high
    
    @property
    def low_price(self) -> float:
        """最低价别名"""
        return self.low
    
    @property
    def close_price(self) -> float:
        """收盘价别名"""
        return self.close
    
    @property
    def vt_symbol(self) -> str:
        """获取完整的证券代码（带交易所后缀）"""
        return f"{self.symbol}.{self.exchange.value}"
    
    def __repr__(self) -> str:
        return (
            f"BarData(symbol={self.vt_symbol}, "
            f"datetime={self.datetime}, "
            f"interval={self.interval.value}, "
            f"O={self.open}, H={self.high}, L={self.low}, C={self.close}, "
            f"V={self.volume})"
        )


@dataclass
class ContractData:
    """
    合约信息
    
    证券/期货合约的基本信息。
    
    Attributes:
        symbol: 证券代码
        exchange: 交易所
        name: 证券名称
        product: 产品类型
        size: 合约乘数
        pricetick: 最小价格变动
        min_volume: 最小交易量
    """
    
    symbol: str                         # 证券代码
    exchange: Exchange                  # 交易所
    name: str = ""                      # 证券名称
    product: str = ""                   # 产品类型
    size: float = 1.0                   # 合约乘数
    pricetick: float = 0.01            # 最小价格变动
    min_volume: int = 1                 # 最小交易量
    
    # 期权相关
    option_type: str = ""              # 期权类型
    option_strike: float = 0.0         # 行权价
    option_underlying: str = ""        # 标的代码
    option_expiry: Optional[datetime] = None  # 到期日
    
    @property
    def vt_symbol(self) -> str:
        """获取完整的证券代码"""
        return f"{self.symbol}.{self.exchange.value}"
    
    def __repr__(self) -> str:
        return f"ContractData(symbol={self.vt_symbol}, name={self.name})"


@dataclass 
class HistoryRequest:
    """
    历史数据请求
    
    用于请求历史K线数据。
    
    Attributes:
        symbol: 证券代码
        exchange: 交易所
        start: 开始时间
        end: 结束时间
        interval: K线周期
    """
    
    symbol: str
    exchange: Exchange
    start: datetime
    end: datetime
    interval: Interval = Interval.DAILY
    
    @property
    def vt_symbol(self) -> str:
        """获取完整的证券代码"""
        return f"{self.symbol}.{self.exchange.value}"
