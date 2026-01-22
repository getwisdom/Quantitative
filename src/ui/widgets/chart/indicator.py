"""
技术指标图形组件

支持在K线图上叠加显示各种技术指标：
- 移动平均线 (MA/EMA)
- MACD
- RSI
- 布林带等
"""

from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass
from abc import ABC, abstractmethod
import numpy as np

import pyqtgraph as pg
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPen, QColor, QPainter

from .candlestick import CandleData


@dataclass
class IndicatorConfig:
    """指标配置"""
    name: str                     # 指标名称
    color: QColor                 # 线条颜色
    width: int = 1                # 线宽
    style: Qt.PenStyle = Qt.PenStyle.SolidLine  # 线型
    visible: bool = True          # 是否可见


class IndicatorItem(pg.GraphicsObject):
    """
    技术指标图形项基类
    
    提供指标曲线的基础绘制功能
    """
    
    def __init__(self, config: Optional[IndicatorConfig] = None):
        """
        初始化指标项
        
        Args:
            config: 指标配置
        """
        super().__init__()
        
        self._config = config or IndicatorConfig(
            name="Indicator",
            color=QColor(255, 255, 0)
        )
        
        # 数据点
        self._values: List[float] = []
        self._x_data: List[int] = []
        
        # 缓存的曲线
        self._curve: Optional[pg.PlotDataItem] = None
        
        # 设置画笔
        self._pen = QPen(self._config.color)
        self._pen.setWidth(self._config.width)
        self._pen.setStyle(self._config.style)
        
    def set_data(self, x_data: List[int], values: List[float]) -> None:
        """
        设置指标数据
        
        Args:
            x_data: X坐标列表（K线索引）
            values: 指标值列表
        """
        self._x_data = x_data
        self._values = values
        self.update()
        
    def set_config(self, config: IndicatorConfig) -> None:
        """更新配置"""
        self._config = config
        self._pen = QPen(config.color)
        self._pen.setWidth(config.width)
        self._pen.setStyle(config.style)
        self.update()
        
    def paint(self, painter: QPainter, option, widget) -> None:
        """绘制指标曲线"""
        if not self._config.visible or not self._values:
            return
            
        painter.setPen(self._pen)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 过滤掉NaN值并绘制曲线
        points = []
        for i, (x, y) in enumerate(zip(self._x_data, self._values)):
            if not np.isnan(y):
                points.append((x, y))
        
        # 绘制折线
        for i in range(len(points) - 1):
            painter.drawLine(
                pg.Point(points[i][0], points[i][1]),
                pg.Point(points[i + 1][0], points[i + 1][1])
            )
    
    def boundingRect(self) -> QRectF:
        """返回边界矩形"""
        if not self._values:
            return QRectF(0, 0, 1, 1)
            
        valid_values = [v for v in self._values if not np.isnan(v)]
        if not valid_values:
            return QRectF(0, 0, 1, 1)
            
        min_y = min(valid_values)
        max_y = max(valid_values)
        
        return QRectF(
            min(self._x_data) if self._x_data else 0,
            min_y,
            len(self._x_data),
            max_y - min_y
        )
        
    def get_name(self) -> str:
        """获取指标名称"""
        return self._config.name
    
    def set_visible(self, visible: bool) -> None:
        """设置可见性"""
        self._config.visible = visible
        self.update()


