# -*- coding: utf-8 -*-
"""
策略基类模块

提供策略开发的基础框架，定义策略生命周期和核心接口。

策略生命周期:
1. on_init()    - 策略初始化，设置参数
2. on_start()   - 策略启动，开始接收数据
3. on_bar()     - 收到K线数据时触发
4. on_tick()    - 收到Tick数据时触发
5. on_order()   - 订单状态更新时触发
6. on_trade()   - 成交回报时触发
7. on_stop()    - 策略停止时触发

Author: QuantTrader Team
Date: 2026-01-21
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
import logging

from ..core.constants import (
    Direction,
    Offset,
    OrderType,
    Exchange,
    Interval,
)
from ..core.data.models import BarData, TickData


class StrategyStatus(Enum):
    """策略状态枚举"""
    CREATED = "created"       # 已创建
    INITED = "inited"         # 已初始化
    RUNNING = "running"       # 运行中
    STOPPED = "stopped"       # 已停止
    ERROR = "error"           # 错误状态


@dataclass
class Signal:
    """
    交易信号
    
    策略产生的交易信号，由策略引擎转发给交易引擎执行。
    """
    strategy_name: str           # 策略名称
    symbol: str                  # 标的代码
    exchange: Exchange           # 交易所
    direction: Direction         # 交易方向
    offset: Offset               # 开平方向
    price: float                 # 价格
    volume: int                  # 数量
    order_type: OrderType = OrderType.LIMIT  # 订单类型
    datetime: datetime = field(default_factory=datetime.now)
    comment: str = ""            # 备注
    
    def __repr__(self) -> str:
        return (
            f"Signal({self.strategy_name}: "
            f"{self.direction.value} {self.offset.value} "
            f"{self.symbol} {self.volume}@{self.price})"
        )


@dataclass
class Position:
    """
    持仓信息
    
    记录策略在某个标的上的持仓状态。
    """
    symbol: str                  # 标的代码
    exchange: Exchange           # 交易所
    direction: Direction         # 持仓方向
    volume: int = 0              # 持仓数量
    frozen: int = 0              # 冻结数量
    cost: float = 0.0            # 持仓成本
    pnl: float = 0.0             # 持仓盈亏
    
    @property
    def available(self) -> int:
        """可用数量"""
        return self.volume - self.frozen
    
    def __repr__(self) -> str:
        return f"Position({self.symbol}: {self.direction.value} {self.volume})"


@dataclass
class OrderData:
    """
    订单数据
    
    记录订单的完整信息。
    """
    order_id: str                # 订单ID
    symbol: str                  # 标的代码
    exchange: Exchange           # 交易所
    direction: Direction         # 交易方向
    offset: Offset               # 开平方向
    price: float                 # 委托价格
    volume: int                  # 委托数量
    traded: int = 0              # 成交数量
    status: str = "submitted"    # 订单状态
    datetime: datetime = field(default_factory=datetime.now)
    
    @property
    def is_active(self) -> bool:
        """订单是否活跃"""
        return self.status in ["submitted", "partial"]


@dataclass
class TradeData:
    """
    成交数据
    
    记录成交回报信息。
    """
    trade_id: str                # 成交ID
    order_id: str                # 订单ID
    symbol: str                  # 标的代码
    exchange: Exchange           # 交易所
    direction: Direction         # 交易方向
    offset: Offset               # 开平方向
    price: float                 # 成交价格
    volume: int                  # 成交数量
    datetime: datetime = field(default_factory=datetime.now)
    commission: float = 0.0      # 手续费


class StrategyBase(ABC):
    """
    策略基类
    
    所有交易策略都应该继承此类，并实现必要的回调方法。
    
    使用示例:
    ```python
    class MyStrategy(StrategyBase):
        # 策略参数
        fast_period: int = 5
        slow_period: int = 20
        
        def on_init(self):
            self.log("策略初始化")
            
        def on_bar(self, bar: BarData):
            # 处理K线数据
            pass
    ```
    
    Attributes:
        name: 策略名称
        symbols: 订阅的标的列表
        parameters: 策略参数字典
        variables: 策略变量字典（需要保存的状态）
    """
    
    # 策略作者
    author: str = ""
    
    # 策略参数（子类可覆盖）
    parameters: List[str] = []
    
    # 策略变量（需要保存的状态变量名）
    variables: List[str] = []
    
    def __init__(
        self,
        strategy_engine: Any,
        name: str,
        symbols: List[str],
        settings: Optional[Dict[str, Any]] = None
    ):
        """
        初始化策略
        
        Args:
            strategy_engine: 策略引擎实例
            name: 策略实例名称
            symbols: 订阅的标的列表
            settings: 策略参数设置
        """
        self._engine = strategy_engine
        self._name = name
        self._symbols = symbols
        self._status = StrategyStatus.CREATED
        
        # 持仓字典: symbol -> Position
        self._positions: Dict[str, Position] = {}
        
        # 活跃订单字典: order_id -> OrderData
        self._active_orders: Dict[str, OrderData] = {}
        
        # K线数据缓存: symbol -> List[BarData]
        self._bar_cache: Dict[str, List[BarData]] = {s: [] for s in symbols}
        
        # 缓存大小限制
        self._bar_cache_size: int = 1000
        
        # 日志器
        self._logger = logging.getLogger(f"Strategy.{name}")
        
        # 应用参数设置
        if settings:
            self._apply_settings(settings)
    
    def _apply_settings(self, settings: Dict[str, Any]) -> None:
        """应用参数设置"""
        for key, value in settings.items():
            if hasattr(self, key):
                setattr(self, key, value)
    
    # ==================== 属性 ====================
    
    @property
    def name(self) -> str:
        """策略名称"""
        return self._name
    
    @property
    def symbols(self) -> List[str]:
        """订阅标的列表"""
        return self._symbols
    
    @property
    def status(self) -> StrategyStatus:
        """策略状态"""
        return self._status
    
    @property
    def is_inited(self) -> bool:
        """是否已初始化"""
        return self._status != StrategyStatus.CREATED
    
    @property
    def is_trading(self) -> bool:
        """是否处于交易状态"""
        return self._status == StrategyStatus.RUNNING
    
    # ==================== 生命周期方法 ====================
    
    def on_init(self) -> None:
        """
        策略初始化回调
        
        在策略启动前调用，用于：
        - 加载历史数据
        - 计算初始指标值
        - 恢复策略状态
        """
        pass
    
    def on_start(self) -> None:
        """
        策略启动回调
        
        策略开始运行时调用。
        """
        pass
    
    @abstractmethod
    def on_bar(self, bar: BarData) -> None:
        """
        K线数据回调
        
        收到新K线时调用，这是策略的主要逻辑入口。
        
        Args:
            bar: K线数据
        """
        pass
    
    def on_tick(self, tick: TickData) -> None:
        """
        Tick数据回调
        
        收到Tick数据时调用。
        
        Args:
            tick: Tick数据
        """
        pass
    
    def on_order(self, order: OrderData) -> None:
        """
        订单状态回调
        
        订单状态更新时调用。
        
        Args:
            order: 订单数据
        """
        pass
    
    def on_trade(self, trade: TradeData) -> None:
        """
        成交回报回调
        
        订单成交时调用。
        
        Args:
            trade: 成交数据
        """
        pass
    
    def on_stop(self) -> None:
        """
        策略停止回调
        
        策略停止时调用，用于清理资源。
        """
        pass
    
    # ==================== 交易接口 ====================
    
    def buy(
        self,
        symbol: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
        exchange: Exchange = Exchange.SH,
        comment: str = ""
    ) -> Optional[str]:
        """
        买入开仓
        
        Args:
            symbol: 标的代码
            price: 委托价格
            volume: 委托数量
            order_type: 订单类型
            exchange: 交易所
            comment: 备注
            
        Returns:
            订单ID，失败返回None
        """
        return self._send_order(
            symbol=symbol,
            exchange=exchange,
            direction=Direction.LONG,
            offset=Offset.OPEN,
            price=price,
            volume=volume,
            order_type=order_type,
            comment=comment
        )
    
    def sell(
        self,
        symbol: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
        exchange: Exchange = Exchange.SH,
        comment: str = ""
    ) -> Optional[str]:
        """
        卖出平仓
        
        Args:
            symbol: 标的代码
            price: 委托价格
            volume: 委托数量
            order_type: 订单类型
            exchange: 交易所
            comment: 备注
            
        Returns:
            订单ID，失败返回None
        """
        return self._send_order(
            symbol=symbol,
            exchange=exchange,
            direction=Direction.SHORT,
            offset=Offset.CLOSE,
            price=price,
            volume=volume,
            order_type=order_type,
            comment=comment
        )
    
    def short(
        self,
        symbol: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
        exchange: Exchange = Exchange.SH,
        comment: str = ""
    ) -> Optional[str]:
        """
        卖出开仓（做空）
        
        Args:
            symbol: 标的代码
            price: 委托价格
            volume: 委托数量
            order_type: 订单类型
            exchange: 交易所
            comment: 备注
            
        Returns:
            订单ID，失败返回None
        """
        return self._send_order(
            symbol=symbol,
            exchange=exchange,
            direction=Direction.SHORT,
            offset=Offset.OPEN,
            price=price,
            volume=volume,
            order_type=order_type,
            comment=comment
        )
    
    def cover(
        self,
        symbol: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
        exchange: Exchange = Exchange.SH,
        comment: str = ""
    ) -> Optional[str]:
        """
        买入平仓（平空）
        
        Args:
            symbol: 标的代码
            price: 委托价格
            volume: 委托数量
            order_type: 订单类型
            exchange: 交易所
            comment: 备注
            
        Returns:
            订单ID，失败返回None
        """
        return self._send_order(
            symbol=symbol,
            exchange=exchange,
            direction=Direction.LONG,
            offset=Offset.CLOSE,
            price=price,
            volume=volume,
            order_type=order_type,
            comment=comment
        )
    
    def cancel_order(self, order_id: str) -> bool:
        """
        撤销订单
        
        Args:
            order_id: 订单ID
            
        Returns:
            是否成功发送撤单请求
        """
        if not self.is_trading:
            self.log("策略未运行，无法撤单", level="warning")
            return False
        
        return self._engine.cancel_order(self.name, order_id)
    
    def cancel_all(self) -> None:
        """撤销所有活跃订单"""
        for order_id in list(self._active_orders.keys()):
            self.cancel_order(order_id)
    
    def _send_order(
        self,
        symbol: str,
        exchange: Exchange,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: int,
        order_type: OrderType,
        comment: str = ""
    ) -> Optional[str]:
        """发送订单（内部方法）"""
        if not self.is_trading:
            self.log("策略未运行，无法下单", level="warning")
            return None
        
        if volume <= 0:
            self.log(f"下单数量无效: {volume}", level="warning")
            return None
        
        # 回测引擎使用直接发单接口
        if hasattr(self._engine, 'send_order'):
            # 检查是否是回测引擎（有不同的接口签名）
            import inspect
            sig = inspect.signature(self._engine.send_order)
            params = list(sig.parameters.keys())
            
            if 'strategy' in params:
                # 回测引擎接口
                return self._engine.send_order(
                    strategy=self,
                    symbol=symbol,
                    direction=direction,
                    offset=offset,
                    price=price,
                    volume=volume,
                )
        
        # 策略引擎使用Signal
        signal = Signal(
            strategy_name=self.name,
            symbol=symbol,
            exchange=exchange,
            direction=direction,
            offset=offset,
            price=price,
            volume=volume,
            order_type=order_type,
            comment=comment
        )
        
        return self._engine.send_order(signal)
    
    # ==================== 数据接口 ====================
    
    def get_position(self, symbol: str) -> Optional[Position]:
        """
        获取持仓
        
        Args:
            symbol: 标的代码
            
        Returns:
            持仓信息，无持仓返回None
        """
        return self._positions.get(symbol)
    
    def get_pos(self, symbol: str) -> int:
        """
        获取持仓数量（简化接口）
        
        Args:
            symbol: 标的代码
            
        Returns:
            持仓数量（多头为正，空头为负）
        """
        # 先尝试从引擎获取（回测模式）
        if self._engine and hasattr(self._engine, 'get_position'):
            return self._engine.get_position(self, symbol)
        
        # 否则从本地缓存获取
        pos = self._positions.get(symbol)
        if not pos:
            return 0
        if pos.direction == Direction.LONG:
            return pos.volume
        else:
            return -pos.volume
    
    def get_position(self, symbol: str) -> int:
        """
        获取持仓数量（兼容接口）
        
        与 get_pos 功能相同，为了兼容回测引擎的接口。
        """
        return self.get_pos(symbol)
    
    def get_bars(self, symbol: str, n: int = 0) -> List[BarData]:
        """
        获取历史K线
        
        Args:
            symbol: 标的代码
            n: 获取数量，0表示全部
            
        Returns:
            K线列表（按时间正序）
        """
        bars = self._bar_cache.get(symbol, [])
        if n > 0:
            return bars[-n:]
        return bars
    
    def get_last_bar(self, symbol: str) -> Optional[BarData]:
        """获取最新K线"""
        bars = self._bar_cache.get(symbol, [])
        return bars[-1] if bars else None
    
    # ==================== 工具方法 ====================
    
    def log(self, msg: str, level: str = "info") -> None:
        """
        输出日志
        
        Args:
            msg: 日志消息
            level: 日志级别 (debug/info/warning/error)
        """
        log_func = getattr(self._logger, level, self._logger.info)
        log_func(msg)
        
        # 同时通过引擎输出
        if self._engine and hasattr(self._engine, 'write_log'):
            self._engine.write_log(self, f"[{self.name}] {msg}")
    
    def write_log(self, msg: str) -> None:
        """
        输出日志（简化接口）
        
        Args:
            msg: 日志消息
        """
        self.log(msg, "info")
    
    def get_parameters(self) -> Dict[str, Any]:
        """获取策略参数"""
        return {name: getattr(self, name, None) for name in self.parameters}
    
    def get_variables(self) -> Dict[str, Any]:
        """获取策略变量"""
        return {name: getattr(self, name, None) for name in self.variables}
    
    def update_setting(self, settings: Dict[str, Any]) -> None:
        """更新策略参数"""
        self._apply_settings(settings)
    
    # ==================== 内部方法 ====================
    
    def _update_bar(self, bar: BarData) -> None:
        """更新K线缓存（由引擎调用）"""
        symbol = f"{bar.symbol}.{bar.exchange.value}"
        
        if symbol not in self._bar_cache:
            self._bar_cache[symbol] = []
        
        self._bar_cache[symbol].append(bar)
        
        # 限制缓存大小
        if len(self._bar_cache[symbol]) > self._bar_cache_size:
            self._bar_cache[symbol] = self._bar_cache[symbol][-self._bar_cache_size:]
    
    def _update_position(self, position: Position) -> None:
        """更新持仓（由引擎调用）"""
        self._positions[position.symbol] = position
    
    def _update_order(self, order: OrderData) -> None:
        """更新订单（由引擎调用）"""
        if order.is_active:
            self._active_orders[order.order_id] = order
        elif order.order_id in self._active_orders:
            del self._active_orders[order.order_id]
    
    def _set_status(self, status: StrategyStatus) -> None:
        """设置状态（由引擎调用）"""
        self._status = status
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name}, status={self.status.value})"
