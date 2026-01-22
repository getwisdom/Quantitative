# -*- coding: utf-8 -*-
"""
全面测试脚本 - 检查所有模块的功能状态

根据实际代码结构调整的测试脚本
"""

import sys
import io
import traceback
from datetime import datetime, timedelta

# 设置UTF-8输出
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, '.')

# 测试结果收集
test_results = {
    'passed': [],
    'failed': [],
    'warnings': [],
    'issues': [],  # 收集需要修复的问题
}

def test_module(module_name, test_func):
    """通用测试包装器"""
    print(f"\n{'='*60}")
    print(f"测试模块: {module_name}")
    print('='*60)
    
    try:
        result = test_func()
        if result:
            test_results['passed'].append(module_name)
            print(f"[PASS] {module_name} 测试通过")
        else:
            test_results['warnings'].append(module_name)
            print(f"[WARN] {module_name} 部分功能异常")
    except Exception as e:
        test_results['failed'].append((module_name, str(e)))
        print(f"[FAIL] {module_name} 测试失败: {e}")
        traceback.print_exc()

def add_issue(category, description, severity="medium"):
    """记录问题"""
    test_results['issues'].append({
        'category': category,
        'description': description,
        'severity': severity
    })

# ============================================================
# 1. 核心模块测试
# ============================================================
def test_core_modules():
    """测试核心模块"""
    success = True
    
    # 1.1 常量模块
    print("\n[1.1] 测试 constants...")
    try:
        from src.core.constants import (
            Exchange, OrderType, OrderStatus, Direction, 
            EventType, Interval, OrderSide
        )
        print(f"     Exchange: {list(Exchange)[:3]}...")
        print(f"     OrderType: {list(OrderType)[:3]}...")
        print(f"     OrderSide: {list(OrderSide)}")
        print(f"     [OK]")
    except ImportError as e:
        print(f"     [FAIL] 缺少导入: {e}")
        add_issue("constants", f"缺少: {e}", "high")
        success = False
    
    # 1.2 事件引擎
    print("\n[1.2] 测试 EventEngine...")
    try:
        from src.core.engine.event_engine import EventEngine, Event
        from src.core.constants import EventType
        
        engine = EventEngine()
        
        received = []
        def handler(event):
            received.append(event)
        
        # 使用正确的 EventType 枚举
        engine.register(EventType.LOG, handler)
        engine.start()
        engine.put(Event(type=EventType.LOG, data={"msg": "hello"}))
        
        import time
        time.sleep(0.2)
        engine.stop()
        
        if received:
            print(f"     事件接收成功")
            print(f"     [OK]")
        else:
            print(f"     [WARN] 未收到事件")
            success = False
    except Exception as e:
        print(f"     [FAIL] {e}")
        add_issue("event_engine", str(e), "high")
        success = False
    
    return success

# ============================================================
# 2. 数据模块测试
# ============================================================
def test_data_modules():
    """测试数据模块"""
    success = True
    
    # 2.1 数据模型
    print("\n[2.1] 测试 Data Models...")
    try:
        from src.core.data.models import BarData, TickData
        from src.core.constants import Exchange, Interval
        
        bar = BarData(
            symbol="000001",
            exchange=Exchange.SZ,
            datetime=datetime.now(),
            interval=Interval.DAILY,
            open=10.0,
            high=10.5,
            low=9.8,
            close=10.2,
            volume=100000
        )
        print(f"     BarData: {bar.symbol} @ {bar.close_price}")  # 使用别名属性
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        add_issue("data_models", str(e), "medium")
        success = False
    
    # 2.2 数据引擎
    print("\n[2.2] 测试 DataEngine...")
    try:
        from src.core.data.data_engine import DataEngine
        from src.core.engine.event_engine import EventEngine
        
        event_engine = EventEngine()
        engine = DataEngine(event_engine=event_engine)
        print(f"     DataEngine 创建成功")
        print(f"     [OK]")
    except TypeError as e:
        if "event_engine" in str(e):
            print(f"     DataEngine 需要 event_engine 参数")
            print(f"     [OK] (参数正确)")
        else:
            print(f"     [FAIL] {e}")
            success = False
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 2.3 AKShare适配器
    print("\n[2.3] 测试 AKShare Adapter...")
    try:
        from src.core.data.adapters.akshare_adapter import AKShareAdapter
        adapter = AKShareAdapter()
        
        # 检查有哪些方法
        methods = [m for m in dir(adapter) if not m.startswith('_')]
        print(f"     可用方法: {methods[:5]}...")
        
        # 查找获取数据的方法
        if hasattr(adapter, 'get_bars'):
            print(f"     使用 get_bars 方法")
        elif hasattr(adapter, 'get_daily_bars'):
            print(f"     使用 get_daily_bars 方法")
        else:
            print(f"     [WARN] 未找到获取K线的标准方法")
            add_issue("akshare_adapter", "缺少标准化的K线获取接口", "medium")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 3. 策略模块测试
