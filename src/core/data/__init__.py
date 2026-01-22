"""
数据模块

提供数据获取、存储和管理功能。

包含:
- models: 数据模型 (TickData, BarData, ContractData)
- adapters: 数据源适配器 (AKShare, Tushare等)
- data_engine: 数据引擎
"""

from .models import (
    TickData,
    BarData,
    ContractData,
    HistoryRequest,
)

from .data_engine import DataEngine

from .adapters import (
    DataAdapterBase,
    AKShareAdapter,
)

__all__ = [
    # 数据模型
    "TickData",
    "BarData",
    "ContractData",
    "HistoryRequest",
    # 数据引擎
    "DataEngine",
    # 适配器
    "DataAdapterBase",
    "AKShareAdapter",
]