class MAItem(IndicatorItem):
    """
    移动平均线图形项
    
    支持SMA和EMA
    """
    
    # 预定义的MA颜色
    MA_COLORS = {
        5: QColor(255, 255, 0),      # 黄色
        10: QColor(255, 0, 255),     # 品红
        20: QColor(0, 255, 255),     # 青色
        30: QColor(255, 165, 0),     # 橙色
        60: QColor(0, 255, 0),       # 绿色
        120: QColor(128, 128, 255),  # 浅蓝
        250: QColor(255, 128, 128),  # 浅红
    }
    
    def __init__(self, 
                 period: int = 20, 
                 ma_type: str = 'sma',
                 color: Optional[QColor] = None):
        """
        初始化移动平均线
        
        Args:
            period: 周期
            ma_type: 类型 ('sma' 或 'ema')
            color: 自定义颜色（可选）
        """
        # 选择颜色
        if color is None:
            color = self.MA_COLORS.get(period, QColor(255, 255, 255))
            
        config = IndicatorConfig(
            name=f"{ma_type.upper()}{period}",
            color=color,
            width=1
        )
        
        super().__init__(config)
        
        self._period = period
        self._ma_type = ma_type.lower()
        
    def calculate(self, closes: List[float]) -> List[float]:
        """
        计算移动平均线
        
        Args:
            closes: 收盘价列表
            
        Returns:
            移动平均线值列表
        """
        if len(closes) < self._period:
            return [np.nan] * len(closes)
            
        closes_array = np.array(closes, dtype=float)
        
        if self._ma_type == 'sma':
            return self._calculate_sma(closes_array)
        elif self._ma_type == 'ema':
            return self._calculate_ema(closes_array)
        else:
            return [np.nan] * len(closes)
            
    def _calculate_sma(self, closes: np.ndarray) -> List[float]:
        """计算简单移动平均"""
        result = np.full(len(closes), np.nan)
        
        for i in range(self._period - 1, len(closes)):
            result[i] = np.mean(closes[i - self._period + 1:i + 1])
            
        return result.tolist()
        
    def _calculate_ema(self, closes: np.ndarray) -> List[float]:
        """计算指数移动平均"""
        result = np.full(len(closes), np.nan)
        
        # 第一个EMA使用SMA初始化
        if len(closes) >= self._period:
            result[self._period - 1] = np.mean(closes[:self._period])
            
            multiplier = 2 / (self._period + 1)
            for i in range(self._period, len(closes)):
                result[i] = (closes[i] - result[i - 1]) * multiplier + result[i - 1]
                
        return result.tolist()
        
    def update_from_candles(self, candles: List[CandleData]) -> None:
        """
        从K线数据更新
        
        Args:
            candles: K线数据列表
        """
        closes = [c.close for c in candles]
        x_data = [c.index for c in candles]
        values = self.calculate(closes)
        self.set_data(x_data, values)


class MACDItem:
    """
    MACD指标组
    
    包含MACD线、信号线和柱状图
    """
    
    def __init__(self,
                 fast_period: int = 12,
                 slow_period: int = 26,
                 signal_period: int = 9):
        """
        初始化MACD
        
        Args:
            fast_period: 快线周期
            slow_period: 慢线周期
            signal_period: 信号线周期
        """
        self._fast_period = fast_period
        self._slow_period = slow_period
        self._signal_period = signal_period
        
        # 创建三个图形项
        self.macd_line = IndicatorItem(IndicatorConfig(
            name="MACD",
            color=QColor(255, 255, 255),
            width=1
        ))
        
        self.signal_line = IndicatorItem(IndicatorConfig(
            name="Signal",
            color=QColor(255, 255, 0),
            width=1
        ))
        
        # 柱状图使用自定义绘制
        self._hist_data: List[Tuple[int, float]] = []
        
    def calculate(self, closes: List[float]) -> Tuple[List[float], List[float], List[float]]:
        """
        计算MACD
        
        Args:
            closes: 收盘价列表
            
        Returns:
            (MACD线, 信号线, 柱状图)
        """
        closes_array = np.array(closes, dtype=float)
        n = len(closes)
        
        # 计算快慢EMA
        fast_ema = self._ema(closes_array, self._fast_period)
        slow_ema = self._ema(closes_array, self._slow_period)
        
        # MACD线 = 快EMA - 慢EMA
        macd = fast_ema - slow_ema
        
        # 信号线 = MACD的EMA
        signal = self._ema(macd, self._signal_period)
        
        # 柱状图 = MACD - 信号线
        hist = macd - signal
        
        return macd.tolist(), signal.tolist(), hist.tolist()
        
    def _ema(self, data: np.ndarray, period: int) -> np.ndarray:
        """计算EMA"""
        result = np.full(len(data), np.nan)
        
        if len(data) >= period:
            result[period - 1] = np.mean(data[:period])
            multiplier = 2 / (period + 1)
            
            for i in range(period, len(data)):
                if not np.isnan(result[i - 1]) and not np.isnan(data[i]):
                    result[i] = (data[i] - result[i - 1]) * multiplier + result[i - 1]
                    
        return result
        
    def update_from_candles(self, candles: List[CandleData]) -> None:
        """
        从K线数据更新
        
        Args:
            candles: K线数据列表
        """
        closes = [c.close for c in candles]
        x_data = [c.index for c in candles]
        
        macd, signal, hist = self.calculate(closes)
        
        self.macd_line.set_data(x_data, macd)
        self.signal_line.set_data(x_data, signal)
        self._hist_data = list(zip(x_data, hist))
        
    def get_items(self) -> List[pg.GraphicsObject]:
        """获取所有图形项"""
        return [self.macd_line, self.signal_line]


