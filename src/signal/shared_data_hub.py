# -*- coding: utf-8 -*-
"""
共享数据中心

统一管理所有监控模块的股票数据，实现数据共享，避免重复获取。

功能特性:
1. 统一自选股管理 - 所有模块共享同一份watchlist
2. 实时行情共享 - 批量获取后分发给各订阅者
3. K线数据缓存 - 技术指标计算数据共享
4. 事件广播 - 数据更新时通知所有监控模块

支持的订阅者:
- 实时监控 (StockMonitor)
- 买卖推荐 (RealtimeAdvisor)
- 个股监控 (StockMonitorWidget)
- K线信号 (KLineSignalMonitor)

Author: QuantTrader Team
Date: 2026-01-22
"""

import threading
import time
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Set, Any
from pathlib import Path
from enum import Enum
import logging
import weakref

logger = logging.getLogger(__name__)


class SubscriberType(Enum):
    """订阅者类型"""
    REALTIME_MONITOR = "realtime_monitor"    # 实时监控
    ADVISOR = "advisor"                       # 买卖推荐
    STOCK_MONITOR = "stock_monitor"           # 个股监控
    KLINE_SIGNAL = "kline_signal"             # K线信号
    CUSTOM = "custom"                         # 自定义


@dataclass
class SharedQuote:
    """
    共享行情数据结构
    
    统一所有模块使用的行情格式
    """
    code: str                     # 股票代码 (如 600000.SH)
    name: str                     # 股票名称
    price: float                  # 当前价格
    open: float                   # 开盘价
    high: float                   # 最高价
    low: float                    # 最低价
    pre_close: float              # 昨收价
    volume: float                 # 成交量
    amount: float                 # 成交额
    bid_price: float = 0.0        # 买一价
    ask_price: float = 0.0        # 卖一价
    bid_volume: float = 0.0       # 买一量
    ask_volume: float = 0.0       # 卖一量
    timestamp: datetime = field(default_factory=datetime.now)
    
    # 额外信息
    update_count: int = 0         # 更新次数
    source: str = "shared"        # 数据来源
    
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
    def is_limit_up(self) -> bool:
        """是否涨停"""
        if self.pre_close == 0:
            return False
        # 科创板/创业板 20%，其他10%
        is_kcb_cyb = self.code.startswith(('688', '300', '301'))
        limit_pct = 20.0 if is_kcb_cyb else 10.0
        return self.change_pct >= limit_pct - 0.1
    
    @property
    def is_limit_down(self) -> bool:
        """是否跌停"""
        if self.pre_close == 0:
            return False
        is_kcb_cyb = self.code.startswith(('688', '300', '301'))
        limit_pct = 20.0 if is_kcb_cyb else 10.0
        return self.change_pct <= -limit_pct + 0.1
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'code': self.code,
            'name': self.name,
            'price': self.price,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'pre_close': self.pre_close,
            'volume': self.volume,
            'amount': self.amount,
            'change': self.change,
            'change_pct': self.change_pct,
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class KLineData:
    """
    K线数据缓存
    
    用于技术指标计算的历史K线数据
    """
    code: str
    df: Any  # pandas DataFrame
    period: str = "daily"         # daily, 60min, 30min, etc.
    last_update: datetime = field(default_factory=datetime.now)
    
    def is_expired(self, max_age_minutes: int = 5) -> bool:
        """检查数据是否过期"""
        age = datetime.now() - self.last_update
        return age > timedelta(minutes=max_age_minutes)


