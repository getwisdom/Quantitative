"""
数据适配器模块

提供各种数据源的适配器实现。
"""

from .base import DataAdapterBase
from .akshare_adapter import AKShareAdapter

__all__ = [
    "DataAdapterBase",
    "AKShareAdapter",
]
