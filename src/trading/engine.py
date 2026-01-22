"""
交易引擎

核心交易管理模块，协调订单、持仓、账户和网关
"""

from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
import threading
import logging

from ..core.constants import (
    Direction, Offset, OrderType, OrderStatus, Exchange, EventType
)
from ..core.engine.event_engine import EventEngine, Event
from .order_manager import OrderManager, Order, Trade
from .position_manager import PositionManager, Position
from .gateway import BaseGateway, SimulatedGateway, AccountInfo


class TradingEngine:
    """
    交易引擎
    
    负责：
    - 管理交易网关
    - 协调订单和持仓
    - 处理交易事件
    - 提供交易接口
    """
    
    def __init__(self, event_engine: EventEngine = None):
        """
        初始化
        
        Args:
            event_engine: 事件引擎（可选）
        """
        self._event_engine = event_engine
        
        # 管理器
        self._order_manager = OrderManager()
        self._position_manager = PositionManager()
        
        # 网关
        self._gateways: Dict[str, BaseGateway] = {}
        self._default_gateway: Optional[str] = None
        
        # 状态
        self._running = False
        self._lock = threading.Lock()
        
        # 日志
        self._logger = logging.getLogger(__name__)
        
        # 设置回调
        self._order_manager.set_order_callback(self._on_order_update)
        self._order_manager.set_trade_callback(self._on_trade_update)
    
    def start(self):
        """启动交易引擎"""
        if self._running:
            return
        
        self._running = True
        self._logger.info("交易引擎已启动")
    
    def stop(self):
        """停止交易引擎"""
        if not self._running:
            return
        
        # 断开所有网关
        for gateway in self._gateways.values():
            if gateway.is_connected:
                gateway.disconnect()
        
        self._running = False
        self._logger.info("交易引擎已停止")
    
    # ==================== 网关管理 ====================
    
    def add_gateway(self, gateway: BaseGateway, default: bool = False):
        """
        添加交易网关
        
        Args:
            gateway: 网关对象
            default: 是否设为默认
        """
        gateway_id = gateway.gateway_id
        
        # 设置回调
        gateway.set_on_order(self._on_gateway_order)
        gateway.set_on_trade(self._on_gateway_trade)
        gateway.set_on_position(self._on_gateway_position)
        gateway.set_on_account(self._on_gateway_account)
        gateway.set_on_error(self._on_gateway_error)
        
        self._gateways[gateway_id] = gateway
        
        if default or self._default_gateway is None:
            self._default_gateway = gateway_id
        
        self._logger.info(f"添加网关: {gateway_id}")
    
    def remove_gateway(self, gateway_id: str):
        """移除网关"""
        if gateway_id in self._gateways:
            gateway = self._gateways[gateway_id]
            if gateway.is_connected:
                gateway.disconnect()
            del self._gateways[gateway_id]
            
            if self._default_gateway == gateway_id:
                self._default_gateway = None
    
    def get_gateway(self, gateway_id: str = None) -> Optional[BaseGateway]:
        """获取网关"""
        if gateway_id is None:
            gateway_id = self._default_gateway
        return self._gateways.get(gateway_id)
    
    def connect_gateway(self, gateway_id: str = None, config: Dict = None) -> bool:
        """连接网关"""
        gateway = self.get_gateway(gateway_id)
        if not gateway:
            return False
        
        return gateway.connect(config or {})
    
    def disconnect_gateway(self, gateway_id: str = None):
        """断开网关"""
        gateway = self.get_gateway(gateway_id)
        if gateway:
            gateway.disconnect()
    
    # ==================== 交易接口 ====================
    
    def buy(
        self,
        symbol: str,
        price: float,
        volume: float,
        exchange: Exchange = Exchange.SH,
        order_type: OrderType = OrderType.LIMIT,
        gateway_id: str = None,
        remark: str = "",
    ) -> Optional[str]:
        """
        买入
        
        Args:
            symbol: 标的代码
            price: 价格
            volume: 数量
            exchange: 交易所
            order_type: 订单类型
            gateway_id: 网关ID
            remark: 备注
        
        Returns:
            str: 订单ID，失败返回None
        """
        return self.send_order(
            symbol=symbol,
            exchange=exchange,
            direction=Direction.LONG,
            offset=Offset.OPEN,
            order_type=order_type,
            price=price,
            volume=volume,
            gateway_id=gateway_id,
            remark=remark,
        )
    
    def sell(
        self,
        symbol: str,
        price: float,
        volume: float,
        exchange: Exchange = Exchange.SH,
        order_type: OrderType = OrderType.LIMIT,
        gateway_id: str = None,
        remark: str = "",
    ) -> Optional[str]:
        """
        卖出
        
        Args:
            symbol: 标的代码
            price: 价格
            volume: 数量
            exchange: 交易所
            order_type: 订单类型
            gateway_id: 网关ID
            remark: 备注
        
        Returns:
            str: 订单ID，失败返回None
        """
        return self.send_order(
            symbol=symbol,
            exchange=exchange,
            direction=Direction.SHORT,
            offset=Offset.CLOSE,
            order_type=order_type,
            price=price,
            volume=volume,
            gateway_id=gateway_id,
            remark=remark,
        )
    
    def send_order(
        self,
        symbol: str,
        exchange: Exchange,
        direction: Direction,
        offset: Offset,
        order_type: OrderType,
        price: float,
        volume: float,
        gateway_id: str = None,
        remark: str = "",
    ) -> Optional[str]:
        """
        发送订单
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            direction: 方向
            offset: 开平
            order_type: 订单类型
            price: 价格
            volume: 数量
            gateway_id: 网关ID
            remark: 备注
        
        Returns:
            str: 订单ID，失败返回None
        """
        if not self._running:
            self._logger.error("交易引擎未启动")
            return None
        
        gateway = self.get_gateway(gateway_id)
        if not gateway:
            self._logger.error(f"网关不存在: {gateway_id}")
            return None
        
        if not gateway.is_connected:
            self._logger.error(f"网关未连接: {gateway.gateway_id}")
            return None
        
        # 创建订单
        order = self._order_manager.create_order(
            symbol=symbol,
            exchange=exchange,
            direction=direction,
            offset=offset,
            order_type=order_type,
            price=price,
            volume=volume,
            gateway_id=gateway.gateway_id,
            remark=remark,
        )
        
        # 发送订单
        success = gateway.send_order(order)
        
        if success:
            self._logger.info(f"订单已发送: {order.order_id}")
            return order.order_id
        else:
            self._order_manager.update_order(order.order_id, OrderStatus.REJECTED)
            self._logger.error(f"订单发送失败: {order.order_id}")
            return None
    
    def cancel_order(self, order_id: str) -> bool:
        """
        撤销订单
        
        Args:
            order_id: 订单ID
        
        Returns:
            bool: 是否成功
        """
        order = self._order_manager.get_order(order_id)
        if not order:
            self._logger.error(f"订单不存在: {order_id}")
            return False
        
        gateway = self.get_gateway(order.gateway_id)
        if not gateway:
            return False
        
        success = gateway.cancel_order(order_id)
        
        if success:
            self._logger.info(f"订单已撤销: {order_id}")
        else:
            self._logger.error(f"订单撤销失败: {order_id}")
        
        return success
    
    def cancel_all_orders(self, symbol: str = None) -> int:
        """
        撤销所有订单
        
        Args:
            symbol: 标的代码（可选，不指定则撤销全部）
        
        Returns:
            int: 撤销数量
        """
        count = 0
        for order in self._order_manager.get_active_orders(symbol):
            if self.cancel_order(order.order_id):
                count += 1
        
        return count
    
    # ==================== 查询接口 ====================
    
    def get_order(self, order_id: str) -> Optional[Order]:
        """获取订单"""
        return self._order_manager.get_order(order_id)
    
    def get_orders(
        self,
        symbol: str = None,
        active_only: bool = False,
    ) -> List[Order]:
        """获取订单列表"""
        return self._order_manager.get_orders(symbol=symbol, active_only=active_only)
    
    def get_active_orders(self, symbol: str = None) -> List[Order]:
        """获取活跃订单"""
        return self._order_manager.get_active_orders(symbol)
    
    def get_trades(self, symbol: str = None) -> List[Trade]:
        """获取成交记录"""
        return self._order_manager.get_trades(symbol=symbol)
    
    def get_position(self, symbol: str, exchange: Exchange) -> Optional[Position]:
        """获取持仓"""
        return self._position_manager.get_position(symbol, exchange)
    
    def get_positions(self) -> List[Position]:
        """获取所有持仓"""
        return self._position_manager.get_positions_with_volume()
    
    def get_account(self, gateway_id: str = None) -> Optional[AccountInfo]:
        """获取账户信息"""
        gateway = self.get_gateway(gateway_id)
        if gateway:
            return gateway.query_account()
        return None
    
    # ==================== 事件回调 ====================
    
    def _on_order_update(self, order: Order):
        """订单更新回调"""
        if self._event_engine:
            event = Event(EventType.ORDER, order)
            self._event_engine.put(event)
    
    def _on_trade_update(self, trade: Trade):
        """成交更新回调"""
        if self._event_engine:
            event = Event(EventType.TRADE, trade)
            self._event_engine.put(event)
    
    def _on_gateway_order(self, order: Order):
        """网关订单回调"""
        self._order_manager._orders[order.order_id] = order
        self._on_order_update(order)
    
    def _on_gateway_trade(self, trade: Trade):
        """网关成交回调"""
        self._order_manager._trades[trade.trade_id] = trade
        self._on_trade_update(trade)
    
    def _on_gateway_position(self, position: Position):
        """网关持仓回调"""
        if self._event_engine:
            event = Event(EventType.POSITION, position)
            self._event_engine.put(event)
    
    def _on_gateway_account(self, account: AccountInfo):
        """网关账户回调"""
        if self._event_engine:
            event = Event(EventType.ACCOUNT, account)
            self._event_engine.put(event)
    
    def _on_gateway_error(self, error_msg: str):
        """网关错误回调"""
        self._logger.error(f"网关错误: {error_msg}")
        if self._event_engine:
            event = Event(EventType.ERROR, {"message": error_msg})
            self._event_engine.put(event)
    
    # ==================== 统计信息 ====================
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        order_stats = self._order_manager.get_statistics()
        position_stats = self._position_manager.get_statistics()
        
        return {
            "orders": order_stats,
            "positions": position_stats,
            "gateways": {
                gw_id: gw.is_connected 
                for gw_id, gw in self._gateways.items()
            },
        }
