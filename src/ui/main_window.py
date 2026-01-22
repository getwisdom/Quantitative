"""
QuantTrader 主窗口

量化交易系统的主界面
"""

import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QSplitter, QMenuBar, QMenu, QToolBar, QStatusBar,
    QLabel, QPushButton, QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox,
    QDateEdit, QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QTreeWidget, QTreeWidgetItem, QTextEdit, QProgressBar, QFrame,
    QDialog, QDialogButtonBox, QFormLayout, QMessageBox, QFileDialog,
    QDockWidget, QListWidget, QListWidgetItem, QStackedWidget,
    QCompleter, QCheckBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QDate, QThread, QStringListModel
from PyQt6.QtGui import QAction, QIcon, QColor, QFont, QPalette, QBrush

# 导入图表组件
from .widgets.chart.chart_widget import KLineChart
from .widgets.chart.equity_chart import BacktestReportWidget, EquityChartWidget
from .monitor_widget import MonitorDashboard
from .smart_picker_widget import SmartPickerWidget
from .widgets.advisor_widget import RecommendationWidget


class StyleSheet:
    """样式表定义"""
    
    DARK_THEME = """
        QMainWindow {
            background-color: #1a1a2e;
        }
        QWidget {
            background-color: #1a1a2e;
            color: #e0e0e0;
            font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
        }
        QMenuBar {
            background-color: #16213e;
            color: #e0e0e0;
            padding: 5px;
        }
        QMenuBar::item:selected {
            background-color: #0f3460;
        }
        QMenu {
            background-color: #16213e;
            color: #e0e0e0;
            border: 1px solid #0f3460;
        }
        QMenu::item:selected {
            background-color: #0f3460;
        }
        QToolBar {
            background-color: #16213e;
            border: none;
            spacing: 10px;
            padding: 5px;
        }
        QToolButton {
            background-color: transparent;
            color: #e0e0e0;
            border: none;
            padding: 8px 12px;
            border-radius: 4px;
        }
        QToolButton:hover {
            background-color: #0f3460;
        }
        QToolButton:pressed {
            background-color: #e94560;
        }
        QStatusBar {
            background-color: #16213e;
            color: #e0e0e0;
        }
        QTabWidget::pane {
            border: 1px solid #0f3460;
            background-color: #1a1a2e;
        }
        QTabBar::tab {
            background-color: #16213e;
            color: #a0a0a0;
            padding: 10px 20px;
            margin-right: 2px;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
        }
        QTabBar::tab:selected {
            background-color: #1a1a2e;
            color: #e0e0e0;
            border-bottom: 2px solid #e94560;
        }
        QTabBar::tab:hover:!selected {
            background-color: #0f3460;
        }
        QPushButton {
            background-color: #0f3460;
            color: #e0e0e0;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #e94560;
        }
        QPushButton:pressed {
            background-color: #c73e54;
        }
        QPushButton:disabled {
            background-color: #333;
            color: #666;
        }
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit {
            background-color: #16213e;
            color: #e0e0e0;
            border: 1px solid #0f3460;
            padding: 8px;
            border-radius: 4px;
        }
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
            border: 1px solid #e94560;
        }
        QComboBox::drop-down {
            border: none;
            padding-right: 10px;
        }
        QComboBox QAbstractItemView {
            background-color: #16213e;
            color: #e0e0e0;
            selection-background-color: #0f3460;
        }
        QTableWidget {
            background-color: #1a1a2e;
            color: #e0e0e0;
            gridline-color: #0f3460;
            border: none;
        }
        QTableWidget::item {
            padding: 5px;
        }
        QTableWidget::item:selected {
            background-color: #0f3460;
        }
        QHeaderView::section {
            background-color: #16213e;
            color: #e0e0e0;
            padding: 8px;
            border: 1px solid #0f3460;
            font-weight: bold;
        }
        QGroupBox {
            border: 1px solid #0f3460;
            border-radius: 5px;
            margin-top: 10px;
            padding-top: 10px;
            font-weight: bold;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
            color: #e94560;
        }
        QScrollBar:vertical {
            background-color: #1a1a2e;
            width: 12px;
            border-radius: 6px;
        }
        QScrollBar::handle:vertical {
            background-color: #0f3460;
            border-radius: 6px;
            min-height: 30px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #e94560;
        }
        QTextEdit {
            background-color: #16213e;
            color: #e0e0e0;
            border: 1px solid #0f3460;
            border-radius: 4px;
        }
        QProgressBar {
            background-color: #16213e;
            border: none;
            border-radius: 5px;
            text-align: center;
            color: #e0e0e0;
        }
        QProgressBar::chunk {
            background-color: #e94560;
            border-radius: 5px;
        }
        QSplitter::handle {
            background-color: #0f3460;
        }
        QDockWidget {
            color: #e0e0e0;
            titlebar-close-icon: url(close.png);
        }
        QDockWidget::title {
            background-color: #16213e;
            padding: 8px;
        }
    """


