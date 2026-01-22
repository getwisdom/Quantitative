# -*- coding: utf-8 -*-
"""
实时监控模块集成界面

集成个股监控、北向资金、板块轮动等功能

Author: QuantTrader Team
Date: 2026-01-21
"""

from datetime import datetime
from typing import Dict, List, Optional
import logging

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QSplitter,
    QLabel, QPushButton, QLineEdit, QGroupBox, QTableWidget, 
    QTableWidgetItem, QHeaderView, QTextEdit, QFrame, QComboBox,
    QSpinBox, QDoubleSpinBox, QMessageBox, QMenu, QDialog,
    QFormLayout, QDialogButtonBox, QCheckBox, QProgressBar,
    QListWidget, QListWidgetItem
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QColor, QAction, QFont, QBrush

logger = logging.getLogger(__name__)


class MonitorThread(QThread):
    """监控线程基类"""
    data_updated = pyqtSignal(object)
    error_occurred = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self._running = False


class KLineSignalThread(MonitorThread):
    """K线信号监控线程"""
    signal_triggered = pyqtSignal(object)  # TechnicalSignal
    
    def __init__(self, check_interval: float = 60.0):
        super().__init__()
        self._check_interval = check_interval
        self._monitor = None
    
    def run(self):
        try:
            from ..signal.kline_signal_monitor import KLineSignalMonitor
            
            self._monitor = KLineSignalMonitor(check_interval=self._check_interval)
            self._monitor.set_signal_callback(lambda sig: self.signal_triggered.emit(sig))
            
            self._running = True
            self._monitor.start()
            
            while self._running:
                self.msleep(100)
                
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def stop(self):
        self._running = False
        if self._monitor:
            self._monitor.stop()
    
    def add_stock(self, code: str) -> bool:
        if self._monitor:
            return self._monitor.add_stock(code)
        return False
    
    def remove_stock(self, code: str) -> bool:
        if self._monitor:
            return self._monitor.remove_stock(code)
        return False
    
    def check_stock_now(self, code: str):
        """立即检测某只股票"""
        if self._monitor:
            return self._monitor.check_stock_now(code)
        return []


class StockMonitorThread(MonitorThread):
    """个股监控线程"""
    alert_triggered = pyqtSignal(str, object, str, str)  # code, quote, type, message
    
    def __init__(self, refresh_interval: float = 3.0):
        super().__init__()
        self._refresh_interval = refresh_interval
        self._monitor = None
    
    def run(self):
        try:
            from ..signal.stock_monitor import StockMonitor
            
            self._monitor = StockMonitor(refresh_interval=self._refresh_interval)
            
            # 设置回调
            self._monitor.set_quote_callback(lambda quotes: self.data_updated.emit(quotes))
            self._monitor.set_alert_callback(
                lambda code, quote, alert_type, msg: self.alert_triggered.emit(code, quote, alert_type.value, msg)
            )
            
            self._running = True
            self._monitor.start()
            
            # 保持线程运行
            while self._running:
                self.msleep(100)
                
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def stop(self):
        self._running = False
        if self._monitor:
            self._monitor.stop()
    
    def add_stock(self, code: str) -> bool:
        if self._monitor:
            return self._monitor.add_stock(code)
        return False
    
    def remove_stock(self, code: str) -> bool:
        if self._monitor:
            return self._monitor.remove_stock(code)
        return False
    
    def get_watchlist(self) -> List[str]:
        if self._monitor:
            return self._monitor.get_watchlist()
        return []
    
    def set_alert(self, code: str, **kwargs):
        if self._monitor:
            self._monitor.set_alert(code, **kwargs)


class NorthFlowThread(MonitorThread):
    """北向资金监控线程"""
    alert_triggered = pyqtSignal(object, str)  # data, message
    
    def __init__(self, refresh_interval: float = 5.0):
        super().__init__()
        self._refresh_interval = refresh_interval
        self._monitor = None
    
    def run(self):
        try:
            from ..signal.north_flow_monitor import NorthFlowMonitor
            
            self._monitor = NorthFlowMonitor(refresh_interval=self._refresh_interval)
            self._monitor.set_callback(lambda data: self.data_updated.emit(data))
            self._monitor.set_alert_callback(
                lambda data, msg: self.alert_triggered.emit(data, msg)
            )
            
            self._running = True
            self._monitor.start()
            
            while self._running:
                self.msleep(100)
                
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def stop(self):
        self._running = False
        if self._monitor:
            self._monitor.stop()
    
    def get_history(self):
        if self._monitor:
            return self._monitor.get_daily_history()
        return []


