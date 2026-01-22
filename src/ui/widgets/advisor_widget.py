"""
实时买卖推荐面板

显示自选股的实时买卖推荐

Author: QuantTrader Team
Date: 2026-01-22
"""

from typing import Dict, List, Optional
from datetime import datetime
import logging

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView, QProgressBar, QFrame,
    QComboBox, QSpinBox, QGroupBox, QTextEdit, QSplitter,
    QAbstractItemView, QMenu, QApplication
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread, pyqtSlot, QObject
from PyQt6.QtGui import QColor, QFont, QAction

logger = logging.getLogger(__name__)


class RefreshWorker(QObject):
    """后台刷新工作器"""
    finished = pyqtSignal()
    progress = pyqtSignal(int, int)  # current, total
    result = pyqtSignal(dict)  # recommendations dict
    error = pyqtSignal(str)
    
    def __init__(self, advisor):
        super().__init__()
        self._advisor = advisor
    
    def run(self):
        """执行刷新"""
        try:
            recommendations = {}
            failed_codes = []
            watchlist = self._advisor.get_watchlist() if self._advisor else []
            
            if not watchlist:
                self.error.emit("自选股列表为空")
                self.finished.emit()
                return
            
            total = len(watchlist)
            for i, code in enumerate(watchlist):
                try:
                    rec = self._advisor.analyze_stock(code)
                    if rec:
                        recommendations[code] = rec
                    self.progress.emit(i + 1, total)
                except Exception as e:
                    failed_codes.append(code)
                    logger.error(f"分析 {code} 失败: {e}")
            
            # 即使部分失败也返回成功的结果
            if recommendations:
                self.result.emit(recommendations)
            
            # 如果有失败的，发送错误通知
            if failed_codes:
                self.error.emit(f"{len(failed_codes)}只股票分析失败: {', '.join(failed_codes[:3])}...")
            
        except Exception as e:
            self.error.emit(f"刷新异常: {str(e)}")
        finally:
            self.finished.emit()


