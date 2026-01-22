"""
K线图表组件测试

测试蜡烛图、成交量图、技术指标和交互功能
"""

import sys
import os
import io
import math
import random
from datetime import datetime, timedelta
from dataclasses import dataclass

# 设置控制台编码
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt


@dataclass
class MockBarData:
    """模拟K线数据"""
    symbol: str
    datetime: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


def generate_mock_data(n: int = 200, start_price: float = 10.0) -> list:
    """
    生成模拟K线数据
    
    Args:
        n: K线数量
        start_price: 起始价格
        
    Returns:
        K线数据列表
    """
    bars = []
    price = start_price
    base_date = datetime(2024, 1, 1)
    
    for i in range(n):
        # 随机波动
        change = random.uniform(-0.03, 0.03)
        
        open_price = price
        close_price = price * (1 + change)
        high_price = max(open_price, close_price) * (1 + random.uniform(0, 0.02))
        low_price = min(open_price, close_price) * (1 - random.uniform(0, 0.02))
        
        # 成交量（随机波动，带有趋势性）
        base_volume = 10000000 + i * 10000
        volume = int(base_volume * random.uniform(0.5, 2.0))
        
        bar = MockBarData(
            symbol="600000",
            datetime=base_date + timedelta(days=i),
            open=round(open_price, 2),
            high=round(high_price, 2),
            low=round(low_price, 2),
            close=round(close_price, 2),
            volume=volume
        )
        
        bars.append(bar)
        price = close_price
        
    return bars


def generate_trending_data(n: int = 200, 
                           start_price: float = 10.0,
                           trend: str = 'up') -> list:
    """
    生成带趋势的K线数据
    
    Args:
        n: K线数量
        start_price: 起始价格
        trend: 趋势方向 ('up', 'down', 'oscillate')
        
    Returns:
        K线数据列表
    """
    bars = []
    price = start_price
    base_date = datetime(2024, 1, 1)
    
    for i in range(n):
        # 趋势影响
        if trend == 'up':
            trend_factor = 0.001  # 轻微上涨趋势
        elif trend == 'down':
            trend_factor = -0.001  # 轻微下跌趋势
        else:
            trend_factor = 0.002 * math.sin(i * 0.1)  # 震荡
        
        # 随机波动 + 趋势
        change = random.uniform(-0.02, 0.02) + trend_factor
        
        open_price = price
        close_price = price * (1 + change)
        high_price = max(open_price, close_price) * (1 + random.uniform(0, 0.015))
        low_price = min(open_price, close_price) * (1 - random.uniform(0, 0.015))
        
        volume = int(10000000 * random.uniform(0.5, 2.0))
        
        bar = MockBarData(
            symbol="600000",
            datetime=base_date + timedelta(days=i),
            open=round(open_price, 2),
            high=round(high_price, 2),
            low=round(low_price, 2),
            close=round(close_price, 2),
            volume=volume
        )
        
        bars.append(bar)
        price = close_price
        
    return bars


