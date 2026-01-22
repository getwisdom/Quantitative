"""
资金曲线图组件

显示回测结果的资金曲线、回撤曲线、收益分布等
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple, Dict, Any
from enum import Enum

import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QGroupBox, QGridLayout, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QComboBox, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPen, QBrush


# 颜色定义
class ChartColors:
    """图表颜色配置"""
    EQUITY = QColor(65, 105, 225)       # 权益曲线 - 皇家蓝
    BENCHMARK = QColor(128, 128, 128)    # 基准曲线 - 灰色
    DRAWDOWN = QColor(220, 20, 60)       # 回撤曲线 - 猩红
    PROFIT = QColor(46, 139, 87)         # 盈利 - 海绿
    LOSS = QColor(220, 20, 60)           # 亏损 - 猩红
    GRID = QColor(50, 50, 50)            # 网格
    BG = QColor(25, 25, 35)              # 背景
    TEXT = QColor(200, 200, 200)         # 文字
    

@dataclass
class EquityPoint:
    """权益数据点"""
    datetime: datetime
    equity: float
    benchmark: float = 0.0
    drawdown: float = 0.0
    daily_return: float = 0.0


class EquityCurveItem(pg.PlotDataItem):
    """
    权益曲线绘制项
    
    支持显示权益曲线和基准对比
    """
    
    def __init__(
        self,
        color: QColor = ChartColors.EQUITY,
        width: int = 2,
        fill: bool = False,
    ):
        super().__init__()
        
        self._color = color
        self._width = width
        self._fill = fill
        
        # 设置画笔
        pen = pg.mkPen(color=color, width=width)
        self.setPen(pen)
        
        # 填充
        if fill:
            self.setFillLevel(0)
            brush = QBrush(QColor(color.red(), color.green(), color.blue(), 50))
            self.setBrush(brush)
    
    def set_data(self, x_data: List[float], y_data: List[float]):
        """设置数据"""
        if not x_data or not y_data:
            return
        
        self.setData(x=np.array(x_data), y=np.array(y_data))


class DrawdownItem(pg.PlotDataItem):
    """
    回撤曲线绘制项
    
    以填充面积图显示回撤
    """
    
    def __init__(self):
        super().__init__()
        
        # 回撤使用红色
        pen = pg.mkPen(color=ChartColors.DRAWDOWN, width=1)
        self.setPen(pen)
        
        # 填充
        self.setFillLevel(0)
        brush = QBrush(QColor(220, 20, 60, 80))
        self.setBrush(brush)
    
    def set_data(self, x_data: List[float], y_data: List[float]):
        """设置数据（回撤为负值显示）"""
        if not x_data or not y_data:
            return
        
        # 回撤转为负数以便在图表上方显示
        neg_dd = [-d * 100 for d in y_data]  # 转为百分比
        self.setData(x=np.array(x_data), y=np.array(neg_dd))


class ReturnDistributionItem(pg.BarGraphItem):
    """
    收益分布直方图
    """
    
    def __init__(self):
        # 初始化时提供空数据
        super().__init__(x=[0], height=[0], width=0.5)
        self._bins = 50
    
    def set_data(self, returns: List[float]):
        """设置收益数据"""
        if not returns or len(returns) < 2:
            return
        
        # 计算直方图
        returns_pct = [r * 100 for r in returns]  # 转为百分比
        hist, bin_edges = np.histogram(returns_pct, bins=self._bins)
        
        # 计算柱状图位置和宽度
        x = (bin_edges[:-1] + bin_edges[1:]) / 2
        width = (bin_edges[1] - bin_edges[0]) * 0.8
        
        # 根据正负设置颜色
        colors = []
        for xi in x:
            if xi >= 0:
                colors.append(ChartColors.PROFIT)
            else:
                colors.append(ChartColors.LOSS)
        
        self.setOpts(x=x, height=hist, width=width, brushes=colors)


class MonthlyReturnsHeatmap(QTableWidget):
    """
    月度收益热力图
    
    以表格形式显示每月收益，颜色深浅表示收益大小
    """
    
    def __init__(self):
        super().__init__()
        
        # 设置样式
        self.setStyleSheet("""
            QTableWidget {
                background-color: #191923;
                color: #c8c8c8;
                gridline-color: #323232;
                border: none;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #2d2d3d;
                color: #c8c8c8;
                padding: 5px;
                border: 1px solid #323232;
            }
        """)
        
        # 月份列
        self.setColumnCount(13)  # 12个月 + 年度汇总
        headers = ['年份'] + [f'{i}月' for i in range(1, 13)] + ['年度']
        self.setHorizontalHeaderLabels(headers)
        
        # 自动调整
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().setVisible(False)
    
    def set_data(self, daily_returns: List[Tuple[datetime, float]]):
        """
        设置日收益数据
        
        Args:
            daily_returns: [(日期, 收益率), ...]
        """
        if not daily_returns:
            return
        
        # 按年月分组
        monthly_returns: Dict[Tuple[int, int], List[float]] = {}
        
        for dt, ret in daily_returns:
            key = (dt.year, dt.month)
            if key not in monthly_returns:
                monthly_returns[key] = []
            monthly_returns[key].append(ret)
        
        # 计算月度累计收益
        monthly_cumulative: Dict[Tuple[int, int], float] = {}
        for key, returns in monthly_returns.items():
            # 累计收益 = (1+r1)*(1+r2)*...*(1+rn) - 1
            cumulative = 1.0
            for r in returns:
                cumulative *= (1 + r)
            monthly_cumulative[key] = cumulative - 1
        
        # 获取年份范围
        years = sorted(set(k[0] for k in monthly_cumulative.keys()))
        
        self.setRowCount(len(years))
        
        for row, year in enumerate(years):
            # 年份
            self.setItem(row, 0, QTableWidgetItem(str(year)))
            
            # 每月收益
            year_return = 1.0
            for month in range(1, 13):
                key = (year, month)
                if key in monthly_cumulative:
                    ret = monthly_cumulative[key]
                    year_return *= (1 + ret)
                    
                    item = QTableWidgetItem(f'{ret*100:.2f}%')
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    
                    # 设置背景颜色
                    color = self._get_color(ret)
                    item.setBackground(QBrush(color))
                    
                    # 设置文字颜色
                    if abs(ret) > 0.05:
                        item.setForeground(QBrush(Qt.GlobalColor.white))
                    
                    self.setItem(row, month, item)
            
            # 年度汇总
            annual_ret = year_return - 1
            item = QTableWidgetItem(f'{annual_ret*100:.2f}%')
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item.setBackground(QBrush(self._get_color(annual_ret)))
            if abs(annual_ret) > 0.05:
                item.setForeground(QBrush(Qt.GlobalColor.white))
            self.setItem(row, 13, item)
    
    def _get_color(self, value: float) -> QColor:
        """根据收益值获取颜色"""
        # 颜色梯度：深红 -> 浅红 -> 白 -> 浅绿 -> 深绿
        if value > 0:
            intensity = min(abs(value) / 0.1, 1.0)  # 10%为最大
            r = int(46 + (200 - 46) * (1 - intensity))
            g = int(139 + (200 - 139) * (1 - intensity))
            b = int(87 + (200 - 87) * (1 - intensity))
            return QColor(r, g, b)
        else:
            intensity = min(abs(value) / 0.1, 1.0)
            r = int(220 - (220 - 200) * (1 - intensity))
            g = int(20 + (200 - 20) * (1 - intensity))
            b = int(60 + (200 - 60) * (1 - intensity))
            return QColor(r, g, b)


class StatisticsPanel(QGroupBox):
    """
    统计指标面板
    
    显示回测的关键绩效指标
    """
    
    def __init__(self, title: str = "绩效指标"):
        super().__init__(title)
        
        self.setStyleSheet("""
            QGroupBox {
                background-color: #1e1e2e;
                border: 1px solid #323232;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                color: #c8c8c8;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QLabel {
                color: #c8c8c8;
            }
        """)
        
        self._layout = QGridLayout(self)
        self._layout.setSpacing(10)
        self._labels: Dict[str, QLabel] = {}
    
    def set_statistics(self, stats: Dict[str, Any]):
        """设置统计数据"""
        # 清除旧的
        for label in self._labels.values():
            self._layout.removeWidget(label)
            label.deleteLater()
        self._labels.clear()
        
        row = 0
        col = 0
        max_cols = 3
        
        for key, value in stats.items():
            # 标签名
            name_label = QLabel(f"{key}:")
            name_label.setStyleSheet("color: #888888;")
            
            # 值标签
            value_label = QLabel(str(value))
            value_label.setStyleSheet("font-weight: bold; color: #e0e0e0;")
            
            # 根据值设置颜色
            if isinstance(value, str):
                if '%' in value:
                    try:
                        num = float(value.replace('%', '').replace(',', ''))
                        if num > 0:
                            value_label.setStyleSheet("font-weight: bold; color: #2e8b57;")
                        elif num < 0:
                            value_label.setStyleSheet("font-weight: bold; color: #dc143c;")
                    except:
                        pass
            
            self._layout.addWidget(name_label, row, col * 2)
            self._layout.addWidget(value_label, row, col * 2 + 1)
            
            self._labels[f"{key}_name"] = name_label
            self._labels[f"{key}_value"] = value_label
            
            col += 1
            if col >= max_cols:
                col = 0
                row += 1


class EquityChartWidget(QWidget):
    """
    资金曲线图表组件
    
    集成权益曲线、回撤曲线、收益分布等
    """
    
    def __init__(self):
        super().__init__()
        
        self._equity_data: List[EquityPoint] = []
        self._init_ui()
    
    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        
        # 统计面板
        self._stats_panel = StatisticsPanel("📊 绩效概览")
        layout.addWidget(self._stats_panel)
        
        # Tab页面
        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #323232;
                background-color: #191923;
            }
            QTabBar::tab {
                background-color: #2d2d3d;
                color: #c8c8c8;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #191923;
                border-bottom: 2px solid #4169e1;
            }
            QTabBar::tab:hover {
                background-color: #3d3d4d;
            }
        """)
        layout.addWidget(self._tabs)
        
        # 创建各个图表页
        self._create_equity_page()
        self._create_drawdown_page()
        self._create_distribution_page()
        self._create_monthly_page()
    
    def _create_equity_page(self):
        """创建权益曲线页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 图表
        self._equity_plot = pg.PlotWidget()
        self._equity_plot.setBackground(ChartColors.BG)
        self._equity_plot.showGrid(x=True, y=True, alpha=0.3)
        self._equity_plot.setLabel('left', '权益', color='#c8c8c8')
        self._equity_plot.setLabel('bottom', '交易日', color='#c8c8c8')
        
        # 权益曲线
        self._equity_curve = EquityCurveItem(ChartColors.EQUITY, 2, True)
        self._equity_plot.addItem(self._equity_curve)
        
        # 基准曲线
        self._benchmark_curve = EquityCurveItem(ChartColors.BENCHMARK, 1, False)
        self._equity_plot.addItem(self._benchmark_curve)
        
        # 图例
        self._equity_plot.addLegend()
        self._equity_curve.setData(name="权益")
        self._benchmark_curve.setData(name="基准")
        
        layout.addWidget(self._equity_plot)
        self._tabs.addTab(widget, "📈 权益曲线")
    
    def _create_drawdown_page(self):
        """创建回撤曲线页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 图表
        self._drawdown_plot = pg.PlotWidget()
        self._drawdown_plot.setBackground(ChartColors.BG)
        self._drawdown_plot.showGrid(x=True, y=True, alpha=0.3)
        self._drawdown_plot.setLabel('left', '回撤 (%)', color='#c8c8c8')
        self._drawdown_plot.setLabel('bottom', '交易日', color='#c8c8c8')
        
        # 回撤曲线
        self._drawdown_curve = DrawdownItem()
        self._drawdown_plot.addItem(self._drawdown_curve)
        
        layout.addWidget(self._drawdown_plot)
        self._tabs.addTab(widget, "📉 回撤曲线")
    
    def _create_distribution_page(self):
        """创建收益分布页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 图表
        self._dist_plot = pg.PlotWidget()
        self._dist_plot.setBackground(ChartColors.BG)
        self._dist_plot.showGrid(x=True, y=True, alpha=0.3)
        self._dist_plot.setLabel('left', '频次', color='#c8c8c8')
        self._dist_plot.setLabel('bottom', '日收益率 (%)', color='#c8c8c8')
        
        # 分布柱状图
        self._dist_bars = ReturnDistributionItem()
        self._dist_plot.addItem(self._dist_bars)
        
        layout.addWidget(self._dist_plot)
        self._tabs.addTab(widget, "📊 收益分布")
    
    def _create_monthly_page(self):
        """创建月度收益页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # 月度收益热力图
        self._monthly_heatmap = MonthlyReturnsHeatmap()
        layout.addWidget(self._monthly_heatmap)
        
        self._tabs.addTab(widget, "📅 月度收益")
    
    def set_backtest_result(self, result: Any):
        """
        设置回测结果
        
        Args:
            result: BacktestResult对象
        """
        # 更新统计面板
        stats = {
            "总收益率": f"{result.total_return:.2%}",
            "年化收益": f"{result.annual_return:.2%}",
            "最大回撤": f"{result.max_drawdown:.2%}",
            "夏普比率": f"{result.sharpe_ratio:.2f}",
            "胜率": f"{result.win_rate:.2%}",
            "盈亏比": f"{result.profit_factor:.2f}",
            "总交易": f"{result.total_trades}笔",
            "回撤天数": f"{result.max_drawdown_duration}天",
            "波动率": f"{result.volatility:.2%}",
        }
        self._stats_panel.set_statistics(stats)
        
        # 更新权益曲线
        if result.equity_curve:
            x = list(range(len(result.equity_curve)))
            self._equity_curve.set_data(x, result.equity_curve)
            
            # 基准曲线（假设买入持有）
            if result.equity_curve:
                initial = result.equity_curve[0]
                benchmark = [initial * (1 + result.total_return * i / len(result.equity_curve)) 
                           for i in range(len(result.equity_curve))]
                self._benchmark_curve.set_data(x, benchmark)
        
        # 更新回撤曲线
        if result.drawdown_curve:
            x = list(range(len(result.drawdown_curve)))
            self._drawdown_curve.set_data(x, result.drawdown_curve)
        
        # 更新收益分布
        if result.daily_returns:
            self._dist_bars.set_data(result.daily_returns)
        
        # 月度收益暂时使用模拟数据（需要日期信息）
        # TODO: 从daily_results中获取日期
    
    def set_equity_data(
        self,
        dates: List[datetime],
        equity: List[float],
        benchmark: Optional[List[float]] = None,
        drawdown: Optional[List[float]] = None,
        daily_returns: Optional[List[float]] = None,
    ):
        """
        设置资金数据
        
        Args:
            dates: 日期列表
            equity: 权益列表
            benchmark: 基准收益列表
            drawdown: 回撤列表
            daily_returns: 日收益率列表
        """
        if not dates or not equity:
            return
        
        # 更新权益曲线
        x = list(range(len(equity)))
        self._equity_curve.set_data(x, equity)
        
        # 更新基准
        if benchmark:
            self._benchmark_curve.set_data(x, benchmark)
        
        # 更新回撤
        if drawdown:
            self._drawdown_curve.set_data(x, drawdown)
        
        # 更新分布
        if daily_returns:
            self._dist_bars.set_data(daily_returns)
        
        # 更新月度收益
        if daily_returns and len(dates) == len(daily_returns):
            self._monthly_heatmap.set_data(list(zip(dates, daily_returns)))


