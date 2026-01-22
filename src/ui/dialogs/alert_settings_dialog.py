"""
预警设置对话框

允许用户自定义技术指标阈值和预警规则

使用示例:
    >>> from src.ui.dialogs.alert_settings_dialog import AlertSettingsDialog
    >>> 
    >>> dialog = AlertSettingsDialog(parent)
    >>> if dialog.exec():
    >>>     settings = dialog.get_settings()
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass, field
import json
import os

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QSpinBox, QDoubleSpinBox,
    QCheckBox, QComboBox, QPushButton, QGroupBox,
    QTabWidget, QWidget, QMessageBox, QScrollArea,
    QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont


@dataclass
class AlertSettings:
    """预警设置数据类"""
    
    # 启用状态
    enabled: bool = True
    
    # 价格预警
    price_alert_enabled: bool = True
    price_upper_limit: float = 0.0  # 0表示不设置
    price_lower_limit: float = 0.0
    price_change_threshold: float = 5.0  # 涨跌幅阈值 (%)
    
    # 均线预警
    ma_alert_enabled: bool = True
    ma_short_period: int = 5
    ma_long_period: int = 20
    
    # MACD预警
    macd_alert_enabled: bool = True
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    
    # KDJ预警
    kdj_alert_enabled: bool = True
    kdj_period: int = 9
    kdj_overbought: int = 80
    kdj_oversold: int = 20
    
    # RSI预警
    rsi_alert_enabled: bool = True
    rsi_period: int = 14
    rsi_overbought: int = 70
    rsi_oversold: int = 30
    
    # 布林带预警
    boll_alert_enabled: bool = True
    boll_period: int = 20
    boll_std: float = 2.0
    
    # 成交量预警
    volume_alert_enabled: bool = True
    volume_ratio_threshold: float = 2.0  # 量比阈值
    
    # 新高新低
    high_low_alert_enabled: bool = True
    high_low_period: int = 60  # 周期天数
    
    # 通知设置
    sound_enabled: bool = True
    popup_enabled: bool = True
    log_enabled: bool = True
    
    # 冷却时间 (秒)
    cooldown_seconds: int = 86400  # 24小时
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'enabled': self.enabled,
            'price': {
                'enabled': self.price_alert_enabled,
                'upper_limit': self.price_upper_limit,
                'lower_limit': self.price_lower_limit,
                'change_threshold': self.price_change_threshold,
            },
            'ma': {
                'enabled': self.ma_alert_enabled,
                'short_period': self.ma_short_period,
                'long_period': self.ma_long_period,
            },
            'macd': {
                'enabled': self.macd_alert_enabled,
                'fast': self.macd_fast,
                'slow': self.macd_slow,
                'signal': self.macd_signal,
            },
            'kdj': {
                'enabled': self.kdj_alert_enabled,
                'period': self.kdj_period,
                'overbought': self.kdj_overbought,
                'oversold': self.kdj_oversold,
            },
            'rsi': {
                'enabled': self.rsi_alert_enabled,
                'period': self.rsi_period,
                'overbought': self.rsi_overbought,
                'oversold': self.rsi_oversold,
            },
            'boll': {
                'enabled': self.boll_alert_enabled,
                'period': self.boll_period,
                'std': self.boll_std,
            },
            'volume': {
                'enabled': self.volume_alert_enabled,
                'ratio_threshold': self.volume_ratio_threshold,
            },
            'high_low': {
                'enabled': self.high_low_alert_enabled,
                'period': self.high_low_period,
            },
            'notification': {
                'sound': self.sound_enabled,
                'popup': self.popup_enabled,
                'log': self.log_enabled,
            },
            'cooldown_seconds': self.cooldown_seconds,
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AlertSettings':
        """从字典创建"""
        settings = cls()
        
        settings.enabled = data.get('enabled', True)
        
        # 价格
        price = data.get('price', {})
        settings.price_alert_enabled = price.get('enabled', True)
        settings.price_upper_limit = price.get('upper_limit', 0)
        settings.price_lower_limit = price.get('lower_limit', 0)
        settings.price_change_threshold = price.get('change_threshold', 5.0)
        
        # MA
        ma = data.get('ma', {})
        settings.ma_alert_enabled = ma.get('enabled', True)
        settings.ma_short_period = ma.get('short_period', 5)
        settings.ma_long_period = ma.get('long_period', 20)
        
        # MACD
        macd = data.get('macd', {})
        settings.macd_alert_enabled = macd.get('enabled', True)
        settings.macd_fast = macd.get('fast', 12)
        settings.macd_slow = macd.get('slow', 26)
        settings.macd_signal = macd.get('signal', 9)
        
        # KDJ
        kdj = data.get('kdj', {})
        settings.kdj_alert_enabled = kdj.get('enabled', True)
        settings.kdj_period = kdj.get('period', 9)
        settings.kdj_overbought = kdj.get('overbought', 80)
        settings.kdj_oversold = kdj.get('oversold', 20)
        
        # RSI
        rsi = data.get('rsi', {})
        settings.rsi_alert_enabled = rsi.get('enabled', True)
        settings.rsi_period = rsi.get('period', 14)
        settings.rsi_overbought = rsi.get('overbought', 70)
        settings.rsi_oversold = rsi.get('oversold', 30)
        
        # BOLL
        boll = data.get('boll', {})
        settings.boll_alert_enabled = boll.get('enabled', True)
        settings.boll_period = boll.get('period', 20)
        settings.boll_std = boll.get('std', 2.0)
        
        # Volume
        volume = data.get('volume', {})
        settings.volume_alert_enabled = volume.get('enabled', True)
        settings.volume_ratio_threshold = volume.get('ratio_threshold', 2.0)
        
        # High/Low
        hl = data.get('high_low', {})
        settings.high_low_alert_enabled = hl.get('enabled', True)
        settings.high_low_period = hl.get('period', 60)
        
        # Notification
        notif = data.get('notification', {})
        settings.sound_enabled = notif.get('sound', True)
        settings.popup_enabled = notif.get('popup', True)
        settings.log_enabled = notif.get('log', True)
        
        settings.cooldown_seconds = data.get('cooldown_seconds', 86400)
        
        return settings


class AlertSettingsDialog(QDialog):
    """
    预警设置对话框
    
    允许用户配置各种技术指标的预警参数
    """
    
    settings_changed = pyqtSignal(object)  # AlertSettings
    
    def __init__(self, parent=None, settings: AlertSettings = None):
        """
        初始化对话框
        
        Args:
            parent: 父窗口
            settings: 现有设置（可选）
        """
        super().__init__(parent)
        
        self._settings = settings or AlertSettings()
        self._init_ui()
        self._load_settings()
        
    def _init_ui(self):
        """初始化UI"""
        self.setWindowTitle("⚙️ 预警设置")
        self.setMinimumSize(500, 600)
        self.setModal(True)
        
        # 深色主题样式
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
                color: #e0e0e0;
            }
            QGroupBox {
                background-color: #252540;
                border: 1px solid #333;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 8px;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #4169e1;
            }
            QLabel {
                color: #c8c8c8;
            }
            QSpinBox, QDoubleSpinBox, QLineEdit {
                background-color: #333;
                border: 1px solid #444;
                border-radius: 4px;
                padding: 5px;
                color: #e0e0e0;
                min-width: 80px;
            }
            QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {
                border-color: #4169e1;
            }
            QCheckBox {
                color: #c8c8c8;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 3px;
                border: 1px solid #555;
                background-color: #333;
            }
            QCheckBox::indicator:checked {
                background-color: #4169e1;
                border-color: #4169e1;
            }
            QPushButton {
                background-color: #333;
                border: 1px solid #444;
                border-radius: 4px;
                padding: 8px 20px;
                color: #e0e0e0;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #444;
            }
            QPushButton:pressed {
                background-color: #555;
            }
            QPushButton#saveBtn {
                background-color: #4169e1;
                border-color: #4169e1;
            }
            QPushButton#saveBtn:hover {
                background-color: #5179f1;
            }
            QTabWidget::pane {
                border: 1px solid #333;
                background-color: #1e1e2e;
            }
            QTabBar::tab {
                background-color: #252540;
                color: #888;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #1e1e2e;
                color: #e0e0e0;
                border-bottom: 2px solid #4169e1;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # 顶部总开关
        header = QHBoxLayout()
        self._enable_checkbox = QCheckBox("启用预警系统")
        self._enable_checkbox.setStyleSheet("font-size: 14px; font-weight: bold;")
        header.addWidget(self._enable_checkbox)
        header.addStretch()
        layout.addLayout(header)
        
        # Tab页
        tabs = QTabWidget()
        
        # 技术指标页
        tabs.addTab(self._create_indicators_tab(), "📊 技术指标")
        
        # 价格预警页
        tabs.addTab(self._create_price_tab(), "💰 价格预警")
        
        # 通知设置页
        tabs.addTab(self._create_notification_tab(), "🔔 通知设置")
        
        layout.addWidget(tabs)
        
        # 按钮栏
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        reset_btn = QPushButton("恢复默认")
        reset_btn.clicked.connect(self._reset_to_default)
        btn_layout.addWidget(reset_btn)
        
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        save_btn = QPushButton("保存")
        save_btn.setObjectName("saveBtn")
        save_btn.clicked.connect(self._save_settings)
        btn_layout.addWidget(save_btn)
        
        layout.addLayout(btn_layout)
        
    def _create_indicators_tab(self) -> QWidget:
        """创建技术指标设置页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        # MA设置
        ma_group = QGroupBox("📈 均线 (MA)")
        ma_layout = QGridLayout(ma_group)
        
        self._ma_enabled = QCheckBox("启用均线交叉预警")
        ma_layout.addWidget(self._ma_enabled, 0, 0, 1, 4)
        
        ma_layout.addWidget(QLabel("短期均线:"), 1, 0)
        self._ma_short = QSpinBox()
        self._ma_short.setRange(1, 250)
        ma_layout.addWidget(self._ma_short, 1, 1)
        
        ma_layout.addWidget(QLabel("长期均线:"), 1, 2)
        self._ma_long = QSpinBox()
        self._ma_long.setRange(1, 250)
        ma_layout.addWidget(self._ma_long, 1, 3)
        
        layout.addWidget(ma_group)
        
        # MACD设置
        macd_group = QGroupBox("📊 MACD")
        macd_layout = QGridLayout(macd_group)
        
        self._macd_enabled = QCheckBox("启用MACD金叉/死叉预警")
        macd_layout.addWidget(self._macd_enabled, 0, 0, 1, 6)
        
        macd_layout.addWidget(QLabel("快线:"), 1, 0)
        self._macd_fast = QSpinBox()
        self._macd_fast.setRange(1, 100)
        macd_layout.addWidget(self._macd_fast, 1, 1)
        
        macd_layout.addWidget(QLabel("慢线:"), 1, 2)
        self._macd_slow = QSpinBox()
        self._macd_slow.setRange(1, 100)
        macd_layout.addWidget(self._macd_slow, 1, 3)
        
        macd_layout.addWidget(QLabel("信号:"), 1, 4)
        self._macd_signal = QSpinBox()
        self._macd_signal.setRange(1, 100)
        macd_layout.addWidget(self._macd_signal, 1, 5)
        
        layout.addWidget(macd_group)
        
        # KDJ设置
        kdj_group = QGroupBox("📉 KDJ")
        kdj_layout = QGridLayout(kdj_group)
        
        self._kdj_enabled = QCheckBox("启用KDJ超买/超卖预警")
        kdj_layout.addWidget(self._kdj_enabled, 0, 0, 1, 6)
        
        kdj_layout.addWidget(QLabel("周期:"), 1, 0)
        self._kdj_period = QSpinBox()
        self._kdj_period.setRange(1, 100)
        kdj_layout.addWidget(self._kdj_period, 1, 1)
        
        kdj_layout.addWidget(QLabel("超买线:"), 1, 2)
        self._kdj_overbought = QSpinBox()
        self._kdj_overbought.setRange(50, 100)
        kdj_layout.addWidget(self._kdj_overbought, 1, 3)
        
        kdj_layout.addWidget(QLabel("超卖线:"), 1, 4)
        self._kdj_oversold = QSpinBox()
        self._kdj_oversold.setRange(0, 50)
        kdj_layout.addWidget(self._kdj_oversold, 1, 5)
        
        layout.addWidget(kdj_group)
        
        # RSI设置
        rsi_group = QGroupBox("📏 RSI")
        rsi_layout = QGridLayout(rsi_group)
        
        self._rsi_enabled = QCheckBox("启用RSI超买/超卖预警")
        rsi_layout.addWidget(self._rsi_enabled, 0, 0, 1, 6)
        
        rsi_layout.addWidget(QLabel("周期:"), 1, 0)
        self._rsi_period = QSpinBox()
        self._rsi_period.setRange(1, 100)
        rsi_layout.addWidget(self._rsi_period, 1, 1)
        
        rsi_layout.addWidget(QLabel("超买线:"), 1, 2)
        self._rsi_overbought = QSpinBox()
        self._rsi_overbought.setRange(50, 100)
        rsi_layout.addWidget(self._rsi_overbought, 1, 3)
        
        rsi_layout.addWidget(QLabel("超卖线:"), 1, 4)
        self._rsi_oversold = QSpinBox()
        self._rsi_oversold.setRange(0, 50)
        rsi_layout.addWidget(self._rsi_oversold, 1, 5)
        
        layout.addWidget(rsi_group)
        
        # 布林带设置
        boll_group = QGroupBox("📐 布林带 (BOLL)")
        boll_layout = QGridLayout(boll_group)
        
        self._boll_enabled = QCheckBox("启用布林带突破预警")
        boll_layout.addWidget(self._boll_enabled, 0, 0, 1, 4)
        
        boll_layout.addWidget(QLabel("周期:"), 1, 0)
        self._boll_period = QSpinBox()
        self._boll_period.setRange(1, 100)
        boll_layout.addWidget(self._boll_period, 1, 1)
        
        boll_layout.addWidget(QLabel("标准差倍数:"), 1, 2)
        self._boll_std = QDoubleSpinBox()
        self._boll_std.setRange(0.5, 5.0)
        self._boll_std.setSingleStep(0.1)
        boll_layout.addWidget(self._boll_std, 1, 3)
        
        layout.addWidget(boll_group)
        
        layout.addStretch()
        return widget
        
    def _create_price_tab(self) -> QWidget:
        """创建价格预警设置页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        # 价格阈值
        price_group = QGroupBox("💲 价格预警")
        price_layout = QGridLayout(price_group)
        
        self._price_enabled = QCheckBox("启用价格预警")
        price_layout.addWidget(self._price_enabled, 0, 0, 1, 4)
        
        price_layout.addWidget(QLabel("涨跌幅阈值 (%):"), 1, 0)
        self._price_change = QDoubleSpinBox()
        self._price_change.setRange(0.1, 20.0)
        self._price_change.setSingleStep(0.5)
        price_layout.addWidget(self._price_change, 1, 1)
        
        price_layout.addWidget(QLabel("价格上限:"), 2, 0)
        self._price_upper = QDoubleSpinBox()
        self._price_upper.setRange(0, 99999)
        self._price_upper.setDecimals(2)
        self._price_upper.setSpecialValueText("不设置")
        price_layout.addWidget(self._price_upper, 2, 1)
        
        price_layout.addWidget(QLabel("价格下限:"), 2, 2)
        self._price_lower = QDoubleSpinBox()
        self._price_lower.setRange(0, 99999)
        self._price_lower.setDecimals(2)
        self._price_lower.setSpecialValueText("不设置")
        price_layout.addWidget(self._price_lower, 2, 3)
        
        layout.addWidget(price_group)
        
        # 成交量预警
        volume_group = QGroupBox("📊 成交量预警")
        volume_layout = QGridLayout(volume_group)
        
        self._volume_enabled = QCheckBox("启用成交量异动预警")
        volume_layout.addWidget(self._volume_enabled, 0, 0, 1, 4)
        
        volume_layout.addWidget(QLabel("量比阈值:"), 1, 0)
        self._volume_ratio = QDoubleSpinBox()
        self._volume_ratio.setRange(1.0, 10.0)
        self._volume_ratio.setSingleStep(0.5)
        volume_layout.addWidget(self._volume_ratio, 1, 1)
        
        volume_layout.addWidget(QLabel("(超过此倍数触发)"), 1, 2, 1, 2)
        
        layout.addWidget(volume_group)
        
        # 新高新低
        hl_group = QGroupBox("📈 新高/新低")
        hl_layout = QGridLayout(hl_group)
        
        self._hl_enabled = QCheckBox("启用新高/新低预警")
        hl_layout.addWidget(self._hl_enabled, 0, 0, 1, 4)
        
        hl_layout.addWidget(QLabel("统计周期 (天):"), 1, 0)
        self._hl_period = QSpinBox()
        self._hl_period.setRange(5, 250)
        hl_layout.addWidget(self._hl_period, 1, 1)
        
        layout.addWidget(hl_group)
        
        layout.addStretch()
        return widget
        
    def _create_notification_tab(self) -> QWidget:
        """创建通知设置页"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        # 通知方式
        notif_group = QGroupBox("🔔 通知方式")
        notif_layout = QVBoxLayout(notif_group)
        
        self._sound_enabled = QCheckBox("声音提醒")
        notif_layout.addWidget(self._sound_enabled)
        
        self._popup_enabled = QCheckBox("弹窗提醒")
        notif_layout.addWidget(self._popup_enabled)
        
        self._log_enabled = QCheckBox("记录日志")
        notif_layout.addWidget(self._log_enabled)
        
        layout.addWidget(notif_group)
        
        # 冷却时间
        cooldown_group = QGroupBox("⏱️ 冷却设置")
        cooldown_layout = QHBoxLayout(cooldown_group)
        
        cooldown_layout.addWidget(QLabel("同一信号冷却时间:"))
        self._cooldown = QSpinBox()
        self._cooldown.setRange(60, 86400 * 7)  # 1分钟到7天
        self._cooldown.setSingleStep(3600)
        self._cooldown.setSuffix(" 秒")
        cooldown_layout.addWidget(self._cooldown)
        
        # 快捷选择
        preset_layout = QHBoxLayout()
        for label, seconds in [("1小时", 3600), ("6小时", 21600), ("24小时", 86400)]:
            btn = QPushButton(label)
            btn.setMaximumWidth(80)
            btn.clicked.connect(lambda checked, s=seconds: self._cooldown.setValue(s))
            preset_layout.addWidget(btn)
        preset_layout.addStretch()
        
        cd_main = QVBoxLayout()
        cd_main.addLayout(cooldown_layout)
        cd_main.addLayout(preset_layout)
        
        cooldown_widget = QWidget()
        cooldown_widget.setLayout(cd_main)
        
        layout.addWidget(cooldown_group)
        
        # 预设快捷按钮
        preset_group = QGroupBox("⚡ 快捷预设")
        preset_layout = QHBoxLayout(preset_group)
        
        conservative_btn = QPushButton("保守型")
        conservative_btn.setToolTip("较高阈值，减少提醒")
        conservative_btn.clicked.connect(self._apply_conservative)
        preset_layout.addWidget(conservative_btn)
        
        moderate_btn = QPushButton("均衡型")
        moderate_btn.setToolTip("默认参数")
        moderate_btn.clicked.connect(self._apply_moderate)
        preset_layout.addWidget(moderate_btn)
        
        aggressive_btn = QPushButton("激进型")
        aggressive_btn.setToolTip("较低阈值，更多提醒")
        aggressive_btn.clicked.connect(self._apply_aggressive)
        preset_layout.addWidget(aggressive_btn)
        
        layout.addWidget(preset_group)
        
        layout.addStretch()
        return widget
        
    def _load_settings(self):
        """加载设置到UI"""
        s = self._settings
        
        self._enable_checkbox.setChecked(s.enabled)
        
        # 价格
        self._price_enabled.setChecked(s.price_alert_enabled)
        self._price_upper.setValue(s.price_upper_limit)
        self._price_lower.setValue(s.price_lower_limit)
        self._price_change.setValue(s.price_change_threshold)
        
        # MA
        self._ma_enabled.setChecked(s.ma_alert_enabled)
        self._ma_short.setValue(s.ma_short_period)
        self._ma_long.setValue(s.ma_long_period)
        
        # MACD
        self._macd_enabled.setChecked(s.macd_alert_enabled)
        self._macd_fast.setValue(s.macd_fast)
        self._macd_slow.setValue(s.macd_slow)
        self._macd_signal.setValue(s.macd_signal)
        
        # KDJ
        self._kdj_enabled.setChecked(s.kdj_alert_enabled)
        self._kdj_period.setValue(s.kdj_period)
        self._kdj_overbought.setValue(s.kdj_overbought)
        self._kdj_oversold.setValue(s.kdj_oversold)
        
        # RSI
        self._rsi_enabled.setChecked(s.rsi_alert_enabled)
        self._rsi_period.setValue(s.rsi_period)
        self._rsi_overbought.setValue(s.rsi_overbought)
        self._rsi_oversold.setValue(s.rsi_oversold)
        
        # BOLL
        self._boll_enabled.setChecked(s.boll_alert_enabled)
        self._boll_period.setValue(s.boll_period)
        self._boll_std.setValue(s.boll_std)
        
        # Volume
        self._volume_enabled.setChecked(s.volume_alert_enabled)
        self._volume_ratio.setValue(s.volume_ratio_threshold)
        
        # High/Low
        self._hl_enabled.setChecked(s.high_low_alert_enabled)
        self._hl_period.setValue(s.high_low_period)
        
        # Notification
        self._sound_enabled.setChecked(s.sound_enabled)
        self._popup_enabled.setChecked(s.popup_enabled)
        self._log_enabled.setChecked(s.log_enabled)
        
        self._cooldown.setValue(s.cooldown_seconds)
        
    def _save_settings(self):
        """保存设置"""
        s = self._settings
        
        s.enabled = self._enable_checkbox.isChecked()
        
        # 价格
        s.price_alert_enabled = self._price_enabled.isChecked()
        s.price_upper_limit = self._price_upper.value()
        s.price_lower_limit = self._price_lower.value()
        s.price_change_threshold = self._price_change.value()
        
        # MA
        s.ma_alert_enabled = self._ma_enabled.isChecked()
        s.ma_short_period = self._ma_short.value()
        s.ma_long_period = self._ma_long.value()
        
        # MACD
        s.macd_alert_enabled = self._macd_enabled.isChecked()
        s.macd_fast = self._macd_fast.value()
        s.macd_slow = self._macd_slow.value()
        s.macd_signal = self._macd_signal.value()
        
        # KDJ
        s.kdj_alert_enabled = self._kdj_enabled.isChecked()
        s.kdj_period = self._kdj_period.value()
        s.kdj_overbought = self._kdj_overbought.value()
        s.kdj_oversold = self._kdj_oversold.value()
        
        # RSI
        s.rsi_alert_enabled = self._rsi_enabled.isChecked()
        s.rsi_period = self._rsi_period.value()
        s.rsi_overbought = self._rsi_overbought.value()
        s.rsi_oversold = self._rsi_oversold.value()
        
        # BOLL
        s.boll_alert_enabled = self._boll_enabled.isChecked()
        s.boll_period = self._boll_period.value()
        s.boll_std = self._boll_std.value()
        
        # Volume
        s.volume_alert_enabled = self._volume_enabled.isChecked()
        s.volume_ratio_threshold = self._volume_ratio.value()
        
        # High/Low
        s.high_low_alert_enabled = self._hl_enabled.isChecked()
        s.high_low_period = self._hl_period.value()
        
        # Notification
        s.sound_enabled = self._sound_enabled.isChecked()
        s.popup_enabled = self._popup_enabled.isChecked()
        s.log_enabled = self._log_enabled.isChecked()
        
        s.cooldown_seconds = self._cooldown.value()
        
        # 发出信号
        self.settings_changed.emit(s)
        
        self.accept()
        
    def _reset_to_default(self):
        """恢复默认设置"""
        reply = QMessageBox.question(
            self,
            "确认",
            "确定要恢复所有设置到默认值吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self._settings = AlertSettings()
            self._load_settings()
            
    def _apply_conservative(self):
        """应用保守型预设"""
        self._rsi_overbought.setValue(80)
        self._rsi_oversold.setValue(20)
        self._kdj_overbought.setValue(85)
        self._kdj_oversold.setValue(15)
        self._price_change.setValue(7.0)
        self._volume_ratio.setValue(3.0)
        self._cooldown.setValue(86400)
        
    def _apply_moderate(self):
        """应用均衡型预设"""
        self._settings = AlertSettings()
        self._load_settings()
        
    def _apply_aggressive(self):
        """应用激进型预设"""
        self._rsi_overbought.setValue(65)
        self._rsi_oversold.setValue(35)
        self._kdj_overbought.setValue(75)
        self._kdj_oversold.setValue(25)
        self._price_change.setValue(3.0)
        self._volume_ratio.setValue(1.5)
        self._cooldown.setValue(3600)
        
    def get_settings(self) -> AlertSettings:
        """获取当前设置"""
        return self._settings


def load_alert_settings(filepath: str = "config/alert_settings.json") -> AlertSettings:
    """
    从文件加载预警设置
    
    Args:
        filepath: 配置文件路径
        
    Returns:
        AlertSettings对象
    """
    try:
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return AlertSettings.from_dict(data)
    except Exception as e:
        print(f"加载预警设置失败: {e}")
        
    return AlertSettings()


def save_alert_settings(settings: AlertSettings, filepath: str = "config/alert_settings.json"):
    """
    保存预警设置到文件
    
    Args:
        settings: AlertSettings对象
        filepath: 配置文件路径
    """
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(settings.to_dict(), f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"保存预警设置失败: {e}")
