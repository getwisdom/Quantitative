"""
K线图表主组件

整合蜡烛图、成交量图、技术指标和交互功能的完整K线图表控件

使用示例:
    >>> from src.ui.widgets.chart import KLineChart
    >>> from src.core.data.models import BarData
    >>> 
    >>> chart = KLineChart()
    >>> chart.set_data(bars)  # 设置K线数据
    >>> chart.add_ma(5)       # 添加5日均线
    >>> chart.add_ma(20)      # 添加20日均线
    >>> chart.show()
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
from dataclasses import dataclass
import numpy as np

import pyqtgraph as pg
from PyQt6.QtCore import Qt, QPointF, pyqtSignal, QRectF
from PyQt6.QtGui import QColor, QFont, QMouseEvent, QWheelEvent
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QPushButton, QComboBox, QCheckBox,
    QGraphicsView, QFrame
)

from .candlestick import CandleData, CandlestickItem
from .volume import VolumeItem
from .crosshair import CrosshairItem, InfoPanel
from .indicator import (
    MAItem, MACDItem, BollingerBandsItem, IndicatorItem,
    RSIItem, KDJItem, MACDHistItem, SubPlotWidget
)


class DateTimeAxis(pg.AxisItem):
    """
    自定义时间轴
    
    将K线索引转换为日期时间显示
    """
    
    def __init__(self, orientation: str = 'bottom', **kwargs):
        super().__init__(orientation, **kwargs)
        
        self._datetime_labels: List[str] = []
        
    def set_datetime_labels(self, labels: List[str]) -> None:
        """设置日期时间标签"""
        self._datetime_labels = labels
        
    def tickStrings(self, values, scale, spacing):
        """重写刻度字符串生成"""
        strings = []
        
        for value in values:
            index = int(round(value))
            if 0 <= index < len(self._datetime_labels):
                # 简化显示格式
                label = self._datetime_labels[index]
                if len(label) > 10:
                    label = label[:10]  # 只显示日期部分
                strings.append(label)
            else:
                strings.append("")
                
        return strings


class KLineChart(QWidget):
    """
    专业K线图表控件
    
    功能特性：
    - 蜡烛图显示（红涨绿跌）
    - 成交量柱状图
    - 技术指标叠加（MA、MACD、布林带等）
    - 十字光标和数据提示
    - 平滑缩放和平移
    - 快捷键支持
    
    信号：
    - data_changed: 数据更新时发出
    - cursor_moved: 光标移动时发出 (index, data)
    """
    
    # 信号定义
    data_changed = pyqtSignal()
    cursor_moved = pyqtSignal(int, object)  # (index, CandleData)
    
    def __init__(self, parent: Optional[QWidget] = None):
        """
        初始化K线图表
        
        Args:
            parent: 父组件
        """
        super().__init__(parent)
        
        # 数据
        self._candle_data: List[CandleData] = []
        self._symbol: str = ""
        
        # 指标项
        self._ma_items: Dict[int, MAItem] = {}
        self._indicator_items: List[IndicatorItem] = []
        
        # 副图管理
        self._sub_plots: Dict[str, SubPlotWidget] = {}
        self._current_sub_indicator: str = ""
        
        # 初始化UI
        self._setup_ui()
        self._setup_interactions()
        
    def _setup_ui(self) -> None:
        """初始化UI布局"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 工具栏
        self._toolbar = self._create_toolbar()
        layout.addWidget(self._toolbar)
        
        # 图表区域使用分割器
        self._splitter = QSplitter(Qt.Orientation.Vertical)
        
        # 创建主K线图
        self._setup_main_chart()
        
        # 创建成交量图
        self._setup_volume_chart()
        
        # 设置分割比例（K线图:成交量图 = 3:1）
        self._splitter.setSizes([300, 100])
        
        layout.addWidget(self._splitter)
        
        # 信息面板（悬浮显示）
        self._info_panel = InfoPanel(self)
        self._info_panel.hide()
        
    def _create_toolbar(self) -> QWidget:
        """创建工具栏"""
        toolbar = QFrame()
        toolbar.setMaximumHeight(36)
        toolbar.setStyleSheet("""
            QFrame {
                background-color: #252525;
                border-bottom: 1px solid #444;
            }
            QPushButton {
                background-color: #333;
                color: white;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 4px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #444;
            }
            QPushButton:pressed {
                background-color: #555;
            }
            QPushButton:checked {
                background-color: #0066cc;
                border-color: #0088ff;
            }
            QComboBox {
                background-color: #333;
                color: white;
                border: 1px solid #555;
                border-radius: 3px;
                padding: 4px 8px;
                min-width: 80px;
            }
            QLabel {
                color: #aaa;
                padding: 0 10px;
            }
        """)
        
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(5)
        
        # 股票代码标签
        self._symbol_label = QLabel("--")
        self._symbol_label.setStyleSheet("color: white; font-weight: bold; font-size: 14px;")
        layout.addWidget(self._symbol_label)
        
        layout.addSpacing(20)
        
        # 均线选择按钮
        ma_periods = [5, 10, 20, 60]
        for period in ma_periods:
            btn = QPushButton(f"MA{period}")
            btn.setCheckable(True)
            btn.setChecked(period in [5, 20])  # 默认显示MA5和MA20
            btn.clicked.connect(lambda checked, p=period: self._toggle_ma(p, checked))
            layout.addWidget(btn)
            
        layout.addSpacing(10)
        
        # 更多指标
        self._indicator_combo = QComboBox()
        self._indicator_combo.addItems(["指标", "MACD", "RSI", "KDJ", "布林带"])
        self._indicator_combo.currentTextChanged.connect(self._on_indicator_changed)
        layout.addWidget(self._indicator_combo)
        
        layout.addStretch()
        
        # 缩放按钮
        zoom_in_btn = QPushButton("+")
        zoom_in_btn.setMaximumWidth(30)
        zoom_in_btn.clicked.connect(self._zoom_in)
        layout.addWidget(zoom_in_btn)
        
        zoom_out_btn = QPushButton("-")
        zoom_out_btn.setMaximumWidth(30)
        zoom_out_btn.clicked.connect(self._zoom_out)
        layout.addWidget(zoom_out_btn)
        
        reset_btn = QPushButton("重置")
        reset_btn.clicked.connect(self._reset_view)
        layout.addWidget(reset_btn)
        
        return toolbar
        
    def _setup_main_chart(self) -> None:
        """创建主K线图"""
        # 创建自定义时间轴
        self._time_axis = DateTimeAxis(orientation='bottom')
        
        # 创建PlotWidget
        self._main_plot_widget = pg.PlotWidget(
            axisItems={'bottom': self._time_axis}
        )
        self._main_plot_widget.setBackground('#1e1e1e')
        
        # 获取PlotItem
        self._main_plot = self._main_plot_widget.getPlotItem()
        self._main_plot.showGrid(x=True, y=True, alpha=0.3)
        self._main_plot.setLabel('left', '价格')
        
        # 禁用默认的自动范围按钮
        self._main_plot.hideButtons()
        
        # 创建蜡烛图项
        self._candlestick = CandlestickItem()
        self._main_plot.addItem(self._candlestick)
        
        # 创建十字光标
        self._crosshair = CrosshairItem()
        self._main_plot.addItem(self._crosshair)
        
        # 添加默认的均线
        self.add_ma(5)
        self.add_ma(20)
        
        self._splitter.addWidget(self._main_plot_widget)
        
    def _setup_volume_chart(self) -> None:
        """创建成交量图"""
        # 创建PlotWidget
        self._volume_plot_widget = pg.PlotWidget()
        self._volume_plot_widget.setBackground('#1e1e1e')
        
        # 获取PlotItem
        self._volume_plot = self._volume_plot_widget.getPlotItem()
        self._volume_plot.showGrid(x=True, y=True, alpha=0.2)
        self._volume_plot.setLabel('left', '成交量')
        
        # 隐藏X轴标签（与主图共享）
        self._volume_plot.getAxis('bottom').setStyle(showValues=False)
        
        # 禁用默认按钮
        self._volume_plot.hideButtons()
        
        # 创建成交量项
        self._volume = VolumeItem()
        self._volume_plot.addItem(self._volume)
        
        # 链接X轴
        self._volume_plot.setXLink(self._main_plot)
        
        self._splitter.addWidget(self._volume_plot_widget)
        
    def _setup_interactions(self) -> None:
        """设置交互事件"""
        # 鼠标移动事件
        self._main_plot_widget.scene().sigMouseMoved.connect(self._on_mouse_moved)
        
        # 鼠标进入/离开事件
        self._main_plot_widget.enterEvent = self._on_enter
        self._main_plot_widget.leaveEvent = self._on_leave
        
    def set_data(self, bars: List[Any], symbol: str = "") -> None:
        """
        设置K线数据
        
        Args:
            bars: K线数据列表（BarData或类似对象）
            symbol: 股票代码
        """
        self._symbol = symbol
        self._symbol_label.setText(symbol if symbol else "--")
        
        # 转换为CandleData
        self._candle_data = []
        for i, bar in enumerate(bars):
            # 支持BarData和dict类型
            if hasattr(bar, 'open'):
                candle = CandleData(
                    index=i,
                    open=bar.open,
                    high=bar.high,
                    low=bar.low,
                    close=bar.close,
                    volume=getattr(bar, 'volume', 0),
                    datetime=str(getattr(bar, 'datetime', ''))[:10]
                )
            elif isinstance(bar, dict):
                candle = CandleData(
                    index=i,
                    open=bar.get('open', 0),
                    high=bar.get('high', 0),
                    low=bar.get('low', 0),
                    close=bar.get('close', 0),
                    volume=bar.get('volume', 0),
                    datetime=str(bar.get('datetime', ''))[:10]
                )
            else:
                continue
                
            self._candle_data.append(candle)
        
        # 更新图形项
        self._candlestick.set_data(self._candle_data)
        self._volume.set_data(self._candle_data)
        self._crosshair.set_data(self._candle_data)
        
        # 更新时间轴
        labels = [c.datetime for c in self._candle_data]
        self._time_axis.set_datetime_labels(labels)
        
        # 更新均线
        for ma_item in self._ma_items.values():
            ma_item.update_from_candles(self._candle_data)
            
        # 自动调整视图
        self._auto_range()
        
        # 发出信号
        self.data_changed.emit()
        
    def add_ma(self, period: int, ma_type: str = 'sma') -> None:
        """
        添加移动平均线
        
        Args:
            period: 周期
            ma_type: 类型 ('sma' 或 'ema')
        """
        if period in self._ma_items:
            return
            
        ma_item = MAItem(period, ma_type)
        
        if self._candle_data:
            ma_item.update_from_candles(self._candle_data)
            
        self._ma_items[period] = ma_item
        self._main_plot.addItem(ma_item)
        
    def remove_ma(self, period: int) -> None:
        """
        移除移动平均线
        
        Args:
            period: 周期
        """
        if period in self._ma_items:
            ma_item = self._ma_items.pop(period)
            self._main_plot.removeItem(ma_item)
            
    def _toggle_ma(self, period: int, show: bool) -> None:
        """切换均线显示"""
        if show:
            self.add_ma(period)
        else:
            self.remove_ma(period)
            
    def _on_indicator_changed(self, text: str) -> None:
        """指标选择变化"""
        if text == "指标":
            # 移除当前副图
            self._remove_sub_plot()
            return
            
        # 切换副图指标
        if text == "MACD":
            self._show_macd_subplot()
        elif text == "RSI":
            self._show_rsi_subplot()
        elif text == "KDJ":
            self._show_kdj_subplot()
        elif text == "布林带":
            self._show_bollinger_on_main()
            self._indicator_combo.setCurrentText("指标")
            
    def _show_macd_subplot(self) -> None:
        """显示MACD副图"""
        # 移除旧副图
        self._remove_sub_plot()
        
        # 创建MACD副图
        subplot = SubPlotWidget("MACD (12, 26, 9)")
        macd_indicator = MACDItem(12, 26, 9)
        subplot.set_indicator(macd_indicator)
        
        # 链接X轴
        subplot.get_plot_item().setXLink(self._main_plot)
        
        # 添加到分割器
        self._splitter.addWidget(subplot)
        self._sub_plots["MACD"] = subplot
        self._current_sub_indicator = "MACD"
        
        # 更新分割比例
        self._update_splitter_sizes()
        
        # 更新数据
        if self._candle_data:
            subplot.update_from_candles(self._candle_data)
            
    def _show_rsi_subplot(self) -> None:
        """显示RSI副图"""
        # 移除旧副图
        self._remove_sub_plot()
        
        # 创建RSI副图
        subplot = SubPlotWidget("RSI (14)")
        rsi_indicator = RSIItem(14)
        subplot.set_indicator(rsi_indicator)
        
        # 链接X轴
        subplot.get_plot_item().setXLink(self._main_plot)
        
        # 添加到分割器
        self._splitter.addWidget(subplot)
        self._sub_plots["RSI"] = subplot
        self._current_sub_indicator = "RSI"
        
        # 更新分割比例
        self._update_splitter_sizes()
        
        # 更新数据
        if self._candle_data:
            subplot.update_from_candles(self._candle_data)
            
    def _show_kdj_subplot(self) -> None:
        """显示KDJ副图"""
        # 移除旧副图
        self._remove_sub_plot()
        
        # 创建KDJ副图
        subplot = SubPlotWidget("KDJ (9, 3, 3)")
        kdj_indicator = KDJItem(9, 3, 3)
        subplot.set_indicator(kdj_indicator)
        
        # 链接X轴
        subplot.get_plot_item().setXLink(self._main_plot)
        
        # 添加到分割器
        self._splitter.addWidget(subplot)
        self._sub_plots["KDJ"] = subplot
        self._current_sub_indicator = "KDJ"
        
        # 更新分割比例
        self._update_splitter_sizes()
        
        # 更新数据
        if self._candle_data:
            subplot.update_from_candles(self._candle_data)
            
    def _show_bollinger_on_main(self) -> None:
        """在主图上显示布林带"""
        # 检查是否已有布林带
        for item in self._indicator_items:
            if isinstance(item, BollingerBandsItem):
                # 已存在则移除
                for line in item.get_items():
                    self._main_plot.removeItem(line)
                self._indicator_items.remove(item)
                return
                
        # 添加布林带
        boll = BollingerBandsItem(20, 2.0)
        if self._candle_data:
            boll.update_from_candles(self._candle_data)
        
        for line in boll.get_items():
            self._main_plot.addItem(line)
            
        self._indicator_items.append(boll)
        
    def _remove_sub_plot(self) -> None:
        """移除当前副图"""
        for name, subplot in list(self._sub_plots.items()):
            subplot.clear_indicator()
            self._splitter.widget(self._splitter.indexOf(subplot)).deleteLater()
            
        self._sub_plots.clear()
        self._current_sub_indicator = ""
        
        # 恢复分割比例
        self._splitter.setSizes([300, 100])
        
    def _update_splitter_sizes(self) -> None:
        """更新分割器大小比例"""
        # 主图 : 成交量 : 副图 = 5 : 1.5 : 2
        count = self._splitter.count()
        if count == 3:
            self._splitter.setSizes([250, 75, 100])
        else:
            self._splitter.setSizes([300, 100])
            
    def add_subplot(self, indicator_name: str) -> None:
        """
        添加副图指标 (公共API)
        
        Args:
            indicator_name: 指标名称 ('MACD', 'RSI', 'KDJ')
        """
        if indicator_name.upper() == 'MACD':
            self._show_macd_subplot()
        elif indicator_name.upper() == 'RSI':
            self._show_rsi_subplot()
        elif indicator_name.upper() == 'KDJ':
            self._show_kdj_subplot()
            
        # 更新下拉框
        self._indicator_combo.blockSignals(True)
        if indicator_name.upper() in ['MACD', 'RSI', 'KDJ']:
            self._indicator_combo.setCurrentText(indicator_name.upper())
        self._indicator_combo.blockSignals(False)
        
    def remove_subplot(self) -> None:
        """
        移除副图指标 (公共API)
        """
        self._remove_sub_plot()
        self._indicator_combo.blockSignals(True)
        self._indicator_combo.setCurrentText("指标")
        self._indicator_combo.blockSignals(False)
        
    def _on_mouse_moved(self, pos: QPointF) -> None:
        """鼠标移动事件"""
        # 转换为图表坐标
        mouse_point = self._main_plot.vb.mapSceneToView(pos)
        
        # 更新十字光标位置
        self._crosshair.set_position(mouse_point)
        
        # 更新视图范围
        view_rect = self._main_plot.vb.viewRect()
        self._crosshair.set_view_rect(view_rect)
        
        # 获取当前K线数据
        index = int(round(mouse_point.x()))
        if 0 <= index < len(self._candle_data):
            candle = self._candle_data[index]
            
            # 计算前收盘
            prev_close = None
            if index > 0:
                prev_close = self._candle_data[index - 1].close
                
            # 更新信息面板
            self._info_panel.update_data(candle, prev_close)
            
            # 定位信息面板
            global_pos = self._main_plot_widget.mapToGlobal(pos.toPoint())
            panel_pos = self.mapFromGlobal(global_pos)
            
            # 确保面板不超出边界
            x = min(panel_pos.x() + 20, self.width() - self._info_panel.width() - 10)
            y = min(max(panel_pos.y() - 50, 40), self.height() - self._info_panel.height() - 10)
            
            self._info_panel.move(int(x), int(y))
            self._info_panel.show()
            
            # 发出信号
            self.cursor_moved.emit(index, candle)
        else:
            self._info_panel.update_data(None)
            
    def _on_enter(self, event) -> None:
        """鼠标进入事件"""
        self._info_panel.show()
        
    def _on_leave(self, event) -> None:
        """鼠标离开事件"""
        self._info_panel.hide()
        self._crosshair.hide_cursor()
        
    def _auto_range(self) -> None:
        """自动调整视图范围"""
        if not self._candle_data:
            return
            
        # X轴范围
        n = len(self._candle_data)
        x_min = max(0, n - 100)  # 默认显示最后100根
        x_max = n + 5
        
        self._main_plot.setXRange(x_min, x_max, padding=0)
        
        # Y轴范围（根据当前可见范围内的价格）
        self._update_y_range(x_min, x_max)
        
    def _update_y_range(self, x_min: int, x_max: int) -> None:
        """更新Y轴范围"""
        if not self._candle_data:
            return
            
        # 获取可见范围内的价格
        visible_data = [
            c for c in self._candle_data
            if x_min <= c.index <= x_max
        ]
        
        if not visible_data:
            return
            
        low = min(c.low for c in visible_data)
        high = max(c.high for c in visible_data)
        margin = (high - low) * 0.1
        
        self._main_plot.setYRange(low - margin, high + margin, padding=0)
        
        # 更新成交量Y轴
        max_vol = max(c.volume for c in visible_data) if visible_data else 1
        self._volume_plot.setYRange(0, max_vol * 1.1, padding=0)
        
    def _zoom_in(self) -> None:
        """放大视图"""
        self._main_plot.getViewBox().scaleBy((0.8, 1))
        
    def _zoom_out(self) -> None:
        """缩小视图"""
        self._main_plot.getViewBox().scaleBy((1.25, 1))
        
    def _reset_view(self) -> None:
        """重置视图"""
        self._auto_range()
        
    def get_data(self) -> List[CandleData]:
        """获取当前K线数据"""
        return self._candle_data
    
    def get_symbol(self) -> str:
        """获取当前股票代码"""
        return self._symbol
    
    def add_trade_marker(self, 
                         index: int, 
                         price: float, 
                         is_buy: bool,
                         text: str = "") -> None:
        """
        添加交易标记
        
        Args:
            index: K线索引
            price: 成交价格
            is_buy: 是否买入
            text: 标记文本
        """
        # 创建标记
        symbol = 'o' if is_buy else 'd'  # 圆形买入，菱形卖出
        color = 'r' if is_buy else 'g'   # 红色买入，绿色卖出
        
        scatter = pg.ScatterPlotItem(
            x=[index],
            y=[price],
            size=12,
            pen=pg.mkPen(color, width=2),
            brush=pg.mkBrush(color),
            symbol=symbol
        )
        
        self._main_plot.addItem(scatter)
        
        # 添加文本标签
        if text:
            text_item = pg.TextItem(text, color=color, anchor=(0.5, 1 if is_buy else 0))
            text_item.setPos(index, price)
            self._main_plot.addItem(text_item)
            
    def clear_trade_markers(self) -> None:
        """清除所有交易标记"""
        # 移除所有ScatterPlotItem和TextItem
        items_to_remove = []
        for item in self._main_plot.items:
            if isinstance(item, (pg.ScatterPlotItem, pg.TextItem)):
                items_to_remove.append(item)
                
        for item in items_to_remove:
            self._main_plot.removeItem(item)


class MiniKLineChart(QWidget):
    """
    迷你K线图
    
    用于行情列表中的缩略显示
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        
        self.setFixedSize(100, 40)
        
        # 创建简化的PlotWidget
        self._plot_widget = pg.PlotWidget()
        self._plot_widget.setBackground('#2d2d2d')
        self._plot_widget.hideAxis('left')
        self._plot_widget.hideAxis('bottom')
        self._plot_widget.setMouseEnabled(False, False)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._plot_widget)
        
        # 价格曲线
        self._curve = self._plot_widget.plot(pen=pg.mkPen('w', width=1))
        
    def set_data(self, closes: List[float]) -> None:
        """设置收盘价数据"""
        if not closes:
            return
            
        # 确定颜色
        if closes[-1] >= closes[0]:
            color = QColor(255, 75, 75)  # 红色
        else:
            color = QColor(0, 230, 118)  # 绿色
            
        self._curve.setData(closes)
        self._curve.setPen(pg.mkPen(color, width=1))
