"""
主题管理模块

提供应用程序主题切换功能:
- 浅色主题 (Light)
- 深色主题 (Dark)
- 自定义主题

Author: qiaoxinqiu
Date: 2026-01-22
"""

from typing import Dict, Optional
from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class ThemeType(Enum):
    """主题类型"""
    LIGHT = "light"
    DARK = "dark"
    CUSTOM = "custom"


@dataclass
class ThemeColors:
    """主题颜色配置"""
    # 背景色
    bg_primary: str = "#FFFFFF"
    bg_secondary: str = "#F5F5F5"
    bg_tertiary: str = "#E0E0E0"
    
    # 前景色/文字
    fg_primary: str = "#212121"
    fg_secondary: str = "#757575"
    fg_disabled: str = "#9E9E9E"
    
    # 强调色
    accent_primary: str = "#1976D2"
    accent_secondary: str = "#2196F3"
    accent_hover: str = "#1565C0"
    
    # 状态色
    success: str = "#4CAF50"
    warning: str = "#FF9800"
    error: str = "#F44336"
    info: str = "#2196F3"
    
    # 涨跌色
    price_up: str = "#F44336"      # 红色 (A股惯例)
    price_down: str = "#4CAF50"    # 绿色
    price_flat: str = "#9E9E9E"    # 灰色
    
    # 边框
    border_primary: str = "#E0E0E0"
    border_secondary: str = "#BDBDBD"
    
    # 特殊
    shadow: str = "rgba(0, 0, 0, 0.1)"
    overlay: str = "rgba(0, 0, 0, 0.5)"


# 预定义主题
LIGHT_THEME = ThemeColors()

DARK_THEME = ThemeColors(
    bg_primary="#1E1E1E",
    bg_secondary="#252526",
    bg_tertiary="#333333",
    
    fg_primary="#E0E0E0",
    fg_secondary="#A0A0A0",
    fg_disabled="#666666",
    
    accent_primary="#569CD6",
    accent_secondary="#4FC3F7",
    accent_hover="#7FDBFF",
    
    success="#4CAF50",
    warning="#FFC107",
    error="#FF5252",
    info="#40C4FF",
    
    price_up="#FF6B6B",
    price_down="#69F0AE",
    price_flat="#808080",
    
    border_primary="#404040",
    border_secondary="#505050",
    
    shadow="rgba(0, 0, 0, 0.3)",
    overlay="rgba(0, 0, 0, 0.7)",
)


