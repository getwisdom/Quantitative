"""
订单管理器

管理订单的创建、提交、取消和状态跟踪
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from enum import Enum
import uuid
import threading
from collections import defaultdict

from ..core.constants import (
    Direction, Offset, OrderType, OrderStatus, Exchange
)


@dataclass
class Order:
    """
    订单对象
    
    表示一个交易订单的完整信息
    """
    # 订单标识
    order_id: str                           # 本地订单ID
    symbol: str                             # 标的代码
    exchange: Exchange                      # 交易所
    
    # 订单内容
    direction: Direction                    # 交易方向
    offset: Offset                          # 开平方向
    order_type: OrderType                   # 订单类型
    price: float                            # 委托价格
    volume: float                           # 委托数量
    
    # 订单状态
    status: OrderStatus = OrderStatus.PENDING  # 订单状态
    traded: float = 0.0                     # 已成交数量
    remaining: float = 0.0                  # 剩余数量
    
    # 时间戳
    create_time: datetime = None            # 创建时间
    update_time: datetime = None            # 更新时间
    
    # 系统信息
    gateway_id: str = ""                    # 网关ID
    sys_order_id: str = ""                  # 交易所订单ID
    
    # 其他
    remark: str = ""                        # 备注
    
    def __post_init__(self):
        if self.create_time is None:
            self.create_time = datetime.now()
        if self.remaining == 0:
            self.remaining = self.volume
    
    @property
    def is_active(self) -> bool:
        """是否活跃订单"""
        return self.status in [
            OrderStatus.PENDING,
            OrderStatus.SUBMITTED,
            OrderStatus.PARTIAL
        ]
    
    @property
    def value(self) -> float:
        """订单金额"""
        return self.price * self.volume
    
    @property
    def traded_value(self) -> float:
        """已成交金额"""
        return self.price * self.traded
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "order_id": self.order_id,
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "direction": self.direction.value,
            "offset": self.offset.value,
            "order_type": self.order_type.value,
            "price": self.price,
            "volume": self.volume,
            "status": self.status.value,
            "traded": self.traded,
            "remaining": self.remaining,
            "create_time": self.create_time.isoformat() if self.create_time else None,
            "update_time": self.update_time.isoformat() if self.update_time else None,
        }


@dataclass 
class Trade:
    """
    成交记录
    
    表示一笔实际成交
    """
    trade_id: str                           # 成交ID
    order_id: str                           # 关联订单ID
    symbol: str                             # 标的代码
    exchange: Exchange                      # 交易所
    
    direction: Direction                    # 交易方向
    offset: Offset                          # 开平方向
    price: float                            # 成交价格
    volume: float                           # 成交数量
    
    trade_time: datetime = None             # 成交时间
    commission: float = 0.0                 # 手续费
    
    gateway_id: str = ""                    # 网关ID
    sys_trade_id: str = ""                  # 交易所成交ID
    
    def __post_init__(self):
        if self.trade_time is None:
            self.trade_time = datetime.now()
    
    @property
    def value(self) -> float:
        """成交金额"""
        return self.price * self.volume


class OrderManager:
    """
    订单管理器
    
    负责订单的生命周期管理：
    - 创建订单
    - 提交订单
    - 取消订单
    - 查询订单
    - 订单状态更新
    """
    
    def __init__(self):
        self._orders: Dict[str, Order] = {}             # order_id -> Order
        self._trades: Dict[str, Trade] = {}             # trade_id -> Trade
        self._symbol_orders: Dict[str, List[str]] = defaultdict(list)  # symbol -> [order_ids]
        
        self._order_id_counter = 0
        self._trade_id_counter = 0
        self._lock = threading.Lock()
        
        # 回调函数
        self._on_order_callback: Optional[Callable] = None
        self._on_trade_callback: Optional[Callable] = None
    
    def set_order_callback(self, callback: Callable[[Order], None]):
        """设置订单更新回调"""
        self._on_order_callback = callback
    
    def set_trade_callback(self, callback: Callable[[Trade], None]):
        """设置成交回调"""
        self._on_trade_callback = callback
    
    def _generate_order_id(self) -> str:
        """生成订单ID"""
        with self._lock:
            self._order_id_counter += 1
            return f"ORD_{datetime.now().strftime('%Y%m%d')}_{self._order_id_counter:06d}"
    
    def _generate_trade_id(self) -> str:
        """生成成交ID"""
        with self._lock:
            self._trade_id_counter += 1
            return f"TRD_{datetime.now().strftime('%Y%m%d')}_{self._trade_id_counter:06d}"
    
    def create_order(
        self,
        symbol: str,
        exchange: Exchange,
        direction: Direction,
        offset: Offset,
        order_type: OrderType,
        price: float,
        volume: float,
        gateway_id: str = "",
        remark: str = "",
    ) -> Order:
        """
        创建订单
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            direction: 交易方向
            offset: 开平方向
            order_type: 订单类型
            price: 委托价格
            volume: 委托数量
            gateway_id: 网关ID
            remark: 备注
        
        Returns:
            Order: 创建的订单对象
        """
        order = Order(
            order_id=self._generate_order_id(),
            symbol=symbol,
            exchange=exchange,
            direction=direction,
            offset=offset,
            order_type=order_type,
            price=price,
            volume=volume,
            gateway_id=gateway_id,
            remark=remark,
        )
        
        # 存储订单
        self._orders[order.order_id] = order
        self._symbol_orders[symbol].append(order.order_id)
        
        return order
    
    def update_order(
        self,
        order_id: str,
        status: Optional[OrderStatus] = None,
        traded: Optional[float] = None,
        sys_order_id: Optional[str] = None,
    ):
        """
        更新订单状态
        
        Args:
            order_id: 订单ID
            status: 新状态
            traded: 已成交数量
            sys_order_id: 交易所订单ID
        """
        order = self._orders.get(order_id)
        if not order:
            return
        
        if status is not None:
            order.status = status
        
        if traded is not None:
            order.traded = traded
            order.remaining = order.volume - traded
        
        if sys_order_id is not None:
            order.sys_order_id = sys_order_id
        
        order.update_time = datetime.now()
        
        # 触发回调
        if self._on_order_callback:
            self._on_order_callback(order)
    
    def record_trade(
        self,
        order_id: str,
        price: float,
        volume: float,
        commission: float = 0.0,
    ) -> Optional[Trade]:
        """
        记录成交
        
        Args:
            order_id: 订单ID
            price: 成交价格
            volume: 成交数量
            commission: 手续费
        
        Returns:
            Trade: 成交记录
        """
        order = self._orders.get(order_id)
        if not order:
            return None
        
        trade = Trade(
            trade_id=self._generate_trade_id(),
            order_id=order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            direction=order.direction,
            offset=order.offset,
            price=price,
            volume=volume,
            commission=commission,
            gateway_id=order.gateway_id,
        )
        
        # 存储成交
        self._trades[trade.trade_id] = trade
        
        # 更新订单
        new_traded = order.traded + volume
        if new_traded >= order.volume:
            self.update_order(order_id, OrderStatus.FILLED, new_traded)
        else:
            self.update_order(order_id, OrderStatus.PARTIAL, new_traded)
        
        # 触发回调
        if self._on_trade_callback:
            self._on_trade_callback(trade)
        
        return trade
    
    def cancel_order(self, order_id: str) -> bool:
        """
        取消订单
        
        Args:
            order_id: 订单ID
        
        Returns:
            bool: 是否成功
        """
        order = self._orders.get(order_id)
        if not order:
            return False
        
        if not order.is_active:
            return False
        
        self.update_order(order_id, OrderStatus.CANCELLED)
        return True
    
    def get_order(self, order_id: str) -> Optional[Order]:
        """获取订单"""
        return self._orders.get(order_id)
    
    def get_orders(
        self,
        symbol: Optional[str] = None,
        status: Optional[OrderStatus] = None,
        active_only: bool = False,
    ) -> List[Order]:
        """
        获取订单列表
        
        Args:
            symbol: 按标的筛选
            status: 按状态筛选
            active_only: 只返回活跃订单
        
        Returns:
            List[Order]: 订单列表
        """
        orders = list(self._orders.values())
        
        if symbol:
            order_ids = self._symbol_orders.get(symbol, [])
            orders = [o for o in orders if o.order_id in order_ids]
        
        if status:
            orders = [o for o in orders if o.status == status]
        
        if active_only:
            orders = [o for o in orders if o.is_active]
        
        return orders
    
    def get_active_orders(self, symbol: Optional[str] = None) -> List[Order]:
        """获取活跃订单"""
        return self.get_orders(symbol=symbol, active_only=True)
    
    def get_trades(
        self,
        symbol: Optional[str] = None,
        order_id: Optional[str] = None,
    ) -> List[Trade]:
        """
        获取成交记录
        
        Args:
            symbol: 按标的筛选
            order_id: 按订单筛选
        
        Returns:
            List[Trade]: 成交列表
        """
        trades = list(self._trades.values())
        
        if symbol:
            trades = [t for t in trades if t.symbol == symbol]
        
        if order_id:
            trades = [t for t in trades if t.order_id == order_id]
        
        return trades
    
    def clear(self):
        """清空所有订单和成交"""
        self._orders.clear()
        self._trades.clear()
        self._symbol_orders.clear()
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        total_orders = len(self._orders)
        active_orders = len([o for o in self._orders.values() if o.is_active])
        filled_orders = len([o for o in self._orders.values() if o.status == OrderStatus.FILLED])
        cancelled_orders = len([o for o in self._orders.values() if o.status == OrderStatus.CANCELLED])
        
        total_trades = len(self._trades)
        total_volume = sum(t.volume for t in self._trades.values())
        total_value = sum(t.value for t in self._trades.values())
        total_commission = sum(t.commission for t in self._trades.values())
        
        return {
            "total_orders": total_orders,
            "active_orders": active_orders,
            "filled_orders": filled_orders,
            "cancelled_orders": cancelled_orders,
            "total_trades": total_trades,
            "total_volume": total_volume,
            "total_value": total_value,
            "total_commission": total_commission,
        }