class SharedDataHub:
    """
    共享数据中心
    
    单例模式，统一管理所有监控模块的数据获取和分发。
    
    使用示例:
    ```python
    # 获取共享数据中心
    hub = SharedDataHub.get_instance()
    
    # 订阅行情更新
    hub.subscribe(
        subscriber_id="my_monitor",
        subscriber_type=SubscriberType.CUSTOM,
        callback=on_quote_update
    )
    
    # 启动数据服务
    hub.start()
    
    # 获取最新行情
    quote = hub.get_quote("600000.SH")
    
    # 获取K线数据（带缓存）
    kline = hub.get_kline("600000.SH", period="daily")
    ```
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._initialized = True
        
        # 自选股列表 - 统一管理
        self._watchlist: Set[str] = set()
        self._watchlist_lock = threading.Lock()
        
        # 行情缓存
        self._quotes: Dict[str, SharedQuote] = {}
        self._quotes_lock = threading.Lock()
        
        # K线数据缓存
        self._klines: Dict[str, KLineData] = {}
        self._klines_lock = threading.Lock()
        
        # 订阅者管理
        self._subscribers: Dict[str, Dict] = {}
        self._subscribers_lock = threading.Lock()
        
        # 运行状态
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._refresh_interval = 3.0  # 默认3秒刷新
        
        # 数据源
        self._data_feed = None
        
        # 配置路径
        self._watchlist_path = Path("watchlist.json")
        
        # 加载自选股
        self._load_watchlist()
        
        logger.info("共享数据中心初始化完成")
    
    @classmethod
    def get_instance(cls) -> 'SharedDataHub':
        """获取单例实例"""
        return cls()
    
    # ==================== 自选股管理 ====================
    
    def _load_watchlist(self) -> None:
        """加载自选股列表"""
        # 尝试多个可能的路径
        possible_paths = [
            Path("watchlist.json"),
            Path("config/watchlist.json"),
            Path(__file__).parent.parent.parent / "watchlist.json",  # 项目根目录
        ]
        
        for path in possible_paths:
            try:
                if path.exists():
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        stocks = data.get('stocks', [])
                        
                        with self._watchlist_lock:
                            for stock in stocks:
                                if isinstance(stock, dict):
                                    code = stock.get('code', '')
                                else:
                                    code = str(stock)
                                if code:
                                    self._watchlist.add(code)
                        
                        if self._watchlist:
                            self._watchlist_path = path  # 记住成功的路径
                            logger.info(f"加载自选股 {len(self._watchlist)} 只 (从 {path})")
                            return
            except Exception as e:
                logger.debug(f"尝试从 {path} 加载自选股失败: {e}")
        
        logger.warning("未找到自选股配置文件 watchlist.json")
    
    def reload_watchlist(self) -> None:
        """重新加载自选股"""
        with self._watchlist_lock:
            self._watchlist.clear()
        self._load_watchlist()
        # 通知所有订阅者
        self._notify_watchlist_change()
    
    def get_watchlist(self) -> List[str]:
        """获取自选股列表"""
        with self._watchlist_lock:
            return list(self._watchlist)
    
    def add_stock(self, code: str) -> None:
        """添加自选股"""
        with self._watchlist_lock:
            self._watchlist.add(code)
        self._save_watchlist()
        self._notify_watchlist_change()
    
    def remove_stock(self, code: str) -> None:
        """移除自选股"""
        with self._watchlist_lock:
            self._watchlist.discard(code)
        self._save_watchlist()
        self._notify_watchlist_change()
    
    def _save_watchlist(self) -> None:
        """保存自选股列表"""
        try:
            with self._watchlist_lock:
                data = {
                    'stocks': [{'code': c} for c in self._watchlist],
                    'update_time': datetime.now().isoformat()
                }
            with open(self._watchlist_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存自选股失败: {e}")
    
    def _notify_watchlist_change(self) -> None:
        """通知自选股变更"""
        watchlist = self.get_watchlist()
        with self._subscribers_lock:
            for sub_id, sub_info in self._subscribers.items():
                if sub_info.get('on_watchlist_change'):
                    try:
                        sub_info['on_watchlist_change'](watchlist)
                    except Exception as e:
                        logger.error(f"通知订阅者 {sub_id} 失败: {e}")
    
    # ==================== 订阅管理 ====================
    
    def subscribe(
        self,
        subscriber_id: str,
        subscriber_type: SubscriberType,
        on_quote_update: Optional[Callable[[Dict[str, SharedQuote]], None]] = None,
        on_watchlist_change: Optional[Callable[[List[str]], None]] = None,
        on_kline_update: Optional[Callable[[str, Any], None]] = None
    ) -> None:
        """
        订阅数据更新
        
        Args:
            subscriber_id: 订阅者唯一标识
            subscriber_type: 订阅者类型
            on_quote_update: 行情更新回调
            on_watchlist_change: 自选股变更回调
            on_kline_update: K线更新回调
        """
        with self._subscribers_lock:
            self._subscribers[subscriber_id] = {
                'type': subscriber_type,
                'on_quote_update': on_quote_update,
                'on_watchlist_change': on_watchlist_change,
                'on_kline_update': on_kline_update,
                'subscribe_time': datetime.now()
            }
        logger.info(f"订阅者 {subscriber_id} ({subscriber_type.value}) 已注册")
    
    def unsubscribe(self, subscriber_id: str) -> None:
        """取消订阅"""
        with self._subscribers_lock:
            if subscriber_id in self._subscribers:
                del self._subscribers[subscriber_id]
                logger.info(f"订阅者 {subscriber_id} 已取消")
    
    def get_subscriber_count(self) -> int:
        """获取订阅者数量"""
        with self._subscribers_lock:
            return len(self._subscribers)
    
    # ==================== 行情数据 ====================
    
    def get_quote(self, code: str) -> Optional[SharedQuote]:
        """获取单个股票行情"""
        with self._quotes_lock:
            return self._quotes.get(code)
    
    def get_all_quotes(self) -> Dict[str, SharedQuote]:
        """获取所有行情"""
        with self._quotes_lock:
            return self._quotes.copy()
    
    def get_quotes_for_watchlist(self) -> Dict[str, SharedQuote]:
        """获取自选股行情"""
        watchlist = self.get_watchlist()
        with self._quotes_lock:
            return {code: self._quotes[code] for code in watchlist if code in self._quotes}
    
    def _fetch_quotes(self) -> None:
        """
        获取行情数据
        
        统一通过 DataManager 获取，避免独立发起网络请求
        """
        watchlist = self.get_watchlist()
        if not watchlist:
            return
        
        try:
            # 使用 DataManager
            from ..core.data_manager import get_data_manager
            dm = get_data_manager()
            
            new_quotes = {}
            with self._quotes_lock:
                for code in watchlist:
                    clean_code = code.split('.')[0]
                    raw = dm.get_quote(clean_code)
                    
                    if raw is None:
                        continue
                    
                    # 转换为共享格式
                    old_quote = self._quotes.get(code)
                    update_count = (old_quote.update_count + 1) if old_quote else 1
                    
                    quote = SharedQuote(
                        code=code,
                        name=getattr(raw, 'name', ''),
                        price=getattr(raw, 'price', 0.0),
                        open=getattr(raw, 'open', 0.0),
                        high=getattr(raw, 'high', 0.0),
                        low=getattr(raw, 'low', 0.0),
                        pre_close=getattr(raw, 'pre_close', 0.0),
                        volume=getattr(raw, 'volume', 0),
                        amount=getattr(raw, 'amount', 0),
                        bid_price=getattr(raw, 'bid_price', 0.0),
                        ask_price=getattr(raw, 'ask_price', 0.0),
                        bid_volume=getattr(raw, 'bid_volume', 0),
                        ask_volume=getattr(raw, 'ask_volume', 0),
                        timestamp=datetime.now(),
                        update_count=update_count,
                        source="shared_hub"
                    )
                    self._quotes[code] = quote
                    new_quotes[code] = quote
            
            # 通知所有订阅者
            if new_quotes:
                self._notify_quote_update(new_quotes)
                
        except Exception as e:
            logger.error(f"获取行情失败: {e}")
    
    def _notify_quote_update(self, quotes: Dict[str, SharedQuote]) -> None:
        """通知行情更新"""
        with self._subscribers_lock:
            for sub_id, sub_info in self._subscribers.items():
                callback = sub_info.get('on_quote_update')
                if callback:
                    try:
                        callback(quotes)
                    except Exception as e:
                        logger.error(f"通知订阅者 {sub_id} 行情失败: {e}")
    
    # ==================== K线数据 ====================
    
    def get_kline(
        self,
        code: str,
        period: str = "daily",
        days: int = 120,
        force_refresh: bool = False
    ) -> Optional[Any]:
        """
        获取K线数据（带缓存）
        
        Args:
            code: 股票代码
            period: 周期 (daily, 60min, 30min)
            days: 获取天数
            force_refresh: 强制刷新
            
        Returns:
            pandas DataFrame
        """
        cache_key = f"{code}_{period}"
        
        with self._klines_lock:
            cached = self._klines.get(cache_key)
            if cached and not force_refresh and not cached.is_expired():
                return cached.df
        
        # 获取新数据
        try:
            from ..core.network import fetch_stock_history, fetch_stock_history_min
            import pandas as pd
            from datetime import datetime, timedelta
            
            clean_code = code.split('.')[0]
            
            if period == "daily":
                # 日K线 (使用带重试的接口)
                end_date = datetime.now().strftime("%Y%m%d")
                start_date = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
                
                df = fetch_stock_history(
                    symbol=clean_code,
                    period="daily",
                    start_date=start_date,
                    end_date=end_date,
                    adjust="qfq"
                )
            else:
                # 分钟K线 (使用带重试的接口)
                df = fetch_stock_history_min(
                    symbol=clean_code,
                    period=period.replace('min', ''),
                    adjust="qfq"
                )
            
            if df is not None and len(df) > 0:
                # 标准化列名
                df.columns = [c.lower() for c in df.columns]
                if '日期' in df.columns:
                    df.rename(columns={'日期': 'date'}, inplace=True)
                if '开盘' in df.columns:
                    df.rename(columns={
                        '开盘': 'open', '收盘': 'close',
                        '最高': 'high', '最低': 'low',
                        '成交量': 'volume', '成交额': 'amount'
                    }, inplace=True)
                
                # 缓存
                with self._klines_lock:
                    self._klines[cache_key] = KLineData(
                        code=code,
                        df=df,
                        period=period,
                        last_update=datetime.now()
                    )
                
                return df
                
        except Exception as e:
            logger.error(f"获取K线 {code} 失败: {e}")
        
        return None
    
    def clear_kline_cache(self, code: Optional[str] = None) -> None:
        """清除K线缓存"""
        with self._klines_lock:
            if code:
                keys_to_remove = [k for k in self._klines if k.startswith(code)]
                for k in keys_to_remove:
                    del self._klines[k]
            else:
                self._klines.clear()
    
    # ==================== 服务控制 ====================
    
    def start(self, refresh_interval: float = 3.0) -> None:
        """启动数据服务"""
        if self._running:
            logger.warning("数据服务已在运行")
            return
        
        self._refresh_interval = refresh_interval
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"共享数据服务已启动，刷新间隔: {refresh_interval}秒")
    
    def stop(self) -> None:
        """停止数据服务"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("共享数据服务已停止")
    
    def _run_loop(self) -> None:
        """数据刷新循环"""
        while self._running:
            try:
                self._fetch_quotes()
            except Exception as e:
                logger.error(f"数据刷新循环异常: {e}")
            
            time.sleep(self._refresh_interval)
    
    @property
    def is_running(self) -> bool:
        """是否正在运行"""
        return self._running
    
    def get_status(self) -> Dict[str, Any]:
        """获取服务状态"""
        return {
            'running': self._running,
            'watchlist_count': len(self._watchlist),
            'quote_count': len(self._quotes),
            'kline_cache_count': len(self._klines),
            'subscriber_count': len(self._subscribers),
            'refresh_interval': self._refresh_interval
        }


