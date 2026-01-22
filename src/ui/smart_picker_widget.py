# -*- coding: utf-8 -*-
"""
智能选股面板

全市场扫描，自动筛选买入信号，实时提示交易机会。

Author: QuantTrader Team
Date: 2026-01-21
"""

from datetime import datetime
from typing import Dict, List, Optional
import logging

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QSplitter,
    QLabel, QPushButton, QGroupBox, QTableWidget, 
    QTableWidgetItem, QHeaderView, QTextEdit, QFrame, QComboBox,
    QSpinBox, QDoubleSpinBox, QCheckBox, QProgressBar,
    QListWidget, QListWidgetItem, QSlider, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QColor, QFont, QBrush

logger = logging.getLogger(__name__)


class ScannerThread(QThread):
    """扫描线程"""
    signal_found = pyqtSignal(object)       # TradingSignal
    scan_progress = pyqtSignal(int, int)    # current, total
    scan_complete = pyqtSignal(list)        # List[TradingSignal]
    error_occurred = pyqtSignal(str)
    status_updated = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self._scanner = None
        self._running = False
    
    def run(self):
        try:
            from ..signal.market_scanner import (
                MarketScanner, PriceChangeFilter, VolumeFilter,
                TurnoverFilter, PricePositionFilter, MarketCapFilter
            )
            
            self.status_updated.emit("正在初始化扫描引擎...")
            
            # 创建扫描器
            self._scanner = MarketScanner(scan_interval=60)
            
            # 添加筛选规则
            self._scanner.add_filter(PriceChangeFilter(min_change=1.0, max_change=7.0))
            self._scanner.add_filter(VolumeFilter(min_amount=5000))
            self._scanner.add_filter(TurnoverFilter(min_turnover=2.0, max_turnover=25.0))
            self._scanner.add_filter(PricePositionFilter())
            self._scanner.add_filter(MarketCapFilter(min_cap=30, max_cap=3000))
            
            # 设置信号回调
            self._scanner.set_signal_callback(
                lambda sig: self.signal_found.emit(sig)
            )
            
            self._running = True
            
            self.status_updated.emit("正在获取全市场股票列表...")
            stock_list = self._scanner.get_stock_list()
            self.status_updated.emit(f"已获取 {len(stock_list)} 只股票")
            
            # 扫描循环
            while self._running:
                self.status_updated.emit("正在扫描全市场...")
                results = self._scanner.scan()
                self.scan_complete.emit(results)
                
                if results:
                    self.status_updated.emit(f"发现 {len(results)} 个交易信号")
                else:
                    self.status_updated.emit("本轮未发现符合条件的股票")
                
                # 等待下次扫描
                for i in range(60):
                    if not self._running:
                        break
                    self.msleep(1000)
                    
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def stop(self):
        self._running = False
        if self._scanner:
            self._scanner.stop()
    
    def scan_once(self):
        """执行单次扫描"""
        if self._scanner:
            return self._scanner.scan()
        return []