class MACDHistItem(pg.GraphicsObject):
    """
    MACD柱状图图形项
    
    红绿柱表示MACD与信号线的差值
    """
    
    def __init__(self):
        super().__init__()
        
        self._data: List[Tuple[int, float]] = []
        self._bar_width = 0.6
        
        self.rise_color = QColor(255, 75, 75, 200)
        self.fall_color = QColor(0, 230, 118, 200)
        
    def set_data(self, data: List[Tuple[int, float]]) -> None:
        """设置数据 (index, value)"""
        self._data = data
        self.update()
        
    def paint(self, painter: QPainter, option, widget) -> None:
        """绘制柱状图"""
        if not self._data:
            return
            
        half_width = self._bar_width / 2
        
        for x, value in self._data:
            if np.isnan(value):
                continue
                
            color = self.rise_color if value >= 0 else self.fall_color
            painter.setPen(QPen(color))
            painter.setBrush(color)
            
            rect = QRectF(
                x - half_width,
                0,
                self._bar_width,
                value
            )
            painter.drawRect(rect)
    
    def boundingRect(self) -> QRectF:
        """返回边界矩形"""
        if not self._data:
            return QRectF(0, 0, 1, 1)
            
        values = [v for _, v in self._data if not np.isnan(v)]
        if not values:
            return QRectF(0, 0, 1, 1)
            
        x_data = [x for x, _ in self._data]
        
        return QRectF(
            min(x_data),
            min(values),
            len(x_data),
            max(values) - min(values)
        )