class TradeListWidget(QTableWidget):
    """
    交易记录列表
    
    显示所有交易详情
    """
    
    def __init__(self):
        super().__init__()
        
        self.setStyleSheet("""
            QTableWidget {
                background-color: #191923;
                color: #c8c8c8;
                gridline-color: #323232;
                border: none;
                selection-background-color: #3d3d5c;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #2d2d3d;
                color: #c8c8c8;
                padding: 8px;
                border: 1px solid #323232;
                font-weight: bold;
            }
        """)
        
        # 列定义
        columns = [
            "时间", "标的", "方向", "开平", "价格", 
            "数量", "金额", "手续费", "盈亏"
        ]
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)
        
        # 自动调整列宽
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().setVisible(False)
        
        # 交替行颜色
        self.setAlternatingRowColors(True)
    
    def set_trades(self, trades: List[Any]):
        """
        设置交易记录
        
        Args:
            trades: TradeRecord列表
        """
        self.setRowCount(len(trades))
        
        # 先配对计算盈亏：找出买入和对应的卖出
        # 使用字典记录每个标的的开仓信息 {symbol: [(price, volume, commission), ...]}
        open_positions: dict = {}
        trade_pnl: dict = {}  # {trade_id: pnl}
        
        for trade in trades:
            symbol = trade.symbol
            if symbol not in open_positions:
                open_positions[symbol] = []
            
            if trade.offset.value == "open":  # 开仓
                open_positions[symbol].append({
                    'price': trade.price,
                    'volume': trade.volume,
                    'commission': trade.commission,
                    'trade_id': trade.trade_id
                })
                trade_pnl[trade.trade_id] = None  # 开仓时盈亏为空
            else:  # 平仓
                if open_positions[symbol]:
                    # FIFO: 取最早的开仓记录
                    open_trade = open_positions[symbol].pop(0)
                    # 计算盈亏 = (卖出价 - 买入价) * 数量 - 手续费
                    pnl = (trade.price - open_trade['price']) * trade.volume
                    pnl -= (open_trade['commission'] + trade.commission)
                    trade_pnl[trade.trade_id] = pnl
                    # 同时更新对应开仓记录的盈亏
                    trade_pnl[open_trade['trade_id']] = pnl
                else:
                    trade_pnl[trade.trade_id] = None
        
        for row, trade in enumerate(trades):
            # 时间
            self.setItem(row, 0, QTableWidgetItem(
                trade.datetime.strftime("%Y-%m-%d %H:%M:%S") if trade.datetime else ""
            ))
            
            # 标的
            self.setItem(row, 1, QTableWidgetItem(trade.symbol))
            
            # 方向
            direction_item = QTableWidgetItem(
                "买入" if trade.direction.value == "long" else "卖出"
            )
            direction_item.setForeground(QBrush(
                ChartColors.PROFIT if trade.direction.value == "long" else ChartColors.LOSS
            ))
            self.setItem(row, 2, direction_item)
            
            # 开平
            self.setItem(row, 3, QTableWidgetItem(
                "开仓" if trade.offset.value == "open" else "平仓"
            ))
            
            # 价格
            self.setItem(row, 4, QTableWidgetItem(f"{trade.price:.2f}"))
            
            # 数量
            self.setItem(row, 5, QTableWidgetItem(f"{trade.volume:.0f}"))
            
            # 金额
            amount = trade.price * trade.volume
            self.setItem(row, 6, QTableWidgetItem(f"{amount:,.2f}"))
            
            # 手续费
            self.setItem(row, 7, QTableWidgetItem(f"{trade.commission:.2f}"))
            
            # 盈亏
            pnl = trade_pnl.get(trade.trade_id)
            if pnl is not None:
                pnl_item = QTableWidgetItem(f"{pnl:+,.2f}")
                if pnl > 0:
                    pnl_item.setForeground(QBrush(ChartColors.PROFIT))
                elif pnl < 0:
                    pnl_item.setForeground(QBrush(ChartColors.LOSS))
                self.setItem(row, 8, pnl_item)
            else:
                self.setItem(row, 8, QTableWidgetItem("-"))


