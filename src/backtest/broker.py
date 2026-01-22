"""
模拟经纪商模块

提供订单撮合和成交模拟功能
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional, List, Callable
from enum import Enum, auto

from ..core.constants import Direction, Offset, OrderType, OrderStatus
from .portfolio import Portfolio, PositionSide


class FillMode(Enum):
    """成交模式"""
    NEXT_BAR_OPEN = auto()      # 下一根K线开盘价成交
    CURRENT_BAR_CLOSE = auto()  # 当前K线收盘价成交
    LIMIT_ORDER = auto()        # 限价单撮合


@dataclass
class Order:
    """订单"""
    order_id: str               # 订单ID
    symbol: str                 # 标的代码
    exchange: str               # 交易所
    direction: Direction        # 方向
    offset: Offset              # 开平
    order_type: OrderType       # 订单类型
    price: float                # 委托价格
    volume: int                 # 委托数量
    traded: int = 0             # 已成交数量
    status: OrderStatus = OrderStatus.PENDING  # 状态
    datetime: datetime = None   # 委托时间
    
    @property
    def remaining(self) -> int:
        """剩余数量"""
        return self.volume - self.traded
    
    @property
    def is_active(self) -> bool:
        """是否活动"""
        return self.status in (
            OrderStatus.PENDING,
            OrderStatus.SUBMITTED,
            OrderStatus.PARTIAL,
        )


@dataclass
class BarSnapshot:
    """K线快照（用于撮合）"""
    symbol: str
    exchange: str
    datetime: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


class SimulatedBroker:
    """
    模拟经纪商
    
    负责订单管理和撮合
    """
    
    def __init__(
        self,
        portfolio: Portfolio,
        fill_mode: FillMode = FillMode.NEXT_BAR_OPEN,
        volume_limit: float = 0.1,
        reject_callback: Callable[[Order, str], None] = None,
        fill_callback: Callable[[Order], None] = None,
    ):
        """
        初始化
        
        Args:
            portfolio: 组合管理器
            fill_mode: 成交模式
            volume_limit: 成交量限制（订单量不能超过K线成交量的比例）
            reject_callback: 订单拒绝回调
            fill_callback: 订单成交回调
        """
        self.portfolio = portfolio
        self.fill_mode = fill_mode
        self.volume_limit = volume_limit
        self.reject_callback = reject_callback
        self.fill_callback = fill_callback
        
        # 活动订单
        self.active_orders: Dict[str, Order] = {}
        
        # 待撮合订单（等待下一根K线开盘）
        self.pending_orders: Dict[str, Order] = {}
        
        # 历史订单
        self.history_orders: List[Order] = []
        
        # 当前K线
        self.current_bars: Dict[str, BarSnapshot] = {}
        
        # 订单计数
        self._order_count = 0
    
    def reset(self) -> None:
        """重置"""
        self.active_orders.clear()
        self.pending_orders.clear()
        self.history_orders.clear()
        self.current_bars.clear()
        self._order_count = 0
    
    def _generate_order_id(self) -> str:
        """生成订单ID"""
        self._order_count += 1
        return f"O{self._order_count:08d}"
    
    def send_order(
        self,
        symbol: str,
        exchange: str,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
        dt: datetime = None,
    ) -> Optional[Order]:
        """
        发送订单
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            direction: 方向
            offset: 开平
            price: 价格
            volume: 数量
            order_type: 订单类型
            dt: 时间
        
        Returns:
            Order: 订单对象，失败返回None
        """
        # 验证订单
        reject_reason = self._validate_order(
            symbol, exchange, direction, offset, price, volume
        )
        
        if reject_reason:
            # 创建被拒绝的订单
            order = Order(
                order_id=self._generate_order_id(),
                symbol=symbol,
                exchange=exchange,
                direction=direction,
                offset=offset,
                order_type=order_type,
                price=price,
                volume=volume,
                status=OrderStatus.REJECTED,
                datetime=dt,
            )
            self.history_orders.append(order)
            
            if self.reject_callback:
                self.reject_callback(order, reject_reason)
            
            return None
        
        # 创建订单
        order = Order(
            order_id=self._generate_order_id(),
            symbol=symbol,
            exchange=exchange,
            direction=direction,
            offset=offset,
            order_type=order_type,
            price=price,
            volume=volume,
            status=OrderStatus.SUBMITTED,
            datetime=dt,
        )
        
        # 根据成交模式处理
        if self.fill_mode == FillMode.CURRENT_BAR_CLOSE:
            # 当前K线收盘价成交
            if symbol in self.current_bars:
                bar = self.current_bars[symbol]
                self._try_fill_order(order, bar)
            else:
                # 没有K线数据，加入待撮合
                self.pending_orders[order.order_id] = order
        else:
            # 下一根K线开盘价成交
            self.pending_orders[order.order_id] = order
        
        # 如果还是活动状态，加入活动订单
        if order.is_active:
            self.active_orders[order.order_id] = order
        
        return order
    
    def cancel_order(self, order_id: str) -> bool:
        """
        撤销订单
        
        Returns:
            bool: 是否成功
        """
        if order_id in self.active_orders:
            order = self.active_orders.pop(order_id)
            order.status = OrderStatus.CANCELLED
            self.history_orders.append(order)
            
            # 从待撮合中移除
            if order_id in self.pending_orders:
                del self.pending_orders[order_id]
            
            return True
        
        return False
    
    def _validate_order(
        self,
        symbol: str,
        exchange: str,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: int,
    ) -> Optional[str]:
        """
        验证订单
        
        Returns:
            str: 拒绝原因，None表示通过
        """
        if volume <= 0:
            return "无效的委托数量"
        
        if price <= 0:
            return "无效的委托价格"
        
        # 检查开仓资金
        if offset == Offset.OPEN:
            required = price * volume
            if required > self.portfolio.account.available:
                return f"资金不足: 需要{required:.2f}, 可用{self.portfolio.account.available:.2f}"
        
        # 检查平仓持仓
        else:
            if direction == Direction.LONG:
                # 平空仓，检查空头持仓
                pos = self.portfolio.get_position(symbol, exchange, PositionSide.SHORT)
            else:
                # 平多仓，检查多头持仓
                pos = self.portfolio.get_position(symbol, exchange, PositionSide.LONG)
            
            if pos.available < volume:
                return f"持仓不足: 需要{volume}, 可用{pos.available}"
        
        return None
    
    def _try_fill_order(self, order: Order, bar: BarSnapshot) -> bool:
        """
        尝试撮合订单
        
        Returns:
            bool: 是否成交
        """
        # 确定成交价格
        if self.fill_mode == FillMode.NEXT_BAR_OPEN:
            fill_price = bar.open
        elif self.fill_mode == FillMode.CURRENT_BAR_CLOSE:
            fill_price = bar.close
        else:
            # 限价单撮合
            if order.direction == Direction.LONG:
                # 买入：委托价 >= 最低价 才能成交
                if order.price < bar.low:
                    return False
                fill_price = min(order.price, bar.high)
            else:
                # 卖出：委托价 <= 最高价 才能成交
                if order.price > bar.high:
                    return False
                fill_price = max(order.price, bar.low)
        
        # 检查成交量限制
        max_volume = int(bar.volume * self.volume_limit)
        fill_volume = min(order.remaining, max_volume) if max_volume > 0 else order.remaining
        
        if fill_volume <= 0:
            return False
        
        # 执行成交
        trade = self.portfolio.update_trade(
            order_id=order.order_id,
            symbol=order.symbol,
            exchange=order.exchange,
            direction=order.direction,
            offset=order.offset,
            price=fill_price,
            volume=fill_volume,
            dt=bar.datetime,
        )
        
        # 更新订单状态
        order.traded += fill_volume
        if order.traded >= order.volume:
            order.status = OrderStatus.FILLED
        else:
            order.status = OrderStatus.PARTIAL
        
        # 从活动订单移除
        if not order.is_active:
            if order.order_id in self.active_orders:
                del self.active_orders[order.order_id]
            if order.order_id in self.pending_orders:
                del self.pending_orders[order.order_id]
            self.history_orders.append(order)
        
        # 回调
        if self.fill_callback:
            self.fill_callback(order)
        
        return True
    
    def on_bar(self, bar: BarSnapshot) -> None:
        """
        处理K线更新
        
        撮合待成交订单
        """
        # 更新当前K线
        self.current_bars[bar.symbol] = bar
        
        # 撮合待成交订单
        orders_to_fill = [
            o for o in list(self.pending_orders.values())
            if o.symbol == bar.symbol
        ]
        
        for order in orders_to_fill:
            self._try_fill_order(order, bar)
    
    def get_active_orders(self, symbol: str = None) -> List[Order]:
        """获取活动订单"""
        if symbol:
            return [o for o in self.active_orders.values() if o.symbol == symbol]
        return list(self.active_orders.values())
    
    def get_all_orders(self) -> List[Order]:
        """获取所有订单"""
        return list(self.active_orders.values()) + self.history_orders
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        all_orders = self.get_all_orders()
        
        filled_orders = [o for o in all_orders if o.status == OrderStatus.FILLED]
        rejected_orders = [o for o in all_orders if o.status == OrderStatus.REJECTED]
        cancelled_orders = [o for o in all_orders if o.status == OrderStatus.CANCELLED]
        
        return {
            "total_orders": len(all_orders),
            "active_orders": len(self.active_orders),
            "filled_orders": len(filled_orders),
            "rejected_orders": len(rejected_orders),
            "cancelled_orders": len(cancelled_orders),
            "fill_rate": len(filled_orders) / len(all_orders) if all_orders else 0,
        }
