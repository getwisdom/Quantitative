# -*- coding: utf-8 -*-
"""
个股实时监控模块

支持用户自定义股票列表的实时行情监控和预警。

功能特性:
- 自选股实时行情
- 价格预警(突破/跌破)
- 涨跌幅预警
- 成交量异动预警
- 多种通知方式

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Set
from enum import Enum
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class AlertType(Enum):
    """预警类型"""
    PRICE_UPPER = "突破上限"
    PRICE_LOWER = "跌破下限"
    CHANGE_UP = "涨幅预警"
    CHANGE_DOWN = "跌幅预警"
    VOLUME_SURGE = "放量异动"
    LIMIT_UP = "涨停"
    LIMIT_DOWN = "跌停"
    # K线技术指标预警
    MA_GOLDEN_CROSS = "均线金叉"
    MA_DEATH_CROSS = "均线死叉"
    MACD_GOLDEN_CROSS = "MACD金叉"
    MACD_DEATH_CROSS = "MACD死叉"
    KDJ_OVERSOLD = "KDJ超卖"
    KDJ_OVERBOUGHT = "KDJ超买"
    BREAK_RESISTANCE = "突破压力位"
    BREAK_SUPPORT = "跌破支撑位"
    NEW_HIGH = "创新高"
    NEW_LOW = "创新低"


@dataclass
class StockQuote:
    """股票实时行情"""
    code: str                     # 股票代码
    name: str                     # 股票名称
    price: float                  # 当前价格
    open: float                   # 开盘价
    high: float                   # 最高价
    low: float                    # 最低价
    pre_close: float              # 昨收价
    volume: float                 # 成交量(手)
    amount: float                 # 成交额(元)
    bid_price: float = 0.0        # 买一价
    ask_price: float = 0.0        # 卖一价
    bid_volume: float = 0.0       # 买一量
    ask_volume: float = 0.0       # 卖一量
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def change(self) -> float:
        """涨跌额"""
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
    def turnover_rate(self) -> float:
        """换手率(%) - 需要外部提供流通股本"""
        return 0.0
    
    @property
    def is_limit_up(self) -> bool:
        """是否涨停"""
        if self.pre_close == 0:
            return False
        limit_pct = 20.0 if self._is_kcb_or_cyb() else 10.0
        return self.change_pct >= limit_pct - 0.01
    
    @property
    def is_limit_down(self) -> bool:
        """是否跌停"""
        if self.pre_close == 0:
            return False
        limit_pct = 20.0 if self._is_kcb_or_cyb() else 10.0
        return self.change_pct <= -limit_pct + 0.01
    
    def _is_kcb_or_cyb(self) -> bool:
        """是否科创板或创业板"""
        return self.code.startswith('688') or self.code.startswith('300')
    
    @property
    def color_code(self) -> str:
        """ANSI颜色代码"""
        if self.change_pct > 0:
            return '\033[91m'  # 红色
        elif self.change_pct < 0:
            return '\033[92m'  # 绿色
        else:
            return '\033[0m'
    
    @property
    def status_icon(self) -> str:
        """状态图标"""
        if self.is_limit_up:
            return "🔴"  # 涨停
        elif self.is_limit_down:
            return "🟢"  # 跌停
        elif self.change_pct >= 5:
            return "🔥"  # 大涨
        elif self.change_pct <= -5:
            return "❄️"   # 大跌
        elif self.change_pct > 0:
            return "▲"
        elif self.change_pct < 0:
            return "▼"
        else:
            return "━"


@dataclass
class StockAlert:
    """股票预警设置"""
    code: str
    price_upper: Optional[float] = None   # 价格上限
    price_lower: Optional[float] = None   # 价格下限
    change_upper: Optional[float] = None  # 涨幅上限(%)
    change_lower: Optional[float] = None  # 跌幅下限(%)
    volume_ratio: Optional[float] = None  # 量比预警倍数


class StockMonitor:
    """
    个股实时监控器
    
    支持自定义股票列表的实时行情监控和预警功能。
    
    ⚡ 已集成共享数据中心 (SharedDataHub)，与其他监控模块共享数据
    
    使用示例:
    ```python
    monitor = StockMonitor()
    
    # 添加自选股
    monitor.add_stock("600519")  # 贵州茅台
    monitor.add_stock("000858")  # 五粮液
    
    # 或批量添加
    monitor.add_stocks(["601318", "600036", "000001"])
    
    # 设置价格预警
    monitor.set_alert("600519", price_upper=2000, price_lower=1800)
    
    # 设置涨跌幅预警
    monitor.set_alert("000858", change_upper=5.0, change_lower=-5.0)
    
    # 启动监控
    monitor.start()
    ```
    """
    
    # 配置文件路径
    CONFIG_FILE = Path("watchlist.json")
    
    def __init__(self, refresh_interval: float = 3.0, use_shared_hub: bool = True):
        """
        初始化个股监控器
        
        Args:
            refresh_interval: 刷新间隔（秒）
            use_shared_hub: 是否使用共享数据中心 (默认True)
        """
        self._refresh_interval = refresh_interval
        self._session = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 共享数据中心
        self._use_shared_hub = use_shared_hub
        self._shared_hub = None
        
        # 自选股列表
        self._watchlist: Set[str] = set()
        
        # 行情缓存
        self._quotes: Dict[str, StockQuote] = {}
        self._history: Dict[str, List[StockQuote]] = {}
        self._prev_volume: Dict[str, float] = {}  # 上一分钟成交量
        
        # 预警设置
        self._alerts: Dict[str, StockAlert] = {}
        self._triggered_alerts: Dict[str, datetime] = {}
        self._alert_cooldown = timedelta(minutes=5)
        
        # 回调函数
        self._quote_callbacks: List[Callable[[Dict[str, StockQuote]], None]] = []
        self._alert_callbacks: List[Callable[[str, StockQuote, AlertType, str], None]] = []
        
        # 初始化共享数据中心
        if use_shared_hub:
            self._init_shared_hub()
        
        self._init_session()
        self._load_watchlist()
        
        logger.info(f"个股监控器初始化完成 (共享数据: {use_shared_hub})，自选股: {len(self._watchlist)}只")
    
    def _init_shared_hub(self):
        """初始化共享数据中心连接"""
        try:
            from .shared_data_hub import get_shared_hub, SubscriberType
            self._shared_hub = get_shared_hub()
            
            # 订阅数据更新
            self._shared_hub.subscribe(
                subscriber_id="stock_monitor",
                subscriber_type=SubscriberType.STOCK_MONITOR,
                on_quote_update=self._on_shared_quote_update,
                on_watchlist_change=self._on_watchlist_change
            )
            
            logger.info("个股监控器已连接到共享数据中心")
        except Exception as e:
            logger.warning(f"共享数据中心连接失败，使用独立模式: {e}")
            self._use_shared_hub = False
    
    def _on_shared_quote_update(self, shared_quotes):
        """共享行情更新回调 - 转换数据格式并触发预警检测"""
        try:
            for code, sq in shared_quotes.items():
                # 转换 SharedQuote 为 StockQuote
                quote = StockQuote(
                    code=sq.code,
                    name=sq.name,
                    price=sq.price,
                    open=sq.open,
                    high=sq.high,
                    low=sq.low,
                    pre_close=sq.pre_close,
                    volume=sq.volume,
                    amount=sq.amount,
                    bid_price=sq.bid_price,
                    ask_price=sq.ask_price,
                    timestamp=sq.timestamp
                )
                
                self._quotes[code] = quote
                
                # 检查预警
                if code in self._alerts:
                    self._check_alerts(code, quote)
            
            # 触发回调
            for callback in self._quote_callbacks:
                try:
                    callback(self._quotes)
                except Exception as e:
                    logger.error(f"行情回调执行失败: {e}")
                    
        except Exception as e:
            logger.error(f"处理共享行情更新失败: {e}")
    
    def _on_watchlist_change(self, watchlist):
        """自选股变更回调"""
        self._watchlist = set(watchlist)
        logger.info(f"个股监控自选股已同步: {len(watchlist)}只")
    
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
    
    def _load_watchlist(self):
        """加载自选股列表"""
        if self.CONFIG_FILE.exists():
            try:
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._watchlist = set(data.get('stocks', []))
                    
                    # 加载预警设置
                    for alert_data in data.get('alerts', []):
                        alert = StockAlert(**alert_data)
                        self._alerts[alert.code] = alert
                    
                    logger.info(f"加载自选股配置: {len(self._watchlist)}只股票")
            except Exception as e:
                logger.error(f"加载自选股配置失败: {e}")
    
    def _save_watchlist(self):
        """保存自选股列表"""
        try:
            data = {
                'stocks': list(self._watchlist),
                'alerts': [
                    {
                        'code': a.code,
                        'price_upper': a.price_upper,
                        'price_lower': a.price_lower,
                        'change_upper': a.change_upper,
                        'change_lower': a.change_lower,
                        'volume_ratio': a.volume_ratio
                    }
                    for a in self._alerts.values()
                ],
                'updated_at': datetime.now().isoformat()
            }
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug("自选股配置已保存")
        except Exception as e:
            logger.error(f"保存自选股配置失败: {e}")
    
    def add_stock(self, code: str) -> bool:
        """
        添加自选股
        
        Args:
            code: 股票代码（6位数字，如 600519）
        
        Returns:
            是否添加成功
        """
        # 规范化代码
        code = code.strip()
        if len(code) != 6 or not code.isdigit():
            logger.warning(f"无效的股票代码: {code}")
            return False
        
        if code in self._watchlist:
            logger.info(f"股票 {code} 已在自选股列表中")
            return True
        
        self._watchlist.add(code)
        self._save_watchlist()
        logger.info(f"添加自选股: {code}")
        return True
    
    def add_stocks(self, codes: List[str]) -> int:
        """
        批量添加自选股
        
        Args:
            codes: 股票代码列表
        
        Returns:
            成功添加的数量
        """
        count = 0
        for code in codes:
            if self.add_stock(code):
                count += 1
        return count
    
    def remove_stock(self, code: str) -> bool:
        """移除自选股"""
        if code in self._watchlist:
            self._watchlist.remove(code)
            if code in self._alerts:
                del self._alerts[code]
            self._save_watchlist()
            logger.info(f"移除自选股: {code}")
            return True
        return False
    
    def clear_watchlist(self):
        """清空自选股列表"""
        self._watchlist.clear()
        self._alerts.clear()
        self._save_watchlist()
        logger.info("自选股列表已清空")
    
    def get_watchlist(self) -> List[str]:
        """获取自选股列表"""
        return list(self._watchlist)
    
    def set_alert(self, code: str, 
                  price_upper: float = None,
                  price_lower: float = None,
                  change_upper: float = None,
                  change_lower: float = None,
                  volume_ratio: float = None) -> None:
        """
        设置股票预警
        
        Args:
            code: 股票代码
            price_upper: 价格上限预警
            price_lower: 价格下限预警
            change_upper: 涨幅预警(%)
            change_lower: 跌幅预警(%)
            volume_ratio: 量比预警倍数
        """
        if code not in self._watchlist:
            self.add_stock(code)
        
        alert = StockAlert(
            code=code,
            price_upper=price_upper,
            price_lower=price_lower,
            change_upper=change_upper,
            change_lower=change_lower,
            volume_ratio=volume_ratio
        )
        self._alerts[code] = alert
        self._save_watchlist()
        logger.info(f"设置预警: {code} -> {alert}")
    
    def clear_alert(self, code: str):
        """清除预警设置"""
        if code in self._alerts:
            del self._alerts[code]
            self._save_watchlist()
    
    def set_quote_callback(self, callback: Callable[[Dict[str, StockQuote]], None]):
        """设置行情回调"""
        self._quote_callbacks.append(callback)
    
    def set_alert_callback(self, callback: Callable[[str, StockQuote, AlertType, str], None]):
        """设置预警回调"""
        self._alert_callbacks.append(callback)
    
    def get_quotes(self) -> Dict[str, StockQuote]:
        """获取所有行情"""
        return self._quotes.copy()
    
    def get_quote(self, code: str) -> Optional[StockQuote]:
        """获取单只股票行情"""
        return self._quotes.get(code)
    
    def start(self):
        """启动监控"""
        if self._running:
            return
        
        if not self._watchlist:
            logger.warning("自选股列表为空，请先添加股票")
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("个股监控已启动")
    
    def stop(self):
        """停止监控"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("个股监控已停止")
    
    def _run_loop(self):
        """监控主循环"""
        while self._running:
            try:
                if self._watchlist:
                    self._fetch_quotes()
                    self._check_alerts()
                    self._notify_callbacks()
            except Exception as e:
                logger.error(f"个股监控循环错误: {e}")
            
            time.sleep(self._refresh_interval)
    
    def _fetch_quotes(self):
        """获取股票行情"""
        if not self._session or not self._watchlist:
            return
        
        try:
            # 转换为新浪代码格式
            sina_codes = []
            for code in self._watchlist:
                if code.startswith('6'):
                    sina_codes.append(f"sh{code}")
                elif code.startswith('0') or code.startswith('3'):
                    sina_codes.append(f"sz{code}")
                elif code.startswith('8') or code.startswith('4'):
                    sina_codes.append(f"bj{code}")  # 北交所
            
            if not sina_codes:
                return
            
            # 分批请求（每批最多50只）
            batch_size = 50
            for i in range(0, len(sina_codes), batch_size):
                batch = sina_codes[i:i+batch_size]
                self._fetch_batch(batch)
                
        except Exception as e:
            logger.error(f"获取股票行情失败: {e}")
    
    def _fetch_batch(self, sina_codes: List[str]):
        """批量获取行情"""
        url = f"http://hq.sinajs.cn/list={','.join(sina_codes)}"
        
        try:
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
                    
                    # 提取标准代码
                    std_code = sina_code[2:]  # 去掉 sh/sz/bj 前缀
                    
                    fields = data_str.split(',')
                    
                    # 新浪股票数据格式（21个字段）:
                    # 0:名称, 1:今开, 2:昨收, 3:当前价, 4:最高, 5:最低,
                    # 6:买一价, 7:卖一价, 8:成交量(股), 9:成交额(元),
                    # 10-19: 五档买卖盘, 20:日期, 21:时间
                    if len(fields) >= 10:
                        quote = StockQuote(
                            code=std_code,
                            name=fields[0],
                            price=float(fields[3] or 0),
                            open=float(fields[1] or 0),
                            pre_close=float(fields[2] or 0),
                            high=float(fields[4] or 0),
                            low=float(fields[5] or 0),
                            bid_price=float(fields[6] or 0),
                            ask_price=float(fields[7] or 0),
                            volume=float(fields[8] or 0) / 100,  # 转为手
                            amount=float(fields[9] or 0),
                            timestamp=datetime.now()
                        )
                        
                        # 更新缓存
                        self._quotes[std_code] = quote
                        
                        # 记录历史
                        if std_code not in self._history:
                            self._history[std_code] = []
                        self._history[std_code].append(quote)
                        if len(self._history[std_code]) > 500:
                            self._history[std_code] = self._history[std_code][-500:]
                
                except Exception as e:
                    logger.debug(f"解析股票数据失败: {e}")
                    
        except Exception as e:
            logger.error(f"批量获取行情失败: {e}")
    
    def _check_alerts(self):
        """检查预警条件"""
        now = datetime.now()
        
        for code, alert in self._alerts.items():
            quote = self._quotes.get(code)
            if not quote or quote.price == 0:
                continue
            
            # 检查冷却期
            alert_key = f"{code}"
            last_trigger = self._triggered_alerts.get(alert_key)
            if last_trigger and now - last_trigger < self._alert_cooldown:
                continue
            
            triggered_type = None
            message = None
            
            # 涨停/跌停预警（最高优先级）
            if quote.is_limit_up:
                triggered_type = AlertType.LIMIT_UP
                message = f"涨停！当前价 {quote.price:.2f}"
            elif quote.is_limit_down:
                triggered_type = AlertType.LIMIT_DOWN
                message = f"跌停！当前价 {quote.price:.2f}"
            
            # 价格预警
            elif alert.price_upper and quote.price >= alert.price_upper:
                triggered_type = AlertType.PRICE_UPPER
                message = f"突破价格上限 {alert.price_upper:.2f}，当前 {quote.price:.2f}"
            elif alert.price_lower and quote.price <= alert.price_lower:
                triggered_type = AlertType.PRICE_LOWER
                message = f"跌破价格下限 {alert.price_lower:.2f}，当前 {quote.price:.2f}"
            
            # 涨跌幅预警
            elif alert.change_upper and quote.change_pct >= alert.change_upper:
                triggered_type = AlertType.CHANGE_UP
                message = f"涨幅达到 {quote.change_pct:.2f}%，超过预警线 {alert.change_upper}%"
            elif alert.change_lower and quote.change_pct <= alert.change_lower:
                triggered_type = AlertType.CHANGE_DOWN
                message = f"跌幅达到 {quote.change_pct:.2f}%，超过预警线 {alert.change_lower}%"
            
            # 触发预警
            if triggered_type:
                self._triggered_alerts[alert_key] = now
                
                for callback in self._alert_callbacks:
                    try:
                        callback(code, quote, triggered_type, message)
                    except Exception as e:
                        logger.error(f"预警回调失败: {e}")
    
    def _notify_callbacks(self):
        """通知行情回调"""
        for callback in self._quote_callbacks:
            try:
                callback(self._quotes)
            except Exception as e:
                logger.error(f"行情回调失败: {e}")
    
    @property
    def is_running(self) -> bool:
        return self._running


