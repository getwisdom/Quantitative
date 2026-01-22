"""
核心模块

提供量化交易系统的核心组件，包括：
- 常量定义 (constants)
- 事件引擎 (engine)
- 数据模块 (data)
"""

from .constants import (
    EventType,
    Direction,
    Offset,
    OrderType,
    OrderStatus,
    SecType,
    Exchange,
    Interval,
    LogLevel,
    DATETIME_FORMAT,
    DATE_FORMAT,
    TIME_FORMAT,
    DEFAULT_CAPITAL,
    DEFAULT_COMMISSION_RATE,
    DEFAULT_SLIPPAGE,
)

from .engine import EventEngine, Event

from .data import (
    TickData,
    BarData,
    ContractData,
    HistoryRequest,
    DataEngine,
    DataAdapterBase,
    AKShareAdapter,
)

__all__ = [
    # 事件引擎
    "EventEngine",
    "Event",
    # 数据引擎
    "DataEngine",
    # 数据模型
    "TickData",
    "BarData",
    "ContractData",
    "HistoryRequest",
    # 数据适配器
    "DataAdapterBase",
    "AKShareAdapter",
    # 枚举类型
    "EventType",
    "Direction",
    "Offset",
    "OrderType",
    "OrderStatus",
    "SecType",
    "Exchange",
    "Interval",
    "LogLevel",
    # 常量
    "DATETIME_FORMAT",
    "DATE_FORMAT",
    "TIME_FORMAT",
    "DEFAULT_CAPITAL",
    "DEFAULT_COMMISSION_RATE",
    "DEFAULT_SLIPPAGE",
]