class RecommendationWidget(QWidget):
    """
    实时买卖推荐面板
    
    功能:
    - 显示自选股列表及实时推荐
    - 置信度可视化
    - 信号详情展示
    - 一键刷新/自动刷新
    - 后台异步刷新，不阻塞UI
    """
    
    # 信号
    stock_selected = pyqtSignal(str)  # 选中股票
    recommendation_updated = pyqtSignal(dict)  # 推荐更新
    _recommendation_received = pyqtSignal(object)  # 内部信号，用于线程安全更新
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self._advisor = None
        self._recommendations: Dict = {}
        self._selected_code: Optional[str] = None
        self._is_refreshing = False
        
        # 后台线程
        self._worker_thread: Optional[QThread] = None
        self._worker: Optional[RefreshWorker] = None
        
        self._init_ui()
        self._init_timer()
        self._init_signals()
    
    def _init_signals(self):
        """初始化内部信号连接"""
        # 连接内部信号，确保从后台线程安全更新 UI
        self._recommendation_received.connect(self._handle_recommendation_update)
    
    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # 标题和控制区
        header = self._create_header()
        layout.addWidget(header)
        
        # 主内容区 - 分割器
        splitter = QSplitter(Qt.Orientation.Vertical)
        
        # 推荐列表
        self._table = self._create_table()
        splitter.addWidget(self._table)
        
        # 信号详情区
        detail_frame = self._create_detail_panel()
        splitter.addWidget(detail_frame)
        
        splitter.setSizes([400, 200])
        layout.addWidget(splitter)
        
        # 状态栏
        self._status_label = QLabel("就绪")
        self._status_label.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(self._status_label)
    
    def _create_header(self) -> QWidget:
        """创建标题栏"""
        frame = QFrame()
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 5)
        
        # 标题
        title = QLabel("📊 实时买卖推荐")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)
        
        layout.addStretch()
        
        # 筛选
        layout.addWidget(QLabel("筛选:"))
        self._filter_combo = QComboBox()
        self._filter_combo.addItems(["全部", "买入信号", "卖出信号", "强烈信号"])
        self._filter_combo.currentTextChanged.connect(self._apply_filter)
        layout.addWidget(self._filter_combo)
        
        # 刷新间隔
        layout.addWidget(QLabel("刷新:"))
        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(10, 300)
        self._interval_spin.setValue(60)
        self._interval_spin.setSuffix(" 秒")
        self._interval_spin.valueChanged.connect(self._update_interval)
        layout.addWidget(self._interval_spin)
        
        # 刷新按钮
        self._refresh_btn = QPushButton("🔄 刷新")
        self._refresh_btn.clicked.connect(self._refresh_all)
        layout.addWidget(self._refresh_btn)
        
        # 启动/停止按钮
        self._toggle_btn = QPushButton("▶ 启动")
        self._toggle_btn.setCheckable(True)
        self._toggle_btn.clicked.connect(self._toggle_auto_refresh)
        layout.addWidget(self._toggle_btn)
        
        return frame
    
    def _create_table(self) -> QTableWidget:
        """创建推荐列表表格"""
        table = QTableWidget()
        
        # 列定义
        columns = [
            "代码", "名称", "推荐", "置信度", "现价",
            "涨跌幅", "买入理由", "风险提示", "更新时间"
        ]
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        
        # 设置列宽
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)
        
        table.setColumnWidth(0, 70)
        table.setColumnWidth(1, 80)
        table.setColumnWidth(2, 80)
        table.setColumnWidth(3, 80)
        table.setColumnWidth(4, 70)
        table.setColumnWidth(5, 70)
        table.setColumnWidth(8, 90)
        
        # 样式
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        
        # 信号连接
        table.itemSelectionChanged.connect(self._on_selection_changed)
        table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        table.customContextMenuRequested.connect(self._show_context_menu)
        
        return table
    
    def _create_detail_panel(self) -> QFrame:
        """创建信号详情面板"""
        frame = QGroupBox("📋 信号详情")
        layout = QVBoxLayout(frame)
        
        self._detail_text = QTextEdit()
        self._detail_text.setReadOnly(True)
        self._detail_text.setMaximumHeight(150)
        self._detail_text.setStyleSheet("""
            QTextEdit {
                background-color: #f8f8f8;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-family: Consolas, monospace;
                font-size: 12px;
            }
        """)
        layout.addWidget(self._detail_text)
        
        return frame
    
    def _init_timer(self):
        """初始化定时器"""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_all)
    
    def set_advisor(self, advisor):
        """设置推荐引擎"""
        from src.signal.realtime_advisor import RealtimeAdvisor
        self._advisor = advisor
        
        # 注册回调
        self._advisor.register_callback(self._on_recommendation_updated)
    
    def _toggle_auto_refresh(self):
        """切换自动刷新"""
        if self._toggle_btn.isChecked():
            interval = self._interval_spin.value() * 1000
            self._timer.start(interval)
            self._toggle_btn.setText("⏹ 停止")
            self._status_label.setText("自动刷新已启动")
            
            # 立即刷新一次
            self._refresh_all()
        else:
            self._timer.stop()
            self._toggle_btn.setText("▶ 启动")
            self._status_label.setText("自动刷新已停止")
    
    def _update_interval(self, value: int):
        """更新刷新间隔"""
        if self._timer.isActive():
            self._timer.setInterval(value * 1000)
    
    def _refresh_all(self):
        """刷新所有推荐（异步）"""
        if self._is_refreshing:
            logger.debug("刷新正在进行中，跳过")
            return
        
        if not self._advisor:
            # 延迟导入，避免循环依赖
            from src.signal.realtime_advisor import get_advisor
            self._advisor = get_advisor()
        
        self._is_refreshing = True
        self._status_label.setText("正在刷新...")
        self._refresh_btn.setEnabled(False)
        
        # 创建后台线程
        self._worker_thread = QThread()
        self._worker = RefreshWorker(self._advisor)
        self._worker.moveToThread(self._worker_thread)
        
        # 连接信号
        self._worker_thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_refresh_progress)
        self._worker.result.connect(self._on_refresh_result)
        self._worker.error.connect(self._on_refresh_error)
        self._worker.finished.connect(self._on_refresh_finished)
        
        # 启动
        self._worker_thread.start()
    
    @pyqtSlot(int, int)
    def _on_refresh_progress(self, current: int, total: int):
        """刷新进度"""
        self._status_label.setText(f"正在刷新... ({current}/{total})")
    
    @pyqtSlot(dict)
    def _on_refresh_result(self, recommendations: dict):
        """刷新结果"""
        self._recommendations.update(recommendations)
        self._update_table()
        
        self._status_label.setText(
            f"已更新 {len(self._recommendations)} 只股票 "
            f"[{datetime.now().strftime('%H:%M:%S')}]"
        )
    
    @pyqtSlot(str)
    def _on_refresh_error(self, error: str):
        """刷新错误"""
        logger.error(f"刷新推荐失败: {error}")
        self._status_label.setText(f"刷新失败: {error}")
    
    @pyqtSlot()
    def _on_refresh_finished(self):
        """刷新完成"""
        self._is_refreshing = False
        self._refresh_btn.setEnabled(True)
        
        # 清理线程
        if self._worker_thread:
            self._worker_thread.quit()
            self._worker_thread.wait()
            self._worker_thread = None
            self._worker = None
    
    def _update_table(self):
        """更新表格数据"""
        # 应用筛选
        filter_text = self._filter_combo.currentText()
        
        filtered = []
        for code, rec in self._recommendations.items():
            if filter_text == "全部":
                filtered.append(rec)
            elif filter_text == "买入信号" and rec.is_buy:
                filtered.append(rec)
            elif filter_text == "卖出信号" and rec.is_sell:
                filtered.append(rec)
            elif filter_text == "强烈信号" and rec.confidence >= 70 or rec.confidence <= 30:
                filtered.append(rec)
        
        # 按置信度排序
        filtered.sort(key=lambda x: x.confidence, reverse=True)
        
        # 填充表格
        self._table.setRowCount(len(filtered))
        
        for row, rec in enumerate(filtered):
            # 代码
            self._table.setItem(row, 0, QTableWidgetItem(rec.code))
            
            # 名称
            self._table.setItem(row, 1, QTableWidgetItem(rec.name))
            
            # 推荐
            rec_item = QTableWidgetItem(f"{rec.icon} {rec.recommendation.value}")
            if rec.is_buy:
                rec_item.setForeground(QColor("#c41e3a"))
            elif rec.is_sell:
                rec_item.setForeground(QColor("#22aa22"))
            self._table.setItem(row, 2, rec_item)
            
            # 置信度 - 使用进度条样式
            conf_item = QTableWidgetItem(f"{rec.confidence:.0f}%")
            conf_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if rec.confidence >= 70:
                conf_item.setBackground(QColor("#ffcccc"))
            elif rec.confidence <= 30:
                conf_item.setBackground(QColor("#ccffcc"))
            self._table.setItem(row, 3, conf_item)
            
            # 现价
            price_item = QTableWidgetItem(f"{rec.current_price:.2f}")
            price_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._table.setItem(row, 4, price_item)
            
            # 涨跌幅
            change_item = QTableWidgetItem(f"{rec.change_pct:+.2f}%")
            change_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if rec.change_pct > 0:
                change_item.setForeground(QColor("#c41e3a"))
            elif rec.change_pct < 0:
                change_item.setForeground(QColor("#22aa22"))
            self._table.setItem(row, 5, change_item)
            
            # 买入理由
            reasons = "; ".join(rec.reasons[:2]) if rec.reasons else "-"
            self._table.setItem(row, 6, QTableWidgetItem(reasons))
            
            # 风险提示
            risks = "; ".join(rec.risks[:2]) if rec.risks else "-"
            self._table.setItem(row, 7, QTableWidgetItem(risks))
            
            # 更新时间
            time_str = rec.update_time.strftime("%H:%M:%S")
            self._table.setItem(row, 8, QTableWidgetItem(time_str))
    
    def _apply_filter(self, filter_text: str):
        """应用筛选"""
        self._update_table()
    
    def _on_selection_changed(self):
        """选中项变化"""
        selected = self._table.selectedItems()
        if not selected:
            return
        
        row = selected[0].row()
        code_item = self._table.item(row, 0)
        if not code_item:
            return
        
        code = code_item.text()
        self._selected_code = code
        
        # 更新详情面板
        self._update_detail(code)
        
        # 发送信号
        self.stock_selected.emit(code)
    
    def _update_detail(self, code: str):
        """更新信号详情"""
        rec = self._recommendations.get(code)
        if not rec:
            self._detail_text.clear()
            return
        
        lines = [
            f"{'=' * 50}",
            f"股票: {rec.code} {rec.name}",
            f"推荐: {rec.recommendation.value}  置信度: {rec.confidence:.0f}%",
            f"现价: {rec.current_price:.2f}  涨跌: {rec.change_pct:+.2f}%",
            f"{'=' * 50}",
            "",
            "📈 买入理由:",
        ]
        
        if rec.reasons:
            for reason in rec.reasons:
                lines.append(f"  ✓ {reason}")
        else:
            lines.append("  (无)")
        
        lines.append("")
        lines.append("⚠️ 风险提示:")
        
        if rec.risks:
            for risk in rec.risks:
                lines.append(f"  ✗ {risk}")
        else:
            lines.append("  (无)")
        
        lines.append("")
        lines.append("📊 技术指标信号:")
        
        for signal in rec.signals:
            direction = "↑" if signal.direction > 0 else ("↓" if signal.direction < 0 else "→")
            lines.append(f"  {direction} [{signal.source.value}] {signal.description} (强度:{signal.strength})")
        
        self._detail_text.setPlainText("\n".join(lines))
    
    def _show_context_menu(self, pos):
        """显示右键菜单"""
        menu = QMenu(self)
        
        # 查看K线
        view_action = QAction("📈 查看K线", self)
        view_action.triggered.connect(self._view_kline)
        menu.addAction(view_action)
        
        # 刷新
        refresh_action = QAction("🔄 刷新此股", self)
        refresh_action.triggered.connect(self._refresh_selected)
        menu.addAction(refresh_action)
        
        menu.addSeparator()
        
        # 复制代码
        copy_action = QAction("📋 复制代码", self)
        copy_action.triggered.connect(self._copy_code)
        menu.addAction(copy_action)
        
        menu.exec(self._table.mapToGlobal(pos))
    
    def _view_kline(self):
        """查看K线图"""
        if self._selected_code:
            self.stock_selected.emit(self._selected_code)
    
    def _refresh_selected(self):
        """刷新选中股票"""
        if not self._selected_code or not self._advisor:
            return
        
        rec = self._advisor.analyze_stock(self._selected_code)
        if rec:
            self._recommendations[self._selected_code] = rec
            self._update_table()
            self._update_detail(self._selected_code)
    
    def _copy_code(self):
        """复制股票代码"""
        if self._selected_code:
            from PyQt6.QtWidgets import QApplication
            clipboard = QApplication.clipboard()
            clipboard.setText(self._selected_code)
    
    def _on_recommendation_updated(self, rec):
        """推荐更新回调（可能从后台线程调用）"""
        # 使用信号确保在主线程更新 UI
        self._recommendation_received.emit(rec)
    
    @pyqtSlot(object)
    def _handle_recommendation_update(self, rec):
        """处理推荐更新（主线程）"""
        from src.signal.realtime_advisor import TradeRecommendation
        
        if isinstance(rec, TradeRecommendation):
            self._recommendations[rec.code] = rec
            self._update_table()
            self.recommendation_updated.emit({rec.code: rec})
            
            # 更新状态栏
            self._status_label.setText(
                f"收到更新: {rec.code} - {rec.recommendation.value} "
                f"[{datetime.now().strftime('%H:%M:%S')}]"
            )
    
    def add_stock(self, code: str):
        """添加股票"""
        if self._advisor:
            self._advisor.add_stock(code)
            # 立即分析
            rec = self._advisor.analyze_stock(code)
            if rec:
                self._recommendations[code] = rec
                self._update_table()
    
    def remove_stock(self, code: str):
        """移除股票"""
        if self._advisor:
            self._advisor.remove_stock(code)
        
        self._recommendations.pop(code, None)
        self._update_table()


# 独立运行测试
if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    
    widget = RecommendationWidget()
    widget.resize(1000, 600)
    widget.show()
    
    sys.exit(app.exec())
