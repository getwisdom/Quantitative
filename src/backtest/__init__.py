"""
回测模块

提供回测引擎、分析器等功能
"""

from .engine import BacktestEngine
from .analyzer import PerformanceAnalyzer, BacktestResult
from .portfolio import Portfolio
from .broker import SimulatedBroker

# 别名，方便使用
BacktestAnalyzer = PerformanceAnalyzer

__all__ = [
    "BacktestEngine",
    "PerformanceAnalyzer",
    "BacktestAnalyzer",
    "BacktestResult",
    "Portfolio",
    "SimulatedBroker",
]