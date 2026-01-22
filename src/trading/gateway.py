"""
交易网关

提供与交易所/券商的接口抽象
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
import threading
import time
import random

from ..core.constants import (
    Direction, Offset, OrderType, OrderStatus, Exchange
)
from .order_manager import Order, Trade, OrderManager
from .position_manager import PositionManager, Position


@dataclass
class AccountInfo:
    """
    账户信息
    """
    account_id: str                         # 账户ID
    balance: float = 0.0                    # 账户余额
    available: float = 0.0                  # 可用资金
    frozen: float = 0.0                     # 冻结资金
    margin: float = 0.0                     # 保证金占用
    commission: float = 0.0                 # 累计手续费
    
    # 盈亏
    realized_pnl: float = 0.0               # 已实现盈亏
    unrealized_pnl: float = 0.0             # 未实现盈亏
    
    # 时间
    update_time: datetime = None
    
    @property
    def equity(self) -> float:
        """总权益"""
        return self.balance + self.unrealized_pnl
    
    def to_dict(self) -> Dict:
        return {
            "account_id": self.account_id,
            "balance": self.balance,
            "available": self.available,
            "frozen": self.frozen,
            "equity": self.equity,
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.unrealized_pnl,
            "commission": self.commission,
        }


class BaseGateway(ABC):
    """
    交易网关基类
    
    定义与交易所/券商交互的接口
    """
    
    def __init__(self, gateway_id: str):
        self.gateway_id = gateway_id
        self._connected = False
        
        # 回调函数
        self._on_connected: Optional[Callable] = None
        self._on_disconnected: Optional[Callable] = None
        self._on_order: Optional[Callable] = None
        self._on_trade: Optional[Callable] = None
        self._on_position: Optional[Callable] = None
        self._on_account: Optional[Callable] = None
        self._on_error: Optional[Callable] = None
    
    @property
    def is_connected(self) -> bool:
        return self._connected
    
    # 回调设置
    def set_on_connected(self, callback: Callable):
        self._on_connected = callback
    
    def set_on_disconnected(self, callback: Callable):
        self._on_disconnected = callback
    
    def set_on_order(self, callback: Callable[[Order], None]):
        self._on_order = callback
    
    def set_on_trade(self, callback: Callable[[Trade], None]):
        self._on_trade = callback
    
    def set_on_position(self, callback: Callable[[Position], None]):
        self._on_position = callback
    
    def set_on_account(self, callback: Callable[[AccountInfo], None]):
        self._on_account = callback
    
    def set_on_error(self, callback: Callable[[str], None]):
        self._on_error = callback
    
    @abstractmethod
    def connect(self, config: Dict) -> bool:
        """
        连接网关
        
        Args:
            config: 连接配置
        
        Returns:
            bool: 是否成功
        """
        pass
    
    @abstractmethod
    def disconnect(self):
        """断开连接"""
        pass
    
    @abstractmethod
    def send_order(self, order: Order) -> bool:
        """
        发送订单
        
        Args:
            order: 订单对象
        
        Returns:
            bool: 是否成功
        """
        pass
    
    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """
        撤销订单
        
        Args:
            order_id: 订单ID
        
        Returns:
            bool: 是否成功
        """
        pass
    
    @abstractmethod
    def query_account(self) -> Optional[AccountInfo]:
        """查询账户"""
        pass
    
    @abstractmethod
    def query_positions(self) -> List[Position]:
        """查询持仓"""
        pass
    
    @abstractmethod
    def query_orders(self, active_only: bool = True) -> List[Order]:
        """查询订单"""
        pass


class SimulatedGateway(BaseGateway):
    """
    模拟交易网关
    
    用于模拟交易和测试
    """
    
    def __init__(
        self,
        gateway_id: str = "SIMULATED",
        commission_rate: float = 0.0003,
        slippage: float = 0.0001,
        fill_delay: float = 0.1,  # 成交延迟（秒）
    ):
        super().__init__(gateway_id)
        
        self._commission_rate = commission_rate
        self._slippage = slippage
        self._fill_delay = fill_delay
        
        # 账户
        self._account = AccountInfo(account_id="SIM_001")
        
        # 管理器
        self._order_manager = OrderManager()
        self._position_manager = PositionManager()
        
        # 价格数据
        self._prices: Dict[str, float] = {}  # symbol -> price
        
        # 后台线程
        self._running = False
        self._thread: Optional[threading.Thread] = None
    
    def connect(self, config: Dict = None) -> bool:
        """连接模拟网关"""
        if self._connected:
            return True
        
        # 初始化账户
        initial_capital = config.get("initial_capital", 1000000) if config else 1000000
        self._account.balance = initial_capital
        self._account.available = initial_capital
        self._account.update_time = datetime.now()
        
        self._connected = True
        self._running = True
        
        # 启动后台处理线程
        self._thread = threading.Thread(target=self._process_orders, daemon=True)
        self._thread.start()
        
        if self._on_connected:
            self._on_connected()
        
        return True
    
    def disconnect(self):
        """断开连接"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=1)
        
        self._connected = False
        
        if self._on_disconnected:
            self._on_disconnected()
    
    def set_price(self, symbol: str, price: float):
        """
        设置标的价格
        
        Args:
            symbol: 标的代码
            price: 价格
        """
        self._prices[symbol] = price
        
        # 更新持仓价格
        for pos in self._position_manager.get_all_positions():
            if pos.symbol == symbol:
                pos.last_price = price
    
    def send_order(self, order: Order) -> bool:
        """发送订单"""
        if not self._connected:
            return False
        
        # 验证资金
        required = order.value * (1 + self._commission_rate)
        if order.direction == Direction.LONG and order.offset == Offset.OPEN:
            if self._account.available < required:
                if self._on_error:
                    self._on_error(f"资金不足: 需要{required:.2f}, 可用{self._account.available:.2f}")
                return False
            
            # 冻结资金
            self._account.available -= required
            self._account.frozen += required
        
        # 更新订单状态
        order.status = OrderStatus.SUBMITTED
        order.gateway_id = self.gateway_id
        order.sys_order_id = f"SIM_{int(time.time()*1000)}"
        
        # 存储订单
        self._order_manager._orders[order.order_id] = order
        
        if self._on_order:
            self._on_order(order)
        
        return True
    
    def cancel_order(self, order_id: str) -> bool:
        """撤销订单"""
        order = self._order_manager.get_order(order_id)
        if not order or not order.is_active:
            return False
        
        # 解冻资金
        if order.direction == Direction.LONG and order.offset == Offset.OPEN:
            frozen = order.remaining * order.price * (1 + self._commission_rate)
            self._account.frozen -= frozen
            self._account.available += frozen
        
        order.status = OrderStatus.CANCELLED
        order.update_time = datetime.now()
        
        if self._on_order:
            self._on_order(order)
        
        return True
    
    def query_account(self) -> AccountInfo:
        """查询账户"""
        # 计算未实现盈亏
        self._account.unrealized_pnl = self._position_manager.get_total_pnl()
        self._account.update_time = datetime.now()
        return self._account
    
    def query_positions(self) -> List[Position]:
        """查询持仓"""
        return self._position_manager.get_positions_with_volume()
    
    def query_orders(self, active_only: bool = True) -> List[Order]:
        """查询订单"""
        return self._order_manager.get_orders(active_only=active_only)
    
    def _process_orders(self):
        """后台处理订单"""
        while self._running:
            try:
                # 处理活跃订单
                for order in self._order_manager.get_active_orders():
                    self._try_fill_order(order)
                
                time.sleep(0.01)  # 10ms
            except Exception as e:
                if self._on_error:
                    self._on_error(f"订单处理错误: {e}")
    
    def _try_fill_order(self, order: Order):
        """尝试成交订单"""
        # 获取当前价格
        price = self._prices.get(order.symbol)
        if price is None:
            return
        
        # 模拟成交逻辑
        can_fill = False
        fill_price = price
        
        if order.order_type == OrderType.MARKET:
            # 市价单立即成交
            can_fill = True
            # 添加滑点
            if order.direction == Direction.LONG:
                fill_price = price * (1 + self._slippage)
            else:
                fill_price = price * (1 - self._slippage)
        
        elif order.order_type == OrderType.LIMIT:
            # 限价单检查价格
            if order.direction == Direction.LONG:
                can_fill = price <= order.price
                fill_price = min(price, order.price)
            else:
                can_fill = price >= order.price
                fill_price = max(price, order.price)
        
        if can_fill:
            self._fill_order(order, fill_price, order.remaining)
    
    def _fill_order(self, order: Order, fill_price: float, fill_volume: float):
        """成交订单"""
        # 计算手续费
        commission = fill_price * fill_volume * self._commission_rate
        
        # 记录成交
        trade = self._order_manager.record_trade(
            order_id=order.order_id,
            price=fill_price,
            volume=fill_volume,
            commission=commission,
        )
        
        if not trade:
            return
        
        # 更新持仓
        is_open = order.offset == Offset.OPEN
        self._position_manager.update_position(
            symbol=order.symbol,
            exchange=order.exchange,
            direction=order.direction,
            volume=fill_volume,
            price=fill_price,
            is_open=is_open,
        )
        
        # 更新账户
        trade_value = fill_price * fill_volume
        
        if order.direction == Direction.LONG:
            if is_open:
                # 买入开仓
                self._account.frozen -= trade_value * (1 + self._commission_rate)
            else:
                # 卖出平仓
                self._account.available += trade_value - commission
        else:
            if is_open:
                # 卖出开仓
                pass  # 保证金交易
            else:
                # 买入平仓
                pass
        
        self._account.commission += commission
        self._account.balance -= commission
        
        # 触发回调
        if self._on_trade:
            self._on_trade(trade)
        
        if self._on_order:
            self._on_order(order)