class TestWindow(QMainWindow):
    """测试窗口"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("K线图表测试 - QuantTrader")
        self.setGeometry(100, 100, 1200, 800)
        
        # 导入K线图表组件
        from src.ui.widgets.chart import KLineChart
        
        # 创建中央组件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 创建K线图表
        self.chart = KLineChart()
        layout.addWidget(self.chart)
        
        # 生成测试数据并设置
        bars = generate_trending_data(200, start_price=10.0, trend='oscillate')
        self.chart.set_data(bars, symbol="600000.SH 浦发银行")
        
        # 添加交易标记示例
        self.chart.add_trade_marker(50, bars[50].close, is_buy=True, text="买入")
        self.chart.add_trade_marker(100, bars[100].close, is_buy=False, text="卖出")
        self.chart.add_trade_marker(150, bars[150].close, is_buy=True, text="买入")


def run_gui_test():
    """运行GUI测试"""
    print("=" * 60)
    print("K线图表GUI测试")
    print("=" * 60)
    
    app = QApplication(sys.argv)
    
    # 设置应用样式
    app.setStyle('Fusion')
    
    # 创建测试窗口
    window = TestWindow()
    window.show()
    
    print("\n✓ K线图表窗口已启动")
    print("\n操作说明:")
    print("  - 鼠标移动: 显示十字光标和数据信息")
    print("  - 鼠标滚轮: 缩放图表")
    print("  - 鼠标拖拽: 平移图表")
    print("  - 工具栏按钮: 切换均线显示")
    print("  - +/- 按钮: 缩放")
    print("  - 重置按钮: 恢复默认视图")
    
    sys.exit(app.exec())


def run_component_test():
    """运行组件单元测试（无GUI）"""
    print("=" * 60)
    print("K线图表组件单元测试")
    print("=" * 60)
    
    # 测试蜡烛图组件
    print("\n[蜡烛图组件测试]")
    from src.ui.widgets.chart.candlestick import CandlestickItem, CandleData
    
    candlestick = CandlestickItem()
    
    test_data = [
        CandleData(0, 10.0, 10.5, 9.8, 10.3, 1000000, "2024-01-01"),
        CandleData(1, 10.3, 10.8, 10.1, 10.6, 1200000, "2024-01-02"),
        CandleData(2, 10.6, 10.6, 10.0, 10.2, 800000, "2024-01-03"),
    ]
    
    candlestick.set_data(test_data)
    assert len(candlestick.get_data()) == 3
    
    min_price, max_price = candlestick.get_price_range()
    assert min_price == 9.8
    assert max_price == 10.8
    
    print("  ✓ 数据设置和获取")
    print("  ✓ 价格范围计算")
    
    # 测试成交量组件
    print("\n[成交量组件测试]")
    from src.ui.widgets.chart.volume import VolumeItem
    
    volume = VolumeItem()
    volume.set_data(test_data)
    
    min_vol, max_vol = volume.get_volume_range()
    assert min_vol == 0
    assert max_vol == 1200000
    
    print("  ✓ 成交量数据设置")
    print("  ✓ 成交量范围计算")
    
    # 测试指标组件
    print("\n[技术指标组件测试]")
    from src.ui.widgets.chart.indicator import MAItem, MACDItem
    
    # MA测试
    ma5 = MAItem(period=5, ma_type='sma')
    
    closes = [10.0, 10.2, 10.4, 10.3, 10.5, 10.7, 10.6, 10.8, 10.9, 11.0]
    ma_values = ma5.calculate(closes)
    
    assert len(ma_values) == len(closes)
    assert not math.isnan(ma_values[4])  # 第5个值应该有效
    assert math.isnan(ma_values[3])  # 前4个值应该是NaN
    
    expected_ma5 = sum(closes[:5]) / 5
    assert abs(ma_values[4] - expected_ma5) < 0.001
    
    print("  ✓ SMA计算")
    
    # EMA测试
    ema5 = MAItem(period=5, ma_type='ema')
    ema_values = ema5.calculate(closes)
    
    assert not math.isnan(ema_values[4])
    print("  ✓ EMA计算")
    
    # MACD测试
    macd = MACDItem(fast_period=12, slow_period=26, signal_period=9)
    
    # 生成足够的数据
    long_closes = [10 + 0.1 * i + random.uniform(-0.5, 0.5) for i in range(50)]
    macd_line, signal_line, hist = macd.calculate(long_closes)
    
    assert len(macd_line) == len(long_closes)
    assert len(signal_line) == len(long_closes)
    assert len(hist) == len(long_closes)
    
    # 验证MACD计算（后面的值应该有效）
    valid_macd = [v for v in macd_line if not math.isnan(v)]
    assert len(valid_macd) > 0
    
    print("  ✓ MACD计算")
    
    # 测试十字光标
    print("\n[十字光标组件测试]")
    from src.ui.widgets.chart.crosshair import CrosshairItem, InfoPanel
    
    crosshair = CrosshairItem()
    crosshair.set_data(test_data)
    
    from PyQt6.QtCore import QPointF
    crosshair.set_position(QPointF(1.0, 10.5))
    
    current = crosshair.get_current_data()
    assert current is not None
    assert current.index == 1
    
    print("  ✓ 十字光标位置设置")
    print("  ✓ 当前数据获取")
    
    print("\n" + "=" * 60)
    print("所有组件测试通过!")
    print("=" * 60)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='K线图表测试')
    parser.add_argument('--gui', action='store_true', help='运行GUI测试')
    parser.add_argument('--unit', action='store_true', help='运行单元测试')
    
    args = parser.parse_args()
    
    if args.gui:
        run_gui_test()
    elif args.unit:
        run_component_test()
    else:
        # 默认先运行单元测试，再运行GUI测试
        run_component_test()
        print("\n是否启动GUI测试？(y/n): ", end='')
        if input().lower() == 'y':
            run_gui_test()


if __name__ == '__main__':
    main()
