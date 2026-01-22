# -*- coding: utf-8 -*-
"""
策略引擎模块

负责策略的加载、运行和管理。

主要功能:
1. 策略生命周期管理（初始化、启动、停止）
2. 策略与数据引擎/交易引擎的桥接
3. 多策略并行运行
4. 策略信号的收集和转发

Author: QuantTrader Team
Date: 2026-01-21
"""

from typing import Dict, List, Optional, Any, Type
from datetime import datetime
from threading import RLock
import traceback
import uuid
import logging

from ..core.engine.event_engine import EventEngine, Event
from ..core.constants import EventType, Exchange
from ..core.data.models import BarData, TickData

from .base import (
    StrategyBase,
    StrategyStatus,
    Signal,
    Position,
    OrderData,
    TradeData,
)


class StrategyEngine:
    """
    策略引擎
    
    负责管理和运行所有交易策略。
    
    主要职责:
    1. 策略的添加、初始化、启动和停止
    2. 将市场数据分发给对应的策略
    3. 收集策略产生的交易信号
    4. 管理策略的持仓和订单状态
    
    使用示例:
    ```python
    # 创建引擎
    event_engine = EventEngine()
    strategy_engine = StrategyEngine(event_engine)
    
    # 添加策略
    strategy_engine.add_strategy(
        strategy_class=MACrossStrategy,
        name="ma_cross_600000",
        symbols=["600000.SH"],
        settings={"fast_period": 5, "slow_period": 20}
    )
    
    # 启动
    event_engine.start()
    strategy_engine.start()
    strategy_engine.init_strategy("ma_cross_600000")
    strategy_engine.start_strategy("ma_cross_600000")
    ```
    
    Attributes:
        is_active: 引擎是否运行中
    """
    
    def __init__(self, event_engine: EventEngine):
        """
        初始化策略引擎
        
        Args:
            event_engine: 事件引擎实例
        """
        self._event_engine = event_engine
        self._active = False
        self._lock = RLock()
        
        # 策略字典: name -> StrategyBase
        self._strategies: Dict[str, StrategyBase] = {}
        
        # 策略类字典: class_name -> class
        self._strategy_classes: Dict[str, Type[StrategyBase]] = {}
        
        # 标的订阅映射: symbol -> List[strategy_name]
        self._symbol_strategy_map: Dict[str, List[str]] = {}
        
        # 订单映射: order_id -> strategy_name
        self._order_strategy_map: Dict[str, str] = {}
        
        # 信号队列（待处理的交易信号）
        self._pending_signals: List[Signal] = []
        
        # 日志器
        self._logger = logging.getLogger("StrategyEngine")
        
        # 注册事件处理器
        self._register_handlers()
    
    def _register_handlers(self) -> None:
        """注册事件处理器"""
        self._event_engine.register(EventType.BAR, self._on_bar)
        self._event_engine.register(EventType.TICK, self._on_tick)
        self._event_engine.register(EventType.ORDER, self._on_order)
        self._event_engine.register(EventType.TRADE, self._on_trade)
        self._event_engine.register(EventType.POSITION, self._on_position)
    
    # ==================== 属性 ====================
    
    @property
    def is_active(self) -> bool:
        """引擎是否运行中"""
        return self._active
    
    @property
    def strategy_names(self) -> List[str]:
        """所有策略名称"""
        return list(self._strategies.keys())
    
    @property
    def strategy_class_names(self) -> List[str]:
        """所有已注册的策略类名称"""
        return list(self._strategy_classes.keys())
    
    # ==================== 引擎控制 ====================
    
    def start(self) -> None:
        """启动策略引擎"""
        if self._active:
            return
        
        self._active = True
        self.write_log("策略引擎已启动")
    
    def stop(self) -> None:
        """停止策略引擎"""
        if not self._active:
            return
        
        # 停止所有策略
        for name in list(self._strategies.keys()):
            self.stop_strategy(name)
        
        self._active = False
        self.write_log("策略引擎已停止")
    
    # ==================== 策略类管理 ====================
    
    def register_strategy_class(
        self,
        strategy_class: Type[StrategyBase],
        class_name: Optional[str] = None
    ) -> None:
        """
        注册策略类
        
        Args:
            strategy_class: 策略类
            class_name: 类名（默认使用类的__name__）
        """
        if class_name is None:
            class_name = strategy_class.__name__
        
        self._strategy_classes[class_name] = strategy_class
        self.write_log(f"已注册策略类: {class_name}")
    
    def get_strategy_class(self, class_name: str) -> Optional[Type[StrategyBase]]:
        """获取策略类"""
        return self._strategy_classes.get(class_name)
    
    # ==================== 策略实例管理 ====================
    
    def add_strategy(
        self,
        strategy_class: Type[StrategyBase],
        name: str,
        symbols: List[str],
        settings: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加策略实例
        
        Args:
            strategy_class: 策略类
            name: 策略实例名称（唯一）
            symbols: 订阅的标的列表
            settings: 策略参数
            
        Returns:
            是否添加成功
        """
        with self._lock:
            if name in self._strategies:
                self.write_log(f"策略已存在: {name}", level="warning")
                return False
            
            try:
                # 创建策略实例
                strategy = strategy_class(
                    strategy_engine=self,
                    name=name,
                    symbols=symbols,
                    settings=settings
                )
                
                self._strategies[name] = strategy
                
                # 更新标的订阅映射
                for symbol in symbols:
                    if symbol not in self._symbol_strategy_map:
                        self._symbol_strategy_map[symbol] = []
                    if name not in self._symbol_strategy_map[symbol]:
                        self._symbol_strategy_map[symbol].append(name)
                
                # 注册策略类（如果未注册）
                class_name = strategy_class.__name__
                if class_name not in self._strategy_classes:
                    self._strategy_classes[class_name] = strategy_class
                
                self.write_log(f"已添加策略: {name} ({class_name})")
                return True
                
            except Exception as e:
                self.write_log(f"添加策略失败: {e}", level="error")
                traceback.print_exc()
                return False
    
    def remove_strategy(self, name: str) -> bool:
        """
        移除策略
        
        Args:
            name: 策略名称
            
        Returns:
            是否移除成功
        """
        with self._lock:
            if name not in self._strategies:
                self.write_log(f"策略不存在: {name}", level="warning")
                return False
            
            strategy = self._strategies[name]
            
            # 确保策略已停止
            if strategy.is_trading:
                self.stop_strategy(name)
            
            # 从订阅映射中移除
            for symbol in strategy.symbols:
                if symbol in self._symbol_strategy_map:
                    if name in self._symbol_strategy_map[symbol]:
                        self._symbol_strategy_map[symbol].remove(name)
            
            del self._strategies[name]
            self.write_log(f"已移除策略: {name}")
            return True
    
    def get_strategy(self, name: str) -> Optional[StrategyBase]:
        """获取策略实例"""
        return self._strategies.get(name)
    
    def get_all_strategies(self) -> Dict[str, StrategyBase]:
        """获取所有策略"""
        return self._strategies.copy()
    
    # ==================== 策略生命周期 ====================
    
    def init_strategy(self, name: str) -> bool:
        """
        初始化策略
        
        Args:
            name: 策略名称
            
        Returns:
            是否初始化成功
        """
        strategy = self._strategies.get(name)
        if not strategy:
            self.write_log(f"策略不存在: {name}", level="warning")
            return False
        
        if strategy.is_inited:
            self.write_log(f"策略已初始化: {name}", level="warning")
            return False
        
        try:
            self.write_log(f"正在初始化策略: {name}")
            
            # 调用策略的初始化方法
            strategy.on_init()
            strategy._set_status(StrategyStatus.INITED)
            
            self.write_log(f"策略初始化完成: {name}")
            return True
            
        except Exception as e:
            strategy._set_status(StrategyStatus.ERROR)
            self.write_log(f"策略初始化失败: {name} - {e}", level="error")
            traceback.print_exc()
            return False
    
    def start_strategy(self, name: str) -> bool:
        """
        启动策略
        
        Args:
            name: 策略名称
            
        Returns:
            是否启动成功
        """
        strategy = self._strategies.get(name)
        if not strategy:
            self.write_log(f"策略不存在: {name}", level="warning")
            return False
        
        if not strategy.is_inited:
            self.write_log(f"策略未初始化: {name}", level="warning")
            return False
        
        if strategy.is_trading:
            self.write_log(f"策略已运行: {name}", level="warning")
            return False
        
        try:
            self.write_log(f"正在启动策略: {name}")
            
            strategy.on_start()
            strategy._set_status(StrategyStatus.RUNNING)
            
            self.write_log(f"策略已启动: {name}")
            return True
            
        except Exception as e:
            strategy._set_status(StrategyStatus.ERROR)
            self.write_log(f"策略启动失败: {name} - {e}", level="error")
            traceback.print_exc()
            return False
    
    def stop_strategy(self, name: str) -> bool:
        """
        停止策略
        
        Args:
            name: 策略名称
            
        Returns:
            是否停止成功
        """
        strategy = self._strategies.get(name)
        if not strategy:
            self.write_log(f"策略不存在: {name}", level="warning")
            return False
        
        if not strategy.is_trading:
            self.write_log(f"策略未运行: {name}", level="warning")
            return False
        
        try:
            self.write_log(f"正在停止策略: {name}")
            
            # 撤销所有活跃订单
            strategy.cancel_all()
            
            strategy.on_stop()
            strategy._set_status(StrategyStatus.STOPPED)
            
            self.write_log(f"策略已停止: {name}")
            return True
            
        except Exception as e:
            strategy._set_status(StrategyStatus.ERROR)
            self.write_log(f"策略停止失败: {name} - {e}", level="error")
            traceback.print_exc()
            return False
    
    def init_all_strategies(self) -> None:
        """初始化所有策略"""
        for name in self._strategies:
            self.init_strategy(name)
    
    def start_all_strategies(self) -> None:
        """启动所有策略"""
        for name in self._strategies:
            strategy = self._strategies[name]
            if strategy.is_inited and not strategy.is_trading:
                self.start_strategy(name)
    
    def stop_all_strategies(self) -> None:
        """停止所有策略"""
        for name in self._strategies:
            strategy = self._strategies[name]
            if strategy.is_trading:
                self.stop_strategy(name)
    
    # ==================== 交易接口 ====================
    
    def send_order(self, signal: Signal) -> Optional[str]:
        """
        发送订单
        
        由策略调用，将交易信号转换为订单。
        
        Args:
            signal: 交易信号
            
        Returns:
            订单ID
        """
        if not self._active:
            self.write_log("引擎未启动，无法下单", level="warning")
            return None
        
        # 生成订单ID
        order_id = f"{signal.strategy_name}_{datetime.now().strftime('%H%M%S')}_{uuid.uuid4().hex[:6]}"
        
        # 记录订单-策略映射
        self._order_strategy_map[order_id] = signal.strategy_name
        
        # 添加到待处理信号队列
        self._pending_signals.append(signal)
        
        # 发送信号事件
        event = Event(
            type=EventType.SIGNAL,
            data=signal,
            source="StrategyEngine"
        )
        self._event_engine.put(event)
        
        self.write_log(f"发送订单: {signal}")
        return order_id
    
    def cancel_order(self, strategy_name: str, order_id: str) -> bool:
        """
        撤销订单
        
        Args:
            strategy_name: 策略名称
            order_id: 订单ID
            
        Returns:
            是否成功发送撤单请求
        """
        # 发送撤单事件
        event = Event(
            type=EventType.CANCEL,
            data={"strategy_name": strategy_name, "order_id": order_id},
            source="StrategyEngine"
        )
        self._event_engine.put(event)
        
        self.write_log(f"撤销订单: {order_id}")
        return True
    
    # ==================== 事件处理 ====================
    
    def _on_bar(self, event: Event) -> None:
        """处理K线事件"""
        bar: BarData = event.data
        symbol = f"{bar.symbol}.{bar.exchange.value}"
        
        # 分发给订阅该标的的策略
        strategy_names = self._symbol_strategy_map.get(symbol, [])
        
        for name in strategy_names:
            strategy = self._strategies.get(name)
            if strategy and strategy.is_trading:
                try:
                    # 更新K线缓存
                    strategy._update_bar(bar)
                    # 调用策略回调
                    strategy.on_bar(bar)
                except Exception as e:
                    self.write_log(f"策略处理Bar异常: {name} - {e}", level="error")
                    traceback.print_exc()
    
    def _on_tick(self, event: Event) -> None:
        """处理Tick事件"""
        tick: TickData = event.data
        symbol = f"{tick.symbol}.{tick.exchange.value}"
        
        strategy_names = self._symbol_strategy_map.get(symbol, [])
        
        for name in strategy_names:
            strategy = self._strategies.get(name)
            if strategy and strategy.is_trading:
                try:
                    strategy.on_tick(tick)
                except Exception as e:
                    self.write_log(f"策略处理Tick异常: {name} - {e}", level="error")
    
    def _on_order(self, event: Event) -> None:
        """处理订单事件"""
        order: OrderData = event.data
        
        # 找到对应的策略
        strategy_name = self._order_strategy_map.get(order.order_id)
        if not strategy_name:
            return
        
        strategy = self._strategies.get(strategy_name)
        if strategy:
            try:
                strategy._update_order(order)
                strategy.on_order(order)
            except Exception as e:
                self.write_log(f"策略处理订单异常: {strategy_name} - {e}", level="error")
    
    def _on_trade(self, event: Event) -> None:
        """处理成交事件"""
        trade: TradeData = event.data
        
        strategy_name = self._order_strategy_map.get(trade.order_id)
        if not strategy_name:
            return
        
        strategy = self._strategies.get(strategy_name)
        if strategy:
            try:
                strategy.on_trade(trade)
            except Exception as e:
                self.write_log(f"策略处理成交异常: {strategy_name} - {e}", level="error")
    
    def _on_position(self, event: Event) -> None:
        """处理持仓事件"""
        position: Position = event.data
        
        # 更新相关策略的持仓
        symbol = position.symbol
        strategy_names = self._symbol_strategy_map.get(symbol, [])
        
        for name in strategy_names:
            strategy = self._strategies.get(name)
            if strategy:
                strategy._update_position(position)
    
    # ==================== 工具方法 ====================
    
    def write_log(self, msg: str, level: str = "info") -> None:
        """
        输出日志
        
        Args:
            msg: 日志消息
            level: 日志级别
        """
        log_func = getattr(self._logger, level, self._logger.info)
        log_func(msg)
        
        # 发送日志事件
        event = Event(
            type=EventType.LOG,
            data={"msg": f"[StrategyEngine] {msg}", "level": level},
            source="StrategyEngine"
        )
        self._event_engine.put(event)
    
    def get_strategy_status(self, name: str) -> Optional[Dict[str, Any]]:
        """
        获取策略状态
        
        Args:
            name: 策略名称
            
        Returns:
            状态字典
        """
        strategy = self._strategies.get(name)
        if not strategy:
            return None
        
        return {
            "name": strategy.name,
            "class": strategy.__class__.__name__,
            "status": strategy.status.value,
            "symbols": strategy.symbols,
            "parameters": strategy.get_parameters(),
            "variables": strategy.get_variables(),
        }
    
    def get_all_strategy_status(self) -> Dict[str, Dict[str, Any]]:
        """获取所有策略状态"""
        return {
            name: self.get_strategy_status(name)
            for name in self._strategies
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """获取引擎统计信息"""
        running_count = sum(
            1 for s in self._strategies.values()
            if s.is_trading
        )
        
        return {
            "active": self._active,
            "total_strategies": len(self._strategies),
            "running_strategies": running_count,
            "registered_classes": len(self._strategy_classes),
            "subscribed_symbols": len(self._symbol_strategy_map),
            "pending_signals": len(self._pending_signals),
        }
    
    def load_history_data(
        self,
        strategy_name: str,
        symbol: str,
        bars: List[BarData]
    ) -> None:
        """
        加载历史数据到策略缓存
        
        用于策略初始化时预加载数据。
        
        Args:
            strategy_name: 策略名称
            symbol: 标的代码
            bars: K线数据列表
        """
        strategy = self._strategies.get(strategy_name)
        if not strategy:
            return
        
        for bar in bars:
            strategy._update_bar(bar)
        
        self.write_log(f"已加载历史数据: {strategy_name} - {symbol} ({len(bars)}条)")
