#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
副图指标功能测试

测试MACD、RSI、KDJ等副图指标的显示
"""

import sys
from datetime import datetime, timedelta
import random

from PyQt6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget, QPushButton, QHBoxLayout
from PyQt6.QtCore import Qt

# 添加项目路径
sys.path.insert(0, '.')

from src.ui.widgets.chart import KLineChart


def generate_mock_data(days: int = 120):
    """生成模拟K线数据"""
    bars = []
    base_price = 100.0
    
    for i in range(days):
        date = datetime.now() - timedelta(days=days - i)
        
        # 随机价格变动
        change = random.uniform(-0.03, 0.03)
        base_price = base_price * (1 + change)
        
        open_price = base_price
        high = base_price * (1 + random.uniform(0, 0.02))
        low = base_price * (1 - random.uniform(0, 0.02))
        close = random.uniform(low, high)
        volume = random.randint(10000, 100000) * 100
        
        bars.append({
            'datetime': date.strftime('%Y-%m-%d'),
            'open': round(open_price, 2),
            'high': round(high, 2),
            'low': round(low, 2),
            'close': round(close, 2),
            'volume': volume
        })
        
        base_price = close
        
    return bars


class TestWindow(QMainWindow):
    """测试窗口"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("副图指标测试 - MACD / RSI / KDJ")
        self.setGeometry(100, 100, 1200, 800)
        
        # 创建中心部件
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        btn_macd = QPushButton("显示 MACD")
        btn_macd.clicked.connect(lambda: self.chart.add_subplot('MACD'))
        toolbar.addWidget(btn_macd)
        
        btn_rsi = QPushButton("显示 RSI")
        btn_rsi.clicked.connect(lambda: self.chart.add_subplot('RSI'))
        toolbar.addWidget(btn_rsi)
        
        btn_kdj = QPushButton("显示 KDJ")
        btn_kdj.clicked.connect(lambda: self.chart.add_subplot('KDJ'))
        toolbar.addWidget(btn_kdj)
        
        btn_clear = QPushButton("清除副图")
        btn_clear.clicked.connect(self.chart.remove_subplot if hasattr(self, 'chart') else lambda: None)
        toolbar.addWidget(btn_clear)
        
        btn_refresh = QPushButton("刷新数据")
        btn_refresh.clicked.connect(self.refresh_data)
        toolbar.addWidget(btn_refresh)
        
        toolbar.addStretch()
        layout.addLayout(toolbar)
        
        # K线图表
        self.chart = KLineChart()
        layout.addWidget(self.chart)
        
        # 加载数据
        self.refresh_data()
        
        # 默认显示MACD
        self.chart.add_subplot('MACD')
        
    def refresh_data(self):
        """刷新数据"""
        bars = generate_mock_data(120)
        self.chart.set_data(bars, "测试股票")


def main():
    """主函数"""
    app = QApplication(sys.argv)
    
    # 设置深色主题
    app.setStyleSheet("""
        QMainWindow {
            background-color: #1e1e1e;
        }
        QPushButton {
            background-color: #333;
            color: white;
            border: 1px solid #555;
            border-radius: 4px;
            padding: 8px 16px;
            font-size: 13px;
        }
        QPushButton:hover {
            background-color: #444;
        }
        QPushButton:pressed {
            background-color: #555;
        }
    """)
    
    window = TestWindow()
    window.show()
    
    print("=" * 50)
    print("副图指标测试")
    print("=" * 50)
    print("功能:")
    print("  - 点击 'MACD' 显示MACD副图")
    print("  - 点击 'RSI' 显示RSI副图")
    print("  - 点击 'KDJ' 显示KDJ副图")
    print("  - 点击 '清除副图' 移除当前副图")
    print("  - 使用工具栏下拉框也可切换指标")
    print("=" * 50)
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
