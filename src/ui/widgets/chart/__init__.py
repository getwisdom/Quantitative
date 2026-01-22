"""
图表组件包

提供K线图、资金曲线等可视化组件
"""

from .candlestick import CandlestickItem, CandleData
from .volume import VolumeItem
from .crosshair import CrosshairItem, InfoPanel
from .indicator import (
    MAItem, MACDItem, BollingerBandsItem, IndicatorItem,
    RSIItem, KDJItem, MACDHistItem, SubPlotWidget
)
from .chart_widget import KLineChart
from .equity_chart import EquityChartWidget, BacktestReportWidget

# 别名
SMAItem = MAItem
EMAItem = MAItem

__all__ = [
    # 基础组件
    "CandlestickItem",
    "CandleData",
    "VolumeItem",
    "CrosshairItem",
    "InfoPanel",
    
    # 指标组件
    "IndicatorItem",
    "MAItem",
    "SMAItem",
    "EMAItem",
    "MACDItem",
    "MACDHistItem",
    "BollingerBandsItem",
    "RSIItem",
    "KDJItem",
    "SubPlotWidget",
    
    # 图表组件
    "KLineChart",
    "EquityChartWidget",
    "BacktestReportWidget",
]