def print_stock_table(quotes: Dict[str, StockQuote], title: str = "自选股行情"):
    """打印股票行情表格"""
    if not quotes:
        print("暂无数据")
        return
    
    # 清屏
    print("\033[2J\033[H", end="")
    
    # 标题
    print("=" * 90)
    print(f"                          📈 {title}")
    print(f"                      更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 90)
    
    # 表头
    print(f"\n  {'代码':<8} {'名称':<10} {'现价':>10} {'涨跌幅':>10} {'涨跌额':>8} {'最高':>10} {'最低':>10} {'成交额':>12}")
    print("-" * 90)
    
    # 按涨跌幅排序
    sorted_quotes = sorted(quotes.values(), key=lambda q: q.change_pct, reverse=True)
    
    for quote in sorted_quotes:
        # 颜色
        color = quote.color_code
        reset = '\033[0m'
        
        # 状态图标
        icon = quote.status_icon
        
        # 涨跌符号
        sign = "+" if quote.change >= 0 else ""
        
        # 成交额格式化
        if quote.amount >= 100000000:
            amount_str = f"{quote.amount/100000000:.2f}亿"
        elif quote.amount >= 10000:
            amount_str = f"{quote.amount/10000:.0f}万"
        else:
            amount_str = f"{quote.amount:.0f}"
        
        print(f"  {quote.code:<8} {quote.name:<10} "
              f"{color}{quote.price:>10.2f}{reset} "
              f"{color}{sign}{quote.change_pct:>9.2f}%{reset} "
              f"{color}{sign}{quote.change:>7.2f}{reset} "
              f"{quote.high:>10.2f} {quote.low:>10.2f} "
              f"{amount_str:>12} {icon}")
    
    print("-" * 90)
    
    # 统计信息
    up_count = sum(1 for q in quotes.values() if q.change_pct > 0)
    down_count = sum(1 for q in quotes.values() if q.change_pct < 0)
    flat_count = len(quotes) - up_count - down_count
    
    print(f"\n  统计: 上涨 {up_count} 只 | 下跌 {down_count} 只 | 平盘 {flat_count} 只 | 共 {len(quotes)} 只")
    print("\n  按 Ctrl+C 退出监控")
    print("=" * 90)
