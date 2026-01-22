"""
蜡烛图组件

使用 PyQtGraph 实现专业的蜡烛图渲染
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass
import numpy as np

import pyqtgraph as pg
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPicture, QColor, QPen, QBrush
from PyQt6.QtWidgets import QGraphicsItem


@dataclass
class CandleData:
    """单根K线数据"""
    index: int          # K线索引
    open: float         # 开盘价
    high: float         # 最高价
    low: float          # 最低价
    close: float        # 收盘价
    volume: float       # 成交量
    datetime: str       # 时间字符串


class CandlestickItem(pg.GraphicsObject):
    """
    蜡烛图图形项
    
    使用 QPicture 预渲染所有K线，提高性能
    """
    
    # 颜色配置
    RISE_COLOR = QColor(255, 75, 75)      # 上涨颜色（红色）
    FALL_COLOR = QColor(84, 252, 252)     # 下跌颜色（青色）
    FLAT_COLOR = QColor(255, 255, 255)    # 平盘颜色（白色）
    
    # 中国市场使用红涨绿跌
    RISE_COLOR_CN = QColor(255, 75, 75)   # 红色上涨
    FALL_COLOR_CN = QColor(0, 230, 118)   # 绿色下跌
    
    def __init__(self, use_cn_color: bool = True):
        """
        初始化蜡烛图
        
        Args:
            use_cn_color: 是否使用中国市场颜色规则（红涨绿跌）
        """
        super().__init__()
        
        self.use_cn_color = use_cn_color
        self._data: List[CandleData] = []
        self._picture: Optional[QPicture] = None
        self._bounding_rect: Optional[QRectF] = None
        
        # 蜡烛宽度（相对于索引单位）
        self._candle_width = 0.7
        
        # 设置颜色
        if use_cn_color:
            self.rise_color = self.RISE_COLOR_CN
            self.fall_color = self.FALL_COLOR_CN
        else:
            self.rise_color = self.RISE_COLOR
            self.fall_color = self.FALL_COLOR
        
    def set_data(self, data: List[CandleData]) -> None:
        """
        设置K线数据
        
        Args:
            data: K线数据列表
        """
        self._data = data
        self._picture = None  # 重置缓存
        self._bounding_rect = None
        self.update()
        
    def get_data(self) -> List[CandleData]:
        """获取K线数据"""
        return self._data
    
    def get_price_range(self) -> Tuple[float, float]:
        """获取价格范围"""
        if not self._data:
            return 0, 1
        
        lows = [d.low for d in self._data]
        highs = [d.high for d in self._data]
        return min(lows), max(highs)
    
    def _generate_picture(self) -> None:
        """生成预渲染的图片"""
        self._picture = QPicture()
        painter = QPainter(self._picture)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        half_width = self._candle_width / 2
        
        for candle in self._data:
            # 确定涨跌颜色
            if candle.close > candle.open:
                color = self.rise_color
                fill = True
            elif candle.close < candle.open:
                color = self.fall_color
                fill = False  # 下跌空心（中国市场通常是实心，这里用空心区分）
            else:
                color = self.FLAT_COLOR
                fill = False
            
            # 设置画笔
            pen = QPen(color)
            pen.setWidth(1)
            painter.setPen(pen)
            
            # 画上下影线
            x = candle.index
            painter.drawLine(
                pg.Point(x, candle.low),
                pg.Point(x, candle.high)
            )
            
            # 画蜡烛实体
            body_top = max(candle.open, candle.close)
            body_bottom = min(candle.open, candle.close)
            body_height = body_top - body_bottom
            
            if body_height < 0.001:  # 开盘价等于收盘价时画横线
                painter.drawLine(
                    pg.Point(x - half_width, candle.open),
                    pg.Point(x + half_width, candle.open)
                )
            else:
                rect = QRectF(
                    x - half_width,
                    body_bottom,
                    self._candle_width,
                    body_height
                )
                
                if fill:
                    painter.setBrush(QBrush(color))
                else:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    
                painter.drawRect(rect)
        
        painter.end()
        
    def paint(self, painter: QPainter, option, widget) -> None:
        """重写绘制方法"""
        if self._picture is None:
            self._generate_picture()
        
        if self._picture:
            self._picture.play(painter)
    
    def boundingRect(self) -> QRectF:
        """返回边界矩形"""
        if self._bounding_rect is None:
            if not self._data:
                self._bounding_rect = QRectF(0, 0, 1, 1)
            else:
                min_price, max_price = self.get_price_range()
                price_range = max_price - min_price
                # 添加一些边距
                margin = price_range * 0.05 if price_range > 0 else 1
                
                self._bounding_rect = QRectF(
                    -0.5,  # 左边界
                    min_price - margin,  # 下边界
                    len(self._data),  # 宽度
                    price_range + 2 * margin  # 高度
                )
        
        return self._bounding_rect
    
    def set_candle_width(self, width: float) -> None:
        """
        设置蜡烛宽度
        
        Args:
            width: 宽度（0-1之间）
        """
        self._candle_width = max(0.1, min(0.95, width))
        self._picture = None
        self.update()
        
    def set_colors(self, rise_color: QColor, fall_color: QColor) -> None:
        """
        设置涨跌颜色
        
        Args:
            rise_color: 上涨颜色
            fall_color: 下跌颜色
        """
        self.rise_color = rise_color
        self.fall_color = fall_color
        self._picture = None
        self.update()


class CandlestickPlot(pg.PlotItem):
    """
    蜡烛图绑定的 PlotItem
    
    提供专门针对K线优化的坐标轴和交互
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # 创建蜡烛图项
        self.candlestick = CandlestickItem()
        self.addItem(self.candlestick)
        
        # 配置坐标轴
        self.setLabel('left', '价格')
        self.showGrid(x=True, y=True, alpha=0.3)
        
        # 禁用默认右键菜单中的某些选项
        self.setMenuEnabled(False)
        
        # 存储时间标签
        self._datetime_labels: List[str] = []
        
    def set_data(self, data: List[CandleData]) -> None:
        """设置K线数据"""
        self.candlestick.set_data(data)
        self._datetime_labels = [d.datetime for d in data]
        
        # 自动调整视图范围
        if data:
            self.autoRange()
            
    def set_x_range(self, start: int, end: int) -> None:
        """设置X轴范围"""
        self.setXRange(start, end, padding=0.02)
        
    def set_y_range(self, low: float, high: float) -> None:
        """设置Y轴范围"""
        self.setYRange(low, high, padding=0.05)
