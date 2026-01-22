# -*- coding: utf-8 -*-
"""
DataManager 功能测试脚本

验证数据管理器的核心功能：
1. 获取实时行情
2. 获取K线数据
3. 获取股票名称
"""

import sys
import os
import logging

# 设置项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger(__name__)


def test_data_manager():
    """测试 DataManager 功能"""
    print("=" * 60)
    print("DataManager 功能测试")
    print("=" * 60)
    
    try:
        from src.core.data_manager import get_data_manager
        dm = get_data_manager()
        print("[OK] DataManager 导入成功")
    except Exception as e:
        print(f"[FAIL] DataManager 导入失败: {e}")
        return
    
    # 测试股票列表
    test_stocks = ["600519", "000001", "603903", "300750"]
    
    # 测试1: 获取股票名称
    print("\n--- 测试1: 获取股票名称 ---")
    for code in test_stocks[:2]:
        try:
            name = dm.get_stock_name(code)
            print(f"  {code}: {name}")
        except Exception as e:
            print(f"  {code}: 获取失败 - {e}")
    
    # 测试2: 获取实时行情
    print("\n--- 测试2: 获取实时行情 ---")
    for code in test_stocks[:2]:
        try:
            quote = dm.get_quote(code)
            if quote:
                print(f"  {code} {quote.name}: {quote.price:.2f} ({quote.change_pct:+.2f}%)")
            else:
                print(f"  {code}: 无数据")
        except Exception as e:
            print(f"  {code}: 获取失败 - {e}")
    
    # 测试3: 获取K线数据
    print("\n--- 测试3: 获取K线数据 ---")
    for code in test_stocks[:2]:
        try:
            df = dm.get_kline(code, period="daily", days=30)
            if df is not None and len(df) > 0:
                print(f"  {code}: 获取 {len(df)} 条K线数据")
                print(f"    列名: {list(df.columns)}")
                print(f"    最新数据: close={df['close'].iloc[-1]:.2f}")
            else:
                print(f"  {code}: 无K线数据")
        except Exception as e:
            print(f"  {code}: 获取失败 - {e}")
            import traceback
            traceback.print_exc()
    
    # 测试4: 缓存命中
    print("\n--- 测试4: 缓存命中测试 ---")
    code = "600519"
    try:
        import time
        start = time.time()
        df1 = dm.get_kline(code, period="daily", days=30)
        first_time = time.time() - start
        
        start = time.time()
        df2 = dm.get_kline(code, period="daily", days=30)
        second_time = time.time() - start
        
        print(f"  首次获取耗时: {first_time*1000:.1f}ms")
        print(f"  缓存获取耗时: {second_time*1000:.1f}ms")
        print(f"  加速比: {first_time/second_time:.1f}x" if second_time > 0 else "  加速比: 极快")
    except Exception as e:
        print(f"  缓存测试失败: {e}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    test_data_manager()
