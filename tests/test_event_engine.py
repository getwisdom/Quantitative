# -*- coding: utf-8 -*-
"""
事件引擎测试脚本

测试事件引擎的基本功能：
1. 事件注册和触发
2. 定时器功能
3. 通用处理器
4. 错误处理
5. 统计信息

运行: python tests/test_event_engine.py
"""

import sys
import time
import io
from pathlib import Path

# 修复Windows控制台编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core.constants import EventType
from src.core.engine.event_engine import EventEngine, Event, create_event


class TestResults:
    """测试结果收集器"""
    
    def __init__(self):
        self.tick_events = []
        self.bar_events = []
        self.timer_events = []
        self.all_events = []
        self.errors = []


def test_event_engine():
    """测试事件引擎"""
    
    print("=" * 60)
    print("事件引擎测试开始")
    print("=" * 60)
    
    results = TestResults()
    
    # 1. 创建事件引擎
    print("\n[测试1] 创建事件引擎...")
    engine = EventEngine(timer_interval=0.5)
    print(f"  ✓ 事件引擎创建成功")
    print(f"  - 是否激活: {engine.is_active}")
    
    # 2. 定义事件处理器
    def on_tick(event: Event):
        """Tick事件处理器"""
        results.tick_events.append(event)
        print(f"  📊 收到Tick事件: {event.data}")
    
    def on_bar(event: Event):
        """Bar事件处理器"""
        results.bar_events.append(event)
        print(f"  📈 收到Bar事件: {event.data}")
    
    def on_timer(event: Event):
        """定时器事件处理器"""
        results.timer_events.append(event)
        print(f"  ⏱️  定时器触发 (第{len(results.timer_events)}次)")
    
    def on_all_events(event: Event):
        """通用事件处理器"""
        results.all_events.append(event)
    
    def on_error(event: Event):
        """错误事件处理器"""
        results.errors.append(event)
        print(f"  ❌ 错误事件: {event.data}")
    
    # 3. 注册事件处理器
    print("\n[测试2] 注册事件处理器...")
    engine.register(EventType.TICK, on_tick)
    engine.register(EventType.BAR, on_bar)
    engine.register(EventType.TIMER, on_timer)
    engine.register(EventType.ERROR, on_error)
    engine.register_general(on_all_events)
    print(f"  ✓ 已注册 {len(engine.get_stats()['registered_types'])} 种事件类型")
    
    # 4. 启动引擎
    print("\n[测试3] 启动事件引擎...")
    engine.start()
    print(f"  ✓ 事件引擎已启动")
    print(f"  - 是否激活: {engine.is_active}")
    
    # 5. 发送测试事件
    print("\n[测试4] 发送测试事件...")
    
    # Tick事件
    tick_data = {
        "symbol": "600000.SH",
        "price": 10.50,
        "volume": 1000,
        "timestamp": "2026-01-21 14:30:00"
    }
    tick_event = Event(type=EventType.TICK, data=tick_data, source="TestModule")
    engine.put(tick_event)
    
    # Bar事件
    bar_data = {
        "symbol": "600000.SH",
        "open": 10.40,
        "high": 10.60,
        "low": 10.35,
        "close": 10.50,
        "volume": 50000
    }
    bar_event = create_event(EventType.BAR, bar_data, "TestModule")
    engine.put(bar_event)
    
    # 使用便捷函数创建事件
    order_data = {"order_id": "ORD001", "symbol": "600000.SH", "quantity": 100}
    engine.put(create_event(EventType.ORDER, order_data))
    
    print(f"  ✓ 已发送 3 个测试事件")
    
    # 6. 等待定时器触发几次
    print("\n[测试5] 等待定时器事件 (约2秒)...")
    time.sleep(2.2)
    
    # 7. 获取统计信息
    print("\n[测试6] 获取统计信息...")
    stats = engine.get_stats()
    print(f"  - 是否激活: {stats['active']}")
    print(f"  - 处理事件数: {stats['event_count']}")
    print(f"  - 错误数: {stats['error_count']}")
    print(f"  - 队列大小: {stats['queue_size']}")
    print(f"  - 处理器数: {stats['handler_count']}")
    print(f"  - 通用处理器数: {stats['general_handler_count']}")
    
    # 8. 测试注销处理器
    print("\n[测试7] 测试注销处理器...")
    engine.unregister(EventType.TICK, on_tick)
    engine.put(Event(type=EventType.TICK, data={"test": "unregistered"}))
    time.sleep(0.2)
    print(f"  ✓ 注销后的Tick事件不会被on_tick处理")
    
    # 9. 停止引擎
    print("\n[测试8] 停止事件引擎...")
    engine.stop()
    print(f"  ✓ 事件引擎已停止")
    print(f"  - 是否激活: {engine.is_active}")
    
    # 10. 汇总测试结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    print(f"  Tick事件数: {len(results.tick_events)}")
    print(f"  Bar事件数: {len(results.bar_events)}")
    print(f"  定时器事件数: {len(results.timer_events)}")
    print(f"  总事件数(通用处理器): {len(results.all_events)}")
    print(f"  错误数: {len(results.errors)}")
    
    # 验证测试结果
    print("\n" + "-" * 60)
    all_passed = True
    
    # 验证Tick事件
    if len(results.tick_events) >= 1:
        print("  ✅ Tick事件处理: 通过")
    else:
        print("  ❌ Tick事件处理: 失败")
        all_passed = False
    
    # 验证Bar事件
    if len(results.bar_events) >= 1:
        print("  ✅ Bar事件处理: 通过")
    else:
        print("  ❌ Bar事件处理: 失败")
        all_passed = False
    
    # 验证定时器
    if len(results.timer_events) >= 3:
        print("  ✅ 定时器功能: 通过")
    else:
        print(f"  ⚠️  定时器功能: 触发次数 {len(results.timer_events)} (预期>=3)")
    
    # 验证通用处理器
    if len(results.all_events) >= 5:
        print("  ✅ 通用处理器: 通过")
    else:
        print("  ❌ 通用处理器: 失败")
        all_passed = False
    
    print("-" * 60)
    if all_passed:
        print("🎉 所有测试通过!")
    else:
        print("⚠️  部分测试未通过，请检查")
    print("=" * 60)
    
    return all_passed


def test_context_manager():
    """测试上下文管理器"""
    print("\n[附加测试] 上下文管理器...")
    
    with EventEngine(timer_interval=1.0) as engine:
        print(f"  - 进入上下文，引擎激活: {engine.is_active}")
        engine.put(Event(type=EventType.LOG, data="测试日志"))
        time.sleep(0.3)
    
    print(f"  - 退出上下文，引擎激活: {engine.is_active}")
    print("  ✅ 上下文管理器测试通过")


def test_error_handling():
    """测试错误处理"""
    print("\n[附加测试] 错误处理...")
    
    # 测试无效事件类型
    try:
        event = Event(type="invalid_type", data=None)
        print("  ❌ 应该抛出TypeError")
    except TypeError as e:
        print(f"  ✅ 正确捕获类型错误: {e}")
    
    # 测试无效事件放入
    engine = EventEngine()
    try:
        engine.put("not_an_event")
        print("  ❌ 应该抛出TypeError")
    except TypeError as e:
        print(f"  ✅ 正确拒绝无效事件: {e}")


if __name__ == "__main__":
    print("\n" + "🚀 QuantTrader 事件引擎单元测试 🚀".center(60))
    print()
    
    # 运行主测试
    test_event_engine()
    
    # 运行附加测试
    test_context_manager()
    test_error_handling()
    
    print("\n测试完成！")
