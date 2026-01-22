"""
成交量图组件

显示K线对应的成交量柱状图
"""

from typing import List, Optional, Tuple
import numpy as np

import pyqtgraph as pg
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPicture, QColor, QPen, QBrush

from .candlestick import CandleData


class VolumeItem(pg.GraphicsObject):
    """
    成交量柱状图图形项
    
    与蜡烛图联动，显示每根K线对应的成交量
    """
    
    # 颜色配置
    RISE_COLOR = QColor(255, 75, 75, 180)    # 上涨颜色（半透明红色）
    FALL_COLOR = QColor(0, 230, 118, 180)    # 下跌颜色（半透明绿色）
    FLAT_COLOR = QColor(128, 128, 128, 180)  # 平盘颜色（半透明灰色）
    
    def __init__(self, use_cn_color: bool = True):
        """
        初始化成交量图
        
        Args:
            use_cn_color: 是否使用中国市场颜色规则
        """
        super().__init__()
        
        self.use_cn_color = use_cn_color
        self._data: List[CandleData] = []
        self._picture: Optional[QPicture] = None
        self._bounding_rect: Optional[QRectF] = None
        
        # 柱状图宽度
        self._bar_width = 0.7
        
        # 设置颜色
        if use_cn_color:
            self.rise_color = self.RISE_COLOR
            self.fall_color = self.FALL_COLOR
        else:
            self.rise_color = self.FALL_COLOR
            self.fall_color = self.RISE_COLOR
            
    def set_data(self, data: List[CandleData]) -> None:
        """
        设置数据
        
        Args:
            data: K线数据列表（与蜡烛图共用）
        """
        self._data = data
        self._picture = None
        self._bounding_rect = None
        self.update()
        
    def get_volume_range(self) -> Tuple[float, float]:
        """获取成交量范围"""
        if not self._data:
            return 0, 1
        
        volumes = [d.volume for d in self._data]
        return 0, max(volumes) if volumes else 1
    
    def _generate_picture(self) -> None:
        """生成预渲染的图片"""
        self._picture = QPicture()
        painter = QPainter(self._picture)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        half_width = self._bar_width / 2
        
        for candle in self._data:
            # 确定涨跌颜色
            if candle.close > candle.open:
                color = self.rise_color
            elif candle.close < candle.open:
                color = self.fall_color
            else:
                color = self.FLAT_COLOR
            
            # 设置画笔和画刷
            pen = QPen(color.darker(120))
            pen.setWidth(1)
            painter.setPen(pen)
            painter.setBrush(QBrush(color))
            
            # 画成交量柱
            x = candle.index
            rect = QRectF(
                x - half_width,
                0,
                self._bar_width,
                candle.volume
            )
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
                _, max_vol = self.get_volume_range()
                margin = max_vol * 0.05 if max_vol > 0 else 1
                
                self._bounding_rect = QRectF(
                    -0.5,
                    0,
                    len(self._data),
                    max_vol + margin
                )
        
        return self._bounding_rect
    
    def set_bar_width(self, width: float) -> None:
        """
        设置柱状图宽度
        
        Args:
            width: 宽度（0-1之间）
        """
        self._bar_width = max(0.1, min(0.95, width))
        self._picture = None
        self.update()


class VolumePlot(pg.PlotItem):
    """
    成交量图的 PlotItem
    
    提供成交量显示和格式化
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # 创建成交量图项
        self.volume_item = VolumeItem()
        self.addItem(self.volume_item)
        
        # 配置坐标轴
        self.setLabel('left', '成交量')
        self.showGrid(x=True, y=True, alpha=0.2)
        
        # 设置Y轴从0开始
        self.setYRange(0, 1)
        
        # 禁用默认右键菜单
        self.setMenuEnabled(False)
        
        # 设置自定义的Y轴刻度格式
        self.getAxis('left').setTickSpacing(major=1e8, minor=5e7)
        
    def set_data(self, data: List[CandleData]) -> None:
        """设置数据"""
        self.volume_item.set_data(data)
        
        # 自动调整Y轴范围
        if data:
            _, max_vol = self.volume_item.get_volume_range()
            self.setYRange(0, max_vol * 1.1)
            
    def format_volume(self, value: float) -> str:
        """
        格式化成交量显示
        
        Args:
            value: 成交量数值
            
        Returns:
            格式化后的字符串
        """
        if value >= 1e8:
            return f"{value / 1e8:.2f}亿"
        elif value >= 1e4:
            return f"{value / 1e4:.2f}万"
        else:
            return f"{value:.0f}"
