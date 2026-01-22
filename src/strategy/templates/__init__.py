# -*- coding: utf-8 -*-
"""
策略模板模块

提供常用的策略模板，供学习和参考使用。
"""

from .ma_cross import MACrossStrategy
from .momentum import MomentumStrategy

__all__ = [
    "MACrossStrategy",
    "MomentumStrategy",
]
