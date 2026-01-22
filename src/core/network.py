"""
网络请求工具模块

提供健壮的网络请求功能，包括:
- 自动重试机制 (指数退避)
- 多数据源切换
- 请求缓存
- 错误处理

Author: qiaoxinqiu
Date: 2026-01-22
"""

import time
import functools
import logging
import hashlib
import json
from typing import Optional, Callable, Any, Dict, List, TypeVar, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
import threading

logger = logging.getLogger(__name__)

T = TypeVar('T')


@dataclass
class RetryConfig:
    """重试配置"""
    max_attempts: int = 3           # 最大重试次数
    initial_delay: float = 1.0      # 初始延迟(秒)
    max_delay: float = 30.0         # 最大延迟(秒)
    backoff_factor: float = 2.0     # 退避因子
    retry_exceptions: tuple = (Exception,)  # 需要重试的异常类型


def retry(
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
    retry_exceptions: tuple = (Exception,),
    on_retry: Optional[Callable] = None
):
    """
    重试装饰器 - 支持指数退避
    
    Args:
        max_attempts: 最大重试次数
        initial_delay: 初始延迟(秒)
        max_delay: 最大延迟(秒)
        backoff_factor: 退避因子
        retry_exceptions: 需要重试的异常类型
        on_retry: 重试时的回调函数
    
    Example:
        @retry(max_attempts=3, backoff_factor=2.0)
        def fetch_data():
            ...
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            delay = initial_delay
            last_exception = None
            
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except retry_exceptions as e:
                    last_exception = e
                    
                    if attempt == max_attempts:
                        logger.error(
                            f"函数 {func.__name__} 在 {max_attempts} 次尝试后失败: {e}"
                        )
                        raise
                    
                    # 计算延迟时间
                    actual_delay = min(delay, max_delay)
                    
                    logger.warning(
                        f"函数 {func.__name__} 第 {attempt} 次失败: {e}, "
                        f"{actual_delay:.1f}秒后重试..."
                    )
                    
                    # 执行重试回调
                    if on_retry:
                        try:
                            on_retry(attempt, e, actual_delay)
                        except Exception:
                            pass
                    
                    time.sleep(actual_delay)
                    delay *= backoff_factor
            
            raise last_exception
        
        return wrapper
    return decorator


class RequestCache:
    """
    请求缓存管理器
    
    支持内存缓存和文件缓存
    """
    
    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        default_ttl: int = 300,  # 默认5分钟
        max_memory_items: int = 1000
    ):
        self.cache_dir = cache_dir or Path("cache/requests")
        self.default_ttl = default_ttl
        self.max_memory_items = max_memory_items
        
        # 内存缓存: {key: (value, expire_time)}
        self._memory_cache: Dict[str, tuple] = {}
        self._lock = threading.Lock()
        
        # 创建缓存目录
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _make_key(self, func_name: str, args: tuple, kwargs: dict) -> str:
        """生成缓存键"""
        key_data = {
            'func': func_name,
            'args': str(args),
            'kwargs': str(sorted(kwargs.items()))
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        with self._lock:
            # 先检查内存缓存
            if key in self._memory_cache:
                value, expire_time = self._memory_cache[key]
                if datetime.now() < expire_time:
                    return value
                else:
                    del self._memory_cache[key]
            
            # 检查文件缓存
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    expire_time = datetime.fromisoformat(data['expire_time'])
                    if datetime.now() < expire_time:
                        return data['value']
                    else:
                        cache_file.unlink()  # 删除过期文件
                except Exception:
                    pass
            
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """设置缓存"""
        ttl = ttl or self.default_ttl
        expire_time = datetime.now() + timedelta(seconds=ttl)
        
        with self._lock:
            # 内存缓存
            if len(self._memory_cache) >= self.max_memory_items:
                # 清理过期项
                now = datetime.now()
                expired_keys = [
                    k for k, (_, exp) in self._memory_cache.items()
                    if exp < now
                ]
                for k in expired_keys:
                    del self._memory_cache[k]
            
            self._memory_cache[key] = (value, expire_time)
            
            # 文件缓存 (仅对可序列化数据)
            try:
                cache_file = self.cache_dir / f"{key}.json"
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump({
                        'value': value,
                        'expire_time': expire_time.isoformat()
                    }, f)
            except (TypeError, ValueError):
                pass  # 无法序列化则跳过文件缓存
    
    def delete(self, key: str):
        """删除缓存"""
        with self._lock:
            self._memory_cache.pop(key, None)
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                cache_file.unlink()
    
    def clear(self):
        """清空所有缓存"""
        with self._lock:
            self._memory_cache.clear()
            for f in self.cache_dir.glob("*.json"):
                f.unlink()


def cached(
    ttl: int = 300,
    cache: Optional[RequestCache] = None
):
    """
    缓存装饰器
    
    Args:
        ttl: 缓存有效期(秒)
        cache: 缓存管理器实例
    
    Example:
        @cached(ttl=60)
        def get_stock_data(code):
            ...
    """
    _cache = cache or RequestCache()
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            # 生成缓存键
            key = _cache._make_key(func.__name__, args, kwargs)
            
            # 尝试获取缓存
            cached_value = _cache.get(key)
            if cached_value is not None:
                logger.debug(f"缓存命中: {func.__name__}")
                return cached_value
            
            # 执行函数
            result = func(*args, **kwargs)
            
            # 存储缓存
            _cache.set(key, result, ttl)
            
            return result
        
        # 添加清除缓存的方法
        wrapper.clear_cache = lambda: _cache.clear()
        
        return wrapper
    return decorator


class MultiSourceFetcher:
    """
    多数据源获取器
    
    支持多个数据源自动切换，当主数据源失败时自动使用备用源
    """
    
    def __init__(self):
        self._sources: List[Dict] = []
        self._current_source_index = 0
        self._lock = threading.Lock()
    
    def register_source(
        self,
        name: str,
        fetcher: Callable,
        priority: int = 0,
        enabled: bool = True
    ):
        """
        注册数据源
        
        Args:
            name: 数据源名称
            fetcher: 获取函数
            priority: 优先级 (数字越小优先级越高)
            enabled: 是否启用
        """
        self._sources.append({
            'name': name,
            'fetcher': fetcher,
            'priority': priority,
            'enabled': enabled,
            'fail_count': 0,
            'last_fail_time': None
        })
        
        # 按优先级排序
        self._sources.sort(key=lambda x: x['priority'])
        
        logger.info(f"注册数据源: {name} (优先级: {priority})")
    
    def fetch(self, *args, **kwargs) -> Any:
        """
        从可用数据源获取数据
        
        自动尝试多个数据源，直到成功或全部失败
        """
        errors = []
        
        for source in self._sources:
            if not source['enabled']:
                continue
            
            # 检查是否在冷却期 (失败后30秒内不重试)
            if source['last_fail_time']:
                cooldown = datetime.now() - source['last_fail_time']
                if cooldown.total_seconds() < 30 and source['fail_count'] >= 3:
                    continue
            
            try:
                logger.debug(f"尝试数据源: {source['name']}")
                result = source['fetcher'](*args, **kwargs)
                
                # 成功后重置失败计数
                source['fail_count'] = 0
                source['last_fail_time'] = None
                
                return result
                
            except Exception as e:
                source['fail_count'] += 1
                source['last_fail_time'] = datetime.now()
                errors.append((source['name'], str(e)))
                logger.warning(f"数据源 {source['name']} 失败: {e}")
        
        # 所有数据源都失败
        error_msg = "; ".join([f"{n}: {e}" for n, e in errors])
        raise RuntimeError(f"所有数据源均失败: {error_msg}")
    
    def reset_all(self):
        """重置所有数据源状态"""
        for source in self._sources:
            source['fail_count'] = 0
            source['last_fail_time'] = None


# ============ AKShare 专用重试包装 ============

@retry(
    max_attempts=3,
    initial_delay=1.0,
    backoff_factor=2.0,
    retry_exceptions=(Exception,)
)
def fetch_stock_realtime_quotes(codes: List[str] = None) -> Any:
    """
    获取实时行情 (带重试)
    
    Args:
        codes: 股票代码列表 (可选，当前API返回全市场)
    
    Returns:
        DataFrame: 实时行情数据
    """
    import akshare as ak
    return ak.stock_zh_a_spot_em()


@retry(max_attempts=5, initial_delay=1.5, backoff_factor=2.0)
def fetch_stock_history(
    symbol: str,
    period: str = "daily",
    adjust: str = "qfq",
    start_date: str = "",
    end_date: str = ""
) -> Any:
    """
    获取历史K线 (带重试)
    
    Args:
        symbol: 股票代码 (6位数字)
        period: 周期 - daily/weekly/monthly
        adjust: 复权类型 - qfq前复权/hfq后复权/空字符串不复权
        start_date: 开始日期 (YYYYMMDD)
        end_date: 结束日期 (YYYYMMDD)
    
    Returns:
        DataFrame: K线数据
    """
    # 请求前短暂休眠避免频繁请求
    time.sleep(0.5)
    import akshare as ak
    return ak.stock_zh_a_hist(
        symbol=symbol,
        period=period,
        adjust=adjust,
        start_date=start_date,
        end_date=end_date
    )


@retry(max_attempts=3, initial_delay=1.0, backoff_factor=2.0)
def fetch_stock_history_min(
    symbol: str,
    period: str = "5",
    adjust: str = "qfq"
) -> Any:
    """
    获取分钟级K线 (带重试)
    
    Args:
        symbol: 股票代码 (6位数字)
        period: 分钟周期 - 1/5/15/30/60
        adjust: 复权类型
    
    Returns:
        DataFrame: 分钟K线数据
    """
    import akshare as ak
    return ak.stock_zh_a_hist_min_em(
        symbol=symbol,
        period=period,
        adjust=adjust
    )


@retry(max_attempts=3, initial_delay=1.0, backoff_factor=2.0)
def fetch_stock_info() -> Any:
    """
    获取股票基本信息列表 (带重试)
    
    Returns:
        DataFrame: 包含 code, name 列
    """
    import akshare as ak
    return ak.stock_info_a_code_name()


@retry(max_attempts=3, initial_delay=1.0, backoff_factor=2.0)
def fetch_index_daily(symbol: str) -> Any:
    """
    获取指数日线数据 (带重试)
    
    Args:
        symbol: 指数代码 (如 sh000001)
    
    Returns:
        DataFrame: 指数日线数据
    """
    import akshare as ak
    return ak.stock_zh_index_daily_em(symbol=symbol)


# ============ 带缓存的高级接口 ============

def get_stock_history_cached(
    symbol: str,
    period: str = "daily",
    days: int = 120,
    cache_ttl: int = 300
) -> Any:
    """
    获取历史K线 (带缓存 + 重试)
    
    Args:
        symbol: 股票代码
        period: 周期
        days: 获取天数
        cache_ttl: 缓存有效期(秒)，默认5分钟
    
    Returns:
        DataFrame 或 None
    """
    cache = get_request_cache()
    clean_code = symbol.split('.')[0]
    cache_key = f"kline_{clean_code}_{period}_{days}"
    
    # 检查缓存
    cached = cache.get(cache_key)
    if cached is not None:
        logger.debug(f"K线缓存命中: {clean_code}")
        return cached
    
    # 请求间隔
    time.sleep(0.3)
    
    try:
        df = fetch_stock_history(symbol=clean_code, period=period)
        if df is not None and len(df) > 0:
            result = df.tail(days)
            cache.set(cache_key, result, ttl=cache_ttl)
            return result
    except Exception as e:
        logger.error(f"获取K线失败 {symbol}: {e}")
    
    return None


def get_stock_info_cached(cache_ttl: int = 86400) -> Any:
    """
    获取股票列表 (带缓存 + 重试)
    
    Args:
        cache_ttl: 缓存有效期(秒)，默认1天
    
    Returns:
        DataFrame 或 None
    """
    cache = get_request_cache()
    cache_key = "stock_info_list"
    
    cached = cache.get(cache_key)
    if cached is not None:
        logger.debug("股票列表缓存命中")
        return cached
    
    try:
        df = fetch_stock_info()
        if df is not None and len(df) > 0:
            cache.set(cache_key, df, ttl=cache_ttl)
            return df
    except Exception as e:
        logger.error(f"获取股票列表失败: {e}")
    
    return None


def get_realtime_quotes_cached(cache_ttl: int = 3) -> Any:
    """
    获取实时行情 (带缓存 + 重试)
    
    Args:
        cache_ttl: 缓存有效期(秒)，默认3秒 (实时数据缓存时间短)
    
    Returns:
        DataFrame 或 None
    """
    cache = get_request_cache()
    cache_key = "realtime_quotes_all"
    
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    
    try:
        df = fetch_stock_realtime_quotes()
        if df is not None and len(df) > 0:
            cache.set(cache_key, df, ttl=cache_ttl)
            return df
    except Exception as e:
        logger.error(f"获取实时行情失败: {e}")
    
    return None


# ============ 全局实例 ============

_request_cache: Optional[RequestCache] = None
_multi_source_fetcher: Optional[MultiSourceFetcher] = None


def get_request_cache() -> RequestCache:
    """获取全局请求缓存实例"""
    global _request_cache
    if _request_cache is None:
        _request_cache = RequestCache()
    return _request_cache


def get_multi_source_fetcher() -> MultiSourceFetcher:
    """获取全局多源获取器实例"""
    global _multi_source_fetcher
    if _multi_source_fetcher is None:
        _multi_source_fetcher = MultiSourceFetcher()
    return _multi_source_fetcher
