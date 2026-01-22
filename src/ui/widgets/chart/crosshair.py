"""
十字光标组件

提供专业的K线图表交互功能：
- 跟随鼠标的十字线
- 数据提示框
- 坐标值显示
"""

from typing import List, Optional, Callable, Dict, Any
from datetime import datetime

import pyqtgraph as pg
from PyQt6.QtCore import Qt, QPointF, pyqtSignal, QRectF
from PyQt6.QtGui import QPen, QColor, QFont, QPainter
from PyQt6.QtWidgets import QGraphicsItem, QLabel, QWidget, QVBoxLayout

from .candlestick import CandleData


class CrosshairItem(pg.GraphicsObject):
    """
    十字光标图形项
    
    显示跟随鼠标的水平和垂直线
    """
    
    # 信号：当光标移动时发出
    cursor_moved = pyqtSignal(int, float)  # (index, price)
    
    def __init__(self, 
                 color: QColor = QColor(255, 255, 255, 180),
                 width: int = 1,
                 style: Qt.PenStyle = Qt.PenStyle.DashLine):
        """
        初始化十字光标
        
        Args:
            color: 光标颜色
            width: 线宽
            style: 线型
        """
        super().__init__()
        
        # 设置画笔
        self._pen = QPen(color)
        self._pen.setWidth(width)
        self._pen.setStyle(style)
        
        # 当前位置
        self._pos: Optional[QPointF] = None
        self._visible = True
        
        # 视图范围
        self._view_rect = QRectF(0, 0, 100, 100)
        
        # K线数据引用
        self._data: List[CandleData] = []
        
        # 设置接收悬停事件
        self.setAcceptHoverEvents(True)
        
    def set_data(self, data: List[CandleData]) -> None:
        """设置K线数据引用"""
        self._data = data
        
    def set_view_rect(self, rect: QRectF) -> None:
        """设置视图矩形"""
        self._view_rect = rect
        self.update()
        
    def set_position(self, pos: QPointF) -> None:
        """
        设置光标位置
        
        Args:
            pos: 场景坐标位置
        """
        self._pos = pos
        self.update()
        
    def hide_cursor(self) -> None:
        """隐藏光标"""
        self._pos = None
        self.update()
        
    def show_cursor(self) -> None:
        """显示光标"""
        self._visible = True
        self.update()
        
    def set_visible(self, visible: bool) -> None:
        """设置可见性"""
        self._visible = visible
        self.update()
    
    def paint(self, painter: QPainter, option, widget) -> None:
        """绘制十字光标"""
        if not self._visible or self._pos is None:
            return
            
        painter.setPen(self._pen)
        
        x = self._pos.x()
        y = self._pos.y()
        
        # 画垂直线
        painter.drawLine(
            QPointF(x, self._view_rect.top()),
            QPointF(x, self._view_rect.bottom())
        )
        
        # 画水平线
        painter.drawLine(
            QPointF(self._view_rect.left(), y),
            QPointF(self._view_rect.right(), y)
        )
    
    def boundingRect(self) -> QRectF:
        """返回边界矩形"""
        return self._view_rect
    
    def get_current_data(self) -> Optional[CandleData]:
        """
        获取当前光标位置的K线数据
        
        Returns:
            当前K线数据，如果无效则返回None
        """
        if self._pos is None or not self._data:
            return None
            
        index = int(round(self._pos.x()))
        if 0 <= index < len(self._data):
            return self._data[index]
        return None