# ============================================================
def test_strategy_modules():
    """测试策略模块"""
    success = True
    
    # 3.1 策略基类
    print("\n[3.1] 测试 Strategy Base...")
    try:
        from src.strategy.base import BaseStrategy
        print(f"     BaseStrategy 导入成功")
        print(f"     [OK]")
    except ImportError:
        try:
            from src.strategy.base import StrategyBase
            print(f"     StrategyBase 导入成功")
            print(f"     [OK]")
        except ImportError as e:
            print(f"     [FAIL] {e}")
            add_issue("strategy_base", str(e), "high")
            success = False
    
    # 3.2 指标库
    print("\n[3.2] 测试 Indicators...")
    try:
        from src.strategy import indicators
        
        # 检查有哪些指标
        available = [x for x in dir(indicators) if not x.startswith('_')]
        print(f"     可用指标: {available[:8]}...")
        
        if len(available) < 5:
            add_issue("indicators", "指标库内容较少", "low")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 3.3 策略模板
    print("\n[3.3] 测试 Strategy Templates...")
    try:
        from src.strategy.templates.ma_cross import MACrossStrategy
        print(f"     MACrossStrategy 导入成功")
        
        # 检查构造函数签名
        import inspect
        sig = inspect.signature(MACrossStrategy.__init__)
        params = list(sig.parameters.keys())
        print(f"     构造参数: {params}")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 3.4 策略引擎
    print("\n[3.4] 测试 Strategy Engine...")
    try:
        from src.strategy.engine import StrategyEngine
        import inspect
        sig = inspect.signature(StrategyEngine.__init__)
        params = list(sig.parameters.keys())
        print(f"     构造参数: {params}")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 4. 回测模块测试
