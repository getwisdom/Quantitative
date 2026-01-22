"""
事件引擎模块

事件驱动架构的核心组件，负责事件的分发和处理。
采用生产者-消费者模式，支持多线程异步处理。

Author: QuantTrader Team
Date: 2026-01-21
"""

from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from queue import Empty, Queue
from typing import Any, Callable, Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor

from src.core.constants import EventType


@dataclass
class Event:
    """
    事件基类
    
    所有系统事件的基础数据结构，包含事件类型、数据和元信息。
    
    Attributes:
        type: 事件类型
        data: 事件携带的数据
        timestamp: 事件创建时间
        source: 事件来源标识
    
    Example:
        >>> event = Event(type=EventType.TICK, data=tick_data)
        >>> engine.put(event)
    """
    
    type: EventType
    data: Any = None
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = ""
    
    def __post_init__(self):
        """初始化后处理"""
        if not isinstance(self.type, EventType):
            raise TypeError(f"事件类型必须是 EventType 枚举，收到: {type(self.type)}")


# 事件处理函数的类型定义
EventHandler = Callable[[Event], None]


class EventEngine:
    """
    事件引擎
    
    系统的核心通信机制，采用发布-订阅模式。
    所有模块通过事件引擎进行解耦通信。
    
    Features:
        - 支持按事件类型订阅
        - 支持通用事件处理器（处理所有事件）
        - 内置定时器功能
        - 线程安全
        - 异步事件处理
    
    Example:
        >>> engine = EventEngine()
        >>> engine.register(EventType.TICK, on_tick)
        >>> engine.start()
        >>> engine.put(Event(EventType.TICK, tick_data))
    """
    
    def __init__(self, max_workers: int = 4, timer_interval: float = 1.0):
        """
        初始化事件引擎
        
        Args:
            max_workers: 线程池最大工作线程数
            timer_interval: 定时器触发间隔（秒）
        """
        # 事件队列
        self._queue: Queue = Queue()
        
        # 事件处理器映射表 {EventType: [handler1, handler2, ...]}
        self._handlers: Dict[EventType, List[EventHandler]] = defaultdict(list)
        
        # 通用处理器（处理所有事件）
        self._general_handlers: List[EventHandler] = []
        
        # 控制标志
        self._active: bool = False
        
        # 线程池
        self._max_workers = max_workers
        self._executor: Optional[ThreadPoolExecutor] = None
        
        # 事件处理线程
        self._thread: Optional[threading.Thread] = None
        
        # 定时器
        self._timer_interval = timer_interval
        self._timer_active: bool = False
        self._timer_thread: Optional[threading.Thread] = None
        
        # 线程锁（用于保护handlers的读写）
        self._lock = threading.RLock()
        
        # 统计信息
        self._event_count: int = 0
        self._error_count: int = 0
    
    def start(self) -> None:
        """
        启动事件引擎
        
        启动事件处理线程和定时器线程。
        如果引擎已经在运行，则忽略本次调用。
        """
        if self._active:
            return
        
        self._active = True
        
        # 创建线程池
        self._executor = ThreadPoolExecutor(max_workers=self._max_workers)
        
        # 启动事件处理线程
        self._thread = threading.Thread(
            target=self._run,
            name="EventEngine-Main"
        )
        self._thread.daemon = True
        self._thread.start()
        
        # 启动定时器
        self._start_timer()
    
    def stop(self) -> None:
        """
        停止事件引擎
        
        安全地关闭事件处理线程、定时器和线程池。
        """
        if not self._active:
            return
        
        self._active = False
        self._timer_active = False
        
        # 放入None来唤醒可能阻塞的线程
        self._queue.put(None)
        
        # 等待线程结束
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        
        if self._timer_thread and self._timer_thread.is_alive():
            self._timer_thread.join(timeout=2.0)
        
        # 关闭线程池
        if self._executor:
            self._executor.shutdown(wait=False)
            self._executor = None
    
    def put(self, event: Event) -> None:
        """
        将事件放入队列
        
        Args:
            event: 要处理的事件对象
        
        Raises:
            TypeError: 如果参数不是 Event 类型
        """
        if not isinstance(event, Event):
            raise TypeError(f"期望 Event 类型，收到: {type(event)}")
        
        self._queue.put(event)
    
    def register(self, event_type: EventType, handler: EventHandler) -> None:
        """
        注册事件处理器
        
        为指定类型的事件注册处理函数。同一处理器不会被重复注册。
        
        Args:
            event_type: 要订阅的事件类型
            handler: 事件处理函数，签名为 (Event) -> None
        
        Example:
            >>> def on_tick(event: Event):
            ...     print(f"收到Tick: {event.data}")
            >>> engine.register(EventType.TICK, on_tick)
        """
        with self._lock:
            handler_list = self._handlers[event_type]
            if handler not in handler_list:
                handler_list.append(handler)
    
    def unregister(self, event_type: EventType, handler: EventHandler) -> None:
        """
        注销事件处理器
        
        移除指定事件类型的处理函数。
        
        Args:
            event_type: 事件类型
            handler: 要移除的处理函数
        """
        with self._lock:
            handler_list = self._handlers[event_type]
            if handler in handler_list:
                handler_list.remove(handler)
    
    def register_general(self, handler: EventHandler) -> None:
        """
        注册通用事件处理器
        
        通用处理器会接收所有类型的事件，适用于日志记录等场景。
        
        Args:
            handler: 事件处理函数
        """
        with self._lock:
            if handler not in self._general_handlers:
                self._general_handlers.append(handler)
    
    def unregister_general(self, handler: EventHandler) -> None:
        """
        注销通用事件处理器
        
        Args:
            handler: 要移除的处理函数
        """
        with self._lock:
            if handler in self._general_handlers:
                self._general_handlers.remove(handler)
    
    def _run(self) -> None:
        """
        事件处理主循环
        
        从队列中获取事件并分发给对应的处理器。
        """
        while self._active:
            try:
                # 使用超时获取，避免无法响应停止信号
                event = self._queue.get(timeout=0.5)
                
                # None 是停止信号
                if event is None:
                    continue
                
                # 处理事件
                self._process(event)
                self._event_count += 1
                
            except Empty:
                # 超时，继续循环
                continue
            except Exception as e:
                self._error_count += 1
                # 创建错误事件
                error_event = Event(
                    type=EventType.ERROR,
                    data={"error": str(e), "type": "process_error"},
                    source="EventEngine"
                )
                self._process(error_event)
    
    def _process(self, event: Event) -> None:
        """
        处理单个事件
        
        将事件分发给所有注册的处理器（包括通用处理器）。
        
        Args:
            event: 要处理的事件
        """
        with self._lock:
            # 获取处理器列表的副本，避免迭代时被修改
            handlers = list(self._handlers.get(event.type, []))
            general_handlers = list(self._general_handlers)
        
        # 调用特定类型的处理器
        for handler in handlers:
            self._safe_call(handler, event)
        
        # 调用通用处理器
        for handler in general_handlers:
            self._safe_call(handler, event)
    
    def _safe_call(self, handler: EventHandler, event: Event) -> None:
        """
        安全地调用处理器
        
        捕获处理器中的异常，避免影响其他处理器。
        
        Args:
            handler: 处理函数
            event: 事件对象
        """
        try:
            handler(event)
        except Exception as e:
            self._error_count += 1
            print(f"[EventEngine] 处理器异常: {handler.__name__}, 错误: {e}")
    
    def _start_timer(self) -> None:
        """启动定时器线程"""
        self._timer_active = True
        self._timer_thread = threading.Thread(
            target=self._run_timer,
            name="EventEngine-Timer"
        )
        self._timer_thread.daemon = True
        self._timer_thread.start()
    
    def _run_timer(self) -> None:
        """定时器主循环"""
        import time
        
        while self._timer_active:
            time.sleep(self._timer_interval)
            
            if self._timer_active:
                # 发送定时器事件
                timer_event = Event(
                    type=EventType.TIMER,
                    data={"interval": self._timer_interval},
                    source="EventEngine.Timer"
                )
                self.put(timer_event)
    
    @property
    def is_active(self) -> bool:
        """引擎是否正在运行"""
        return self._active
    
    @property
    def event_count(self) -> int:
        """已处理的事件数量"""
        return self._event_count
    
    @property
    def error_count(self) -> int:
        """处理过程中的错误数量"""
        return self._error_count
    
    @property
    def queue_size(self) -> int:
        """当前队列中的事件数量"""
        return self._queue.qsize()
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取引擎统计信息
        
        Returns:
            包含统计数据的字典
        """
        with self._lock:
            handler_count = sum(len(h) for h in self._handlers.values())
        
        return {
            "active": self._active,
            "event_count": self._event_count,
            "error_count": self._error_count,
            "queue_size": self._queue.qsize(),
            "handler_count": handler_count,
            "general_handler_count": len(self._general_handlers),
            "registered_types": list(self._handlers.keys())
        }
    
    def __enter__(self) -> "EventEngine":
        """上下文管理器入口"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """上下文管理器出口"""
        self.stop()


# 便捷函数
def create_event(
    event_type: EventType,
    data: Any = None,
    source: str = ""
) -> Event:
    """
    创建事件的便捷函数
    
    Args:
        event_type: 事件类型
        data: 事件数据
        source: 事件来源
    
    Returns:
        创建的事件对象
    """
    return Event(type=event_type, data=data, source=source)