class BacktestReportWidget(QWidget):
    """
    回测报告组件
    
    完整的回测分析界面，包含：
    - 绩效概览
    - 资金曲线
    - 回撤分析
    - 交易列表
    - 月度收益
    """
    
    def __init__(self):
        super().__init__()
        
        self._init_ui()
    
    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        # 顶部标题栏
        header = self._create_header()
        layout.addWidget(header)
        
        # 分割器
        splitter = QSplitter(Qt.Orientation.Vertical)
        
        # 图表区域
        self._equity_chart = EquityChartWidget()
        splitter.addWidget(self._equity_chart)
        
        # 交易列表
        trades_group = QGroupBox("📝 交易记录")
        trades_group.setStyleSheet("""
            QGroupBox {
                background-color: #1e1e2e;
                border: 1px solid #323232;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                color: #c8c8c8;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        trades_layout = QVBoxLayout(trades_group)
        self._trade_list = TradeListWidget()
        trades_layout.addWidget(self._trade_list)
        splitter.addWidget(trades_group)
        
        # 设置分割比例
        splitter.setSizes([400, 200])
        
        layout.addWidget(splitter)
    
    def _create_header(self) -> QWidget:
        """创建标题栏"""
        header = QFrame()
        header.setStyleSheet("""
            QFrame {
                background-color: #2d2d3d;
                border-radius: 5px;
                padding: 10px;
            }
            QLabel {
                color: #c8c8c8;
            }
        """)
        
        layout = QHBoxLayout(header)
        
        # 标题
        self._title_label = QLabel("📊 回测报告")
        self._title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #e0e0e0;")
        layout.addWidget(self._title_label)
        
        layout.addStretch()
        
        # 导出按钮
        export_btn = QPushButton("📤 导出报告")
        export_btn.setStyleSheet("""
            QPushButton {
                background-color: #4169e1;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #5179f1;
            }
            QPushButton:pressed {
                background-color: #3159d1;
            }
        """)
        export_btn.clicked.connect(self._export_report)
        layout.addWidget(export_btn)
        
        return header
    
    def set_result(self, result: Any, trades: List[Any] = None):
        """
        设置回测结果
        
        Args:
            result: BacktestResult对象
            trades: 交易记录列表
        """
        # 保存数据用于导出
        self._current_result = result
        self._current_trades = trades
        
        # 更新标题
        self._title_label.setText(f"📊 回测报告 - {result.strategy_name}")
        
        # 更新图表
        self._equity_chart.set_backtest_result(result)
        
        # 更新交易列表
        if trades:
            self._trade_list.set_trades(trades)
    
    def _export_report(self):
        """导出报告"""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        
        # 选择保存路径
        filepath, selected_filter = QFileDialog.getSaveFileName(
            self,
            "导出回测报告",
            f"backtest_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "HTML文件 (*.html);;PDF文件 (*.pdf)"
        )
        
        if not filepath:
            return
            
        try:
            from src.backtest.report_generator import ReportGenerator
            
            # 获取结果数据
            result = self._current_result if hasattr(self, '_current_result') else None
            trades = self._current_trades if hasattr(self, '_current_trades') else None
            
            if result is None:
                QMessageBox.warning(self, "导出失败", "没有可导出的回测数据")
                return
                
            generator = ReportGenerator(result, trades)
            
            if filepath.endswith('.pdf'):
                success = generator.generate_pdf(filepath)
            else:
                if not filepath.endswith('.html'):
                    filepath += '.html'
                success = generator.generate_html(filepath)
                
            if success:
                QMessageBox.information(
                    self, 
                    "导出成功", 
                    f"报告已保存至:\n{filepath}"
                )
            else:
                QMessageBox.warning(self, "导出失败", "生成报告时出错")
                
        except Exception as e:
            QMessageBox.critical(self, "导出错误", f"导出失败: {str(e)}")