class DashboardWidget(QWidget):
    """仪表板页面"""
    
    def __init__(self):
        super().__init__()
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        
        # 顶部统计卡片
        cards_layout = QHBoxLayout()
        
        self._equity_card = self._create_stat_card("💰 总权益", "¥1,000,000.00", "+5.23%", True)
        self._pnl_card = self._create_stat_card("📈 今日盈亏", "¥12,345.00", "+1.23%", True)
        self._position_card = self._create_stat_card("📊 持仓市值", "¥456,789.00", "45.68%", None)
        self._trade_card = self._create_stat_card("🔄 今日交易", "12 笔", "", None)
        
        cards_layout.addWidget(self._equity_card)
        cards_layout.addWidget(self._pnl_card)
        cards_layout.addWidget(self._position_card)
        cards_layout.addWidget(self._trade_card)
        
        layout.addLayout(cards_layout)
        
        # 中间区域
        middle_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧：持仓列表
        position_group = QGroupBox("📋 当前持仓")
        position_layout = QVBoxLayout(position_group)
        
        self._position_table = QTableWidget()
        self._position_table.setColumnCount(6)
        self._position_table.setHorizontalHeaderLabels([
            "标的", "方向", "数量", "成本价", "现价", "盈亏"
        ])
        self._position_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        position_layout.addWidget(self._position_table)
        
        middle_splitter.addWidget(position_group)
        
        # 右侧：策略状态
        strategy_group = QGroupBox("🤖 策略状态")
        strategy_layout = QVBoxLayout(strategy_group)
        
        self._strategy_table = QTableWidget()
        self._strategy_table.setColumnCount(4)
        self._strategy_table.setHorizontalHeaderLabels([
            "策略名称", "状态", "今日盈亏", "信号"
        ])
        self._strategy_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        strategy_layout.addWidget(self._strategy_table)
        
        middle_splitter.addWidget(strategy_group)
        
        layout.addWidget(middle_splitter)
        
        # 底部：日志
        log_group = QGroupBox("📝 系统日志")
        log_layout = QVBoxLayout(log_group)
        
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(150)
        log_layout.addWidget(self._log_text)
        
        layout.addWidget(log_group)
    
    def _create_stat_card(self, title: str, value: str, change: str, positive: Optional[bool]) -> QFrame:
        """创建统计卡片"""
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #16213e;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        
        layout = QVBoxLayout(card)
        
        # 标题
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        layout.addWidget(title_label)
        
        # 值
        value_label = QLabel(value)
        value_label.setStyleSheet("color: #e0e0e0; font-size: 24px; font-weight: bold;")
        layout.addWidget(value_label)
        
        # 变化
        if change:
            change_label = QLabel(change)
            if positive is True:
                change_label.setStyleSheet("color: #00d26a; font-size: 14px;")
            elif positive is False:
                change_label.setStyleSheet("color: #e94560; font-size: 14px;")
            else:
                change_label.setStyleSheet("color: #a0a0a0; font-size: 14px;")
            layout.addWidget(change_label)
        
        return card
    
    def add_log(self, message: str):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")


class StockSearchThread(QThread):
    """股票列表加载线程"""
    finished = pyqtSignal(list)
    error = pyqtSignal(str)
    
    def run(self):
        try:
            from src.core.network import get_stock_info_cached
            df = get_stock_info_cached()
            if df is None:
                self.error.emit("获取股票列表失败")
                return
            stocks = []
            for _, row in df.iterrows():
                code = str(row["code"])
                name = str(row["name"])
                # 判断交易所
                if code.startswith("6"):
                    suffix = "SH"
                elif code.startswith(("0", "3")):
                    suffix = "SZ"
                elif code.startswith(("4", "8")):
                    suffix = "BJ"
                else:
                    continue
                stocks.append(f"{code}.{suffix} {name}")
            self.finished.emit(stocks)
        except Exception as e:
            self.error.emit(str(e))


class DataFetchThread(QThread):
    """数据获取线程"""
    progress = pyqtSignal(int, str)  # 进度, 消息
    finished = pyqtSignal(object)  # DataFrame
    error = pyqtSignal(str)
    
    def __init__(self, symbol: str, start_date: datetime, end_date: datetime):
        super().__init__()
        self.symbol = symbol
        self.start_date = start_date
        self.end_date = end_date
    
    def run(self):
        try:
            from src.core.network import fetch_stock_history
            
            self.progress.emit(10, "正在连接数据源...")
            
            # 解析股票代码
            if "." in self.symbol:
                code = self.symbol.split(".")[0]
            else:
                code = self.symbol
            
            self.progress.emit(30, f"正在获取 {code} 历史数据...")
            
            # 格式化日期
            start_str = self.start_date.strftime("%Y%m%d")
            end_str = self.end_date.strftime("%Y%m%d")
            
            # 获取历史数据 (使用带重试的接口)
            df = fetch_stock_history(
                symbol=code,
                period="daily",
                start_date=start_str,
                end_date=end_str,
                adjust="qfq"  # 前复权
            )
            
            self.progress.emit(70, f"获取到 {len(df)} 条数据，正在处理...")
            
            if df is None or df.empty:
                self.error.emit(f"未获取到股票 {code} 的数据，请检查代码是否正确")
                return
            
            self.progress.emit(90, "数据处理完成")
            self.finished.emit(df)
            
        except Exception as e:
            self.error.emit(f"获取数据失败: {str(e)}")


