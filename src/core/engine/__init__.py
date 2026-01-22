"""
引擎模块

提供事件引擎、数据引擎、交易引擎等核心组件
"""

from .event_engine import EventEngine, Event

__all__ = ["EventEngine", "Event"]
