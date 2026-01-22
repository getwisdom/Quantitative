"""
UI 组件模块

提供各种可视化组件

主要组件:
- KLineChart: 专业K线图表控件
- CandlestickItem: 蜡烛图图形项
- VolumeItem: 成交量图形项
- CrosshairItem: 十字光标
- EquityChartWidget: 权益曲线图表
- BacktestReportWidget: 回测报告组件

使用示例:
    >>> from src.ui.widgets import KLineChart
    >>> from src.core.data.models import BarData
    >>> 
    >>> chart = KLineChart()
    >>> chart.set_data(bars, symbol="600000.SH")
    >>> chart.add_ma(5)
    >>> chart.add_ma(20)
    >>> chart.show()
"""

from .chart import (
    KLineChart,
    CandlestickItem,
    CandleData,
    VolumeItem,
    CrosshairItem,
    InfoPanel,
    IndicatorItem,
    MAItem,
    SMAItem,
    EMAItem,
    MACDItem,
    BollingerBandsItem,
    EquityChartWidget,
    BacktestReportWidget,
)

__all__ = [
    "KLineChart",
    "CandlestickItem",
    "CandleData",
    "VolumeItem",
    "CrosshairItem",
    "InfoPanel",
    "IndicatorItem",
    "MAItem",
    "SMAItem",
    "EMAItem",
    "MACDItem",
    "BollingerBandsItem",
    "EquityChartWidget",
    "BacktestReportWidget",
]