class BollingerBandsItem:
    """
    布林带指标组
    
    包含上轨、中轨（MA）和下轨
    """
    
    def __init__(self, period: int = 20, std_dev: float = 2.0):
        """
        初始化布林带
        
        Args:
            period: 周期
            std_dev: 标准差倍数
        """
        self._period = period
        self._std_dev = std_dev
        
        # 创建三条线
        self.upper_band = IndicatorItem(IndicatorConfig(
            name="BB_Upper",
            color=QColor(128, 128, 255, 150),
            width=1,
            style=Qt.PenStyle.DashLine
        ))
        
        self.middle_band = IndicatorItem(IndicatorConfig(
            name="BB_Middle",
            color=QColor(255, 255, 255),
            width=1
        ))
        
        self.lower_band = IndicatorItem(IndicatorConfig(
            name="BB_Lower",
            color=QColor(128, 128, 255, 150),
            width=1,
            style=Qt.PenStyle.DashLine
        ))
        
    def calculate(self, closes: List[float]) -> Tuple[List[float], List[float], List[float]]:
        """
        计算布林带
        
        Args:
            closes: 收盘价列表
            
        Returns:
            (上轨, 中轨, 下轨)
        """
        closes_array = np.array(closes, dtype=float)
        n = len(closes)
        
        upper = np.full(n, np.nan)
        middle = np.full(n, np.nan)
        lower = np.full(n, np.nan)
        
        for i in range(self._period - 1, n):
            window = closes_array[i - self._period + 1:i + 1]
            ma = np.mean(window)
            std = np.std(window)
            
            middle[i] = ma
            upper[i] = ma + self._std_dev * std
            lower[i] = ma - self._std_dev * std
            
        return upper.tolist(), middle.tolist(), lower.tolist()
        
    def update_from_candles(self, candles: List[CandleData]) -> None:
        """从K线数据更新"""
        closes = [c.close for c in candles]
        x_data = [c.index for c in candles]
        
        upper, middle, lower = self.calculate(closes)
        
        self.upper_band.set_data(x_data, upper)
        self.middle_band.set_data(x_data, middle)
        self.lower_band.set_data(x_data, lower)
        
    def get_items(self) -> List[pg.GraphicsObject]:
        """获取所有图形项"""
        return [self.upper_band, self.middle_band, self.lower_band]


class RSIItem:
    """
    RSI（相对强弱指数）指标
    
    显示RSI曲线及超买/超卖区域
    """
    
    def __init__(self, period: int = 14, overbought: float = 70, oversold: float = 30):
        """
        初始化RSI指标
        
        Args:
            period: RSI周期
            overbought: 超买线
            oversold: 超卖线
        """
        self._period = period
        self._overbought = overbought
        self._oversold = oversold
        
        # RSI曲线
        self.rsi_line = IndicatorItem(IndicatorConfig(
            name=f"RSI{period}",
            color=QColor(255, 215, 0),  # 金色
            width=1
        ))
        
        # 数据缓存
        self._rsi_values: List[float] = []
        self._x_data: List[int] = []
        
    def calculate(self, closes: List[float]) -> List[float]:
        """
        计算RSI
        
        Args:
            closes: 收盘价列表
            
        Returns:
            RSI值列表 (0-100)
        """
        n = len(closes)
        if n < self._period + 1:
            return [np.nan] * n
            
        closes_array = np.array(closes, dtype=float)
        
        # 计算价格变化
        delta = np.diff(closes_array)
        
        # 分离涨跌
        gains = np.where(delta > 0, delta, 0)
        losses = np.where(delta < 0, -delta, 0)
        
        rsi = np.full(n, np.nan)
        
        # 第一个RSI值使用简单平均
        avg_gain = np.mean(gains[:self._period])
        avg_loss = np.mean(losses[:self._period])
        
        if avg_loss != 0:
            rs = avg_gain / avg_loss
            rsi[self._period] = 100 - (100 / (1 + rs))
        else:
            rsi[self._period] = 100
            
        # 后续使用平滑平均
        for i in range(self._period + 1, n):
            avg_gain = (avg_gain * (self._period - 1) + gains[i - 1]) / self._period
            avg_loss = (avg_loss * (self._period - 1) + losses[i - 1]) / self._period
            
            if avg_loss != 0:
                rs = avg_gain / avg_loss
                rsi[i] = 100 - (100 / (1 + rs))
            else:
                rsi[i] = 100
                
        return rsi.tolist()
        
    def update_from_candles(self, candles: List[CandleData]) -> None:
        """从K线数据更新"""
        closes = [c.close for c in candles]
        self._x_data = [c.index for c in candles]
        
        self._rsi_values = self.calculate(closes)
        self.rsi_line.set_data(self._x_data, self._rsi_values)
        
    def get_items(self) -> List[pg.GraphicsObject]:
        """获取图形项"""
        return [self.rsi_line]
        
    def get_level_lines(self) -> List[Tuple[float, QColor, str]]:
        """获取水平参考线 (值, 颜色, 标签)"""
        return [
            (self._overbought, QColor(255, 75, 75, 100), f"超买({self._overbought})"),
            (50, QColor(255, 255, 255, 50), "50"),
            (self._oversold, QColor(0, 230, 118, 100), f"超卖({self._oversold})")
        ]
        
    def get_range(self) -> Tuple[float, float]:
        """获取Y轴范围"""
        return (0, 100)


