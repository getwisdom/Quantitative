# -*- coding: utf-8 -*-
"""
策略引擎测试脚本

测试策略引擎的核心功能:
1. 策略添加和管理
2. 策略生命周期（初始化、启动、停止）
3. K线数据分发
4. 技术指标计算
5. 交易信号生成

运行: python tests/test_strategy_engine.py
"""

import sys
import io
from pathlib import Path
from datetime import datetime, timedelta
import time

# 修复Windows控制台编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core import EventEngine, Event, EventType, Exchange, Interval, BarData
from src.strategy import (
    StrategyEngine,
    StrategyBase,
    MACrossStrategy,
    MomentumStrategy,
    sma, ema, macd, rsi, crossover,
)


def test_indicators():
    """测试技术指标"""
    print("\n" + "=" * 60)
    print("技术指标测试")
    print("=" * 60)
    
    import numpy as np
    
    # 测试数据
    prices = [10, 11, 12, 11, 13, 14, 13, 15, 16, 14, 15, 16, 17, 16, 18]
    
    # SMA
    print("\n[SMA测试]")
    sma_result = sma(prices, 5)
    print(f"  数据: {prices}")
    print(f"  SMA(5): {[f'{x:.2f}' if not np.isnan(x) else 'nan' for x in sma_result]}")
    
    # EMA
    print("\n[EMA测试]")
    ema_result = ema(prices, 5)
    print(f"  EMA(5): {[f'{x:.2f}' if not np.isnan(x) else 'nan' for x in ema_result]}")
    
    # MACD
    print("\n[MACD测试]")
    dif, dea, hist = macd(prices, fast_period=5, slow_period=10, signal_period=3)
    print(f"  DIF最新: {dif[-1]:.4f}")
    print(f"  DEA最新: {dea[-1]:.4f}")
    
    # RSI
    print("\n[RSI测试]")
    rsi_result = rsi(prices, period=5)
    print(f"  RSI(5)最新: {rsi_result[-1]:.2f}")
    
    # Crossover
    print("\n[交叉检测测试]")
    fast = sma(prices, 3)
    slow = sma(prices, 5)
    cross = crossover(fast, slow)
    cross_points = [i for i, x in enumerate(cross) if x]
    print(f"  金叉位置: {cross_points}")
    
    print("\n✓ 技术指标测试通过")
    return True


def test_strategy_engine():
    """测试策略引擎"""
    print("\n" + "=" * 60)
    print("策略引擎测试")
    print("=" * 60)
    
    # 1. 创建引擎
    print("\n[测试1] 创建事件引擎和策略引擎...")
    event_engine = EventEngine()
    strategy_engine = StrategyEngine(event_engine)
    print(f"  ✓ 引擎创建成功")
    
    # 2. 启动引擎
    print("\n[测试2] 启动引擎...")
    event_engine.start()
    strategy_engine.start()
    print(f"  - 事件引擎状态: {event_engine.is_active}")
    print(f"  - 策略引擎状态: {strategy_engine.is_active}")
    
    # 3. 添加策略
    print("\n[测试3] 添加双均线策略...")
    success = strategy_engine.add_strategy(
        strategy_class=MACrossStrategy,
        name="ma_cross_test",
        symbols=["600000.SH"],
        settings={
            "fast_period": 3,
            "slow_period": 5,
            "trade_volume": 100
        }
    )
    print(f"  - 添加结果: {success}")
    print(f"  - 已注册策略: {strategy_engine.strategy_names}")
    
    # 4. 初始化策略
    print("\n[测试4] 初始化策略...")
    strategy_engine.init_strategy("ma_cross_test")
    strategy = strategy_engine.get_strategy("ma_cross_test")
    print(f"  - 策略状态: {strategy.status.value}")
    
    # 5. 启动策略
    print("\n[测试5] 启动策略...")
    strategy_engine.start_strategy("ma_cross_test")
    print(f"  - 策略状态: {strategy.status.value}")
    print(f"  - 是否交易中: {strategy.is_trading}")
    
    # 6. 模拟K线数据
    print("\n[测试6] 模拟K线数据推送...")
    
    # 生成测试数据（模拟上涨趋势再下跌）
    test_prices = [
        10.0, 10.2, 10.5, 10.3, 10.8,  # 上涨
        11.0, 11.2, 11.5, 11.8, 12.0,  # 继续上涨
        11.8, 11.5, 11.2, 11.0, 10.8,  # 开始下跌
    ]
    
    base_time = datetime.now() - timedelta(days=len(test_prices))
    
    for i, price in enumerate(test_prices):
        bar = BarData(
            symbol="600000",
            exchange=Exchange.SH,
            datetime=base_time + timedelta(days=i),
            interval=Interval.DAILY,
            open=price - 0.1,
            high=price + 0.2,
            low=price - 0.2,
            close=price,
            volume=100000 + i * 1000
        )
        
        # 发送K线事件
        event = Event(
            type=EventType.BAR,
            data=bar,
            source="test"
        )
        event_engine.put(event)
        
        # 等待处理
        time.sleep(0.05)
    
    print(f"  ✓ 已推送 {len(test_prices)} 根K线")
    
    # 等待处理完成
    time.sleep(0.3)
    
    # 7. 检查策略状态
    print("\n[测试7] 检查策略指标...")
    indicator_values = strategy.get_indicator_values()
    for key, value in indicator_values.items():
        print(f"  - {key}: {value}")
    
    # 8. 获取策略统计
    print("\n[测试8] 获取引擎统计...")
    stats = strategy_engine.get_stats()
    for key, value in stats.items():
        print(f"  - {key}: {value}")
    
    # 9. 停止策略
    print("\n[测试9] 停止策略...")
    strategy_engine.stop_strategy("ma_cross_test")
    print(f"  - 策略状态: {strategy.status.value}")
    
    # 10. 移除策略
    print("\n[测试10] 移除策略...")
    strategy_engine.remove_strategy("ma_cross_test")
    print(f"  - 剩余策略: {strategy_engine.strategy_names}")
    
    # 11. 停止引擎
    print("\n[测试11] 停止引擎...")
    strategy_engine.stop()
    event_engine.stop()
    print(f"  ✓ 引擎已停止")
    
    print("\n" + "=" * 60)
    print("策略引擎测试完成!")
    print("=" * 60)
    
    return True


