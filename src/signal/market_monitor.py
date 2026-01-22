# -*- coding: utf-8 -*-
"""
大盘指数实时监控模块

提供主要市场指数的实时行情监控和预警功能。

支持的指数:
- 上证指数 (000001.SH)
- 深证成指 (399001.SZ)
- 创业板指 (399006.SZ)
- 科创50 (000688.SH)
- 沪深300 (000300.SH)
- 中证500 (000905.SH)

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class MarketStatus(Enum):
    """市场状态"""
    PRE_MARKET = "盘前"          # 盘前
    MORNING_CALL = "早盘集合竞价"  # 9:15-9:25
    MORNING_SESSION = "上午盘"    # 9:30-11:30
    LUNCH_BREAK = "午间休市"      # 11:30-13:00
    AFTERNOON_SESSION = "下午盘"  # 13:00-15:00
    CLOSED = "已收盘"            # 15:00后
    WEEKEND = "周末休市"          # 周末


class MarketTrend(Enum):
    """市场趋势"""
    STRONG_UP = "强势上涨"
    UP = "上涨"
    FLAT = "横盘"
    DOWN = "下跌"
    STRONG_DOWN = "强势下跌"


@dataclass
class IndexQuote:
    """指数行情数据"""
    code: str                     # 指数代码
    name: str                     # 指数名称
    price: float                  # 当前点位
    open: float                   # 开盘点位
    high: float                   # 最高点位
    low: float                    # 最低点位
    pre_close: float              # 昨收点位
    volume: float                 # 成交量（亿手）
    amount: float                 # 成交额（亿元）
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def change(self) -> float:
        """涨跌点数"""
        return self.price - self.pre_close
    
    @property
    def change_pct(self) -> float:
        """涨跌幅(%)"""
        if self.pre_close == 0:
            return 0.0
        return (self.price - self.pre_close) / self.pre_close * 100
    
    @property
    def amplitude(self) -> float:
        """振幅(%)"""
        if self.pre_close == 0:
            return 0.0
        return (self.high - self.low) / self.pre_close * 100
    
    @property
    def trend(self) -> MarketTrend:
        """市场趋势判断"""
        pct = self.change_pct
        if pct >= 2.0:
            return MarketTrend.STRONG_UP
        elif pct >= 0.5:
            return MarketTrend.UP
        elif pct <= -2.0:
            return MarketTrend.STRONG_DOWN
        elif pct <= -0.5:
            return MarketTrend.DOWN
        else:
            return MarketTrend.FLAT
    
    @property
    def trend_icon(self) -> str:
        """趋势图标"""
        icons = {
            MarketTrend.STRONG_UP: "🚀",
            MarketTrend.UP: "📈",
            MarketTrend.FLAT: "➡️",
            MarketTrend.DOWN: "📉",
            MarketTrend.STRONG_DOWN: "💥",
        }
        return icons.get(self.trend, "")
    
    @property
    def color_code(self) -> str:
        """ANSI颜色代码"""
        if self.change_pct > 0:
            return '\033[91m'  # 红色（A股上涨为红）
        elif self.change_pct < 0:
            return '\033[92m'  # 绿色（A股下跌为绿）
        else:
            return '\033[0m'   # 默认
    
    def format_display(self) -> str:
        """格式化显示"""
        sign = "+" if self.change >= 0 else ""
        return (
            f"{self.name}: {self.price:.2f} "
            f"({sign}{self.change:.2f} {sign}{self.change_pct:.2f}%)"
        )


# 主要指数代码映射
MAJOR_INDICES = {
    "000001.SH": "上证指数",
    "399001.SZ": "深证成指",
    "399006.SZ": "创业板指",
    "000688.SH": "科创50",
    "000300.SH": "沪深300",
    "000905.SH": "中证500",
    "000852.SH": "中证1000",
    "899050.BJ": "北证50",
}

# 新浪指数代码映射
SINA_INDEX_MAP = {
    "000001.SH": "s_sh000001",
    "399001.SZ": "s_sz399001",
    "399006.SZ": "s_sz399006",
    "000688.SH": "s_sh000688",
    "000300.SH": "s_sh000300",
    "000905.SH": "s_sh000905",
    "000852.SH": "s_sh000852",
    "899050.BJ": "s_bj899050",
}


class MarketMonitor:
    """
    大盘监控器
    
    实时监控主要市场指数，支持预警和状态推送。
    
    使用示例:
    ```python
    monitor = MarketMonitor()
    
    # 设置行情回调
    monitor.set_callback(lambda quotes: print(quotes))
    
    # 设置预警
    monitor.set_alert("000001.SH", upper=3500, lower=3200)
    
    # 启动监控
    monitor.start()
    ```
    """
    
    def __init__(self, refresh_interval: float = 3.0):
        """
        初始化大盘监控器
        
        Args:
            refresh_interval: 刷新间隔（秒）
        """
        self._refresh_interval = refresh_interval
        self._session = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 行情缓存
        self._quotes: Dict[str, IndexQuote] = {}
        self._history: Dict[str, List[IndexQuote]] = {}
        
        # 回调函数
        self._callbacks: List[Callable[[Dict[str, IndexQuote]], None]] = []
        self._alert_callbacks: List[Callable[[str, IndexQuote, str], None]] = []
        
        # 预警设置: code -> {"upper": float, "lower": float}
        self._alerts: Dict[str, Dict[str, float]] = {}
        
        # 已触发的预警（防止重复）
        self._triggered_alerts: Dict[str, datetime] = {}
        self._alert_cooldown = timedelta(minutes=10)
        
        self._init_session()
        logger.info("大盘监控器初始化完成")
    
    def _init_session(self):
        """初始化HTTP会话"""
        try:
            import requests
            self._session = requests.Session()
            self._session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'http://finance.sina.com.cn'
            })
        except ImportError:
            logger.error("requests库未安装")
    
    def set_callback(self, callback: Callable[[Dict[str, IndexQuote]], None]) -> None:
        """设置行情回调"""
        self._callbacks.append(callback)
    
    def set_alert_callback(self, callback: Callable[[str, IndexQuote, str], None]) -> None:
        """
        设置预警回调
        
        Args:
            callback: 回调函数 (code, quote, message)
        """
        self._alert_callbacks.append(callback)
    
    def set_alert(self, code: str, upper: float = None, lower: float = None) -> None:
        """
        设置预警阈值
        
        Args:
            code: 指数代码
            upper: 上限预警点位
            lower: 下限预警点位
        """
        if code not in self._alerts:
            self._alerts[code] = {}
        
        if upper is not None:
            self._alerts[code]["upper"] = upper
        if lower is not None:
            self._alerts[code]["lower"] = lower
        
        logger.info(f"设置预警: {code} 上限={upper} 下限={lower}")
    
    def clear_alert(self, code: str) -> None:
        """清除预警设置"""
        if code in self._alerts:
            del self._alerts[code]
    
    def get_quotes(self) -> Dict[str, IndexQuote]:
        """获取最新行情"""
        return self._quotes.copy()
    
    def get_quote(self, code: str) -> Optional[IndexQuote]:
        """获取单个指数行情"""
        return self._quotes.get(code)
    
    def start(self) -> None:
        """启动监控"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("大盘监控已启动")
    
    def stop(self) -> None:
        """停止监控"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("大盘监控已停止")
    
    def _run_loop(self) -> None:
        """监控循环"""
        while self._running:
            try:
                self._fetch_quotes()
                self._check_alerts()
                self._notify_callbacks()
            except Exception as e:
                logger.error(f"监控循环错误: {e}")
            
            time.sleep(self._refresh_interval)
    
    def _fetch_quotes(self) -> None:
        """获取指数行情"""
        if not self._session:
            return
        
        try:
            # 构建新浪指数代码列表
            sina_codes = list(SINA_INDEX_MAP.values())
            url = f"http://hq.sinajs.cn/list={','.join(sina_codes)}"
            
            response = self._session.get(url, timeout=5)
            response.encoding = 'gbk'
            
            for line in response.text.strip().split('\n'):
                if not line or '=' not in line:
                    continue
                
                try:
                    parts = line.split('=')
                    sina_code = parts[0].split('_')[-1]
                    data_str = parts[1].strip('"').strip(';').strip('"')
                    
                    if not data_str:
                        continue
                    
                    # 查找对应的标准代码
                    std_code = None
                    for code, sc in SINA_INDEX_MAP.items():
                        if sc == sina_code:
                            std_code = code
                            break
                    
                    if not std_code:
                        continue
                    
                    fields = data_str.split(',')
                    
                    # 新浪指数数据格式: 名称,当前点,涨跌点,涨跌幅,成交量,成交额
                    if len(fields) >= 6:
                        current_price = float(fields[1] or 0)
                        change_val = float(fields[2] or 0)
                        pre_close = current_price - change_val
                        
                        quote = IndexQuote(
                            code=std_code,
                            name=fields[0],
                            price=current_price,
                            open=pre_close,  # 近似用昨收
                            high=current_price,  # 简化
                            low=current_price,   # 简化
                            pre_close=pre_close,
                            volume=float(fields[4] or 0) / 100000000,  # 转为亿
                            amount=float(fields[5] or 0) / 100000000,  # 转为亿
                            timestamp=datetime.now()
                        )
                        self._quotes[std_code] = quote
                        
                        # 记录历史
                        if std_code not in self._history:
                            self._history[std_code] = []
                        self._history[std_code].append(quote)
                        if len(self._history[std_code]) > 1000:
                            self._history[std_code] = self._history[std_code][-1000:]
                
                except Exception as e:
                    logger.debug(f"解析指数数据失败: {e}")
                    
        except Exception as e:
            logger.error(f"获取指数行情失败: {e}")
    
    def _check_alerts(self) -> None:
        """检查预警"""
        for code, thresholds in self._alerts.items():
            quote = self._quotes.get(code)
            if not quote:
                continue
            
            # 检查是否在冷却期
            last_trigger = self._triggered_alerts.get(code)
            if last_trigger and datetime.now() - last_trigger < self._alert_cooldown:
                continue
            
            message = None
            
            # 上限预警
            if "upper" in thresholds and quote.price >= thresholds["upper"]:
                message = f"突破上限 {thresholds['upper']:.2f}"
            
            # 下限预警
            elif "lower" in thresholds and quote.price <= thresholds["lower"]:
                message = f"跌破下限 {thresholds['lower']:.2f}"
            
            if message:
                self._triggered_alerts[code] = datetime.now()
                for callback in self._alert_callbacks:
                    try:
                        callback(code, quote, message)
                    except Exception as e:
                        logger.error(f"预警回调失败: {e}")
    
    def _notify_callbacks(self) -> None:
        """通知回调"""
        for callback in self._callbacks:
            try:
                callback(self._quotes)
            except Exception as e:
                logger.error(f"行情回调失败: {e}")
    
    @property
    def is_running(self) -> bool:
        return self._running


def get_market_status() -> MarketStatus:
    """获取当前市场状态"""
    now = datetime.now()
    
    # 周末
    if now.weekday() >= 5:
        return MarketStatus.WEEKEND
    
    current_time = now.time()
    from datetime import time as dtime
    
    # 盘前
    if current_time < dtime(9, 15):
        return MarketStatus.PRE_MARKET
    
    # 早盘集合竞价
    if dtime(9, 15) <= current_time < dtime(9, 30):
        return MarketStatus.MORNING_CALL
    
    # 上午盘
    if dtime(9, 30) <= current_time < dtime(11, 30):
        return MarketStatus.MORNING_SESSION
    
    # 午间休市
    if dtime(11, 30) <= current_time < dtime(13, 0):
        return MarketStatus.LUNCH_BREAK
    
    # 下午盘
    if dtime(13, 0) <= current_time < dtime(15, 0):
        return MarketStatus.AFTERNOON_SESSION
    
    # 已收盘
    return MarketStatus.CLOSED


def print_market_overview(quotes: Dict[str, IndexQuote]) -> None:
    """打印市场概览"""
    if not quotes:
        print("暂无数据")
        return
    
    # 清屏
    print("\033[2J\033[H", end="")
    
    # 标题
    print("=" * 70)
    print("                    📊 A股大盘实时监控")
    print("=" * 70)
    
    # 市场状态
    status = get_market_status()
    print(f"\n  市场状态: {status.value}  |  更新时间: {datetime.now().strftime('%H:%M:%S')}")
    print("-" * 70)
    
    # 指数行情
    print(f"\n  {'指数名称':<10} {'最新点位':>12} {'涨跌幅':>10} {'涨跌点':>10} {'成交额':>12}")
    print("-" * 70)
    
    # 按代码排序显示
    sorted_codes = ["000001.SH", "399001.SZ", "399006.SZ", "000300.SH", "000905.SH"]
    
    for code in sorted_codes:
        quote = quotes.get(code)
        if not quote:
            continue
        
        # 颜色
        if quote.change_pct > 0:
            color = '\033[91m'  # 红色
            sign = "+"
        elif quote.change_pct < 0:
            color = '\033[92m'  # 绿色
            sign = ""
        else:
            color = '\033[0m'
            sign = ""
        
        reset = '\033[0m'
        
        amount_str = f"{quote.amount:.0f}亿" if quote.amount > 0 else "-"
        
        print(f"  {quote.name:<10} {color}{quote.price:>12.2f}{reset} "
              f"{color}{sign}{quote.change_pct:>9.2f}%{reset} "
              f"{color}{sign}{quote.change:>9.2f}{reset} "
              f"{amount_str:>12}")
    
    print("-" * 70)
    
    # 市场情绪指标
    sh_quote = quotes.get("000001.SH")
    if sh_quote:
        print(f"\n  市场情绪: {sh_quote.trend_icon} {sh_quote.trend.value}")
    
    print("\n  按 Ctrl+C 退出监控")
    print("=" * 70)