# ==================== 便捷函数 ====================

_hub_instance: Optional[SharedDataHub] = None


def get_shared_hub() -> SharedDataHub:
    """获取共享数据中心实例"""
    global _hub_instance
    if _hub_instance is None:
        _hub_instance = SharedDataHub.get_instance()
    return _hub_instance


def get_shared_quote(code: str) -> Optional[SharedQuote]:
    """获取共享行情"""
    return get_shared_hub().get_quote(code)


def get_shared_kline(code: str, period: str = "daily") -> Optional[Any]:
    """获取共享K线数据"""
    return get_shared_hub().get_kline(code, period)


def subscribe_quotes(
    subscriber_id: str,
    on_update: Callable[[Dict[str, SharedQuote]], None]
) -> None:
    """快速订阅行情更新"""
    get_shared_hub().subscribe(
        subscriber_id=subscriber_id,
        subscriber_type=SubscriberType.CUSTOM,
        on_quote_update=on_update
    )


# ==================== 测试代码 ====================

if __name__ == "__main__":
    import sys
    
    logging.basicConfig(level=logging.INFO)
    
    # 创建测试回调
    def on_quote(quotes: Dict[str, SharedQuote]):
        for code, q in quotes.items():
            print(f"  {q.name}: {q.price:.2f} ({q.change_pct:+.2f}%)")
    
    # 获取共享中心
    hub = get_shared_hub()
    
    # 订阅
    hub.subscribe(
        subscriber_id="test_monitor",
        subscriber_type=SubscriberType.CUSTOM,
        on_quote_update=on_quote
    )
    
    print(f"自选股: {hub.get_watchlist()}")
    print(f"状态: {hub.get_status()}")
    
    # 启动服务
    hub.start(refresh_interval=5.0)
    
    # 运行一段时间
    try:
        print("\n按 Ctrl+C 退出...\n")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        hub.stop()
        print("\n已停止")