class InfoPanel(QWidget):
    """
    数据信息面板
    
    显示当前光标位置的OHLCV数据
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        
        self._setup_ui()
        
    def _setup_ui(self) -> None:
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(2)
        
        # 设置样式
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(30, 30, 30, 220);
                border: 1px solid #555;
                border-radius: 5px;
            }
            QLabel {
                color: white;
                font-size: 11px;
                font-family: Consolas, Monaco, monospace;
                background: transparent;
                border: none;
            }
        """)
        
        # 创建标签
        self._labels: Dict[str, QLabel] = {}
        
        fields = [
            ('datetime', '时间'),
            ('open', '开盘'),
            ('high', '最高'),
            ('low', '最低'),
            ('close', '收盘'),
            ('volume', '成交量'),
            ('change', '涨跌'),
        ]
        
        for key, name in fields:
            label = QLabel(f"{name}: --")
            label.setMinimumWidth(120)
            layout.addWidget(label)
            self._labels[key] = label
            
        self.setFixedWidth(140)
        
    def update_data(self, data: Optional[CandleData], prev_close: Optional[float] = None) -> None:
        """
        更新显示数据
        
        Args:
            data: K线数据
            prev_close: 前一日收盘价（用于计算涨跌幅）
        """
        if data is None:
            for label in self._labels.values():
                label.setText(label.text().split(':')[0] + ": --")
            return
            
        # 更新各字段
        self._labels['datetime'].setText(f"时间: {data.datetime}")
        self._labels['open'].setText(f"开盘: {data.open:.2f}")
        self._labels['high'].setText(f"最高: {data.high:.2f}")
        self._labels['low'].setText(f"最低: {data.low:.2f}")
        self._labels['close'].setText(f"收盘: {data.close:.2f}")
        
        # 格式化成交量
        vol = data.volume
        if vol >= 1e8:
            vol_str = f"{vol / 1e8:.2f}亿"
        elif vol >= 1e4:
            vol_str = f"{vol / 1e4:.2f}万"
        else:
            vol_str = f"{vol:.0f}"
        self._labels['volume'].setText(f"成交量: {vol_str}")
        
        # 计算涨跌幅
        if prev_close and prev_close > 0:
            change = (data.close - prev_close) / prev_close * 100
            color = "#ff4b4b" if change >= 0 else "#00e676"
            sign = "+" if change >= 0 else ""
            self._labels['change'].setText(f"涨跌: {sign}{change:.2f}%")
            self._labels['change'].setStyleSheet(f"color: {color}; background: transparent; border: none;")
        else:
            # 使用开盘价计算当日涨跌
            if data.open > 0:
                change = (data.close - data.open) / data.open * 100
                color = "#ff4b4b" if change >= 0 else "#00e676"
                sign = "+" if change >= 0 else ""
                self._labels['change'].setText(f"涨跌: {sign}{change:.2f}%")
                self._labels['change'].setStyleSheet(f"color: {color}; background: transparent; border: none;")


class AxisLabel(pg.GraphicsObject):
    """
    坐标轴标签
    
    在坐标轴上显示当前光标对应的数值
    """
    
    def __init__(self, 
                 orientation: str = 'left',
                 bg_color: QColor = QColor(80, 80, 80),
                 text_color: QColor = QColor(255, 255, 255)):
        """
        初始化轴标签
        
        Args:
            orientation: 方向 ('left', 'right', 'bottom', 'top')
            bg_color: 背景颜色
            text_color: 文字颜色
        """
        super().__init__()
        
        self._orientation = orientation
        self._bg_color = bg_color
        self._text_color = text_color
        
        self._text = ""
        self._pos = QPointF(0, 0)
        self._visible = False
        
        # 标签尺寸
        self._width = 70
        self._height = 20
        
    def set_value(self, value: float, pos: float) -> None:
        """
        设置显示值
        
        Args:
            value: 数值
            pos: 在轴上的位置
        """
        self._text = f"{value:.2f}"
        
        if self._orientation in ('left', 'right'):
            self._pos = QPointF(0, pos)
        else:
            self._pos = QPointF(pos, 0)
            
        self._visible = True
        self.update()
        
    def hide_label(self) -> None:
        """隐藏标签"""
        self._visible = False
        self.update()
        
    def paint(self, painter: QPainter, option, widget) -> None:
        """绘制标签"""
        if not self._visible:
            return
            
        # 背景矩形
        rect = QRectF(
            self._pos.x() - self._width / 2,
            self._pos.y() - self._height / 2,
            self._width,
            self._height
        )
        
        painter.fillRect(rect, self._bg_color)
        painter.setPen(QPen(self._text_color))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._text)
    
    def boundingRect(self) -> QRectF:
        """返回边界矩形"""
        return QRectF(
            self._pos.x() - self._width / 2,
            self._pos.y() - self._height / 2,
            self._width,
            self._height
        )