class ThemeManager:
    """
    主题管理器
    
    管理应用程序的主题切换
    """
    
    CONFIG_FILE = Path("config/theme.json")
    
    def __init__(self):
        self._current_theme: ThemeType = ThemeType.LIGHT
        self._colors: ThemeColors = LIGHT_THEME
        self._custom_colors: Optional[ThemeColors] = None
        self._callbacks = []
        
        self._load_config()
    
    def _load_config(self):
        """加载主题配置"""
        try:
            if self.CONFIG_FILE.exists():
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                theme_name = data.get('theme', 'light')
                if theme_name == 'dark':
                    self.set_theme(ThemeType.DARK)
                elif theme_name == 'custom' and 'custom_colors' in data:
                    self._custom_colors = ThemeColors(**data['custom_colors'])
                    self.set_theme(ThemeType.CUSTOM)
                else:
                    self.set_theme(ThemeType.LIGHT)
                    
                logger.info(f"加载主题: {theme_name}")
        except Exception as e:
            logger.warning(f"加载主题配置失败: {e}")
    
    def _save_config(self):
        """保存主题配置"""
        try:
            self.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            
            data = {
                'theme': self._current_theme.value,
            }
            
            if self._custom_colors:
                data['custom_colors'] = {
                    k: v for k, v in self._custom_colors.__dict__.items()
                }
            
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logger.error(f"保存主题配置失败: {e}")
    
    @property
    def current_theme(self) -> ThemeType:
        """当前主题类型"""
        return self._current_theme
    
    @property
    def colors(self) -> ThemeColors:
        """当前主题颜色"""
        return self._colors
    
    @property
    def is_dark(self) -> bool:
        """是否为深色主题"""
        return self._current_theme == ThemeType.DARK
    
    def set_theme(self, theme: ThemeType):
        """设置主题"""
        self._current_theme = theme
        
        if theme == ThemeType.LIGHT:
            self._colors = LIGHT_THEME
        elif theme == ThemeType.DARK:
            self._colors = DARK_THEME
        elif theme == ThemeType.CUSTOM and self._custom_colors:
            self._colors = self._custom_colors
        
        self._save_config()
        self._notify_callbacks()
        
        logger.info(f"主题已切换: {theme.value}")
    
    def toggle_theme(self):
        """切换明暗主题"""
        if self._current_theme == ThemeType.LIGHT:
            self.set_theme(ThemeType.DARK)
        else:
            self.set_theme(ThemeType.LIGHT)
    
    def set_custom_colors(self, colors: ThemeColors):
        """设置自定义颜色"""
        self._custom_colors = colors
        if self._current_theme == ThemeType.CUSTOM:
            self._colors = colors
            self._save_config()
            self._notify_callbacks()
    
    def register_callback(self, callback):
        """注册主题变更回调"""
        self._callbacks.append(callback)
    
    def _notify_callbacks(self):
        """通知所有回调"""
        for callback in self._callbacks:
            try:
                callback(self._colors)
            except Exception as e:
                logger.error(f"主题回调执行失败: {e}")
    
    def get_stylesheet(self) -> str:
        """
        获取 Qt 样式表
        
        Returns:
            完整的 QSS 样式表字符串
        """
        c = self._colors
        
        return f"""
        /* ========== 全局样式 ========== */
        QWidget {{
            background-color: {c.bg_primary};
            color: {c.fg_primary};
            font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            font-size: 13px;
        }}
        
        /* ========== 主窗口 ========== */
        QMainWindow {{
            background-color: {c.bg_primary};
        }}
        
        /* ========== 菜单栏 ========== */
        QMenuBar {{
            background-color: {c.bg_secondary};
            color: {c.fg_primary};
            border-bottom: 1px solid {c.border_primary};
            padding: 2px;
        }}
        
        QMenuBar::item {{
            padding: 6px 12px;
            background-color: transparent;
        }}
        
        QMenuBar::item:selected {{
            background-color: {c.accent_primary};
            color: white;
        }}
        
        QMenu {{
            background-color: {c.bg_primary};
            border: 1px solid {c.border_primary};
        }}
        
        QMenu::item {{
            padding: 8px 30px;
        }}
        
        QMenu::item:selected {{
            background-color: {c.accent_primary};
            color: white;
        }}
        
        /* ========== 工具栏 ========== */
        QToolBar {{
            background-color: {c.bg_secondary};
            border: none;
            spacing: 5px;
            padding: 5px;
        }}
        
        QToolButton {{
            background-color: transparent;
            border: none;
            padding: 5px;
            border-radius: 4px;
        }}
        
        QToolButton:hover {{
            background-color: {c.bg_tertiary};
        }}
        
        QToolButton:pressed {{
            background-color: {c.accent_primary};
        }}
        
        /* ========== 按钮 ========== */
        QPushButton {{
            background-color: {c.accent_primary};
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            font-weight: bold;
        }}
        
        QPushButton:hover {{
            background-color: {c.accent_hover};
        }}
        
        QPushButton:pressed {{
            background-color: {c.accent_secondary};
        }}
        
        QPushButton:disabled {{
            background-color: {c.bg_tertiary};
            color: {c.fg_disabled};
        }}
        
        QPushButton[flat="true"] {{
            background-color: transparent;
            color: {c.accent_primary};
        }}
        
        QPushButton[flat="true"]:hover {{
            background-color: {c.bg_tertiary};
        }}
        
        /* ========== 输入框 ========== */
        QLineEdit, QTextEdit, QPlainTextEdit {{
            background-color: {c.bg_secondary};
            color: {c.fg_primary};
            border: 1px solid {c.border_primary};
            border-radius: 4px;
            padding: 6px;
        }}
        
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
            border-color: {c.accent_primary};
        }}
        
        QLineEdit:disabled {{
            background-color: {c.bg_tertiary};
            color: {c.fg_disabled};
        }}
        
        /* ========== 下拉框 ========== */
        QComboBox {{
            background-color: {c.bg_secondary};
            color: {c.fg_primary};
            border: 1px solid {c.border_primary};
            border-radius: 4px;
            padding: 6px;
            min-width: 100px;
        }}
        
        QComboBox:hover {{
            border-color: {c.accent_primary};
        }}
        
        QComboBox::drop-down {{
            border: none;
            width: 20px;
        }}
        
        QComboBox QAbstractItemView {{
            background-color: {c.bg_primary};
            color: {c.fg_primary};
            border: 1px solid {c.border_primary};
            selection-background-color: {c.accent_primary};
            selection-color: white;
        }}
        
        /* ========== 表格 ========== */
        QTableWidget, QTableView {{
            background-color: {c.bg_primary};
            color: {c.fg_primary};
            gridline-color: {c.border_primary};
            border: 1px solid {c.border_primary};
            border-radius: 4px;
        }}
        
        QTableWidget::item, QTableView::item {{
            padding: 8px;
        }}
        
        QTableWidget::item:selected, QTableView::item:selected {{
            background-color: {c.accent_primary};
            color: white;
        }}
        
        QTableWidget::item:alternate, QTableView::item:alternate {{
            background-color: {c.bg_secondary};
        }}
        
        QHeaderView::section {{
            background-color: {c.bg_secondary};
            color: {c.fg_primary};
            padding: 8px;
            border: none;
            border-bottom: 2px solid {c.border_primary};
            font-weight: bold;
        }}
        
        /* ========== 滚动条 ========== */
        QScrollBar:vertical {{
            background-color: {c.bg_secondary};
            width: 12px;
            border-radius: 6px;
        }}
        
        QScrollBar::handle:vertical {{
            background-color: {c.border_secondary};
            border-radius: 6px;
            min-height: 30px;
        }}
        
        QScrollBar::handle:vertical:hover {{
            background-color: {c.accent_secondary};
        }}
        
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        
        QScrollBar:horizontal {{
            background-color: {c.bg_secondary};
            height: 12px;
            border-radius: 6px;
        }}
        
        QScrollBar::handle:horizontal {{
            background-color: {c.border_secondary};
            border-radius: 6px;
            min-width: 30px;
        }}
        
        QScrollBar::handle:horizontal:hover {{
            background-color: {c.accent_secondary};
        }}
        
        /* ========== Tab栏 ========== */
        QTabWidget::pane {{
            border: 1px solid {c.border_primary};
            border-radius: 4px;
            background-color: {c.bg_primary};
        }}
        
        QTabBar::tab {{
            background-color: {c.bg_secondary};
            color: {c.fg_secondary};
            padding: 10px 20px;
            border: none;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
        }}
        
        QTabBar::tab:selected {{
            background-color: {c.bg_primary};
            color: {c.accent_primary};
            font-weight: bold;
        }}
        
        QTabBar::tab:hover:!selected {{
            background-color: {c.bg_tertiary};
        }}
        
        /* ========== 进度条 ========== */
        QProgressBar {{
            background-color: {c.bg_secondary};
            border: none;
            border-radius: 4px;
            text-align: center;
            color: {c.fg_primary};
        }}
        
        QProgressBar::chunk {{
            background-color: {c.accent_primary};
            border-radius: 4px;
        }}
        
        /* ========== 分组框 ========== */
        QGroupBox {{
            border: 1px solid {c.border_primary};
            border-radius: 4px;
            margin-top: 10px;
            padding-top: 10px;
        }}
        
        QGroupBox::title {{
            color: {c.fg_primary};
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 0 5px;
        }}
        
        /* ========== 标签 ========== */
        QLabel {{
            color: {c.fg_primary};
        }}
        
        QLabel[heading="true"] {{
            font-size: 16px;
            font-weight: bold;
            color: {c.fg_primary};
        }}
        
        QLabel[subheading="true"] {{
            color: {c.fg_secondary};
        }}
        
        /* ========== 复选框/单选框 ========== */
        QCheckBox, QRadioButton {{
            color: {c.fg_primary};
            spacing: 8px;
        }}
        
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 18px;
            height: 18px;
        }}
        
        /* ========== 分割线 ========== */
        QSplitter::handle {{
            background-color: {c.border_primary};
        }}
        
        QSplitter::handle:horizontal {{
            width: 2px;
        }}
        
        QSplitter::handle:vertical {{
            height: 2px;
        }}
        
        /* ========== 状态栏 ========== */
        QStatusBar {{
            background-color: {c.bg_secondary};
            color: {c.fg_secondary};
            border-top: 1px solid {c.border_primary};
        }}
        
        /* ========== 提示框 ========== */
        QToolTip {{
            background-color: {c.bg_tertiary};
            color: {c.fg_primary};
            border: 1px solid {c.border_primary};
            border-radius: 4px;
            padding: 5px;
        }}
        
        /* ========== 涨跌色 ========== */
        .price-up {{
            color: {c.price_up};
        }}
        
        .price-down {{
            color: {c.price_down};
        }}
        
        .price-flat {{
            color: {c.price_flat};
        }}
        
        /* ========== 状态色 ========== */
        .status-success {{
            color: {c.success};
        }}
        
        .status-warning {{
            color: {c.warning};
        }}
        
        .status-error {{
            color: {c.error};
        }}
        
        .status-info {{
            color: {c.info};
        }}
        """
    
    def apply_to_app(self, app):
        """
        应用主题到 QApplication
        
        Args:
            app: QApplication 实例
        """
        app.setStyleSheet(self.get_stylesheet())
        logger.info(f"已应用主题到应用程序")


# ============ 全局实例 ============

_theme_manager: Optional[ThemeManager] = None


def get_theme_manager() -> ThemeManager:
    """获取全局主题管理器"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager


def get_current_colors() -> ThemeColors:
    """获取当前主题颜色"""
    return get_theme_manager().colors


def toggle_theme():
    """切换明暗主题"""
    get_theme_manager().toggle_theme()