class SectorMonitorThread(MonitorThread):
    """板块监控线程"""
    
    def __init__(self, refresh_interval: float = 5.0):
        super().__init__()
        self._refresh_interval = refresh_interval
        self._monitor = None
    
    def run(self):
        try:
            from ..signal.sector_monitor import SectorMonitor
            
            self._monitor = SectorMonitor(refresh_interval=self._refresh_interval)
            self._monitor.set_callback(
                lambda ind, con: self.data_updated.emit({'industry': ind, 'concept': con})
            )
            
            self._running = True
            self._monitor.start()
            
            while self._running:
                self.msleep(100)
                
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def stop(self):
        self._running = False
        if self._monitor:
            self._monitor.stop()


class AddStockDialog(QDialog):
    """添加股票对话框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加自选股")
        self.setMinimumWidth(350)
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        form = QFormLayout()
        
        # 股票代码
        self._code_input = QLineEdit()
        self._code_input.setPlaceholderText("例如: 600519")
        form.addRow("股票代码:", self._code_input)
        
        # 预警设置
        self._enable_alert = QCheckBox("启用价格预警")
        form.addRow("", self._enable_alert)
        
        self._price_upper = QDoubleSpinBox()
        self._price_upper.setRange(0, 99999)
        self._price_upper.setDecimals(2)
        self._price_upper.setEnabled(False)
        form.addRow("价格上限:", self._price_upper)
        
        self._price_lower = QDoubleSpinBox()
        self._price_lower.setRange(0, 99999)
        self._price_lower.setDecimals(2)
        self._price_lower.setEnabled(False)
        form.addRow("价格下限:", self._price_lower)
        
        self._enable_alert.toggled.connect(self._price_upper.setEnabled)
        self._enable_alert.toggled.connect(self._price_lower.setEnabled)
        
        layout.addLayout(form)
        
        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
    
    def get_data(self) -> dict:
        """获取输入数据"""
        data = {
            'code': self._code_input.text().strip(),
            'alert_enabled': self._enable_alert.isChecked(),
        }
        if self._enable_alert.isChecked():
            if self._price_upper.value() > 0:
                data['price_upper'] = self._price_upper.value()
            if self._price_lower.value() > 0:
                data['price_lower'] = self._price_lower.value()
        return data


class StockMonitorWidget(QWidget):
    """个股监控面板"""
    
    def __init__(self):
        super().__init__()
        self._thread: Optional[StockMonitorThread] = None
        self._watchlist: List[dict] = []  # 本地缓存的自选股列表
        self._init_ui()
        self._load_watchlist()  # 启动时加载自选股
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        self._add_btn = QPushButton("➕ 添加股票")
        self._add_btn.clicked.connect(self._add_stock)
        toolbar.addWidget(self._add_btn)
        
        self._remove_btn = QPushButton("➖ 删除选中")
        self._remove_btn.clicked.connect(self._remove_stock)
        toolbar.addWidget(self._remove_btn)
        
        toolbar.addStretch()
        
        self._status_label = QLabel("状态: 未启动")
        toolbar.addWidget(self._status_label)
        
        self._start_btn = QPushButton("▶️ 启动监控")
        self._start_btn.clicked.connect(self._toggle_monitor)
        toolbar.addWidget(self._start_btn)
        
        layout.addLayout(toolbar)
        
        # 股票列表
        self._table = QTableWidget()
        self._table.setColumnCount(9)
        self._table.setHorizontalHeaderLabels([
            "代码", "名称", "现价", "涨跌幅", "涨跌额", 
            "最高", "最低", "成交额", "状态"
        ])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self._table)
        
        # 预警日志
        log_group = QGroupBox("预警日志")
        log_layout = QVBoxLayout(log_group)
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(120)
        log_layout.addWidget(self._log_text)
        layout.addWidget(log_group)
    
    def _add_stock(self):
        """添加股票"""
        dialog = AddStockDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.get_data()
            code = data.get('code', '')
            
            if not code or len(code) != 6 or not code.isdigit():
                QMessageBox.warning(self, "错误", "请输入有效的6位股票代码")
                return
            
            if self._thread:
                if self._thread.add_stock(code):
                    self._log(f"添加自选股: {code}")
                    
                    # 设置预警
                    if data.get('alert_enabled'):
                        self._thread.set_alert(
                            code,
                            price_upper=data.get('price_upper'),
                            price_lower=data.get('price_lower')
                        )
    
    def _remove_stock(self):
        """删除选中股票"""
        rows = set(item.row() for item in self._table.selectedItems())
        if not rows:
            return
        
        codes = []
        for row in rows:
            code_item = self._table.item(row, 0)
            if code_item:
                codes.append(code_item.text())
        
        if codes and self._thread:
            for code in codes:
                self._thread.remove_stock(code)
                self._log(f"移除自选股: {code}")
    
    def _show_context_menu(self, pos):
        """显示右键菜单"""
        menu = QMenu(self)
        
        add_action = menu.addAction("添加股票")
        add_action.triggered.connect(self._add_stock)
        
        remove_action = menu.addAction("删除选中")
        remove_action.triggered.connect(self._remove_stock)
        
        menu.addSeparator()
        
        alert_action = menu.addAction("设置预警")
        alert_action.triggered.connect(self._set_alert)
        
        menu.exec(self._table.mapToGlobal(pos))
    
    def _set_alert(self):
        """设置预警"""
        rows = set(item.row() for item in self._table.selectedItems())
        if not rows:
            return
        
        # 简化：只处理第一个选中的
        row = list(rows)[0]
        code_item = self._table.item(row, 0)
        if code_item and self._thread:
            code = code_item.text()
            # TODO: 弹出预警设置对话框
            self._log(f"预警设置: {code}")
    
    def _toggle_monitor(self):
        """切换监控状态"""
        if self._thread and self._thread.isRunning():
            self._stop_monitor()
        else:
            self._start_monitor()
    
    def _start_monitor(self):
        """启动监控"""
        self._thread = StockMonitorThread()
        self._thread.data_updated.connect(self._update_table)
        self._thread.alert_triggered.connect(self._on_alert)
        self._thread.error_occurred.connect(self._on_error)
        self._thread.start()
        
        self._start_btn.setText("⏹️ 停止监控")
        self._status_label.setText("状态: 运行中")
        self._status_label.setStyleSheet("color: #00d26a;")
        self._log("个股监控已启动")
    
    def _stop_monitor(self):
        """停止监控"""
        if self._thread:
            self._thread.stop()
            self._thread.wait()
            self._thread = None
        
        self._start_btn.setText("▶️ 启动监控")
        self._status_label.setText("状态: 已停止")
        self._status_label.setStyleSheet("color: #e94560;")
        self._log("个股监控已停止")
    
    def _update_table(self, quotes: dict):
        """更新表格"""
        self._table.setRowCount(len(quotes))
        
        for row, (code, quote) in enumerate(sorted(quotes.items(), 
                                                    key=lambda x: x[1].change_pct, 
                                                    reverse=True)):
            # 颜色
            if quote.change_pct > 0:
                color = QColor("#e94560")  # 红色
            elif quote.change_pct < 0:
                color = QColor("#00d26a")  # 绿色
            else:
                color = QColor("#e0e0e0")  # 灰色
            
            items = [
                quote.code,
                quote.name,
                f"{quote.price:.2f}",
                f"{quote.change_pct:+.2f}%",
                f"{quote.change:+.2f}",
                f"{quote.high:.2f}",
                f"{quote.low:.2f}",
                self._format_amount(quote.amount),
                quote.status_icon
            ]
            
            for col, text in enumerate(items):
                item = QTableWidgetItem(str(text))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col in [2, 3, 4]:  # 价格相关列着色
                    item.setForeground(color)
                self._table.setItem(row, col, item)
    
    def _format_amount(self, amount: float) -> str:
        """格式化成交额"""
        if amount >= 1e8:
            return f"{amount/1e8:.2f}亿"
        elif amount >= 1e4:
            return f"{amount/1e4:.0f}万"
        else:
            return f"{amount:.0f}"
    
    def _on_alert(self, code: str, quote, alert_type: str, message: str):
        """预警触发"""
        self._log(f"⚠️ [{code}] {quote.name}: {alert_type} - {message}")
        
        # 播放声音提示
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except:
            pass
    
    def _on_error(self, error: str):
        """错误处理"""
        self._log(f"❌ 错误: {error}")
    
    def _log(self, message: str):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
    
    def _load_watchlist(self):
        """加载并显示自选股列表（无需启动监控）"""
        import json
        from pathlib import Path
        
        # 尝试加载 watchlist.json
        watchlist_paths = [
            Path("watchlist.json"),
            Path("config/watchlist.json"),
            Path(__file__).parent.parent.parent / "watchlist.json",
        ]
        
        stocks = []
        for path in watchlist_paths:
            if path.exists():
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        stocks = data.get('stocks', [])
                        if stocks:
                            break
                except Exception as e:
                    logger.warning(f"加载自选股失败: {e}")
        
        if not stocks:
            self._log("暂无自选股，请点击「添加股票」")
            return
        
        # 显示自选股列表（静态显示，仅代码和名称）
        self._table.setRowCount(len(stocks))
        
        for row, stock in enumerate(stocks):
            code = stock.get('code', stock) if isinstance(stock, dict) else stock
            name = stock.get('name', '--') if isinstance(stock, dict) else '--'
            
            items = [
                code,           # 代码
                name,           # 名称
                "--",           # 现价
                "--",           # 涨跌幅
                "--",           # 涨跌额
                "--",           # 最高
                "--",           # 最低
                "--",           # 成交额
                "待监控"        # 状态
            ]
            
            for col, text in enumerate(items):
                item = QTableWidgetItem(str(text))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 8:  # 状态列
                    item.setForeground(QColor("#a0a0a0"))
                self._table.setItem(row, col, item)
        
        self._log(f"已加载 {len(stocks)} 只自选股，点击「启动监控」获取实时行情")
        self._watchlist = stocks
    
    def cleanup(self):
        """清理资源"""
        self._stop_monitor()


class NorthFlowWidget(QWidget):
    """北向资金监控面板"""
    
    def __init__(self):
        super().__init__()
        self._thread: Optional[NorthFlowThread] = None
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        self._status_label = QLabel("状态: 未启动")
        toolbar.addWidget(self._status_label)
        
        toolbar.addStretch()
        
        self._start_btn = QPushButton("▶️ 启动监控")
        self._start_btn.clicked.connect(self._toggle_monitor)
        toolbar.addWidget(self._start_btn)
        
        layout.addLayout(toolbar)
        
        # 主要数据显示
        data_layout = QHBoxLayout()
        
        # 总北向
        self._total_card = self._create_data_card("北向资金净流入", "-- 亿")
        data_layout.addWidget(self._total_card)
        
        # 沪股通
        self._sh_card = self._create_data_card("沪股通", "-- 亿")
        data_layout.addWidget(self._sh_card)
        
        # 深股通
        self._sz_card = self._create_data_card("深股通", "-- 亿")
        data_layout.addWidget(self._sz_card)
        
        layout.addLayout(data_layout)
        
        # 趋势显示
        trend_group = QGroupBox("资金趋势")
        trend_layout = QVBoxLayout(trend_group)
        
        self._trend_label = QLabel("等待数据...")
        self._trend_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._trend_label.setFont(QFont("Microsoft YaHei", 14))
        trend_layout.addWidget(self._trend_label)
        
        # 可视化条
        self._flow_bar = QProgressBar()
        self._flow_bar.setRange(-100, 100)
        self._flow_bar.setValue(0)
        self._flow_bar.setTextVisible(False)
        self._flow_bar.setStyleSheet("""
            QProgressBar {
                background-color: #16213e;
                border-radius: 5px;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #e94560;
                border-radius: 5px;
            }
        """)
        trend_layout.addWidget(self._flow_bar)
        
        layout.addWidget(trend_group)
        
        # 历史数据
        history_group = QGroupBox("近期历史")
        history_layout = QVBoxLayout(history_group)
        
        self._history_table = QTableWidget()
        self._history_table.setColumnCount(4)
        self._history_table.setHorizontalHeaderLabels(["日期", "北向合计", "沪股通", "深股通"])
        self._history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._history_table.setMaximumHeight(200)
        history_layout.addWidget(self._history_table)
        
        layout.addWidget(history_group)
        
        # 预警日志
        log_group = QGroupBox("资金预警")
        log_layout = QVBoxLayout(log_group)
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(100)
        log_layout.addWidget(self._log_text)
        layout.addWidget(log_group)
    
    def _create_data_card(self, title: str, value: str) -> QFrame:
        """创建数据卡片"""
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #16213e;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        
        layout = QVBoxLayout(card)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        value_label = QLabel(value)
        value_label.setStyleSheet("color: #e0e0e0; font-size: 24px; font-weight: bold;")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setObjectName("value_label")
        layout.addWidget(value_label)
        
        return card
    
    def _toggle_monitor(self):
        """切换监控状态"""
        if self._thread and self._thread.isRunning():
            self._stop_monitor()
        else:
            self._start_monitor()
    
    def _start_monitor(self):
        """启动监控"""
        self._thread = NorthFlowThread()
        self._thread.data_updated.connect(self._update_data)
        self._thread.alert_triggered.connect(self._on_alert)
        self._thread.error_occurred.connect(self._on_error)
        self._thread.start()
        
        self._start_btn.setText("⏹️ 停止监控")
        self._status_label.setText("状态: 运行中")
        self._status_label.setStyleSheet("color: #00d26a;")
        self._log("北向资金监控已启动")
        
        # 延迟加载历史数据
        QTimer.singleShot(3000, self._load_history)
    
    def _stop_monitor(self):
        """停止监控"""
        if self._thread:
            self._thread.stop()
            self._thread.wait()
            self._thread = None
        
        self._start_btn.setText("▶️ 启动监控")
        self._status_label.setText("状态: 已停止")
        self._status_label.setStyleSheet("color: #e94560;")
        self._log("北向资金监控已停止")
    
    def _update_data(self, data):
        """更新数据显示"""
        # 更新总北向
        total_label = self._total_card.findChild(QLabel, "value_label")
        if total_label:
            sign = "+" if data.total_net >= 0 else ""
            total_label.setText(f"{sign}{data.total_net:.2f} 亿")
            color = "#e94560" if data.total_net >= 0 else "#00d26a"
            total_label.setStyleSheet(f"color: {color}; font-size: 24px; font-weight: bold;")
        
        # 更新沪股通
        sh_label = self._sh_card.findChild(QLabel, "value_label")
        if sh_label:
            sign = "+" if data.sh_net >= 0 else ""
            sh_label.setText(f"{sign}{data.sh_net:.2f} 亿")
            color = "#e94560" if data.sh_net >= 0 else "#00d26a"
            sh_label.setStyleSheet(f"color: {color}; font-size: 24px; font-weight: bold;")
        
        # 更新深股通
        sz_label = self._sz_card.findChild(QLabel, "value_label")
        if sz_label:
            sign = "+" if data.sz_net >= 0 else ""
            sz_label.setText(f"{sign}{data.sz_net:.2f} 亿")
            color = "#e94560" if data.sz_net >= 0 else "#00d26a"
            sz_label.setStyleSheet(f"color: {color}; font-size: 24px; font-weight: bold;")
        
        # 更新趋势
        self._trend_label.setText(f"{data.trend_icon} {data.trend.value}")
        
        # 更新流向条
        bar_value = int(min(max(data.total_net, -100), 100))
        self._flow_bar.setValue(bar_value)
    
    def _load_history(self):
        """加载历史数据"""
        if not self._thread:
            return
        
        history = self._thread.get_history()
        if not history:
            return
        
        # 显示最近10天
        recent = history[-10:]
        self._history_table.setRowCount(len(recent))
        
        for row, h in enumerate(reversed(recent)):
            items = [
                h.trade_date.strftime("%m-%d"),
                f"{h.total_net:+.2f}",
                f"{h.sh_net:+.2f}",
                f"{h.sz_net:+.2f}"
            ]
            
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                
                if col > 0:
                    value = float(text)
                    color = QColor("#e94560") if value >= 0 else QColor("#00d26a")
                    item.setForeground(color)
                
                self._history_table.setItem(row, col, item)
    
    def _on_alert(self, data, message: str):
        """预警触发"""
        self._log(f"⚠️ {message}")
        
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except:
            pass
    
    def _on_error(self, error: str):
        """错误处理"""
        self._log(f"❌ 错误: {error}")
    
    def _log(self, message: str):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
    
    def cleanup(self):
        """清理资源"""
        self._stop_monitor()


class SectorMonitorWidget(QWidget):
    """板块监控面板"""
    
    def __init__(self):
        super().__init__()
        self._thread: Optional[SectorMonitorThread] = None
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        self._type_combo = QComboBox()
        self._type_combo.addItems(["行业板块", "概念板块"])
        self._type_combo.currentIndexChanged.connect(self._switch_view)
        toolbar.addWidget(QLabel("板块类型:"))
        toolbar.addWidget(self._type_combo)
        
        toolbar.addStretch()
        
        self._status_label = QLabel("状态: 未启动")
        toolbar.addWidget(self._status_label)
        
        self._start_btn = QPushButton("▶️ 启动监控")
        self._start_btn.clicked.connect(self._toggle_monitor)
        toolbar.addWidget(self._start_btn)
        
        layout.addLayout(toolbar)
        
        # 板块列表
        self._table = QTableWidget()
        self._table.setColumnCount(8)
        self._table.setHorizontalHeaderLabels([
            "板块名称", "涨跌幅", "领涨股", "领涨幅", 
            "上涨数", "下跌数", "主力净流入", "热度"
        ])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setAlternatingRowColors(True)
        
        layout.addWidget(self._table)
        
        # 板块统计
        stats_layout = QHBoxLayout()
        
        self._up_label = QLabel("上涨板块: --")
        self._up_label.setStyleSheet("color: #e94560; font-weight: bold;")
        stats_layout.addWidget(self._up_label)
        
        self._down_label = QLabel("下跌板块: --")
        self._down_label.setStyleSheet("color: #00d26a; font-weight: bold;")
        stats_layout.addWidget(self._down_label)
        
        stats_layout.addStretch()
        
        self._update_time = QLabel("更新时间: --")
        stats_layout.addWidget(self._update_time)
        
        layout.addLayout(stats_layout)
        
        # 缓存数据
        self._industry_data = {}
        self._concept_data = {}
    
    def _toggle_monitor(self):
        """切换监控状态"""
        if self._thread and self._thread.isRunning():
            self._stop_monitor()
        else:
            self._start_monitor()
    
    def _start_monitor(self):
        """启动监控"""
        self._thread = SectorMonitorThread()
        self._thread.data_updated.connect(self._update_data)
        self._thread.error_occurred.connect(self._on_error)
        self._thread.start()
        
        self._start_btn.setText("⏹️ 停止监控")
        self._status_label.setText("状态: 运行中")
        self._status_label.setStyleSheet("color: #00d26a;")
    
    def _stop_monitor(self):
        """停止监控"""
        if self._thread:
            self._thread.stop()
            self._thread.wait()
            self._thread = None
        
        self._start_btn.setText("▶️ 启动监控")
        self._status_label.setText("状态: 已停止")
        self._status_label.setStyleSheet("color: #e94560;")
    
    def _update_data(self, data: dict):
        """更新数据"""
        self._industry_data = data.get('industry', {})
        self._concept_data = data.get('concept', {})
        
        self._switch_view()
        self._update_time.setText(f"更新时间: {datetime.now().strftime('%H:%M:%S')}")
    
    def _switch_view(self):
        """切换视图"""
        if self._type_combo.currentIndex() == 0:
            self._display_sectors(self._industry_data)
        else:
            self._display_sectors(self._concept_data)
    
    def _display_sectors(self, sectors: dict):
        """显示板块数据"""
        if not sectors:
            return
        
        # 按涨跌幅排序
        sorted_sectors = sorted(sectors.values(), key=lambda s: s.change_pct, reverse=True)
        
        self._table.setRowCount(len(sorted_sectors))
        
        up_count = 0
        down_count = 0
        
        for row, sector in enumerate(sorted_sectors):
            if sector.change_pct > 0:
                up_count += 1
                color = QColor("#e94560")
            elif sector.change_pct < 0:
                down_count += 1
                color = QColor("#00d26a")
            else:
                color = QColor("#e0e0e0")
            
            # 主力净流入颜色
            if sector.main_inflow > 0:
                flow_color = QColor("#e94560")
            elif sector.main_inflow < 0:
                flow_color = QColor("#00d26a")
            else:
                flow_color = QColor("#e0e0e0")
            
            items = [
                (sector.name, None),
                (f"{sector.change_pct:+.2f}%", color),
                (sector.leader_stock, None),
                (f"{sector.leader_change:+.2f}%", color),
                (str(sector.up_count), QColor("#e94560")),
                (str(sector.down_count), QColor("#00d26a")),
                (f"{sector.main_inflow:+.2f}亿", flow_color),
                (sector.heat_level, None)
            ]
            
            for col, (text, item_color) in enumerate(items):
                item = QTableWidgetItem(str(text))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if item_color:
                    item.setForeground(item_color)
                self._table.setItem(row, col, item)
        
        self._up_label.setText(f"上涨板块: {up_count}")
        self._down_label.setText(f"下跌板块: {down_count}")
    
    def _on_error(self, error: str):
        """错误处理"""
        logger.error(f"板块监控错误: {error}")
    
    def cleanup(self):
        """清理资源"""
        self._stop_monitor()


class KLineSignalWidget(QWidget):
    """K线技术信号监控面板"""
    
    def __init__(self):
        super().__init__()
        self._thread: Optional[KLineSignalThread] = None
        self._signals_history: List = []  # 历史信号
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 工具栏
        toolbar = QHBoxLayout()
        
        # 添加股票
        self._code_input = QLineEdit()
        self._code_input.setPlaceholderText("输入股票代码...")
        self._code_input.setMaximumWidth(150)
        toolbar.addWidget(self._code_input)
        
        self._add_btn = QPushButton("➕ 添加")
        self._add_btn.clicked.connect(self._add_stock)
        toolbar.addWidget(self._add_btn)
        
        self._check_btn = QPushButton("🔍 立即检测")
        self._check_btn.clicked.connect(self._check_stock_now)
        toolbar.addWidget(self._check_btn)
        
        toolbar.addStretch()
        
        self._status_label = QLabel("状态: 未启动")
        toolbar.addWidget(self._status_label)
        
        self._start_btn = QPushButton("▶️ 启动监控")
        self._start_btn.clicked.connect(self._toggle_monitor)
        toolbar.addWidget(self._start_btn)
        
        layout.addLayout(toolbar)
        
        # 信号类型说明
        info_frame = QFrame()
        info_frame.setStyleSheet("""
            QFrame {
                background-color: #16213e;
                border-radius: 5px;
                padding: 5px;
            }
        """)
        info_layout = QHBoxLayout(info_frame)
        info_layout.setContentsMargins(10, 5, 10, 5)
        
        info_layout.addWidget(QLabel("信号图标说明:"))
        info_layout.addWidget(QLabel("🔴 强买入"))
        info_layout.addWidget(QLabel("🟡 弱买入"))
        info_layout.addWidget(QLabel("🟢 强卖出"))
        info_layout.addWidget(QLabel("🔵 弱卖出"))
        info_layout.addStretch()
        
        layout.addWidget(info_frame)
        
        # 信号列表
        self._signal_table = QTableWidget()
        self._signal_table.setColumnCount(7)
        self._signal_table.setHorizontalHeaderLabels([
            "时间", "代码", "名称", "信号类型", "价格", "涨跌幅", "操作建议"
        ])
        self._signal_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._signal_table.setAlternatingRowColors(True)
        self._signal_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        
        layout.addWidget(self._signal_table)
        
        # 信号统计
        stats_layout = QHBoxLayout()
        
        self._buy_count = QLabel("买入信号: 0")
        self._buy_count.setStyleSheet("color: #e94560; font-weight: bold;")
        stats_layout.addWidget(self._buy_count)
        
        self._sell_count = QLabel("卖出信号: 0")
        self._sell_count.setStyleSheet("color: #00d26a; font-weight: bold;")
        stats_layout.addWidget(self._sell_count)
        
        stats_layout.addStretch()
        
        self._last_check = QLabel("最后检测: --")
        stats_layout.addWidget(self._last_check)
        
        layout.addLayout(stats_layout)
        
        # 信号日志
        log_group = QGroupBox("📋 信号日志")
        log_layout = QVBoxLayout(log_group)
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(150)
        log_layout.addWidget(self._log_text)
        layout.addWidget(log_group)
    
    def _add_stock(self):
        """添加监控股票"""
        code = self._code_input.text().strip()
        if not code or len(code) != 6 or not code.isdigit():
            QMessageBox.warning(self, "错误", "请输入有效的6位股票代码")
            return
        
        if self._thread:
            if self._thread.add_stock(code):
                self._log(f"添加监控: {code}")
                self._code_input.clear()
            else:
                QMessageBox.warning(self, "错误", "添加失败")
        else:
            # 未启动时保存到配置
            try:
                from ..signal.kline_signal_monitor import KLineSignalMonitor
                monitor = KLineSignalMonitor()
                monitor.add_stock(code)
                self._log(f"添加监控: {code} (将在启动后生效)")
                self._code_input.clear()
            except Exception as e:
                self._log(f"添加失败: {e}")
    
    def _check_stock_now(self):
        """立即检测当前输入的股票"""
        code = self._code_input.text().strip()
        if not code or len(code) != 6 or not code.isdigit():
            QMessageBox.warning(self, "错误", "请输入有效的6位股票代码")
            return
        
        self._log(f"正在检测 {code} 的技术信号...")
        
        try:
            from ..signal.kline_signal_monitor import KLineSignalMonitor
            
            monitor = KLineSignalMonitor()
            signals = monitor.check_stock_now(code)
            
            if signals:
                for signal in signals:
                    self._on_signal(signal)
                self._log(f"检测完成: {code} 发现 {len(signals)} 个信号")
            else:
                self._log(f"检测完成: {code} 暂无新信号")
                
        except Exception as e:
            self._log(f"检测失败: {e}")
    
    def _toggle_monitor(self):
        """切换监控状态"""
        if self._thread and self._thread.isRunning():
            self._stop_monitor()
        else:
            self._start_monitor()
    
    def _start_monitor(self):
        """启动监控"""
        self._thread = KLineSignalThread()
        self._thread.signal_triggered.connect(self._on_signal)
        self._thread.error_occurred.connect(self._on_error)
        self._thread.start()
        
        self._start_btn.setText("⏹️ 停止监控")
        self._status_label.setText("状态: 运行中")
        self._status_label.setStyleSheet("color: #00d26a;")
        self._log("K线信号监控已启动 (每日15:00-16:00自动检测)")
    
    def _stop_monitor(self):
        """停止监控"""
        if self._thread:
            self._thread.stop()
            self._thread.wait()
            self._thread = None
        
        self._start_btn.setText("▶️ 启动监控")
        self._status_label.setText("状态: 已停止")
        self._status_label.setStyleSheet("color: #e94560;")
        self._log("K线信号监控已停止")
    
    def _on_signal(self, signal):
        """收到信号"""
        # 添加到历史
        self._signals_history.insert(0, signal)
        if len(self._signals_history) > 100:
            self._signals_history = self._signals_history[:100]
        
        # 更新表格
        row = 0
        self._signal_table.insertRow(row)
        
        # 颜色
        if signal.is_buy:
            color = QColor("#e94560")  # 红色 - 买入
            advice = "建议关注" if signal.strength >= 2 else "可关注"
        else:
            color = QColor("#00d26a")  # 绿色 - 卖出
            advice = "建议减仓" if signal.strength >= 2 else "注意风险"
        
        items = [
            signal.signal_time.strftime("%m-%d %H:%M"),
            signal.code,
            signal.name,
            f"{signal.icon} {signal.signal_type.value}",
            f"{signal.price:.2f}",
            f"{signal.change_pct:+.2f}%",
            advice
        ]
        
        for col, text in enumerate(items):
            item = QTableWidgetItem(str(text))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if col in [4, 5]:  # 价格和涨跌幅
                item.setForeground(color)
            elif col == 6:  # 操作建议
                item.setForeground(color)
                item.setFont(QFont("Microsoft YaHei", 9, QFont.Weight.Bold))
            self._signal_table.setItem(row, col, item)
        
        # 更新统计
        buy_count = sum(1 for s in self._signals_history if s.is_buy)
        sell_count = len(self._signals_history) - buy_count
        self._buy_count.setText(f"买入信号: {buy_count}")
        self._sell_count.setText(f"卖出信号: {sell_count}")
        self._last_check.setText(f"最后检测: {datetime.now().strftime('%H:%M:%S')}")
        
        # 日志
        self._log(signal.signal_text)
        
        # 声音提示
        try:
            import winsound
            if signal.strength >= 2:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except:
            pass
    
    def _on_error(self, error: str):
        """错误处理"""
        self._log(f"❌ 错误: {error}")
    
    def _log(self, message: str):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
    
    def cleanup(self):
        """清理资源"""
        self._stop_monitor()


class MonitorDashboard(QWidget):
    """
    综合监控仪表板
    
    集成个股监控、北向资金、板块轮动、K线信号等功能
    """
    
    def __init__(self):
        super().__init__()
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 顶部信息栏
        info_bar = QHBoxLayout()
        
        self._market_label = QLabel("📊 A股实时监控系统")
        self._market_label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        info_bar.addWidget(self._market_label)
        
        info_bar.addStretch()
        
        self._time_label = QLabel()
        info_bar.addWidget(self._time_label)
        
        layout.addLayout(info_bar)
        
        # 选项卡
        self._tabs = QTabWidget()
        
        # 个股监控
        self._stock_widget = StockMonitorWidget()
        self._tabs.addTab(self._stock_widget, "📈 个股监控")
        
        # K线信号监控 (新增)
        self._kline_widget = KLineSignalWidget()
        self._tabs.addTab(self._kline_widget, "📊 K线信号")
        
        # 北向资金
        self._north_widget = NorthFlowWidget()
        self._tabs.addTab(self._north_widget, "💰 北向资金")
        
        # 板块监控
        self._sector_widget = SectorMonitorWidget()
        self._tabs.addTab(self._sector_widget, "🏭 板块轮动")
        
        layout.addWidget(self._tabs)
        
        # 时间更新
        self._timer = QTimer()
        self._timer.timeout.connect(self._update_time)
        self._timer.start(1000)
        self._update_time()
    
    def _update_time(self):
        """更新时间"""
        now = datetime.now()
        self._time_label.setText(f"🕐 {now.strftime('%Y-%m-%d %H:%M:%S')}")
    
    def cleanup(self):
        """清理资源"""
        self._stock_widget.cleanup()
        self._kline_widget.cleanup()
        self._north_widget.cleanup()
        self._sector_widget.cleanup()
        self._timer.stop()
