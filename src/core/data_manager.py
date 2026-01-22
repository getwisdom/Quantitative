# -*- coding: utf-8 -*-
"""
统一数据管理中心

项目级别的数据管理模块，所有数据获取请求统一由此模块处理。
其他模块不应该直接调用网络层，而是通过此模块获取数据。

设计原则:
1. 单一数据源 - 所有数据请求的唯一入口
2. 统一缓存 - 避免重复请求相同数据
3. 请求限速 - 防止触发服务器限流
4. 自动重试 - 网络错误自动恢复
5. 数据共享 - 多模块共享同一份数据

支持的数据类型:
- 实时行情 (Realtime Quotes)
- 日K线/周K线/月K线 (Daily/Weekly/Monthly OHLCV)
- 分钟K线 (Minute OHLCV)
- 股票列表 (Stock List)
- 指数数据 (Index Data)

Author: QuantTrader Team
Date: 2026-01-22
"""

import threading
import time
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Set, Any, Tuple
from pathlib import Path
from enum import Enum
import pandas as pd

logger = logging.getLogger(__name__)


# ==================== 数据结构定义 ====================

class SubscriberType(Enum):
    """订阅者类型"""
    REALTIME_MONITOR = "realtime_monitor"    # 实时监控
    ADVISOR = "advisor"                       # 买卖推荐
    STOCK_MONITOR = "stock_monitor"           # 个股监控
    KLINE_SIGNAL = "kline_signal"             # K线信号
    UI_WIDGET = "ui_widget"                   # UI组件
    CUSTOM = "custom"                         # 自定义


@dataclass
class StockQuote:
    """
    股票实时行情
    """
    code: str                     # 股票代码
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
    update_count: int = 0         # 更新次数
    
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
class StockInfo:
    """股票基本信息"""
    code: str
    name: str
    exchange: str = ""  # SH, SZ, BJ


@dataclass 
class CachedData:
    """带缓存时间的数据"""
    data: Any
    timestamp: datetime = field(default_factory=datetime.now)
    ttl_seconds: int = 300  # 默认5分钟过期
    
    def is_expired(self) -> bool:
        """检查数据是否过期"""
        age = datetime.now() - self.timestamp
        return age.total_seconds() > self.ttl_seconds


