# -*- coding: utf-8 -*-
"""
北向资金监控模块

实时监控沪股通、深股通的北向资金流入流出情况。

功能特性:
- 北向资金实时净流入
- 沪股通/深股通分项数据
- 资金流向趋势分析
- 大额流入/流出预警
- 历史数据统计

数据来源: 东方财富

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional, Callable, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class NorthFlowType(Enum):
    """北向资金类型"""
    TOTAL = "北向资金"
    SH_CONNECT = "沪股通"
    SZ_CONNECT = "深股通"


class FlowTrend(Enum):
    """资金流向趋势"""
    STRONG_INFLOW = "大幅流入"
    INFLOW = "流入"
    SLIGHT_INFLOW = "小幅流入"
    NEUTRAL = "持平"
    SLIGHT_OUTFLOW = "小幅流出"
    OUTFLOW = "流出"
    STRONG_OUTFLOW = "大幅流出"


@dataclass
class NorthFlowData:
    """北向资金数据"""
    timestamp: datetime                # 时间戳
    
    # 总北向资金
    total_inflow: float = 0.0         # 总买入（亿）
    total_outflow: float = 0.0        # 总卖出（亿）
    total_net: float = 0.0            # 净流入（亿）
    
    # 沪股通
    sh_inflow: float = 0.0            # 沪股通买入（亿）
    sh_outflow: float = 0.0           # 沪股通卖出（亿）
    sh_net: float = 0.0               # 沪股通净流入（亿）
    sh_quota_remain: float = 0.0      # 沪股通余额（亿）
    
    # 深股通
    sz_inflow: float = 0.0            # 深股通买入（亿）
    sz_outflow: float = 0.0           # 深股通卖出（亿）
    sz_net: float = 0.0               # 深股通净流入（亿）
    sz_quota_remain: float = 0.0      # 深股通余额（亿）
    
    @property
    def trend(self) -> FlowTrend:
        """资金趋势判断"""
        net = self.total_net
        if net >= 50:
            return FlowTrend.STRONG_INFLOW
        elif net >= 20:
            return FlowTrend.INFLOW
        elif net >= 5:
            return FlowTrend.SLIGHT_INFLOW
        elif net <= -50:
            return FlowTrend.STRONG_OUTFLOW
        elif net <= -20:
            return FlowTrend.OUTFLOW
        elif net <= -5:
            return FlowTrend.SLIGHT_OUTFLOW
        else:
            return FlowTrend.NEUTRAL
    
    @property
    def trend_icon(self) -> str:
        """趋势图标"""
        icons = {
            FlowTrend.STRONG_INFLOW: "🚀🚀",
            FlowTrend.INFLOW: "📈",
            FlowTrend.SLIGHT_INFLOW: "↗️",
            FlowTrend.NEUTRAL: "➡️",
            FlowTrend.SLIGHT_OUTFLOW: "↘️",
            FlowTrend.OUTFLOW: "📉",
            FlowTrend.STRONG_OUTFLOW: "💥💥",
        }
        return icons.get(self.trend, "")
    
    @property
    def color_code(self) -> str:
        """ANSI颜色代码"""
        if self.total_net > 0:
            return '\033[91m'  # 红色（流入）
        elif self.total_net < 0:
            return '\033[92m'  # 绿色（流出）
        else:
            return '\033[0m'


@dataclass
class NorthFlowHistory:
    """北向资金历史数据"""
    trade_date: date
    total_net: float           # 当日净流入
    sh_net: float              # 沪股通净流入
    sz_net: float              # 深股通净流入
    cumulative_net: float = 0  # 累计净流入


class NorthFlowMonitor:
    """
    北向资金监控器
    
    实时监控沪深港通北向资金流动情况。
    
    使用示例:
    ```python
    monitor = NorthFlowMonitor()
    
    # 设置回调
    monitor.set_callback(lambda data: print(data))
    
    # 设置大额流入预警（50亿）
    monitor.set_alert(threshold=50)
    
    # 启动监控
    monitor.start()
    
    # 获取最新数据
    data = monitor.get_latest()
    print(f"北向资金净流入: {data.total_net:.2f}亿")
    ```
    """
    
    # 东方财富北向资金接口
    NORTH_FLOW_URL = "http://push2.eastmoney.com/api/qt/kamt.rtmin/get"
    HISTORY_URL = "http://push2his.eastmoney.com/api/qt/kamt.kline/get"
    
    def __init__(self, refresh_interval: float = 5.0):
        """
        初始化北向资金监控器
        
        Args:
            refresh_interval: 刷新间隔（秒）
        """
        self._refresh_interval = refresh_interval
        self._session = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 数据缓存
        self._current_data: Optional[NorthFlowData] = None
        self._intraday_history: List[NorthFlowData] = []  # 日内分时数据
        self._daily_history: List[NorthFlowHistory] = []   # 历史日数据
        
        # 预警设置
        self._alert_threshold: float = 50.0  # 预警阈值（亿）
        self._last_alert_time: Optional[datetime] = None
        self._alert_cooldown = timedelta(minutes=30)
        
        # 回调函数
        self._callbacks: List[Callable[[NorthFlowData], None]] = []
        self._alert_callbacks: List[Callable[[NorthFlowData, str], None]] = []
        
        self._init_session()
        logger.info("北向资金监控器初始化完成")
    
    def _init_session(self):
        """初始化HTTP会话"""
        try:
            import requests
            self._session = requests.Session()
            self._session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'http://data.eastmoney.com/'
            })
        except ImportError:
            logger.error("requests库未安装")
    
    def set_callback(self, callback: Callable[[NorthFlowData], None]):
        """设置数据回调"""
        self._callbacks.append(callback)
    
    def set_alert_callback(self, callback: Callable[[NorthFlowData, str], None]):
        """设置预警回调"""
        self._alert_callbacks.append(callback)
    
    def set_alert(self, threshold: float = 50.0):
        """
        设置预警阈值
        
        Args:
            threshold: 净流入/流出超过此值触发预警（亿）
        """
        self._alert_threshold = abs(threshold)
        logger.info(f"设置北向资金预警阈值: ±{self._alert_threshold}亿")
    
    def get_latest(self) -> Optional[NorthFlowData]:
        """获取最新数据"""
        return self._current_data
    
    def get_intraday_history(self) -> List[NorthFlowData]:
        """获取日内分时数据"""
        return self._intraday_history.copy()
    
    def get_daily_history(self, days: int = 30) -> List[NorthFlowHistory]:
        """获取历史日数据"""
        return self._daily_history[-days:]
    
    def get_statistics(self) -> Dict:
        """
        获取统计信息
        
        Returns:
            统计字典，包含今日、近5日、近20日等数据
        """
        stats = {
            'today': 0.0,
            'week_5d': 0.0,
            'month_20d': 0.0,
            'max_inflow_day': None,
            'max_outflow_day': None,
        }
        
        if self._current_data:
            stats['today'] = self._current_data.total_net
        
        if self._daily_history:
            # 近5日
            recent_5 = self._daily_history[-5:]
            stats['week_5d'] = sum(d.total_net for d in recent_5)
            
            # 近20日
            recent_20 = self._daily_history[-20:]
            stats['month_20d'] = sum(d.total_net for d in recent_20)
            
            # 最大流入日
            max_inflow = max(self._daily_history, key=lambda d: d.total_net)
            stats['max_inflow_day'] = {
                'date': max_inflow.trade_date,
                'net': max_inflow.total_net
            }
            
            # 最大流出日
            max_outflow = min(self._daily_history, key=lambda d: d.total_net)
            stats['max_outflow_day'] = {
                'date': max_outflow.trade_date,
                'net': max_outflow.total_net
            }
        
        return stats
    
    def start(self):
        """启动监控"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("北向资金监控已启动")
    
    def stop(self):
        """停止监控"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("北向资金监控已停止")
    
    def _run_loop(self):
        """监控主循环"""
        # 先加载历史数据
        self._fetch_daily_history()
        
        while self._running:
            try:
                self._fetch_realtime_data()
                self._check_alerts()
                self._notify_callbacks()
            except Exception as e:
                logger.error(f"北向资金监控循环错误: {e}")
            
            time.sleep(self._refresh_interval)
    
    def _fetch_realtime_data(self):
        """获取实时北向资金数据"""
        if not self._session:
            return
        
        try:
            params = {
                'fields1': 'f1,f2,f3,f4',
                'fields2': 'f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63',
                'ut': 'b2884a393a59ad64002292a3e90d46a5',
                'cb': ''
            }
            
            response = self._session.get(self.NORTH_FLOW_URL, params=params, timeout=10)
            
            # 解析JSON
            text = response.text.strip()
            if text.startswith('('):
                text = text[1:-1]
            
            import json
            data = json.loads(text)
            
            if data.get('data'):
                d = data['data']
                
                # 解析分时数据
                s2n = d.get('s2n', [])  # 北向资金分时
                
                if s2n:
                    # 获取最新一条数据
                    latest = s2n[-1].split(',')
                    
                    # 格式: 时间,沪股通净买额,深股通净买额,北向净买额,...
                    if len(latest) >= 4:
                        self._current_data = NorthFlowData(
                            timestamp=datetime.now(),
                            sh_net=float(latest[1] or 0) / 10000,  # 转为亿
                            sz_net=float(latest[2] or 0) / 10000,
                            total_net=float(latest[3] or 0) / 10000,
                        )
                        
                        # 记录日内历史
                        self._intraday_history.append(self._current_data)
                        if len(self._intraday_history) > 500:
                            self._intraday_history = self._intraday_history[-500:]
        
        except Exception as e:
            logger.error(f"获取北向资金实时数据失败: {e}")
    
    def _fetch_daily_history(self):
        """获取历史日数据"""
        if not self._session:
            return
        
        try:
            params = {
                'fields1': 'f1,f2,f3,f4',
                'fields2': 'f51,f52,f53,f54,f55,f56',
                'klt': '101',  # 日线
                'lmt': '60',   # 最近60天
                'ut': 'b2884a393a59ad64002292a3e90d46a5',
                'cb': ''
            }
            
            response = self._session.get(self.HISTORY_URL, params=params, timeout=10)
            
            text = response.text.strip()
            if text.startswith('('):
                text = text[1:-1]
            
            import json
            data = json.loads(text)
            
            if data.get('data') and data['data'].get('s2n'):
                self._daily_history.clear()
                
                cumulative = 0
                for item in data['data']['s2n']:
                    fields = item.split(',')
                    if len(fields) >= 4:
                        trade_date = datetime.strptime(fields[0], '%Y-%m-%d').date()
                        sh_net = float(fields[1] or 0) / 10000
                        sz_net = float(fields[2] or 0) / 10000
                        total_net = float(fields[3] or 0) / 10000
                        
                        cumulative += total_net
                        
                        history = NorthFlowHistory(
                            trade_date=trade_date,
                            total_net=total_net,
                            sh_net=sh_net,
                            sz_net=sz_net,
                            cumulative_net=cumulative
                        )
                        self._daily_history.append(history)
                
                logger.info(f"加载北向资金历史数据: {len(self._daily_history)}天")
        
        except Exception as e:
            logger.error(f"获取北向资金历史数据失败: {e}")
    
    def _check_alerts(self):
        """检查预警"""
        if not self._current_data:
            return
        
        # 检查冷却期
        if self._last_alert_time:
            if datetime.now() - self._last_alert_time < self._alert_cooldown:
                return
        
        message = None
        net = self._current_data.total_net
        
        if abs(net) >= self._alert_threshold:
            if net > 0:
                message = f"北向资金大幅流入! 净流入 {net:.2f} 亿元"
            else:
                message = f"北向资金大幅流出! 净流出 {abs(net):.2f} 亿元"
        
        if message:
            self._last_alert_time = datetime.now()
            
            for callback in self._alert_callbacks:
                try:
                    callback(self._current_data, message)
                except Exception as e:
                    logger.error(f"北向资金预警回调失败: {e}")
    
    def _notify_callbacks(self):
        """通知数据回调"""
        if not self._current_data:
            return
        
        for callback in self._callbacks:
            try:
                callback(self._current_data)
            except Exception as e:
                logger.error(f"北向资金数据回调失败: {e}")
    
    @property
    def is_running(self) -> bool:
        return self._running


def print_north_flow_dashboard(data: NorthFlowData, history: List[NorthFlowHistory] = None):
    """打印北向资金监控面板"""
    if not data:
        print("暂无数据")
        return
    
    # 清屏
    print("\033[2J\033[H", end="")
    
    print("=" * 80)
    print("                      💰 北向资金实时监控")
    print(f"                   更新时间: {data.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    
    # 总体数据
    color = data.color_code
    reset = '\033[0m'
    
    sign = "+" if data.total_net >= 0 else ""
    
    print(f"\n  {data.trend_icon} 北向资金净流入: {color}{sign}{data.total_net:.2f} 亿{reset}")
    print(f"     趋势判断: {data.trend.value}")
    
    print("\n" + "-" * 80)
    
    # 分项数据
    print("\n  📊 分项明细")
    print("-" * 80)
    
    # 沪股通
    sh_color = '\033[91m' if data.sh_net >= 0 else '\033[92m'
    sh_sign = "+" if data.sh_net >= 0 else ""
    print(f"    🔷 沪股通: {sh_color}{sh_sign}{data.sh_net:.2f} 亿{reset}")
    
    # 深股通
    sz_color = '\033[91m' if data.sz_net >= 0 else '\033[92m'
    sz_sign = "+" if data.sz_net >= 0 else ""
    print(f"    🔶 深股通: {sz_color}{sz_sign}{data.sz_net:.2f} 亿{reset}")
    
    # 历史统计
    if history and len(history) >= 5:
        print("\n" + "-" * 80)
        print("\n  📈 历史统计")
        print("-" * 80)
        
        # 近5日
        recent_5 = history[-5:]
        sum_5d = sum(h.total_net for h in recent_5)
        color_5d = '\033[91m' if sum_5d >= 0 else '\033[92m'
        sign_5d = "+" if sum_5d >= 0 else ""
        print(f"    近5日累计: {color_5d}{sign_5d}{sum_5d:.2f} 亿{reset}")
        
        # 近20日
        if len(history) >= 20:
            recent_20 = history[-20:]
            sum_20d = sum(h.total_net for h in recent_20)
            color_20d = '\033[91m' if sum_20d >= 0 else '\033[92m'
            sign_20d = "+" if sum_20d >= 0 else ""
            print(f"    近20日累计: {color_20d}{sign_20d}{sum_20d:.2f} 亿{reset}")
        
        # 近5日详情
        print("\n    近5日明细:")
        for h in recent_5[-5:]:
            h_color = '\033[91m' if h.total_net >= 0 else '\033[92m'
            h_sign = "+" if h.total_net >= 0 else ""
            print(f"      {h.trade_date.strftime('%m-%d')}: {h_color}{h_sign}{h.total_net:>8.2f} 亿{reset}")
    
    # 资金流向条
    print("\n" + "-" * 80)
    print("\n  📊 资金流向可视化")
    print("-" * 80)
    
    # 绘制简易条形图
    max_val = 100  # 假设最大100亿
    bar_length = 40
    
    # 沪股通
    sh_ratio = min(abs(data.sh_net) / max_val, 1.0)
    sh_bar_len = int(sh_ratio * bar_length)
    if data.sh_net >= 0:
        sh_bar = "█" * sh_bar_len + "░" * (bar_length - sh_bar_len)
        print(f"    沪股通 [{sh_color}{sh_bar}{reset}] {sh_sign}{data.sh_net:.2f}亿")
    else:
        sh_bar = "░" * (bar_length - sh_bar_len) + "█" * sh_bar_len
        print(f"    沪股通 [{sh_color}{sh_bar}{reset}] {sh_sign}{data.sh_net:.2f}亿")
    
    # 深股通
    sz_ratio = min(abs(data.sz_net) / max_val, 1.0)
    sz_bar_len = int(sz_ratio * bar_length)
    if data.sz_net >= 0:
        sz_bar = "█" * sz_bar_len + "░" * (bar_length - sz_bar_len)
        print(f"    深股通 [{sz_color}{sz_bar}{reset}] {sz_sign}{data.sz_net:.2f}亿")
    else:
        sz_bar = "░" * (bar_length - sz_bar_len) + "█" * sz_bar_len
        print(f"    深股通 [{sz_color}{sz_bar}{reset}] {sz_sign}{data.sz_net:.2f}亿")
    
    print("\n" + "=" * 80)
    print("  按 Ctrl+C 退出监控")
    print("=" * 80)


def format_north_flow_summary(data: NorthFlowData) -> str:
    """格式化北向资金摘要（用于通知）"""
    if not data:
        return "北向资金数据暂无"
    
    sign = "+" if data.total_net >= 0 else ""
    sh_sign = "+" if data.sh_net >= 0 else ""
    sz_sign = "+" if data.sz_net >= 0 else ""
    
    return (
        f"📊 北向资金 {data.timestamp.strftime('%H:%M')}\n"
        f"━━━━━━━━━━━━━\n"
        f"💰 净流入: {sign}{data.total_net:.2f}亿\n"
        f"🔷 沪股通: {sh_sign}{data.sh_net:.2f}亿\n"
        f"🔶 深股通: {sz_sign}{data.sz_net:.2f}亿\n"
        f"📈 趋势: {data.trend.value} {data.trend_icon}"
    )
