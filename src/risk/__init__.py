"""
风险管理模块

提供仓位计算、风险规则、风险引擎等功能
"""

from .position_sizer import (
    PositionSizer,
    PositionSize,
    FixedSizer,
    PercentSizer,
    RiskBasedSizer,
    ATRSizer,
    KellySizer
)
from .risk_rules import (
    RiskRule,
    RiskCheckResult,
    MaxDrawdownRule,
    DailyLossLimitRule,
    MaxPositionRule,
    ConsecutiveLossRule,
)
from .risk_engine import RiskEngine

# 别名
SizerResult = PositionSize

__all__ = [
    "PositionSizer",
    "PositionSize",
    "SizerResult",
    "FixedSizer",
    "PercentSizer",
    "RiskBasedSizer",
    "ATRSizer",
    "KellySizer",
    "RiskRule",
    "RiskCheckResult",
    "MaxDrawdownRule",
    "DailyLossLimitRule",
    "MaxPositionRule",
    "ConsecutiveLossRule",
    "RiskEngine",
]