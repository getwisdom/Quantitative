"""
数据引擎模块

负责数据的获取、缓存和分发。
是连接数据源和策略/回测模块的桥梁。

Author: QuantTrader Team
Date: 2026-01-21
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Type

import pandas as pd

from src.core.constants import EventType, Exchange, Interval
from src.core.engine.event_engine import EventEngine, Event
from src.core.data.models import BarData, TickData, ContractData, HistoryRequest
from src.core.data.adapters.base import DataAdapterBase
from src.core.data.adapters.akshare_adapter import AKShareAdapter


class DataEngine:
    """
    数据引擎
    
    统一管理各种数据源，提供数据获取、缓存和分发功能。
    
    Features:
        - 多数据源管理
        - 数据缓存
        - 事件驱动的数据分发
        - 历史数据查询
        - 合约信息查询
    
    Example:
        >>> from src.core import EventEngine
        >>> event_engine = EventEngine()
        >>> data_engine = DataEngine(event_engine)
        >>> data_engine.start()
        >>> 
        >>> # 获取历史数据
        >>> bars = data_engine.get_history(
        ...     symbol="600000",
        ...     exchange=Exchange.SH,
        ...     start=datetime(2024, 1, 1),
        ...     end=datetime(2024, 12, 31)
        ... )
    """
    
    def __init__(self, event_engine: EventEngine):
        """
        初始化数据引擎
        
        Args:
            event_engine: 事件引擎实例
        """
        self._event_engine = event_engine
        
        # 数据适配器 {name: adapter}
        self._adapters: Dict[str, DataAdapterBase] = {}
        
        # 默认适配器名称
        self._default_adapter: str = ""
        
        # 数据缓存 {vt_symbol: {interval: DataFrame}}
        self._bar_cache: Dict[str, Dict[str, pd.DataFrame]] = {}
        
        # 合约缓存 {vt_symbol: ContractData}
        self._contracts: Dict[str, ContractData] = {}
        
        # 订阅列表 {vt_symbol: adapter_name}
        self._subscriptions: Dict[str, str] = {}
        
        # 运行状态
        self._active: bool = False
        
        # 线程锁
        self._lock = threading.RLock()
    
    def start(self) -> None:
        """启动数据引擎"""
        if self._active:
            return
        
        self._active = True
        
        # 注册事件处理器
        self._register_event_handlers()
        
        print("[DataEngine] 数据引擎已启动")
    
    def stop(self) -> None:
        """停止数据引擎"""
        if not self._active:
            return
        
        self._active = False
        
        # 断开所有适配器
        for adapter in self._adapters.values():
            if adapter.connected:
                adapter.disconnect()
        
        print("[DataEngine] 数据引擎已停止")
    
    def add_adapter(
        self,
        adapter: DataAdapterBase,
        is_default: bool = False
    ) -> None:
        """
        添加数据适配器
        
        Args:
            adapter: 数据适配器实例
            is_default: 是否设为默认适配器
        """
        with self._lock:
            self._adapters[adapter.name] = adapter
            
            if is_default or not self._default_adapter:
                self._default_adapter = adapter.name
            
            # 注册回调
            adapter.register_tick_callback(self._on_tick)
            adapter.register_bar_callback(self._on_bar)
            
            print(f"[DataEngine] 已添加数据适配器: {adapter.name}")
    
    def remove_adapter(self, name: str) -> None:
        """
        移除数据适配器
        
        Args:
            name: 适配器名称
        """
        with self._lock:
            if name in self._adapters:
                adapter = self._adapters.pop(name)
                if adapter.connected:
                    adapter.disconnect()
                
                if self._default_adapter == name:
                    self._default_adapter = next(iter(self._adapters), "")
                
                print(f"[DataEngine] 已移除数据适配器: {name}")
    
    def get_adapter(self, name: str = "") -> Optional[DataAdapterBase]:
        """
        获取数据适配器
        
        Args:
            name: 适配器名称，为空则返回默认适配器
        
        Returns:
            数据适配器实例
        """
        if not name:
            name = self._default_adapter
        return self._adapters.get(name)
    
    def connect_adapter(self, name: str = "", **kwargs) -> bool:
        """
        连接数据适配器
        
        Args:
            name: 适配器名称
            **kwargs: 连接参数
        
        Returns:
            连接是否成功
        """
        adapter = self.get_adapter(name)
        if adapter:
            return adapter.connect(**kwargs)
        return False
    
    def init_default_adapter(self) -> bool:
        """
        初始化默认的AKShare适配器
        
        Returns:
            初始化是否成功
        """
        adapter = AKShareAdapter()
        self.add_adapter(adapter, is_default=True)
        return adapter.connect()
    
    def get_history(
        self,
        symbol: str,
        exchange: Exchange,
        start: datetime,
        end: datetime,
        interval: Interval = Interval.DAILY,
        adapter_name: str = "",
        use_cache: bool = True
    ) -> List[BarData]:
        """
        获取历史K线数据
        
        Args:
            symbol: 证券代码
            exchange: 交易所
            start: 开始时间
            end: 结束时间
            interval: K线周期
            adapter_name: 使用的适配器名称
            use_cache: 是否使用缓存
        
        Returns:
            K线数据列表
        """
        vt_symbol = f"{symbol}.{exchange.value}"
        cache_key = interval.value
        
        # 检查缓存
        if use_cache:
            cached = self._get_cached_bars(vt_symbol, cache_key, start, end)
            if cached:
                return cached
        
        # 从适配器获取数据
        adapter = self.get_adapter(adapter_name)
        if not adapter:
            print("[DataEngine] 未找到可用的数据适配器")
            return []
        
        if not adapter.connected:
            print(f"[DataEngine] 适配器 {adapter.name} 未连接")
            return []
        
        request = HistoryRequest(
            symbol=symbol,
            exchange=exchange,
            start=start,
            end=end,
            interval=interval
        )
        
        bars = adapter.query_history(request)
        
        # 更新缓存
        if bars and use_cache:
            self._update_cache(vt_symbol, cache_key, bars)
        
        return bars
    
    def get_history_df(
        self,
        symbol: str,
        exchange: Exchange,
        start: datetime,
        end: datetime,
        interval: Interval = Interval.DAILY,
        adapter_name: str = ""
    ) -> pd.DataFrame:
        """
        获取历史K线数据（DataFrame格式）
        
        Args:
            symbol: 证券代码
            exchange: 交易所
            start: 开始时间
            end: 结束时间
            interval: K线周期
            adapter_name: 使用的适配器名称
        
        Returns:
            包含OHLCV数据的DataFrame
        """
        bars = self.get_history(
            symbol=symbol,
            exchange=exchange,
            start=start,
            end=end,
            interval=interval,
            adapter_name=adapter_name
        )
        
        if not bars:
            return pd.DataFrame()
        
        data = []
        for bar in bars:
            data.append({
                "datetime": bar.datetime,
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume,
                "turnover": bar.turnover,
            })
        
        df = pd.DataFrame(data)
        df.set_index("datetime", inplace=True)
        return df
    
    def get_contract(
        self,
        symbol: str,
        exchange: Exchange,
        adapter_name: str = ""
    ) -> Optional[ContractData]:
        """
        获取合约信息
        
        Args:
            symbol: 证券代码
            exchange: 交易所
            adapter_name: 适配器名称
        
        Returns:
            合约信息
        """
        vt_symbol = f"{symbol}.{exchange.value}"
        
        # 检查缓存
        if vt_symbol in self._contracts:
            return self._contracts[vt_symbol]
        
        # 从适配器获取
        adapter = self.get_adapter(adapter_name)
        if adapter and adapter.connected:
            contract = adapter.query_contract(symbol, exchange)
            if contract:
                self._contracts[vt_symbol] = contract
                return contract
        
        return None
    
    def get_all_contracts(
        self,
        exchange: Optional[Exchange] = None,
        adapter_name: str = ""
    ) -> List[ContractData]:
        """
        获取所有合约
        
        Args:
            exchange: 交易所筛选
            adapter_name: 适配器名称
        
        Returns:
            合约列表
        """
        adapter = self.get_adapter(adapter_name)
        if adapter and adapter.connected:
            contracts = adapter.query_contracts(exchange)
            
            # 更新缓存
            for contract in contracts:
                self._contracts[contract.vt_symbol] = contract
            
            return contracts
        
        return []
    
    def subscribe(
        self,
        symbols: List[str],
        adapter_name: str = ""
    ) -> bool:
        """
        订阅实时行情
        
        Args:
            symbols: 证券代码列表 (格式: "symbol.exchange")
            adapter_name: 适配器名称
        
        Returns:
            订阅是否成功
        """
        adapter = self.get_adapter(adapter_name)
        if not adapter:
            return False
        
        # 记录订阅
        for symbol in symbols:
            self._subscriptions[symbol] = adapter.name
        
        return adapter.subscribe(symbols, self._on_tick)
    
    def unsubscribe(self, symbols: List[str]) -> bool:
        """
        取消订阅
        
        Args:
            symbols: 证券代码列表
        
        Returns:
            取消订阅是否成功
        """
        success = True
        
        # 按适配器分组
        adapter_symbols: Dict[str, List[str]] = {}
        for symbol in symbols:
            if symbol in self._subscriptions:
                adapter_name = self._subscriptions.pop(symbol)
                if adapter_name not in adapter_symbols:
                    adapter_symbols[adapter_name] = []
                adapter_symbols[adapter_name].append(symbol)
        
        # 逐个适配器取消订阅
        for adapter_name, syms in adapter_symbols.items():
            adapter = self.get_adapter(adapter_name)
            if adapter:
                if not adapter.unsubscribe(syms):
                    success = False
        
        return success
    
    def clear_cache(self, vt_symbol: str = "") -> None:
        """
        清除数据缓存
        
        Args:
            vt_symbol: 证券代码，为空则清除所有
        """
        with self._lock:
            if vt_symbol:
                self._bar_cache.pop(vt_symbol, None)
            else:
                self._bar_cache.clear()
    
    def _get_cached_bars(
        self,
        vt_symbol: str,
        cache_key: str,
        start: datetime,
        end: datetime
    ) -> List[BarData]:
        """获取缓存的K线数据"""
        with self._lock:
            if vt_symbol not in self._bar_cache:
                return []
            if cache_key not in self._bar_cache[vt_symbol]:
                return []
            
            df = self._bar_cache[vt_symbol][cache_key]
            if df.empty:
                return []
            
            # 检查缓存是否覆盖请求范围
            df_start = df.index.min()
            df_end = df.index.max()
            
            if df_start <= start and df_end >= end:
                # 从缓存中提取数据
                filtered = df[(df.index >= start) & (df.index <= end)]
                # 这里简化处理，实际应该转换回BarData
                return []  # 暂时返回空，让其重新查询
            
            return []
    
    def _update_cache(
        self,
        vt_symbol: str,
        cache_key: str,
        bars: List[BarData]
    ) -> None:
        """更新K线缓存"""
        if not bars:
            return
        
        with self._lock:
            if vt_symbol not in self._bar_cache:
                self._bar_cache[vt_symbol] = {}
            
            # 转换为DataFrame
            data = []
            for bar in bars:
                data.append({
                    "datetime": bar.datetime,
                    "open": bar.open,
                    "high": bar.high,
                    "low": bar.low,
                    "close": bar.close,
                    "volume": bar.volume,
                    "turnover": bar.turnover,
                })
            
            df = pd.DataFrame(data)
            df.set_index("datetime", inplace=True)
            
            # 合并或替换
            if cache_key in self._bar_cache[vt_symbol]:
                existing = self._bar_cache[vt_symbol][cache_key]
                df = pd.concat([existing, df])
                df = df[~df.index.duplicated(keep='last')]
                df.sort_index(inplace=True)
            
            self._bar_cache[vt_symbol][cache_key] = df
    
    def _on_tick(self, tick: TickData) -> None:
        """处理Tick数据回调"""
        # 发布Tick事件
        event = Event(
            type=EventType.TICK,
            data=tick,
            source="DataEngine"
        )
        self._event_engine.put(event)
    
    def _on_bar(self, bar: BarData) -> None:
        """处理Bar数据回调"""
        # 发布Bar事件
        event = Event(
            type=EventType.BAR,
            data=bar,
            source="DataEngine"
        )
        self._event_engine.put(event)
    
    def _register_event_handlers(self) -> None:
        """注册事件处理器"""
        # 可以在这里注册对其他事件的处理
        pass
    
    @property
    def is_active(self) -> bool:
        """引擎是否运行中"""
        return self._active
    
    @property
    def adapter_names(self) -> List[str]:
        """已注册的适配器名称列表"""
        return list(self._adapters.keys())
    
    @property
    def default_adapter_name(self) -> str:
        """默认适配器名称"""
        return self._default_adapter
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取引擎统计信息
        
        Returns:
            统计信息字典
        """
        return {
            "active": self._active,
            "adapters": list(self._adapters.keys()),
            "default_adapter": self._default_adapter,
            "cached_symbols": list(self._bar_cache.keys()),
            "contracts_count": len(self._contracts),
            "subscriptions": list(self._subscriptions.keys()),
        }