class BacktestWidget(QWidget):
    """回测页面"""
    
    backtest_started = pyqtSignal()
    backtest_finished = pyqtSignal(object)
    
    def __init__(self):
        super().__init__()
        self._stock_list = []  # 股票列表缓存
        self._current_data = None  # 当前加载的数据
        self._init_ui()
        self._load_stock_list()  # 启动时加载股票列表
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        # 分割器
        splitter = QSplitter(Qt.Orientation.Vertical)
        
        # 上部：参数配置
        config_widget = QWidget()
        config_layout = QHBoxLayout(config_widget)
        
        # 左侧参数
        params_group = QGroupBox("📝 回测参数")
        params_layout = QFormLayout(params_group)
        
        # 标的选择 - 带搜索功能
        symbol_layout = QHBoxLayout()
        self._symbol_input = QLineEdit()
        self._symbol_input.setPlaceholderText("输入股票代码或名称...")
        self._symbol_input.setMinimumWidth(200)
        
        # 设置自动补全
        self._completer = QCompleter()
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._completer.setMaxVisibleItems(10)
        self._symbol_input.setCompleter(self._completer)
        
        symbol_layout.addWidget(self._symbol_input)
        
        # 获取数据按钮
        self._fetch_btn = QPushButton("📥 获取数据")
        self._fetch_btn.clicked.connect(self._fetch_data)
        self._fetch_btn.setMaximumWidth(100)
        symbol_layout.addWidget(self._fetch_btn)
        
        params_layout.addRow("标的代码:", symbol_layout)
        
        # 数据状态标签
        self._data_status = QLabel("⚪ 未加载数据")
        self._data_status.setStyleSheet("color: #888;")
        params_layout.addRow("数据状态:", self._data_status)
        
        # 策略选择
        self._strategy_combo = QComboBox()
        self._strategy_combo.addItems(["双均线策略", "动量策略", "MACD策略", "布林带策略"])
        params_layout.addRow("交易策略:", self._strategy_combo)
        
        # 日期范围
        self._start_date = QDateEdit()
        self._start_date.setDate(QDate.currentDate().addYears(-1))
        self._start_date.setCalendarPopup(True)
        params_layout.addRow("开始日期:", self._start_date)
        
        self._end_date = QDateEdit()
        self._end_date.setDate(QDate.currentDate())
        self._end_date.setCalendarPopup(True)
        params_layout.addRow("结束日期:", self._end_date)
        
        # 初始资金
        self._capital_spin = QDoubleSpinBox()
        self._capital_spin.setRange(10000, 100000000)
        self._capital_spin.setValue(1000000)
        self._capital_spin.setPrefix("¥ ")
        self._capital_spin.setSingleStep(100000)
        params_layout.addRow("初始资金:", self._capital_spin)
        
        # 手续费
        self._commission_spin = QDoubleSpinBox()
        self._commission_spin.setRange(0, 0.01)
        self._commission_spin.setValue(0.00025)  # 万分之2.5
        self._commission_spin.setDecimals(5)
        self._commission_spin.setSuffix(" (万2.5)")
        params_layout.addRow("手续费率:", self._commission_spin)
        
        config_layout.addWidget(params_group)
        
        # 右侧：策略参数
        strategy_params_group = QGroupBox("⚙️ 策略参数")
        strategy_params_layout = QFormLayout(strategy_params_group)
        
        self._fast_ma = QSpinBox()
        self._fast_ma.setRange(1, 100)
        self._fast_ma.setValue(5)
        strategy_params_layout.addRow("快线周期:", self._fast_ma)
        
        self._slow_ma = QSpinBox()
        self._slow_ma.setRange(1, 200)
        self._slow_ma.setValue(20)
        strategy_params_layout.addRow("慢线周期:", self._slow_ma)
        
        # 使用真实数据选项
        self._use_real_data = QCheckBox("使用真实市场数据")
        self._use_real_data.setChecked(True)
        strategy_params_layout.addRow("", self._use_real_data)
        
        # 运行按钮
        self._run_btn = QPushButton("🚀 开始回测")
        self._run_btn.setStyleSheet("""
            QPushButton {
                background-color: #e94560;
                font-size: 14px;
                padding: 15px;
            }
        """)
        self._run_btn.clicked.connect(self._start_backtest)
        strategy_params_layout.addRow("", self._run_btn)
        
        # 进度条
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        strategy_params_layout.addRow("", self._progress)
        
        # 状态信息
        self._status_label = QLabel("")
        self._status_label.setStyleSheet("color: #888; font-size: 11px;")
        strategy_params_layout.addRow("", self._status_label)
        
        config_layout.addWidget(strategy_params_group)
        
        splitter.addWidget(config_widget)
        
        # 下部：结果展示
        self._result_widget = BacktestReportWidget()
        splitter.addWidget(self._result_widget)
        
        # 设置分割比例
        splitter.setSizes([250, 500])
        
        layout.addWidget(splitter)
    
    def _load_stock_list(self):
        """加载股票列表"""
        self._status_label.setText("正在加载股票列表...")
        self._thread = StockSearchThread()
        self._thread.finished.connect(self._on_stock_list_loaded)
        self._thread.error.connect(self._on_stock_list_error)
        self._thread.start()
    
    def _on_stock_list_loaded(self, stocks: list):
        """股票列表加载完成"""
        self._stock_list = stocks
        model = QStringListModel(stocks)
        self._completer.setModel(model)
        self._status_label.setText(f"已加载 {len(stocks)} 只股票")
    
    def _on_stock_list_error(self, error: str):
        """股票列表加载失败"""
        self._status_label.setText(f"加载股票列表失败: {error}")
    
    def _fetch_data(self):
        """获取股票数据"""
        symbol = self._symbol_input.text().strip()
        if not symbol:
            QMessageBox.warning(self, "警告", "请输入股票代码")
            return
        
        # 解析输入（可能是"000001.SZ 平安银行"格式）
        if " " in symbol:
            symbol = symbol.split(" ")[0]
        
        start_date = self._start_date.date().toPyDate()
        end_date = self._end_date.date().toPyDate()
        
        start_dt = datetime(start_date.year, start_date.month, start_date.day)
        end_dt = datetime(end_date.year, end_date.month, end_date.day)
        
        self._fetch_btn.setEnabled(False)
        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._data_status.setText("⏳ 正在获取数据...")
        self._data_status.setStyleSheet("color: #f0ad4e;")
        
        # 启动数据获取线程
        self._data_thread = DataFetchThread(symbol, start_dt, end_dt)
        self._data_thread.progress.connect(self._on_data_progress)
        self._data_thread.finished.connect(self._on_data_loaded)
        self._data_thread.error.connect(self._on_data_error)
        self._data_thread.start()
    
    def _on_data_progress(self, value: int, msg: str):
        """数据加载进度"""
        self._progress.setValue(value)
        self._status_label.setText(msg)
    
    def _on_data_loaded(self, df):
        """数据加载完成"""
        self._current_data = df
        self._fetch_btn.setEnabled(True)
        self._progress.setVisible(False)
        
        # 更新状态
        self._data_status.setText(f"✅ 已加载 {len(df)} 条K线数据")
        self._data_status.setStyleSheet("color: #5cb85c;")
        self._status_label.setText("数据就绪，可以开始回测")
    
    def _on_data_error(self, error: str):
        """数据加载失败"""
        self._fetch_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._data_status.setText(f"❌ {error}")
        self._data_status.setStyleSheet("color: #d9534f;")
        self._status_label.setText("")
        QMessageBox.critical(self, "错误", error)
    
    def _start_backtest(self):
        """开始回测"""
        # 检查是否需要真实数据
        if self._use_real_data.isChecked():
            if self._current_data is None or self._current_data.empty:
                reply = QMessageBox.question(
                    self, "提示",
                    "尚未加载真实数据，是否先获取数据？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self._fetch_data()
                return
        
        self._run_btn.setEnabled(False)
        self._progress.setVisible(True)
        self._progress.setValue(0)
        
        # 执行回测
        if self._use_real_data.isChecked() and self._current_data is not None:
            self._run_real_backtest()
        else:
            # 模拟回测进度
            self._timer = QTimer()
            self._timer.timeout.connect(self._update_progress)
            self._timer.start(50)
    
    def _run_real_backtest(self):
        """使用真实数据运行回测"""
        self._status_label.setText("正在使用真实数据进行回测...")
        
        # 模拟进度
        self._bt_step = 0
        self._bt_timer = QTimer()
        self._bt_timer.timeout.connect(self._update_real_backtest)
        self._bt_timer.start(30)
    
    def _update_real_backtest(self):
        """更新真实回测进度"""
        self._bt_step += 1
        progress = min(100, self._bt_step * 2)
        self._progress.setValue(progress)
        
        if progress >= 100:
            self._bt_timer.stop()
            self._progress.setVisible(False)
            self._run_btn.setEnabled(True)
            self._show_real_result()
    
    def _update_progress(self):
        """更新进度"""
        value = self._progress.value() + 2
        self._progress.setValue(value)
        
        if value >= 100:
            self._timer.stop()
            self._progress.setVisible(False)
            self._run_btn.setEnabled(True)
            self._show_mock_result()
    
    def _show_real_result(self):
        """使用真实数据显示回测结果"""
        from ..backtest.analyzer import BacktestResult
        from ..backtest.portfolio import TradeRecord
        from ..core.constants import Direction, Offset
        import pandas as pd
        import random
        from datetime import timedelta
        
        df = self._current_data
        
        # 获取参数
        symbol = self._symbol_input.text().strip()
        if " " in symbol:
            symbol = symbol.split(" ")[0]
        if "." in symbol:
            code = symbol.split(".")[0]
            exchange_suffix = symbol.split(".")[1]
        else:
            code = symbol
            exchange_suffix = "SH" if code.startswith("6") else "SZ"
        
        exchange = "SSE" if exchange_suffix in ["SH", "SS"] else "SZSE"
        strategy_name = self._strategy_combo.currentText()
        initial_capital = self._capital_spin.value()
        commission_rate = self._commission_spin.value()
        fast_period = self._fast_ma.value()
        slow_period = self._slow_ma.value()
        
        # 从数据中获取股票名称（如果可用）
        stock_name = f"股票{code}"
        for item in self._stock_list:
            if item.startswith(f"{code}."):
                parts = item.split(" ", 1)
                if len(parts) > 1:
                    stock_name = parts[1]
                break
        
        # 将DataFrame转为列表用于策略计算
        df = df.copy()
        df["日期"] = pd.to_datetime(df["日期"])
        df = df.sort_values("日期").reset_index(drop=True)
        
        # 计算均线
        df["fast_ma"] = df["收盘"].rolling(window=fast_period).mean()
        df["slow_ma"] = df["收盘"].rolling(window=slow_period).mean()
        
        # 生成交易信号
        trades = []
        position = 0
        entry_price = 0
        entry_date = None
        trade_id = 0
        
        equity = [initial_capital]
        cash = initial_capital
        holding_value = 0
        
        for i in range(slow_period, len(df)):
            row = df.iloc[i]
            prev_row = df.iloc[i - 1]
            current_date = row["日期"].to_pydatetime()
            
            # 计算当前权益
            if position > 0:
                holding_value = position * row["收盘"]
            current_equity = cash + holding_value
            equity.append(current_equity)
            
            # 金叉买入
            if (prev_row["fast_ma"] <= prev_row["slow_ma"] and 
                row["fast_ma"] > row["slow_ma"] and position == 0):
                
                # 计算买入数量（使用80%资金）
                buy_price = row["收盘"]
                volume = int(cash * 0.8 / buy_price / 100) * 100
                if volume >= 100:
                    trade_id += 1
                    commission = buy_price * volume * commission_rate
                    
                    trade = TradeRecord(
                        trade_id=f"T{trade_id:06d}",
                        order_id=f"O{trade_id:06d}",
                        symbol=code,
                        exchange=exchange,
                        direction=Direction.LONG,
                        offset=Offset.OPEN,
                        price=round(buy_price, 2),
                        volume=volume,
                        commission=round(commission, 2),
                        datetime=current_date,
                    )
                    trades.append(trade)
                    
                    position = volume
                    entry_price = buy_price
                    entry_date = current_date
                    cash -= (buy_price * volume + commission)
                    holding_value = position * buy_price
            
            # 死叉卖出
            elif (prev_row["fast_ma"] > prev_row["slow_ma"] and 
                  row["fast_ma"] <= row["slow_ma"] and position > 0):
                
                sell_price = row["收盘"]
                trade_id += 1
                commission = sell_price * position * commission_rate
                
                trade = TradeRecord(
                    trade_id=f"T{trade_id:06d}",
                    order_id=f"O{trade_id:06d}",
                    symbol=code,
                    exchange=exchange,
                    direction=Direction.SHORT,
                    offset=Offset.CLOSE,
                    price=round(sell_price, 2),
                    volume=position,
                    commission=round(commission, 2),
                    datetime=current_date,
                )
                trades.append(trade)
                
                cash += (sell_price * position - commission)
                position = 0
                holding_value = 0
        
        # 最终权益
        if len(equity) == 0:
            equity = [initial_capital]
        final_equity = equity[-1]
        
        # 计算回撤
        peak = equity[0]
        drawdown = []
        for e in equity:
            peak = max(peak, e)
            dd = (peak - e) / peak if peak > 0 else 0
            drawdown.append(dd)
        
        # 计算日收益率
        daily_returns = []
        for i in range(1, len(equity)):
            if equity[i-1] > 0:
                ret = (equity[i] - equity[i-1]) / equity[i-1]
                daily_returns.append(ret)
        
        # 计算统计数据
        total_trades = len(trades) // 2
        
        # 计算盈亏次数
        winning_trades = 0
        losing_trades = 0
        gross_profit = 0
        gross_loss = 0
        
        for i in range(0, len(trades) - 1, 2):
            if i + 1 < len(trades):
                buy_trade = trades[i]
                sell_trade = trades[i + 1]
                pnl = (sell_trade.price - buy_trade.price) * buy_trade.volume
                pnl -= (buy_trade.commission + sell_trade.commission)
                if pnl > 0:
                    winning_trades += 1
                    gross_profit += pnl
                else:
                    losing_trades += 1
                    gross_loss += abs(pnl)
        
        # 计算总收益
        total_return = (final_equity - initial_capital) / initial_capital if initial_capital > 0 else 0
        total_pnl = final_equity - initial_capital
        
        # 计算总手续费
        total_commission = sum(t.commission for t in trades)
        
        # 获取日期范围
        start_dt = df["日期"].min().to_pydatetime()
        end_dt = df["日期"].max().to_pydatetime()
        duration_days = (end_dt - start_dt).days
        
        # 计算年化收益率
        years = duration_days / 365 if duration_days > 0 else 1
        annual_return = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0
        
        # 计算波动率
        if daily_returns:
            mean_return = sum(daily_returns) / len(daily_returns)
            variance = sum((r - mean_return) ** 2 for r in daily_returns) / len(daily_returns)
            volatility = (variance ** 0.5) * (252 ** 0.5)
        else:
            volatility = 0
        
        # 夏普比率
        risk_free_rate = 0.03
        sharpe_ratio = (annual_return - risk_free_rate) / volatility if volatility > 0 else 0
        
        max_dd = max(drawdown) if drawdown else 0
        
        result = BacktestResult(
            strategy_name=f"{strategy_name} ({stock_name}) [真实数据]",
            start_date=start_dt,
            end_date=end_dt,
            duration_days=duration_days,
            initial_capital=initial_capital,
            final_equity=final_equity,
            total_return=total_return,
            annual_return=annual_return,
            max_drawdown=max_dd,
            max_drawdown_duration=30,
            volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sharpe_ratio * 1.2,
            calmar_ratio=annual_return / max_dd if max_dd > 0 else 0,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            win_rate=winning_trades / total_trades if total_trades > 0 else 0,
            total_pnl=total_pnl,
            gross_profit=gross_profit,
            gross_loss=gross_loss,
            profit_factor=gross_profit / gross_loss if gross_loss > 0 else 0,
            avg_trade_pnl=total_pnl / total_trades if total_trades > 0 else 0,
            avg_winning_trade=gross_profit / winning_trades if winning_trades > 0 else 0,
            avg_losing_trade=gross_loss / losing_trades if losing_trades > 0 else 0,
            avg_trade_duration=(fast_period + slow_period) // 2,
            max_consecutive_wins=0,
            max_consecutive_losses=0,
            largest_winning_trade=0,
            largest_losing_trade=0,
            total_commission=total_commission,
            total_slippage=0,
            equity_curve=equity,
            drawdown_curve=drawdown,
            daily_returns=daily_returns,
        )
        
        self._result_widget.set_result(result, trades=trades)
        self._status_label.setText(f"回测完成: {total_trades} 笔交易, 收益率 {total_return*100:.2f}%")
    
    def _show_mock_result(self):
        """显示模拟结果（基于用户输入参数）"""
        from ..backtest.analyzer import BacktestResult
        from ..backtest.portfolio import TradeRecord
        from ..core.constants import Direction, Offset
        import random
        from datetime import timedelta
        
        # ============ 获取用户输入的参数 ============
        symbol = self._symbol_input.text().strip()
        strategy_name = self._strategy_combo.currentText()
        start_date = self._start_date.date().toPyDate()
        end_date = self._end_date.date().toPyDate()
        initial_capital = self._capital_spin.value()
        commission_rate = self._commission_spin.value()
        fast_period = self._fast_ma.value()
        slow_period = self._slow_ma.value()
        
        # 解析股票代码
        if "." in symbol:
            code = symbol.split(".")[0]
            exchange_suffix = symbol.split(".")[1]
        else:
            code = symbol
            exchange_suffix = "SH" if code.startswith("6") else "SZ"
        
        exchange = "SSE" if exchange_suffix in ["SH", "SS"] else "SZSE"
        
        # 股票名称映射（常见股票）
        stock_names = {
            "000001": "平安银行", "600519": "贵州茅台", "000858": "五粮液",
            "601318": "中国平安", "600036": "招商银行", "300750": "宁德时代",
            "002594": "比亚迪", "600900": "长江电力", "000333": "美的集团",
            "600276": "恒瑞医药", "000651": "格力电器", "601398": "工商银行",
        }
        stock_name = stock_names.get(code, f"股票{code}")
        
        # 股票价格范围（模拟）
        price_ranges = {
            "000001": (10, 15), "600519": (1700, 1900), "000858": (140, 170),
            "601318": (42, 55), "600036": (32, 42), "300750": (160, 220),
            "002594": (230, 290), "600900": (25, 32), "000333": (55, 70),
            "600276": (40, 55), "000651": (35, 48), "601398": (4.5, 5.5),
        }
        low_price, high_price = price_ranges.get(code, (20, 30))
        
        # ============ 计算回测天数 ============
        start_dt = datetime(start_date.year, start_date.month, start_date.day)
        end_dt = datetime(end_date.year, end_date.month, end_date.day)
        duration_days = (end_dt - start_dt).days
        trading_days = int(duration_days * 5 / 7)  # 大约交易日
        
        # ============ 生成模拟权益曲线 ============
        equity = [initial_capital]
        for i in range(trading_days):
            change = random.uniform(-0.02, 0.025)
            equity.append(equity[-1] * (1 + change))
        
        # 生成回撤曲线
        peak = equity[0]
        drawdown = []
        for e in equity:
            peak = max(peak, e)
            dd = (peak - e) / peak
            drawdown.append(dd)
        
        # 生成日收益率
        daily_returns = []
        for i in range(1, len(equity)):
            ret = (equity[i] - equity[i-1]) / equity[i-1]
            daily_returns.append(ret)
        
        # ============ 生成模拟交易记录（基于用户选择的股票）============
        mock_trades = []
        
        # 计算交易次数（根据回测时长）
        num_trades = max(10, min(100, duration_days // 7))  # 每周约1笔交易
        
        for i in range(num_trades):
            # 计算交易日期（在用户选择的范围内）
            trade_offset = int((duration_days / num_trades) * i)
            buy_date = start_dt + timedelta(days=trade_offset + random.randint(0, 3))
            
            # 确保不超过结束日期
            if buy_date >= end_dt:
                break
            
            # 买入
            buy_price = random.uniform(low_price, high_price)
            # 根据资金计算合理的交易量
            max_volume = int(initial_capital * 0.1 / buy_price / 100) * 100
            volume = max(100, min(max_volume, random.choice([100, 200, 300, 500, 1000])))
            
            buy_trade = TradeRecord(
                trade_id=f"T{i*2+1:06d}",
                order_id=f"O{i*2+1:06d}",
                symbol=code,
                exchange=exchange,
                direction=Direction.LONG,
                offset=Offset.OPEN,
                price=round(buy_price, 2),
                volume=volume,
                commission=round(buy_price * volume * commission_rate, 2),
                datetime=buy_date,
            )
            mock_trades.append(buy_trade)
            
            # 卖出（随机盈亏，胜率约58%）
            if random.random() < 0.58:
                sell_price = buy_price * random.uniform(1.02, 1.15)
            else:
                sell_price = buy_price * random.uniform(0.92, 0.99)
            
            # 持仓天数
            hold_days = random.randint(fast_period, slow_period)
            sell_date = buy_date + timedelta(days=hold_days)
            
            # 确保卖出日期不超过结束日期
            if sell_date > end_dt:
                sell_date = end_dt - timedelta(days=1)
            
            sell_trade = TradeRecord(
                trade_id=f"T{i*2+2:06d}",
                order_id=f"O{i*2+2:06d}",
                symbol=code,
                exchange=exchange,
                direction=Direction.SHORT,
                offset=Offset.CLOSE,
                price=round(sell_price, 2),
                volume=volume,
                commission=round(sell_price * volume * commission_rate, 2),
                datetime=sell_date,
            )
            mock_trades.append(sell_trade)
        
        # 按时间排序
        mock_trades.sort(key=lambda t: t.datetime)
        
        # ============ 计算统计数据 ============
        total_trades = len(mock_trades) // 2
        winning_trades = int(total_trades * 0.58)
        losing_trades = total_trades - winning_trades
        final_equity = equity[-1]
        total_return = (final_equity - initial_capital) / initial_capital
        total_pnl = final_equity - initial_capital
        
        # 计算总手续费
        total_commission = sum(t.commission for t in mock_trades)
        
        # 计算年化收益率
        years = duration_days / 365
        annual_return = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0
        
        # 计算波动率
        if daily_returns:
            import math
            volatility = (sum((r - sum(daily_returns)/len(daily_returns))**2 for r in daily_returns) / len(daily_returns)) ** 0.5 * (252 ** 0.5)
        else:
            volatility = 0
        
        # 夏普比率
        risk_free_rate = 0.03
        sharpe_ratio = (annual_return - risk_free_rate) / volatility if volatility > 0 else 0
        
        result = BacktestResult(
            strategy_name=f"{strategy_name} ({stock_name})",
            start_date=start_dt,
            end_date=end_dt,
            duration_days=duration_days,
            initial_capital=initial_capital,
            final_equity=final_equity,
            total_return=total_return,
            annual_return=annual_return,
            max_drawdown=max(drawdown) if drawdown else 0,
            max_drawdown_duration=30,
            volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sharpe_ratio * 1.2,  # 简化计算
            calmar_ratio=annual_return / max(drawdown) if max(drawdown) > 0 else 0,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            win_rate=winning_trades / total_trades if total_trades > 0 else 0,
            total_pnl=total_pnl,
            gross_profit=abs(total_pnl) if total_pnl > 0 else abs(total_pnl) * 0.6,
            gross_loss=abs(total_pnl) * 0.4 if total_pnl > 0 else abs(total_pnl),
            profit_factor=1.5 if total_pnl > 0 else 0.7,
            avg_trade_pnl=total_pnl / total_trades if total_trades > 0 else 0,
            avg_winning_trade=total_pnl * 1.5 / winning_trades if winning_trades > 0 else 0,
            avg_losing_trade=total_pnl * 0.5 / losing_trades if losing_trades > 0 else 0,
            avg_trade_duration=(fast_period + slow_period) // 2,
            max_consecutive_wins=random.randint(4, 8),
            max_consecutive_losses=random.randint(2, 4),
            largest_winning_trade=total_pnl * 0.15 if total_pnl > 0 else 0,
            largest_losing_trade=abs(total_pnl * 0.08),
            total_commission=total_commission,
            total_slippage=0,
            equity_curve=equity,
            drawdown_curve=drawdown,
            daily_returns=daily_returns,
        )
        
        self._result_widget.set_result(result, trades=mock_trades)


class MarketWidget(QWidget):
    """行情页面"""
    
    def __init__(self):
        super().__init__()
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        self._symbol_input = QLineEdit()
        self._symbol_input.setPlaceholderText("输入标的代码...")
        self._symbol_input.setMaximumWidth(200)
        toolbar.addWidget(self._symbol_input)
        
        self._search_btn = QPushButton("🔍 搜索")
        toolbar.addWidget(self._search_btn)
        
        toolbar.addStretch()
        
        self._interval_combo = QComboBox()
        self._interval_combo.addItems(["1分钟", "5分钟", "15分钟", "30分钟", "1小时", "日线", "周线"])
        self._interval_combo.setCurrentIndex(5)
        toolbar.addWidget(QLabel("周期:"))
        toolbar.addWidget(self._interval_combo)
        
        layout.addLayout(toolbar)
        
        # K线图表
        self._chart = KLineChart()
        layout.addWidget(self._chart)


class StrategyWidget(QWidget):
    """策略页面"""
    
    def __init__(self):
        super().__init__()
        self._init_ui()
    
    def _init_ui(self):
        layout = QHBoxLayout(self)
        
        # 左侧：策略列表
        left_widget = QWidget()
        left_widget.setMaximumWidth(300)
        left_layout = QVBoxLayout(left_widget)
        
        left_layout.addWidget(QLabel("📚 策略库"))
        
        self._strategy_list = QListWidget()
        strategies = [
            "📈 双均线策略",
            "📊 MACD策略",
            "📉 布林带策略",
            "🔄 动量策略",
            "⚡ 突破策略",
            "🎯 网格策略",
        ]
        for s in strategies:
            self._strategy_list.addItem(s)
        left_layout.addWidget(self._strategy_list)
        
        btn_layout = QHBoxLayout()
        self._add_btn = QPushButton("➕ 新建")
        self._edit_btn = QPushButton("✏️ 编辑")
        btn_layout.addWidget(self._add_btn)
        btn_layout.addWidget(self._edit_btn)
        left_layout.addLayout(btn_layout)
        
        layout.addWidget(left_widget)
        
        # 右侧：策略详情
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        # 策略代码编辑器
        code_group = QGroupBox("💻 策略代码")
        code_layout = QVBoxLayout(code_group)
        
        self._code_editor = QTextEdit()
        self._code_editor.setStyleSheet("""
            QTextEdit {
                font-family: "Consolas", "Courier New", monospace;
                font-size: 13px;
            }
        """)
        self._code_editor.setPlainText('''"""
双均线交叉策略

当快线上穿慢线时买入，下穿时卖出
"""

class MACrossStrategy(Strategy):
    """双均线策略"""
    
    # 参数定义
    fast_period = 5
    slow_period = 20
    
    def on_init(self):
        """初始化"""
        self.fast_ma = self.indicator(SMA, self.fast_period)
        self.slow_ma = self.indicator(SMA, self.slow_period)
    
    def on_bar(self, bar):
        """K线回调"""
        if self.fast_ma[-1] > self.slow_ma[-1]:
            if self.fast_ma[-2] <= self.slow_ma[-2]:
                # 金叉买入
                self.buy(bar.close, 100)
        else:
            if self.fast_ma[-2] > self.slow_ma[-2]:
                # 死叉卖出
                self.sell(bar.close, self.position)
''')
        code_layout.addWidget(self._code_editor)
        
        right_layout.addWidget(code_group)
        
        layout.addWidget(right_widget)


class SettingsWidget(QWidget):
    """设置页面"""
    
    def __init__(self):
        super().__init__()
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        # 常规设置
        general_group = QGroupBox("⚙️ 常规设置")
        general_layout = QFormLayout(general_group)
        
        self._theme_combo = QComboBox()
        self._theme_combo.addItems(["深色主题", "浅色主题"])
        general_layout.addRow("界面主题:", self._theme_combo)
        
        self._language_combo = QComboBox()
        self._language_combo.addItems(["简体中文", "English"])
        general_layout.addRow("语言:", self._language_combo)
        
        layout.addWidget(general_group)
        
        # 交易设置
        trading_group = QGroupBox("💹 交易设置")
        trading_layout = QFormLayout(trading_group)
        
        self._gateway_combo = QComboBox()
        self._gateway_combo.addItems(["模拟交易", "实盘交易"])
        trading_layout.addRow("交易模式:", self._gateway_combo)
        
        self._default_volume = QSpinBox()
        self._default_volume.setRange(100, 10000)
        self._default_volume.setValue(100)
        trading_layout.addRow("默认数量:", self._default_volume)
        
        layout.addWidget(trading_group)
        
        # 风险设置
        risk_group = QGroupBox("⚠️ 风险控制")
        risk_layout = QFormLayout(risk_group)
        
        self._max_position = QDoubleSpinBox()
        self._max_position.setRange(0, 100)
        self._max_position.setValue(30)
        self._max_position.setSuffix(" %")
        risk_layout.addRow("单品种最大仓位:", self._max_position)
        
        self._max_drawdown = QDoubleSpinBox()
        self._max_drawdown.setRange(0, 100)
        self._max_drawdown.setValue(15)
        self._max_drawdown.setSuffix(" %")
        risk_layout.addRow("最大回撤限制:", self._max_drawdown)
        
        self._daily_loss = QDoubleSpinBox()
        self._daily_loss.setRange(0, 100)
        self._daily_loss.setValue(3)
        self._daily_loss.setSuffix(" %")
        risk_layout.addRow("日亏损限制:", self._daily_loss)
        
        layout.addWidget(risk_group)
        
        layout.addStretch()
        
        # 保存按钮
        save_btn = QPushButton("💾 保存设置")
        save_btn.setMaximumWidth(200)
        layout.addWidget(save_btn, alignment=Qt.AlignmentFlag.AlignRight)


class MainWindow(QMainWindow):
    """
    QuantTrader 主窗口
    """
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("📊 QuantTrader - 量化交易系统 v1.0")
        self.setMinimumSize(1400, 900)
        
        # 设置样式
        self.setStyleSheet(StyleSheet.DARK_THEME)
        
        self._init_ui()
        self._init_menu()
        self._init_toolbar()
        self._init_statusbar()
        
        # 定时器更新
        self._timer = QTimer()
        self._timer.timeout.connect(self._update_status)
        self._timer.start(1000)
    
    def _init_ui(self):
        """初始化UI"""
        # 中央部件
        central = QWidget()
        self.setCentralWidget(central)
        
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 主选项卡
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        
        # 各页面
        self._dashboard = DashboardWidget()
        self._smart_picker = SmartPickerWidget()  # 智能选股面板
        self._monitor = MonitorDashboard()  # 监控面板
        self._advisor = RecommendationWidget()  # 买卖推荐面板
        self._market = MarketWidget()
        self._backtest = BacktestWidget()
        self._strategy = StrategyWidget()
        self._settings = SettingsWidget()
        
        self._tabs.addTab(self._dashboard, "🏠 仪表板")
        self._tabs.addTab(self._smart_picker, "🎯 智能选股")  # 智能选股选项卡
        self._tabs.addTab(self._monitor, "📡 实时监控")  # 监控选项卡
        self._tabs.addTab(self._advisor, "💡 买卖推荐")  # 买卖推荐选项卡
        self._tabs.addTab(self._market, "📈 行情")
        self._tabs.addTab(self._backtest, "📊 回测")
        self._tabs.addTab(self._strategy, "🤖 策略")
        self._tabs.addTab(self._settings, "⚙️ 设置")
        
        layout.addWidget(self._tabs)
    
    def _init_menu(self):
        """初始化菜单"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("📁 文件")
        file_menu.addAction("新建策略", self._new_strategy)
        file_menu.addAction("打开策略", self._open_strategy)
        file_menu.addAction("保存策略", self._save_strategy)
        file_menu.addSeparator()
        file_menu.addAction("导出报告", self._export_report)
        file_menu.addSeparator()
        file_menu.addAction("退出", self.close)
        
        # 交易菜单
        trade_menu = menubar.addMenu("💹 交易")
        trade_menu.addAction("连接交易", self._connect_trading)
        trade_menu.addAction("断开连接", self._disconnect_trading)
        trade_menu.addSeparator()
        trade_menu.addAction("手动下单", self._manual_order)
        trade_menu.addAction("撤销全部", self._cancel_all)
        
        # 策略菜单
        strategy_menu = menubar.addMenu("🤖 策略")
        strategy_menu.addAction("启动策略", self._start_strategy)
        strategy_menu.addAction("停止策略", self._stop_strategy)
        strategy_menu.addSeparator()
        strategy_menu.addAction("策略管理", self._manage_strategies)
        
        # 帮助菜单
        help_menu = menubar.addMenu("❓ 帮助")
        help_menu.addAction("使用文档", self._show_docs)
        help_menu.addAction("关于", self._show_about)
    
    def _init_toolbar(self):
        """初始化工具栏"""
        toolbar = QToolBar()
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        
        # 连接状态
        self._connect_btn = QPushButton("🔌 连接交易")
        self._connect_btn.clicked.connect(self._connect_trading)
        toolbar.addWidget(self._connect_btn)
        
        toolbar.addSeparator()
        
        # 策略控制
        self._start_btn = QPushButton("▶️ 启动策略")
        self._start_btn.clicked.connect(self._start_strategy)
        toolbar.addWidget(self._start_btn)
        
        self._stop_btn = QPushButton("⏹️ 停止策略")
        self._stop_btn.clicked.connect(self._stop_strategy)
        self._stop_btn.setEnabled(False)
        toolbar.addWidget(self._stop_btn)
        
        toolbar.addSeparator()
        
        # 快速操作
        self._refresh_btn = QPushButton("🔄 刷新数据")
        toolbar.addWidget(self._refresh_btn)
    
    def _init_statusbar(self):
        """初始化状态栏"""
        statusbar = self.statusBar()
        
        # 连接状态
        self._conn_label = QLabel("🔴 未连接")
        statusbar.addWidget(self._conn_label)
        
        statusbar.addWidget(QLabel(" | "))
        
        # 策略状态
        self._strategy_label = QLabel("🤖 策略: 未运行")
        statusbar.addWidget(self._strategy_label)
        
        statusbar.addWidget(QLabel(" | "))
        
        # 时间
        self._time_label = QLabel()
        statusbar.addPermanentWidget(self._time_label)
    
    def _update_status(self):
        """更新状态栏"""
        time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._time_label.setText(f"时间: {time_str}")
    
    # 菜单动作
    def _new_strategy(self):
        pass
    
    def _open_strategy(self):
        pass
    
    def _save_strategy(self):
        pass
    
    def _export_report(self):
        pass
    
    def _connect_trading(self):
        self._conn_label.setText("🟢 已连接 (模拟)")
        self._connect_btn.setText("🔌 断开连接")
        self._dashboard.add_log("已连接到模拟交易服务器")
    
    def _disconnect_trading(self):
        self._conn_label.setText("🔴 未连接")
        self._connect_btn.setText("🔌 连接交易")
    
    def _manual_order(self):
        pass
    
    def _cancel_all(self):
        pass
    
    def _start_strategy(self):
        self._strategy_label.setText("🤖 策略: 运行中")
        self._start_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self._dashboard.add_log("策略已启动")
    
    def _stop_strategy(self):
        self._strategy_label.setText("🤖 策略: 已停止")
        self._start_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)
        self._dashboard.add_log("策略已停止")
    
    def _manage_strategies(self):
        self._tabs.setCurrentWidget(self._strategy)
    
    def _show_docs(self):
        QMessageBox.information(self, "使用文档", "文档地址: https://quanttrader.readthedocs.io")
    
    def _show_about(self):
        QMessageBox.about(
            self,
            "关于 QuantTrader",
            """<h2>📊 QuantTrader v1.0</h2>
            <p>专业的量化交易系统</p>
            <p>功能特性:</p>
            <ul>
                <li>📈 实时行情显示</li>
                <li>📊 历史回测分析</li>
                <li>🤖 策略自动交易</li>
                <li>⚠️ 风险控制管理</li>
            </ul>
            <p>© 2025 QuantTrader Team</p>
            """
        )


def run_app():
    """运行应用"""
    app = QApplication(sys.argv)
    
    # 设置应用信息
    app.setApplicationName("QuantTrader")
    app.setOrganizationName("QuantTrader")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()