class KDJItem:
    """
    KDJ（随机指标）
    
    显示K线、D线和J线
    """
    
    def __init__(self, n: int = 9, m1: int = 3, m2: int = 3):
        """
        初始化KDJ
        
        Args:
            n: RSV周期
            m1: K平滑周期
            m2: D平滑周期
        """
        self._n = n
        self._m1 = m1
        self._m2 = m2
        
        # K、D、J三条线
        self.k_line = IndicatorItem(IndicatorConfig(
            name="K",
            color=QColor(255, 255, 255),  # 白色
            width=1
        ))
        
        self.d_line = IndicatorItem(IndicatorConfig(
            name="D",
            color=QColor(255, 255, 0),  # 黄色
            width=1
        ))
        
        self.j_line = IndicatorItem(IndicatorConfig(
            name="J",
            color=QColor(255, 0, 255),  # 品红
            width=1
        ))
        
        # 数据缓存
        self._k_values: List[float] = []
        self._d_values: List[float] = []
        self._j_values: List[float] = []
        self._x_data: List[int] = []
        
    def calculate(self, highs: List[float], lows: List[float], closes: List[float]) \
            -> Tuple[List[float], List[float], List[float]]:
        """
        计算KDJ
        
        Args:
            highs: 最高价列表
            lows: 最低价列表
            closes: 收盘价列表
            
        Returns:
            (K值, D值, J值) 列表
        """
        n = len(closes)
        if n < self._n:
            return [np.nan] * n, [np.nan] * n, [np.nan] * n
            
        highs_array = np.array(highs, dtype=float)
        lows_array = np.array(lows, dtype=float)
        closes_array = np.array(closes, dtype=float)
        
        k_values = np.full(n, np.nan)
        d_values = np.full(n, np.nan)
        j_values = np.full(n, np.nan)
        
        # 计算RSV
        for i in range(self._n - 1, n):
            highest = np.max(highs_array[i - self._n + 1:i + 1])
            lowest = np.min(lows_array[i - self._n + 1:i + 1])
            
            if highest != lowest:
                rsv = (closes_array[i] - lowest) / (highest - lowest) * 100
            else:
                rsv = 50
                
            # 计算K、D值 (使用SMA平滑)
            if i == self._n - 1:
                k_values[i] = rsv
                d_values[i] = rsv
            else:
                k_values[i] = (rsv + (self._m1 - 1) * k_values[i - 1]) / self._m1
                d_values[i] = (k_values[i] + (self._m2 - 1) * d_values[i - 1]) / self._m2
                
            # J = 3K - 2D
            j_values[i] = 3 * k_values[i] - 2 * d_values[i]
            
        return k_values.tolist(), d_values.tolist(), j_values.tolist()
        
    def update_from_candles(self, candles: List[CandleData]) -> None:
        """从K线数据更新"""
        highs = [c.high for c in candles]
        lows = [c.low for c in candles]
        closes = [c.close for c in candles]
        self._x_data = [c.index for c in candles]
        
        self._k_values, self._d_values, self._j_values = self.calculate(highs, lows, closes)
        
        self.k_line.set_data(self._x_data, self._k_values)
        self.d_line.set_data(self._x_data, self._d_values)
        self.j_line.set_data(self._x_data, self._j_values)
        
    def get_items(self) -> List[pg.GraphicsObject]:
        """获取所有图形项"""
        return [self.k_line, self.d_line, self.j_line]
        
    def get_level_lines(self) -> List[Tuple[float, QColor, str]]:
        """获取水平参考线"""
        return [
            (80, QColor(255, 75, 75, 100), "超买(80)"),
            (50, QColor(255, 255, 255, 50), "50"),
            (20, QColor(0, 230, 118, 100), "超卖(20)")
        ]
        
    def get_range(self) -> Tuple[float, float]:
        """获取Y轴范围"""
        return (0, 100)