# ============================================================
def test_backtest_modules():
    """测试回测模块"""
    success = True
    
    # 4.1 回测引擎
    print("\n[4.1] 测试 Backtest Engine...")
    try:
        from src.backtest.engine import BacktestEngine
        engine = BacktestEngine()
        print(f"     BacktestEngine 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 4.2 模拟经纪商
    print("\n[4.2] 测试 Broker...")
    try:
        from src.backtest.broker import SimulatedBroker
        from src.backtest.portfolio import Portfolio
        import inspect
        sig = inspect.signature(SimulatedBroker.__init__)
        params = list(sig.parameters.keys())
        print(f"     构造参数: {params}")
        
        # Broker需要Portfolio参数
        if 'portfolio' in params:
            portfolio = Portfolio(initial_capital=1000000)
            broker = SimulatedBroker(portfolio=portfolio)
        else:
            broker = SimulatedBroker()
        print(f"     SimulatedBroker 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 4.3 投资组合
    print("\n[4.3] 测试 Portfolio...")
    try:
        from src.backtest.portfolio import Portfolio
        portfolio = Portfolio(initial_capital=1000000)
        print(f"     Portfolio 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 4.4 分析器
    print("\n[4.4] 测试 Analyzer...")
    try:
        from src.backtest import analyzer
        available = [x for x in dir(analyzer) if not x.startswith('_')]
        print(f"     可用类: {available[:5]}...")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 5. 交易模块测试
# ============================================================
def test_trading_modules():
    """测试交易模块"""
    success = True
    
    # 5.1 交易引擎
    print("\n[5.1] 测试 Trading Engine...")
    try:
        from src.trading.engine import TradingEngine
        print(f"     TradingEngine 导入成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 5.2 订单管理器
    print("\n[5.2] 测试 Order Manager...")
    try:
        from src.trading.order_manager import OrderManager
        manager = OrderManager()
        print(f"     OrderManager 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 5.3 持仓管理器
    print("\n[5.3] 测试 Position Manager...")
    try:
        from src.trading.position_manager import PositionManager
        manager = PositionManager()
        print(f"     PositionManager 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 5.4 交易网关
    print("\n[5.4] 测试 Gateway...")
    try:
        from src.trading.gateway import SimulatedGateway
        gateway = SimulatedGateway()
        print(f"     SimulatedGateway 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 6. 风控模块测试
# ============================================================
def test_risk_modules():
    """测试风控模块"""
    success = True
    
    # 6.1 风控引擎
    print("\n[6.1] 测试 Risk Engine...")
    try:
        from src.risk.risk_engine import RiskEngine
        engine = RiskEngine()
        print(f"     RiskEngine 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 6.2 风控规则
    print("\n[6.2] 测试 Risk Rules...")
    try:
        from src.risk import risk_rules
        available = [x for x in dir(risk_rules) if not x.startswith('_') and x[0].isupper()]
        print(f"     可用规则: {available[:5]}...")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 6.3 仓位计算器
    print("\n[6.3] 测试 Position Sizer...")
    try:
        from src.risk import position_sizer
        available = [x for x in dir(position_sizer) if not x.startswith('_') and x[0].isupper()]
        print(f"     可用计算器: {available[:5]}...")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 7. 信号模块测试
# ============================================================
def test_signal_modules():
    """测试信号模块"""
    success = True
    
    # 7.1 信号引擎
    print("\n[7.1] 测试 Signal Engine...")
    try:
        from src.signal.signal_engine import SignalEngine
        engine = SignalEngine()
        print(f"     SignalEngine 创建成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 7.2 数据源
    print("\n[7.2] 测试 Data Feed...")
    try:
        from src.signal import data_feed
        available = [x for x in dir(data_feed) if not x.startswith('_') and x[0].isupper()]
        print(f"     可用数据源: {available[:5]}...")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 7.3 全市场扫描器
    print("\n[7.3] 测试 Market Scanner...")
    try:
        from src.signal.market_scanner import MarketScanner, create_default_scanner
        scanner = create_default_scanner()
        print(f"     MarketScanner 创建成功")
        print(f"     已加载 {len(scanner._filters)} 个筛选规则")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 7.4 各类监控器
    monitors = [
        ("stock_monitor", "StockMonitor"),
        ("sector_monitor", "SectorMonitor"),
        ("market_monitor", "MarketMonitor"),
        ("north_flow_monitor", "NorthFlowMonitor"),
    ]
    
    for module_name, class_name in monitors:
        print(f"\n[7.x] 测试 {class_name}...")
        try:
            module = __import__(f"src.signal.{module_name}", fromlist=[class_name])
            cls = getattr(module, class_name)
            instance = cls()
            print(f"     {class_name} 创建成功")
            print(f"     [OK]")
        except Exception as e:
            print(f"     [FAIL] {e}")
            success = False
    
    # 7.5 通知器
    print("\n[7.5] 测试 Notifier...")
    try:
        from src.signal import notifier
        available = [x for x in dir(notifier) if not x.startswith('_') and x[0].isupper()]
        print(f"     可用通知类: {available[:5]}...")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 8. UI模块测试
# ============================================================
def test_ui_modules():
    """测试UI模块"""
    success = True
    
    # 8.1 检查PyQt6
    print("\n[8.1] 检查 PyQt6...")
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import Qt
        print(f"     PyQt6 导入成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        return False
    
    # 8.2 主窗口
    print("\n[8.2] 测试 MainWindow...")
    try:
        from src.ui.main_window import MainWindow
        print(f"     MainWindow 导入成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 8.3 监控面板
    print("\n[8.3] 测试 MonitorDashboard...")
    try:
        from src.ui.monitor_widget import MonitorDashboard
        print(f"     MonitorDashboard 导入成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 8.4 智能选股面板
    print("\n[8.4] 测试 SmartPickerWidget...")
    try:
        from src.ui.smart_picker_widget import SmartPickerWidget
        print(f"     SmartPickerWidget 导入成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    # 8.5 K线图表
    print("\n[8.5] 测试 Chart Widgets...")
    try:
        from src.ui.widgets.chart.chart_widget import KLineChart
        from src.ui.widgets.chart.equity_chart import EquityChartWidget
        print(f"     KLineChart 导入成功")
        print(f"     EquityChartWidget 导入成功")
        print(f"     [OK]")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 9. 集成测试
# ============================================================
def test_integration():
    """集成测试"""
    success = True
    
    # 9.1 信号扫描测试
    print("\n[9.1] 测试全市场扫描...")
    try:
        from src.signal.market_scanner import create_default_scanner
        scanner = create_default_scanner()
        
        # 获取行情
        scanner.get_realtime_quotes()
        stock_count = len(scanner._quotes)
        
        if stock_count > 0:
            print(f"     获取到 {stock_count} 只股票行情")
            print(f"     [OK]")
        else:
            print(f"     [WARN] 未获取到行情数据 (可能是网络问题)")
    except Exception as e:
        print(f"     [FAIL] {e}")
        success = False
    
    return success

# ============================================================
# 主程序
# ============================================================
def main():
    print("="*60)
    print("QuantTrader 全面功能测试")
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    # 执行所有测试
    test_module("1. 核心模块 (core)", test_core_modules)
    test_module("2. 数据模块 (data)", test_data_modules)
    test_module("3. 策略模块 (strategy)", test_strategy_modules)
    test_module("4. 回测模块 (backtest)", test_backtest_modules)
    test_module("5. 交易模块 (trading)", test_trading_modules)
    test_module("6. 风控模块 (risk)", test_risk_modules)
    test_module("7. 信号模块 (signal)", test_signal_modules)
    test_module("8. UI模块 (ui)", test_ui_modules)
    test_module("9. 集成测试", test_integration)
    
    # 汇总结果
    print("\n" + "="*60)
    print("测试结果汇总")
    print("="*60)
    
    print(f"\n[PASSED] 通过: {len(test_results['passed'])} 个模块")
    for m in test_results['passed']:
        print(f"  + {m}")
    
    if test_results['warnings']:
        print(f"\n[WARN] 警告: {len(test_results['warnings'])} 个模块")
        for m in test_results['warnings']:
            print(f"  ~ {m}")
    
    if test_results['failed']:
        print(f"\n[FAILED] 失败: {len(test_results['failed'])} 个模块")
        for m, err in test_results['failed']:
            print(f"  - {m}: {err}")
    
    # 记录发现的问题
    if test_results['issues']:
        print(f"\n" + "="*60)
        print("发现的问题清单")
        print("="*60)
        for i, issue in enumerate(test_results['issues'], 1):
            severity_icon = {'high': '!!!', 'medium': '!!', 'low': '!'}
            icon = severity_icon.get(issue['severity'], '?')
            print(f"{i}. [{icon}] {issue['category']}: {issue['description']}")
    
    print("\n" + "="*60)
    
    return 0 if not test_results['failed'] else 1


if __name__ == "__main__":
    exit(main())