class DataManager:
    """
    统一数据管理中心
    
    单例模式，作为项目中所有数据访问的唯一入口。
    
    使用方式:
    ```python
    from src.core.data_manager import get_data_manager
    
    dm = get_data_manager()
    
    # 获取实时行情
    quote = dm.get_quote("600519")
    
    # 获取K线数据
    kline = dm.get_kline("600519", period="daily", days=120)
    
    # 获取股票名称
    name = dm.get_stock_name("600519")
    
    # 订阅行情更新
    dm.subscribe("my_module", on_quote_update=my_callback)
    
    # 启动后台数据服务
    dm.start()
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
        
        # ========== 自选股管理 ==========
        self._watchlist: Set[str] = set()
        self._watchlist_lock = threading.Lock()
        self._watchlist_path = Path("watchlist.json")
        
        # ========== 数据缓存 ==========
        # 实时行情
        self._quotes: Dict[str, StockQuote] = {}
        self._quotes_lock = threading.Lock()
        
        # K线数据 (key: "code_period")
        self._klines: Dict[str, CachedData] = {}
        self._klines_lock = threading.Lock()
        
        # 股票列表
        self._stock_list: Optional[CachedData] = None
        self._stock_list_lock = threading.Lock()
        
        # 股票名称映射 (code -> name)
        self._stock_names: Dict[str, str] = {}
        self._stock_names_lock = threading.Lock()
        
        # ========== 订阅者管理 ==========
        self._subscribers: Dict[str, Dict] = {}
        self._subscribers_lock = threading.Lock()
        
        # ========== 运行状态 ==========
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._refresh_interval = 3.0
        
        # ========== 请求限速 ==========
        self._last_request_time: Dict[str, datetime] = {}
        self._request_interval = 0.3  # 请求间隔（秒）
        self._request_lock = threading.Lock()
        
        # ========== 数据源 ==========
        self._realtime_feed = None  # 实时行情数据源
        
        # 加载自选股
        self._load_watchlist()
        
        logger.info("数据管理中心初始化完成")
    
    @classmethod
    def get_instance(cls) -> 'DataManager':
        """获取单例实例"""
        return cls()
    
    # ==================== 请求限速 ====================
    
    def _rate_limit(self, request_type: str = "default") -> None:
        """
        请求限速
        
        确保同类型请求之间有足够间隔
        """
        with self._request_lock:
            last_time = self._last_request_time.get(request_type)
            if last_time:
                elapsed = (datetime.now() - last_time).total_seconds()
                if elapsed < self._request_interval:
                    time.sleep(self._request_interval - elapsed)
            self._last_request_time[request_type] = datetime.now()
    
    # ==================== 自选股管理 ====================
    
    def _load_watchlist(self) -> None:
        """加载自选股列表"""
        possible_paths = [
            Path("watchlist.json"),
            Path("config/watchlist.json"),
            Path(__file__).parent.parent.parent / "watchlist.json",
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
                                    # 清理代码格式
                                    clean_code = code.split('.')[0]
                                    self._watchlist.add(clean_code)
                        
                        if self._watchlist:
                            self._watchlist_path = path
                            logger.info(f"加载自选股 {len(self._watchlist)} 只 (从 {path})")
                            return
            except Exception as e:
                logger.debug(f"尝试从 {path} 加载自选股失败: {e}")
    
    def get_watchlist(self) -> List[str]:
        """获取自选股列表"""
        with self._watchlist_lock:
            return list(self._watchlist)
    
    def add_to_watchlist(self, code: str) -> None:
        """添加自选股"""
        clean_code = code.split('.')[0]
        with self._watchlist_lock:
            self._watchlist.add(clean_code)
        self._save_watchlist()
        self._notify_watchlist_change()
    
    def remove_from_watchlist(self, code: str) -> None:
        """移除自选股"""
        clean_code = code.split('.')[0]
        with self._watchlist_lock:
            self._watchlist.discard(clean_code)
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
    
    def reload_watchlist(self) -> None:
        """重新加载自选股"""
        with self._watchlist_lock:
            self._watchlist.clear()
        self._load_watchlist()
        self._notify_watchlist_change()
    
    # ==================== 实时行情 ====================
    
    def get_quote(self, code: str) -> Optional[StockQuote]:
        """
        获取股票实时行情
        
        优先从缓存获取，如果缓存为空则触发刷新
        """
        clean_code = code.split('.')[0]
        
        with self._quotes_lock:
            quote = self._quotes.get(clean_code)
            if quote:
                return quote
        
        # 缓存中没有，尝试单独获取
        self._fetch_single_quote(clean_code)
        
        with self._quotes_lock:
            return self._quotes.get(clean_code)
    
    def get_quotes(self, codes: List[str]) -> Dict[str, StockQuote]:
        """获取多只股票行情"""
        result = {}
        missing = []
        
        with self._quotes_lock:
            for code in codes:
                clean_code = code.split('.')[0]
                if clean_code in self._quotes:
                    result[clean_code] = self._quotes[clean_code]
                else:
                    missing.append(clean_code)
        
        # 获取缺失的行情
        if missing:
            self._fetch_quotes(missing)
            with self._quotes_lock:
                for code in missing:
                    if code in self._quotes:
                        result[code] = self._quotes[code]
        
        return result
    
    def get_all_quotes(self) -> Dict[str, StockQuote]:
        """获取所有缓存的行情"""
        with self._quotes_lock:
            return self._quotes.copy()
    
    def get_watchlist_quotes(self) -> Dict[str, StockQuote]:
        """获取自选股行情"""
        watchlist = self.get_watchlist()
        return self.get_quotes(watchlist)
    
    def _fetch_single_quote(self, code: str) -> None:
        """获取单只股票行情"""
        self._fetch_quotes([code])
    
    def _fetch_quotes(self, codes: Optional[List[str]] = None) -> None:
        """
        获取实时行情
        
        Args:
            codes: 股票代码列表，为None时获取自选股
        """
        if codes is None:
            codes = self.get_watchlist()
        
        if not codes:
            return
        
        try:
            self._rate_limit("realtime")
            
            # 初始化数据源
            if self._realtime_feed is None:
                from ..signal.data_feed import SinaDataFeed
                self._realtime_feed = SinaDataFeed()
            
            # 批量获取行情
            raw_quotes = self._realtime_feed.get_realtime_quotes(codes)
            
            if raw_quotes:
                new_quotes = {}
                with self._quotes_lock:
                    for code, raw in raw_quotes.items():
                        clean_code = code.split('.')[0]
                        old_quote = self._quotes.get(clean_code)
                        update_count = (old_quote.update_count + 1) if old_quote else 1
                        
                        quote = StockQuote(
                            code=clean_code,
                            name=raw.name,
                            price=raw.price,
                            open=raw.open,
                            high=raw.high,
                            low=raw.low,
                            pre_close=raw.pre_close,
                            volume=raw.volume,
                            amount=raw.amount,
                            bid_price=getattr(raw, 'bid_price', 0.0),
                            ask_price=getattr(raw, 'ask_price', 0.0),
                            bid_volume=getattr(raw, 'bid_volume', 0.0),
                            ask_volume=getattr(raw, 'ask_volume', 0.0),
                            timestamp=datetime.now(),
                            update_count=update_count
                        )
                        self._quotes[clean_code] = quote
                        new_quotes[clean_code] = quote
                        
                        # 同时更新名称映射
                        if raw.name:
                            self._stock_names[clean_code] = raw.name
                
                # 通知订阅者
                self._notify_quote_update(new_quotes)
                
        except Exception as e:
            logger.error(f"获取实时行情失败: {e}")
    
    # ==================== K线数据 ====================
    
    def get_kline(
        self,
        code: str,
        period: str = "daily",
        days: int = 120,
        force_refresh: bool = False
    ) -> Optional[pd.DataFrame]:
        """
        获取K线数据
        
        Args:
            code: 股票代码
            period: 周期 (daily, weekly, monthly, 60, 30, 15, 5, 1)
            days: 获取天数（仅日K有效）
            force_refresh: 强制刷新
            
        Returns:
            pandas DataFrame with columns: date, open, high, low, close, volume, amount
        """
        clean_code = code.split('.')[0]
        cache_key = f"{clean_code}_{period}_{days}"
        
        # 检查缓存
        if not force_refresh:
            with self._klines_lock:
                cached = self._klines.get(cache_key)
                if cached and not cached.is_expired():
                    return cached.data
        
        # 获取新数据
        try:
            self._rate_limit("kline")
            
            from .network import fetch_stock_history, fetch_stock_history_min
            
            if period in ["daily", "weekly", "monthly"]:
                end_date = datetime.now().strftime("%Y%m%d")
                start_date = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
                
                df = fetch_stock_history(
                    symbol=clean_code,
                    period=period,
                    start_date=start_date,
                    end_date=end_date,
                    adjust="qfq"
                )
            else:
                # 分钟K线
                df = fetch_stock_history_min(
                    symbol=clean_code,
                    period=period,
                    adjust="qfq"
                )
            
            if df is not None and len(df) > 0:
                # 标准化列名
                df = self._normalize_kline_columns(df)
                
                # 缓存数据
                ttl = 300 if period == "daily" else 60  # 日K缓存5分钟，分钟K缓存1分钟
                with self._klines_lock:
                    self._klines[cache_key] = CachedData(
                        data=df,
                        ttl_seconds=ttl
                    )
                
                return df
                
        except Exception as e:
            logger.error(f"获取K线 {code} ({period}) 失败: {e}")
        
        # 返回缓存的旧数据（如果有）
        with self._klines_lock:
            cached = self._klines.get(cache_key)
            if cached:
                return cached.data
        
        return None
    
    def _normalize_kline_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化K线列名"""
        column_map = {
            '日期': 'date', '时间': 'time',
            '开盘': 'open', '收盘': 'close',
            '最高': 'high', '最低': 'low',
            '成交量': 'volume', '成交额': 'amount',
            '涨跌幅': 'change_pct', '涨跌额': 'change',
            '振幅': 'amplitude', '换手率': 'turnover'
        }
        
        # 转小写
        df.columns = [c.lower() if isinstance(c, str) else c for c in df.columns]
        
        # 映射中文列名
        for cn, en in column_map.items():
            cn_lower = cn.lower()
            if cn_lower in df.columns:
                df.rename(columns={cn_lower: en}, inplace=True)
            elif cn in df.columns:
                df.rename(columns={cn: en}, inplace=True)
        
        return df
    
    def clear_kline_cache(self, code: Optional[str] = None) -> None:
        """清除K线缓存"""
        with self._klines_lock:
            if code:
                clean_code = code.split('.')[0]
                keys_to_remove = [k for k in self._klines if k.startswith(clean_code)]
                for k in keys_to_remove:
                    del self._klines[k]
            else:
                self._klines.clear()
    
    # ==================== 股票列表 ====================
    
    def get_stock_list(self, force_refresh: bool = False) -> Optional[pd.DataFrame]:
        """
        获取全部A股列表
        
        Returns:
            DataFrame with columns: code, name
        """
        # 检查缓存
        if not force_refresh:
            with self._stock_list_lock:
                if self._stock_list and not self._stock_list.is_expired():
                    return self._stock_list.data
        
        # 获取新数据
        try:
            self._rate_limit("stock_list")
            
            from .network import fetch_stock_info
            
            df = fetch_stock_info()
            
            if df is not None and len(df) > 0:
                # 缓存（24小时过期）
                with self._stock_list_lock:
                    self._stock_list = CachedData(
                        data=df,
                        ttl_seconds=86400
                    )
                
                # 更新名称映射
                with self._stock_names_lock:
                    for _, row in df.iterrows():
                        code = str(row.get('code', ''))
                        name = str(row.get('name', ''))
                        if code and name:
                            self._stock_names[code] = name
                
                return df
                
        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
        
        # 返回缓存的旧数据
        with self._stock_list_lock:
            if self._stock_list:
                return self._stock_list.data
        
        return None
    
    def get_stock_name(self, code: str) -> str:
        """
        获取股票名称
        
        优先从缓存获取，没有则从股票列表查询
        """
        clean_code = code.split('.')[0]
        
        # 从缓存获取
        with self._stock_names_lock:
            if clean_code in self._stock_names:
                return self._stock_names[clean_code]
        
        # 从行情缓存获取
        with self._quotes_lock:
            if clean_code in self._quotes:
                return self._quotes[clean_code].name
        
        # 从股票列表获取
        df = self.get_stock_list()
        if df is not None:
            match = df[df['code'] == clean_code]
            if len(match) > 0:
                name = match['name'].iloc[0]
                with self._stock_names_lock:
                    self._stock_names[clean_code] = name
                return name
        
        return clean_code  # 返回代码本身作为默认
    
    def get_stock_info(self, code: str) -> Optional[StockInfo]:
        """获取股票基本信息"""
        clean_code = code.split('.')[0]
        name = self.get_stock_name(clean_code)
        
        # 判断交易所
        if clean_code.startswith('6'):
            exchange = "SH"
        elif clean_code.startswith(('0', '3')):
            exchange = "SZ"
        elif clean_code.startswith(('4', '8')):
            exchange = "BJ"
        else:
            exchange = ""
        
        return StockInfo(code=clean_code, name=name, exchange=exchange)
    
    def search_stocks(self, keyword: str, limit: int = 20) -> List[StockInfo]:
        """
        搜索股票
        
        支持代码和名称模糊匹配
        """
        results = []
        df = self.get_stock_list()
        
        if df is None:
            return results
        
        keyword = keyword.lower()
        
        for _, row in df.iterrows():
            code = str(row.get('code', ''))
            name = str(row.get('name', ''))
            
            if keyword in code.lower() or keyword in name.lower():
                info = StockInfo(code=code, name=name)
                results.append(info)
                
                if len(results) >= limit:
                    break
        
        return results
    
    # ==================== 订阅管理 ====================
    
    def subscribe(
        self,
        subscriber_id: str,
        subscriber_type: SubscriberType = SubscriberType.CUSTOM,
        on_quote_update: Optional[Callable[[Dict[str, StockQuote]], None]] = None,
        on_watchlist_change: Optional[Callable[[List[str]], None]] = None,
        on_kline_update: Optional[Callable[[str, pd.DataFrame], None]] = None
    ) -> None:
        """
        订阅数据更新
        
        Args:
            subscriber_id: 订阅者唯一标识
            subscriber_type: 订阅者类型
            on_quote_update: 行情更新回调 (quotes: Dict[code, StockQuote])
            on_watchlist_change: 自选股变更回调 (watchlist: List[str])
            on_kline_update: K线更新回调 (code: str, df: DataFrame)
        """
        with self._subscribers_lock:
            self._subscribers[subscriber_id] = {
                'type': subscriber_type,
                'on_quote_update': on_quote_update,
                'on_watchlist_change': on_watchlist_change,
                'on_kline_update': on_kline_update,
                'subscribe_time': datetime.now()
            }
        logger.info(f"订阅者 [{subscriber_id}] ({subscriber_type.value}) 已注册")
    
    def unsubscribe(self, subscriber_id: str) -> None:
        """取消订阅"""
        with self._subscribers_lock:
            if subscriber_id in self._subscribers:
                del self._subscribers[subscriber_id]
                logger.info(f"订阅者 [{subscriber_id}] 已取消")
    
    def _notify_quote_update(self, quotes: Dict[str, StockQuote]) -> None:
        """通知行情更新"""
        with self._subscribers_lock:
            for sub_id, sub_info in self._subscribers.items():
                callback = sub_info.get('on_quote_update')
                if callback:
                    try:
                        callback(quotes)
                    except Exception as e:
                        logger.error(f"通知订阅者 {sub_id} 行情失败: {e}")
    
    def _notify_watchlist_change(self) -> None:
        """通知自选股变更"""
        watchlist = self.get_watchlist()
        with self._subscribers_lock:
            for sub_id, sub_info in self._subscribers.items():
                callback = sub_info.get('on_watchlist_change')
                if callback:
                    try:
                        callback(watchlist)
                    except Exception as e:
                        logger.error(f"通知订阅者 {sub_id} 自选股变更失败: {e}")
    
    def get_subscriber_count(self) -> int:
        """获取订阅者数量"""
        with self._subscribers_lock:
            return len(self._subscribers)
    
    # ==================== 服务控制 ====================
    
    def start(self, refresh_interval: float = 3.0) -> None:
        """
        启动后台数据服务
        
        定时刷新自选股行情
        """
        if self._running:
            logger.warning("数据服务已在运行")
            return
        
        self._refresh_interval = refresh_interval
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"数据管理服务已启动，刷新间隔: {refresh_interval}秒")
    
    def stop(self) -> None:
        """停止数据服务"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("数据管理服务已停止")
    
    def _run_loop(self) -> None:
        """后台数据刷新循环"""
        while self._running:
            try:
                # 刷新自选股行情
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
            'quote_cache_count': len(self._quotes),
            'kline_cache_count': len(self._klines),
            'subscriber_count': len(self._subscribers),
            'refresh_interval': self._refresh_interval,
            'stock_names_cached': len(self._stock_names)
        }
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """获取缓存统计"""
        kline_expired = 0
        with self._klines_lock:
            for cached in self._klines.values():
                if cached.is_expired():
                    kline_expired += 1
        
        return {
            'quotes': len(self._quotes),
            'klines_total': len(self._klines),
            'klines_expired': kline_expired,
            'stock_list_cached': self._stock_list is not None,
            'stock_names': len(self._stock_names)
        }


# ==================== 全局访问函数 ====================

_data_manager: Optional[DataManager] = None


def get_data_manager() -> DataManager:
    """获取数据管理中心实例"""
    global _data_manager
    if _data_manager is None:
        _data_manager = DataManager.get_instance()
    return _data_manager


# 便捷函数
def get_quote(code: str) -> Optional[StockQuote]:
    """获取股票行情"""
    return get_data_manager().get_quote(code)


def get_kline(code: str, period: str = "daily", days: int = 120) -> Optional[pd.DataFrame]:
    """获取K线数据"""
    return get_data_manager().get_kline(code, period, days)


def get_stock_name(code: str) -> str:
    """获取股票名称"""
    return get_data_manager().get_stock_name(code)


def get_watchlist() -> List[str]:
    """获取自选股"""
    return get_data_manager().get_watchlist()