class SubPlotWidget(pg.PlotWidget):
    """
    副图组件基类
    
    用于在主图下方显示技术指标（MACD、RSI、KDJ等）
    """
    
    def __init__(self, title: str = ""):
        """
        初始化副图
        
        Args:
            title: 副图标题
        """
        super().__init__()
        
        self._title = title
        self._indicator = None
        self._level_lines: List[pg.InfiniteLine] = []
        
        # 设置样式
        self.setBackground('#1a1a1a')
        self.showGrid(x=True, y=True, alpha=0.2)
        self.hideButtons()
        
        # 获取PlotItem
        self._plot = self.getPlotItem()
        
        # 添加标题标签
        self._title_label = pg.TextItem(title, color='#888888', anchor=(0, 0))
        self._title_label.setPos(5, 0)
        self._plot.addItem(self._title_label)
        
        # 隐藏X轴标签（与主图共享）
        self._plot.getAxis('bottom').setStyle(showValues=False)
        
    def set_indicator(self, indicator) -> None:
        """
        设置指标
        
        Args:
            indicator: 指标对象 (MACDItem, RSIItem, KDJItem等)
        """
        # 清除旧指标
        self.clear_indicator()
        
        self._indicator = indicator
        
        # 添加指标图形项
        for item in indicator.get_items():
            self._plot.addItem(item)
            
        # 如果是MACD，添加柱状图
        if isinstance(indicator, MACDItem):
            self._hist_item = MACDHistItem()
            self._plot.addItem(self._hist_item)
            
        # 添加水平参考线
        if hasattr(indicator, 'get_level_lines'):
            for value, color, label in indicator.get_level_lines():
                line = pg.InfiniteLine(
                    pos=value,
                    angle=0,
                    pen=pg.mkPen(color, width=1, style=Qt.PenStyle.DashLine)
                )
                self._plot.addItem(line)
                self._level_lines.append(line)
                
                # 添加标签
                text = pg.TextItem(label, color=color, anchor=(1, 0.5))
                text.setPos(0, value)
                self._plot.addItem(text)
                
    def clear_indicator(self) -> None:
        """清除当前指标"""
        if self._indicator:
            for item in self._indicator.get_items():
                self._plot.removeItem(item)
                
        # 清除柱状图
        if hasattr(self, '_hist_item'):
            self._plot.removeItem(self._hist_item)
            del self._hist_item
            
        # 清除参考线
        for line in self._level_lines:
            self._plot.removeItem(line)
        self._level_lines.clear()
        
        self._indicator = None
        
    def update_from_candles(self, candles: List[CandleData]) -> None:
        """更新数据"""
        if self._indicator:
            self._indicator.update_from_candles(candles)
            
            # 如果是MACD，更新柱状图
            if isinstance(self._indicator, MACDItem) and hasattr(self, '_hist_item'):
                self._hist_item.set_data(self._indicator._hist_data)
                
            # 调整Y轴范围
            self._auto_range_y()
            
    def _auto_range_y(self) -> None:
        """自动调整Y轴范围"""
        if self._indicator and hasattr(self._indicator, 'get_range'):
            y_min, y_max = self._indicator.get_range()
            margin = (y_max - y_min) * 0.1
            self._plot.setYRange(y_min - margin, y_max + margin, padding=0)
            
    def get_plot_item(self) -> pg.PlotItem:
        """获取PlotItem用于X轴联动"""
        return self._plot
        
    def set_title(self, title: str) -> None:
        """更新标题"""
        self._title = title
        self._title_label.setText(title)