def test_momentum_strategy():
    """测试动量策略"""
    print("\n" + "=" * 60)
    print("动量策略测试")
    print("=" * 60)
    
    event_engine = EventEngine()
    strategy_engine = StrategyEngine(event_engine)
    
    event_engine.start()
    strategy_engine.start()
    
    # 添加动量策略
    strategy_engine.add_strategy(
        strategy_class=MomentumStrategy,
        name="momentum_test",
        symbols=["600519.SH"],
        settings={
            "momentum_period": 5,
            "entry_threshold": 0.03,
            "rsi_period": 5,
            "trade_volume": 100
        }
    )
    
    strategy_engine.init_strategy("momentum_test")
    strategy_engine.start_strategy("momentum_test")
    
    strategy = strategy_engine.get_strategy("momentum_test")
    
    # 模拟强势上涨行情
    print("\n[模拟行情] 强势上涨...")
    prices = [100, 102, 105, 108, 112, 115, 118, 120, 122, 125]
    base_time = datetime.now() - timedelta(days=len(prices))
    
    for i, price in enumerate(prices):
        bar = BarData(
            symbol="600519",
            exchange=Exchange.SH,
            datetime=base_time + timedelta(days=i),
            interval=Interval.DAILY,
            open=price - 1,
            high=price + 2,
            low=price - 2,
            close=price,
            volume=50000
        )
        
        event = Event(type=EventType.BAR, data=bar, source="test")
        event_engine.put(event)
        time.sleep(0.05)
    
    time.sleep(0.3)
    
    print(f"\n[策略状态]")
    values = strategy.get_indicator_values()
    for k, v in values.items():
        if isinstance(v, float):
            print(f"  - {k}: {v:.4f}")
        else:
            print(f"  - {k}: {v}")
    
    # 清理
    strategy_engine.stop()
    event_engine.stop()
    
    print("\n✓ 动量策略测试完成")
    return True


def test_multiple_strategies():
    """测试多策略并行"""
    print("\n" + "=" * 60)
    print("多策略并行测试")
    print("=" * 60)
    
    event_engine = EventEngine()
    strategy_engine = StrategyEngine(event_engine)
    
    event_engine.start()
    strategy_engine.start()
    
    # 添加多个策略
    strategies = [
        ("ma_fast", MACrossStrategy, ["600000.SH"], {"fast_period": 3, "slow_period": 5}),
        ("ma_slow", MACrossStrategy, ["600000.SH"], {"fast_period": 5, "slow_period": 10}),
        ("momentum", MomentumStrategy, ["600000.SH"], {"momentum_period": 10}),
    ]
    
    for name, cls, symbols, settings in strategies:
        strategy_engine.add_strategy(cls, name, symbols, settings)
        strategy_engine.init_strategy(name)
        strategy_engine.start_strategy(name)
    
    print(f"\n已启动策略: {strategy_engine.strategy_names}")
    
    # 推送数据
    prices = [10, 10.5, 11, 10.8, 11.5, 12, 11.8, 12.5, 13, 12.5]
    base_time = datetime.now() - timedelta(days=len(prices))
    
    for i, price in enumerate(prices):
        bar = BarData(
            symbol="600000",
            exchange=Exchange.SH,
            datetime=base_time + timedelta(days=i),
            interval=Interval.DAILY,
            open=price - 0.1,
            high=price + 0.2,
            low=price - 0.2,
            close=price,
            volume=100000
        )
        event = Event(type=EventType.BAR, data=bar, source="test")
        event_engine.put(event)
        time.sleep(0.02)
    
    time.sleep(0.3)
    
    # 显示各策略状态
    print("\n[各策略状态]")
    all_status = strategy_engine.get_all_strategy_status()
    for name, status in all_status.items():
        print(f"\n  {name}:")
        print(f"    - 类型: {status['class']}")
        print(f"    - 状态: {status['status']}")
        print(f"    - 参数: {status['parameters']}")
    
    # 清理
    strategy_engine.stop()
    event_engine.stop()
    
    print("\n✓ 多策略测试完成")
    return True


if __name__ == "__main__":
    print("\n" + "🚀 QuantTrader 策略引擎单元测试 🚀".center(60))
    print()
    
    # 运行测试
    test_indicators()
    test_strategy_engine()
    test_momentum_strategy()
    test_multiple_strategies()
    
    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
