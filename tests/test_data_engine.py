# -*- coding: utf-8 -*-
"""
数据引擎测试脚本

测试数据引擎的基本功能：
1. 数据适配器管理
2. 历史数据获取
3. 合约查询
4. 事件分发

运行: python tests/test_data_engine.py
"""

import sys
import io
from pathlib import Path
from datetime import datetime, timedelta

# 修复Windows控制台编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core import (
    EventEngine,
    DataEngine,
    AKShareAdapter,
    Exchange,
    Interval,
    EventType,
    TickData,
    BarData,
)
from src.core.engine.event_engine import Event


def test_data_engine():
    """测试数据引擎"""
    
    print("=" * 60)
    print("数据引擎测试开始")
    print("=" * 60)
    
    # 1. 创建事件引擎
    print("\n[测试1] 创建事件引擎和数据引擎...")
    event_engine = EventEngine()
    data_engine = DataEngine(event_engine)
    print(f"  ✓ 事件引擎创建成功")
    print(f"  ✓ 数据引擎创建成功")
    
    # 2. 启动引擎
    print("\n[测试2] 启动引擎...")
    event_engine.start()
    data_engine.start()
    print(f"  - 事件引擎状态: {event_engine.is_active}")
    print(f"  - 数据引擎状态: {data_engine.is_active}")
    
    # 3. 添加AKShare适配器
    print("\n[测试3] 添加数据适配器...")
    adapter = AKShareAdapter()
    data_engine.add_adapter(adapter, is_default=True)
    print(f"  - 已注册适配器: {data_engine.adapter_names}")
    print(f"  - 默认适配器: {data_engine.default_adapter_name}")
    
    # 4. 连接适配器
    print("\n[测试4] 连接数据源...")
    try:
        connected = data_engine.connect_adapter()
        if connected:
            print(f"  ✓ 数据源连接成功")
        else:
            print(f"  ⚠️ 数据源连接失败（可能未安装akshare）")
            print(f"  请运行: pip install akshare")
    except Exception as e:
        print(f"  ❌ 连接异常: {e}")
        connected = False
    
    # 5. 测试历史数据获取（如果连接成功）
    if connected:
        print("\n[测试5] 获取历史K线数据...")
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)
            
            bars = data_engine.get_history(
                symbol="600000",
                exchange=Exchange.SH,
                start=start_date,
                end=end_date,
                interval=Interval.DAILY
            )
            
            if bars:
                print(f"  ✓ 获取到 {len(bars)} 条K线数据")
                print(f"  - 第一条: {bars[0]}")
                print(f"  - 最后一条: {bars[-1]}")
            else:
                print(f"  ⚠️ 未获取到数据（可能是非交易时间或网络问题）")
        except Exception as e:
            print(f"  ❌ 获取数据异常: {e}")
        
        # 6. 测试DataFrame格式
        print("\n[测试6] 获取DataFrame格式数据...")
        try:
            df = data_engine.get_history_df(
                symbol="600000",
                exchange=Exchange.SH,
                start=start_date,
                end=end_date
            )
            
            if not df.empty:
                print(f"  ✓ DataFrame形状: {df.shape}")
                print(f"  - 列: {list(df.columns)}")
                print(f"  - 最新5行:")
                print(df.tail().to_string(max_cols=6))
            else:
                print(f"  ⚠️ DataFrame为空")
        except Exception as e:
            print(f"  ❌ 异常: {e}")
        
        # 7. 测试合约查询
        print("\n[测试7] 查询股票列表...")
        try:
            contracts = data_engine.get_all_contracts(exchange=Exchange.SH)
            if contracts:
                print(f"  ✓ 获取到 {len(contracts)} 只上海股票")
                print(f"  - 示例: {contracts[0]}")
            else:
                print(f"  ⚠️ 未获取到合约列表")
        except Exception as e:
            print(f"  ❌ 查询异常: {e}")
    else:
        print("\n[跳过] 测试5-7 因数据源未连接而跳过")
    
    # 8. 测试事件分发
    print("\n[测试8] 测试事件分发...")
    received_events = []
    
    def on_bar(event: Event):
        received_events.append(event)
    
    event_engine.register(EventType.BAR, on_bar)
    
    # 模拟发送Bar数据
    test_bar = BarData(
        symbol="600000",
        exchange=Exchange.SH,
        datetime=datetime.now(),
        interval=Interval.DAILY,
        open=10.40,
        high=10.60,
        low=10.35,
        close=10.50,
        volume=100000
    )
    
    # 通过数据引擎触发
    data_engine._on_bar(test_bar)
    
    import time
    time.sleep(0.2)
    
    if received_events:
        print(f"  ✓ 事件分发成功，收到 {len(received_events)} 个事件")
    else:
        print(f"  ⚠️ 未收到事件")
    
    # 9. 获取统计信息
    print("\n[测试9] 获取统计信息...")
    stats = data_engine.get_stats()
    for key, value in stats.items():
        print(f"  - {key}: {value}")
    
    # 10. 停止引擎
    print("\n[测试10] 停止引擎...")
    data_engine.stop()
    event_engine.stop()
    print(f"  ✓ 引擎已停止")
    
    # 汇总
    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)
    
    return True


def test_adapter_directly():
    """直接测试适配器"""
    print("\n" + "=" * 60)
    print("AKShare适配器直接测试")
    print("=" * 60)
    
    adapter = AKShareAdapter()
    
    # 连接
    print("\n[连接测试]")
    if adapter.connect():
        print(f"  ✓ 适配器连接成功")
        print(f"  - 名称: {adapter.name}")
        print(f"  - 状态: {adapter.connected}")
        
        # 查询数据
        print("\n[数据查询测试]")
        try:
            from src.core.data.models import HistoryRequest
            
            request = HistoryRequest(
                symbol="000001",
                exchange=Exchange.SZ,
                start=datetime(2025, 1, 1),
                end=datetime(2025, 12, 31),
                interval=Interval.DAILY
            )
            
            bars = adapter.query_history(request)
            if bars:
                print(f"  ✓ 查询成功: {len(bars)} 条数据")
            else:
                print(f"  ⚠️ 无数据返回")
        except Exception as e:
            print(f"  ❌ 查询失败: {e}")
        
        adapter.disconnect()
    else:
        print(f"  ❌ 连接失败，请安装akshare")


if __name__ == "__main__":
    print("\n" + "🚀 QuantTrader 数据引擎单元测试 🚀".center(60))
    print()
    
    # 运行主测试
    test_data_engine()
    
    # 运行适配器测试
    test_adapter_directly()
    
    print("\n测试完成！")
