"""
交易引擎模块

提供订单管理、持仓管理、交易网关等功能
"""

from .order_manager import OrderManager
from .position_manager import PositionManager, Position
from .gateway import BaseGateway, SimulatedGateway
from .engine import TradingEngine

__all__ = [
    "OrderManager",
    "PositionManager",
    "Position",
    "BaseGateway",
    "SimulatedGateway",
    "TradingEngine",
]