class SmartPickerWidget(QWidget):
    """
    智能选股面板
    
    功能:
    - 全市场扫描（5000+股票）
    - 多策略筛选（涨幅、量能、换手、市值）
    - 实时买入信号提示
    - 声音/弹窗通知
    """
    
    def __init__(self):
        super().__init__()
        self._thread: Optional[ScannerThread] = None
        self._signals: List = []  # 信号历史
        self._signal_count = {"buy": 0, "strong_buy": 0, "watch": 0}
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # ========== 顶部工具栏 ==========
        toolbar = QHBoxLayout()
        
        # 标题
        title = QLabel("🎯 全市场智能选股")
        title.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        title.setStyleSheet("color: #4a90d9;")
        toolbar.addWidget(title)
        
        toolbar.addStretch()
        
        # 状态
        self._status_label = QLabel("状态: 未启动")
        self._status_label.setStyleSheet("color: #a0a0a0;")
        toolbar.addWidget(self._status_label)
        
        # 控制按钮
        self._start_btn = QPushButton("🚀 启动扫描")
        self._start_btn.setMinimumWidth(120)
        self._start_btn.clicked.connect(self._toggle_scanner)
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a90d9;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #357abd;
            }
        """)
        toolbar.addWidget(self._start_btn)
        
        layout.addLayout(toolbar)
        
        # ========== 统计卡片 ==========
        stats_layout = QHBoxLayout()
        
        self._strong_buy_card = self._create_stat_card("🟢 强烈买入", "0", "#00d26a")
        stats_layout.addWidget(self._strong_buy_card)
        
        self._buy_card = self._create_stat_card("🔵 买入信号", "0", "#4a90d9")
        stats_layout.addWidget(self._buy_card)
        
        self._watch_card = self._create_stat_card("👀 关注", "0", "#f0a500")
        stats_layout.addWidget(self._watch_card)
        
        self._total_card = self._create_stat_card("📊 已扫描", "0 只", "#a0a0a0")
        stats_layout.addWidget(self._total_card)
        
        layout.addLayout(stats_layout)
        
        # ========== 主内容区 ==========
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧：信号列表
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        signal_group = QGroupBox("📡 实时买入信号")
        signal_layout = QVBoxLayout(signal_group)
        
        self._signal_table = QTableWidget()
        self._signal_table.setColumnCount(7)
        self._signal_table.setHorizontalHeaderLabels([
            "时间", "代码", "名称", "信号", "现价", "评分", "原因"
        ])
        self._signal_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._signal_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._signal_table.setAlternatingRowColors(True)
        self._signal_table.verticalHeader().setVisible(False)
        signal_layout.addWidget(self._signal_table)
        
        left_layout.addWidget(signal_group)
        splitter.addWidget(left_widget)
        
        # 右侧：详情和日志
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # 选中信号详情
        detail_group = QGroupBox("📋 信号详情")
        detail_layout = QVBoxLayout(detail_group)
        
        self._detail_text = QTextEdit()
        self._detail_text.setReadOnly(True)
        self._detail_text.setMaximumHeight(150)
        self._detail_text.setStyleSheet("""
            QTextEdit {
                background-color: #1a1a2e;
                color: #e0e0e0;
                border-radius: 5px;
                padding: 10px;
                font-family: "Microsoft YaHei";
            }
        """)
        self._detail_text.setPlaceholderText("点击信号查看详情...")
        detail_layout.addWidget(self._detail_text)
        right_layout.addWidget(detail_group)
        
        # 扫描日志
        log_group = QGroupBox("📜 扫描日志")
        log_layout = QVBoxLayout(log_group)
        
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setStyleSheet("""
            QTextEdit {
                background-color: #0f0f23;
                color: #a0a0a0;
                border-radius: 5px;
                padding: 5px;
                font-family: Consolas;
                font-size: 11px;
            }
        """)
        log_layout.addWidget(self._log_text)
        right_layout.addWidget(log_group)
        
        splitter.addWidget(right_widget)
        splitter.setSizes([600, 400])
        
        layout.addWidget(splitter)
        
        # ========== 底部筛选设置 ==========
        filter_group = QGroupBox("⚙️ 筛选条件")
        filter_layout = QHBoxLayout(filter_group)
        
        # 涨幅范围
        filter_layout.addWidget(QLabel("涨幅:"))
        self._min_change = QDoubleSpinBox()
        self._min_change.setRange(0, 10)
        self._min_change.setValue(1.0)
        self._min_change.setSuffix("%")
        filter_layout.addWidget(self._min_change)
        filter_layout.addWidget(QLabel("-"))
        self._max_change = QDoubleSpinBox()
        self._max_change.setRange(0, 10)
        self._max_change.setValue(7.0)
        self._max_change.setSuffix("%")
        filter_layout.addWidget(self._max_change)
        
        filter_layout.addSpacing(20)
        
        # 成交额
        filter_layout.addWidget(QLabel("成交额≥:"))
        self._min_amount = QSpinBox()
        self._min_amount.setRange(1000, 100000)
        self._min_amount.setValue(5000)
        self._min_amount.setSuffix("万")
        filter_layout.addWidget(self._min_amount)
        
        filter_layout.addSpacing(20)
        
        # 换手率
        filter_layout.addWidget(QLabel("换手率:"))
        self._min_turnover = QDoubleSpinBox()
        self._min_turnover.setRange(0, 50)
        self._min_turnover.setValue(2.0)
        self._min_turnover.setSuffix("%")
        filter_layout.addWidget(self._min_turnover)
        
        filter_layout.addSpacing(20)
        
        # 声音提示
        self._sound_check = QCheckBox("声音提示")
        self._sound_check.setChecked(True)
        filter_layout.addWidget(self._sound_check)
        
        filter_layout.addStretch()
        
        layout.addWidget(filter_group)
        
        # 表格点击事件
        self._signal_table.cellClicked.connect(self._on_signal_clicked)
    
    def _create_stat_card(self, title: str, value: str, color: str) -> QFrame:
        """创建统计卡片"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #16213e;
                border-radius: 10px;
                border-left: 4px solid {color};
                padding: 10px;
            }}
        """)
        
        layout = QVBoxLayout(card)
        layout.setSpacing(5)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #a0a0a0; font-size: 12px;")
        layout.addWidget(title_label)
        
        value_label = QLabel(value)
        value_label.setStyleSheet(f"color: {color}; font-size: 24px; font-weight: bold;")
        value_label.setObjectName("value_label")
        layout.addWidget(value_label)
        
        return card
    
    def _toggle_scanner(self):
        """切换扫描状态"""
        if self._thread and self._thread.isRunning():
            self._stop_scanner()
        else:
            self._start_scanner()
    
    def _start_scanner(self):
        """启动扫描"""
        self._thread = ScannerThread()
        self._thread.signal_found.connect(self._on_signal)
        self._thread.scan_complete.connect(self._on_scan_complete)
        self._thread.status_updated.connect(self._on_status)
        self._thread.error_occurred.connect(self._on_error)
        self._thread.start()
        
        self._start_btn.setText("⏹️ 停止扫描")
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #e94560;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #c73e54;
            }
        """)
        
        self._log("🚀 全市场扫描引擎已启动")
    
    def _stop_scanner(self):
        """停止扫描"""
        if self._thread:
            self._thread.stop()
            self._thread.wait()
            self._thread = None
        
        self._start_btn.setText("🚀 启动扫描")
        self._start_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a90d9;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #357abd;
            }
        """)
        
        self._status_label.setText("状态: 已停止")
        self._status_label.setStyleSheet("color: #e94560;")
        self._log("⏹️ 扫描已停止")
    
    def _on_signal(self, signal):
        """处理新信号"""
        self._signals.append(signal)
        
        # 更新统计
        if signal.signal_type.value == "强烈买入":
            self._signal_count["strong_buy"] += 1
        elif signal.signal_type.value == "买入":
            self._signal_count["buy"] += 1
        else:
            self._signal_count["watch"] += 1
        
        self._update_stats()
        
        # 添加到表格
        self._add_signal_to_table(signal)
        
        # 声音提示
        if self._sound_check.isChecked() and signal.is_buy_signal:
            self._play_alert()
        
        # 日志
        self._log(f"{signal.signal_icon} {signal.name}({signal.symbol}) "
                  f"| {signal.signal_type.value} | ¥{signal.price:.2f} | 评分:{signal.score:.0f}")
    
    def _add_signal_to_table(self, signal):
        """添加信号到表格"""
        row = 0
        self._signal_table.insertRow(row)
        
        # 信号类型颜色
        if signal.signal_type.value == "强烈买入":
            color = QColor("#00d26a")
        elif signal.signal_type.value == "买入":
            color = QColor("#4a90d9")
        else:
            color = QColor("#f0a500")
        
        items = [
            signal.timestamp.strftime('%H:%M:%S'),
            signal.symbol,
            signal.name,
            f"{signal.signal_icon} {signal.signal_type.value}",
            f"¥{signal.price:.2f}",
            f"{signal.score:.0f}",
            signal.reason[:20] + "..." if len(signal.reason) > 20 else signal.reason
        ]
        
        for col, text in enumerate(items):
            item = QTableWidgetItem(text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if col == 3:  # 信号类型列
                item.setForeground(color)
                item.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
            self._signal_table.setItem(row, col, item)
        
        # 限制表格行数
        while self._signal_table.rowCount() > 50:
            self._signal_table.removeRow(self._signal_table.rowCount() - 1)
    
    def _on_signal_clicked(self, row: int, col: int):
        """点击信号显示详情"""
        if row < len(self._signals):
            # 获取对应信号（倒序）
            idx = len(self._signals) - 1 - row
            if 0 <= idx < len(self._signals):
                signal = self._signals[idx]
                self._detail_text.setHtml(self._format_signal_detail(signal))
    
    def _format_signal_detail(self, signal) -> str:
        """格式化信号详情"""
        buy_color = "#00d26a" if signal.is_buy_signal else "#f0a500"
        
        html = f"""
        <div style="font-family: Microsoft YaHei;">
            <h3 style="color: {buy_color}; margin-bottom: 5px;">
                {signal.signal_icon} {signal.name} ({signal.symbol})
            </h3>
            <p><b>信号类型:</b> <span style="color: {buy_color};">{signal.signal_type.value}</span></p>
            <p><b>当前价格:</b> ¥{signal.price:.2f}</p>
            <p><b>综合评分:</b> {signal.score:.0f}/100</p>
            <p><b>目标价格:</b> ¥{signal.target_price:.2f} (+5%)</p>
            <p><b>止损价格:</b> ¥{signal.stop_loss:.2f} (-3%)</p>
            <p><b>触发原因:</b> {signal.reason}</p>
            <p><b>触发时间:</b> {signal.timestamp.strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        """
        return html
    
    def _on_scan_complete(self, results: list):
        """扫描完成"""
        count = len(results)
        self._log(f"✅ 本轮扫描完成，发现 {count} 个符合条件的股票")
    
    def _on_status(self, status: str):
        """更新状态"""
        self._status_label.setText(f"状态: {status}")
        self._status_label.setStyleSheet("color: #00d26a;")
    
    def _on_error(self, error: str):
        """错误处理"""
        self._log(f"❌ 错误: {error}")
        self._status_label.setText(f"错误: {error}")
        self._status_label.setStyleSheet("color: #e94560;")
    
    def _update_stats(self):
        """更新统计"""
        strong_label = self._strong_buy_card.findChild(QLabel, "value_label")
        if strong_label:
            strong_label.setText(str(self._signal_count["strong_buy"]))
        
        buy_label = self._buy_card.findChild(QLabel, "value_label")
        if buy_label:
            buy_label.setText(str(self._signal_count["buy"]))
        
        watch_label = self._watch_card.findChild(QLabel, "value_label")
        if watch_label:
            watch_label.setText(str(self._signal_count["watch"]))
    
    def _play_alert(self):
        """播放提示音"""
        try:
            import winsound
            # 买入信号：上升音调
            for freq in [600, 800, 1000]:
                winsound.Beep(freq, 100)
        except:
            pass
    
    def _log(self, message: str):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
        # 滚动到底部
        scrollbar = self._log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def cleanup(self):
        """清理资源"""
        self._stop_scanner()
