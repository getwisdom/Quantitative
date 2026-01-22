# -*- coding: utf-8 -*-
"""
K线技术指标监控模块

基于日K线数据进行技术指标分析，实时检测买卖信号并发出提醒。

功能特性:
- 均线金叉/死叉检测 (MA5/MA10/MA20/MA60)
- MACD金叉/死叉检测
- KDJ超买/超卖检测
- RSI超买/超卖检测
- 布林带突破检测
- 成交量异动检测
- 创新高/新低检测
- 支撑位/压力位突破检测

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional, Callable, Set, Tuple
from enum import Enum
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class SignalType(Enum):
    """信号类型"""
    # 均线信号
    MA_GOLDEN_CROSS_5_10 = "MA5上穿MA10"
    MA_GOLDEN_CROSS_5_20 = "MA5上穿MA20"
    MA_GOLDEN_CROSS_10_20 = "MA10上穿MA20"
    MA_GOLDEN_CROSS_20_60 = "MA20上穿MA60"
    MA_DEATH_CROSS_5_10 = "MA5下穿MA10"
    MA_DEATH_CROSS_5_20 = "MA5下穿MA20"
    MA_DEATH_CROSS_10_20 = "MA10下穿MA20"
    MA_DEATH_CROSS_20_60 = "MA20下穿MA60"
    
    # MACD信号
    MACD_GOLDEN_CROSS = "MACD金叉"
    MACD_DEATH_CROSS = "MACD死叉"
    MACD_ZERO_CROSS_UP = "MACD上穿零轴"
    MACD_ZERO_CROSS_DOWN = "MACD下穿零轴"
    
    # KDJ信号
    KDJ_GOLDEN_CROSS = "KDJ金叉"
    KDJ_DEATH_CROSS = "KDJ死叉"
    KDJ_OVERSOLD = "KDJ超卖(<20)"
    KDJ_OVERBOUGHT = "KDJ超买(>80)"
    
    # RSI信号
    RSI_OVERSOLD = "RSI超卖(<30)"
    RSI_OVERBOUGHT = "RSI超买(>70)"
    
    # 布林带信号
    BOLL_BREAK_UPPER = "突破布林上轨"
    BOLL_BREAK_LOWER = "跌破布林下轨"
    BOLL_SQUEEZE = "布林带收窄"
    
    # 价格信号
    NEW_HIGH_20 = "创20日新高"
    NEW_HIGH_60 = "创60日新高"
    NEW_LOW_20 = "创20日新低"
    NEW_LOW_60 = "创60日新低"
    
    # 成交量信号
    VOLUME_SURGE = "放量(>2倍)"
    VOLUME_SHRINK = "缩量(<0.5倍)"
    
    # 形态信号
    BREAK_RESISTANCE = "突破压力位"
    BREAK_SUPPORT = "跌破支撑位"


@dataclass
class TechnicalSignal:
    """技术信号"""
    code: str                    # 股票代码
    name: str                    # 股票名称
    signal_type: SignalType      # 信号类型
    signal_time: datetime        # 信号时间
    price: float                 # 当前价格
    change_pct: float            # 涨跌幅
    description: str             # 信号描述
    strength: int = 1            # 信号强度 1-3
    is_buy: bool = True          # 是否买入信号
    
    @property
    def icon(self) -> str:
        """信号图标"""
        if self.is_buy:
            return "🔴" if self.strength >= 2 else "🟡"
        else:
            return "🟢" if self.strength >= 2 else "🔵"
    
    @property
    def signal_text(self) -> str:
        """格式化信号文本"""
        direction = "买入" if self.is_buy else "卖出"
        return f"{self.icon} [{self.code}] {self.name} {self.signal_type.value} | {direction}信号 | 价格:{self.price:.2f} | 涨跌:{self.change_pct:+.2f}%"


@dataclass
class KLineData:
    """K线数据"""
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float = 0.0


class TechnicalAnalyzer:
    """技术指标分析器"""
    
    @staticmethod
    def calc_ma(closes: List[float], period: int) -> List[Optional[float]]:
        """计算移动平均线"""
        result = [None] * len(closes)
        for i in range(period - 1, len(closes)):
            result[i] = sum(closes[i - period + 1:i + 1]) / period
        return result
    
    @staticmethod
    def calc_ema(closes: List[float], period: int) -> List[float]:
        """计算指数移动平均线"""
        result = [closes[0]] if closes else []
        multiplier = 2 / (period + 1)
        for i in range(1, len(closes)):
            ema = (closes[i] - result[-1]) * multiplier + result[-1]
            result.append(ema)
        return result
    
    @staticmethod
    def calc_macd(closes: List[float], 
                  fast: int = 12, slow: int = 26, signal: int = 9
                  ) -> Tuple[List[float], List[float], List[float]]:
        """
        计算MACD指标
        
        Returns:
            (dif, dea, macd_bar)
        """
        ema_fast = TechnicalAnalyzer.calc_ema(closes, fast)
        ema_slow = TechnicalAnalyzer.calc_ema(closes, slow)
        
        # DIF = EMA12 - EMA26
        dif = [f - s for f, s in zip(ema_fast, ema_slow)]
        
        # DEA = EMA9(DIF)
        dea = TechnicalAnalyzer.calc_ema(dif, signal)
        
        # MACD柱 = 2 * (DIF - DEA)
        macd_bar = [2 * (d - e) for d, e in zip(dif, dea)]
        
        return dif, dea, macd_bar
    
    @staticmethod
    def calc_kdj(highs: List[float], lows: List[float], closes: List[float],
                 period: int = 9) -> Tuple[List[float], List[float], List[float]]:
        """
        计算KDJ指标
        
        Returns:
            (K, D, J)
        """
        n = len(closes)
        k_values = [50.0] * n
        d_values = [50.0] * n
        j_values = [50.0] * n
        
        for i in range(period - 1, n):
            highest = max(highs[i - period + 1:i + 1])
            lowest = min(lows[i - period + 1:i + 1])
            
            if highest == lowest:
                rsv = 50
            else:
                rsv = (closes[i] - lowest) / (highest - lowest) * 100
            
            # K = 2/3 * 前K + 1/3 * RSV
            if i == period - 1:
                k_values[i] = rsv
            else:
                k_values[i] = 2/3 * k_values[i-1] + 1/3 * rsv
            
            # D = 2/3 * 前D + 1/3 * K
            if i == period - 1:
                d_values[i] = k_values[i]
            else:
                d_values[i] = 2/3 * d_values[i-1] + 1/3 * k_values[i]
            
            # J = 3*K - 2*D
            j_values[i] = 3 * k_values[i] - 2 * d_values[i]
        
        return k_values, d_values, j_values
    
    @staticmethod
    def calc_rsi(closes: List[float], period: int = 14) -> List[Optional[float]]:
        """计算RSI指标"""
        n = len(closes)
        result = [None] * n
        
        if n < period + 1:
            return result
        
        # 计算涨跌
        gains = []
        losses = []
        for i in range(1, n):
            change = closes[i] - closes[i-1]
            gains.append(max(0, change))
            losses.append(max(0, -change))
        
        # 初始平均
        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        
        for i in range(period, n):
            if avg_loss == 0:
                result[i] = 100
            else:
                rs = avg_gain / avg_loss
                result[i] = 100 - (100 / (1 + rs))
            
            # 平滑更新
            if i < n - 1:
                avg_gain = (avg_gain * (period - 1) + gains[i]) / period
                avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        
        return result
    
    @staticmethod
    def calc_boll(closes: List[float], period: int = 20, 
                  std_dev: float = 2.0) -> Tuple[List[Optional[float]], List[Optional[float]], List[Optional[float]]]:
        """
        计算布林带
        
        Returns:
            (upper, middle, lower)
        """
        n = len(closes)
        upper = [None] * n
        middle = [None] * n
        lower = [None] * n
        
        for i in range(period - 1, n):
            window = closes[i - period + 1:i + 1]
            ma = sum(window) / period
            
            # 标准差
            variance = sum((x - ma) ** 2 for x in window) / period
            std = variance ** 0.5
            
            middle[i] = ma
            upper[i] = ma + std_dev * std
            lower[i] = ma - std_dev * std
        
        return upper, middle, lower


class KLineSignalMonitor:
    """
    K线技术信号监控器
    
    基于日K线数据检测技术指标信号，并发出实时提醒。
    
    ⚡ 已集成共享数据中心 (SharedDataHub)，与其他监控模块共享数据
    
    使用示例:
    ```python
    monitor = KLineSignalMonitor()
    
    # 添加监控股票
    monitor.add_stock("600519")
    monitor.add_stock("000858")
    
    # 设置信号回调
    monitor.set_signal_callback(lambda signal: print(signal.signal_text))
    
    # 启动监控（每天收盘后检测一次）
    monitor.start()
    ```
    """
    
    CONFIG_FILE = Path("kline_monitor.json")
    
    def __init__(self, check_interval: float = 60.0, use_shared_hub: bool = True):
        """
        初始化K线信号监控器
        
        Args:
            check_interval: 检测间隔（秒），默认60秒
            use_shared_hub: 是否使用共享数据中心 (默认True)
        """
        self._check_interval = check_interval
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 共享数据中心
        self._use_shared_hub = use_shared_hub
        self._shared_hub = None
        
        # 监控股票列表
        self._watchlist: Set[str] = set()
        
        # K线数据缓存
        self._kline_cache: Dict[str, List[KLineData]] = {}
        self._stock_names: Dict[str, str] = {}
        
        # 信号缓存（避免重复触发）
        self._triggered_signals: Dict[str, datetime] = {}
        self._signal_cooldown = timedelta(hours=24)  # 同一信号24小时冷却
        
        # 回调函数
        self._signal_callbacks: List[Callable[[TechnicalSignal], None]] = []
        
        # 初始化共享数据中心
        if use_shared_hub:
            self._init_shared_hub()
        
        # 加载配置
        self._load_config()
        
        logger.info(f"K线信号监控器初始化完成 (共享数据: {use_shared_hub})，监控股票: {len(self._watchlist)}只")
    
    def _init_shared_hub(self):
        """初始化共享数据中心连接"""
        try:
            from .shared_data_hub import get_shared_hub, SubscriberType
            self._shared_hub = get_shared_hub()
            
            # 订阅数据更新
            self._shared_hub.subscribe(
                subscriber_id="kline_signal_monitor",
                subscriber_type=SubscriberType.KLINE_SIGNAL,
                on_watchlist_change=self._on_watchlist_change
            )
            
            logger.info("K线监控器已连接到共享数据中心")
        except Exception as e:
            logger.warning(f"共享数据中心连接失败，使用独立模式: {e}")
            self._use_shared_hub = False
    
    def _on_watchlist_change(self, watchlist):
        """自选股变更回调"""
        # 同步自选股列表
        self._watchlist = set(watchlist)
        logger.info(f"K线监控自选股已同步: {len(watchlist)}只")
    
    def _load_config(self):
        """加载配置"""
        if self.CONFIG_FILE.exists():
            try:
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._watchlist = set(data.get('stocks', []))
            except Exception as e:
                logger.error(f"加载K线监控配置失败: {e}")
    
    def _save_config(self):
        """保存配置"""
        try:
            data = {
                'stocks': list(self._watchlist),
                'updated_at': datetime.now().isoformat()
            }
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存K线监控配置失败: {e}")
    
    def add_stock(self, code: str) -> bool:
        """添加监控股票"""
        code = code.strip()
        if len(code) != 6 or not code.isdigit():
            return False
        
        self._watchlist.add(code)
        self._save_config()
        return True
    
    def remove_stock(self, code: str) -> bool:
        """移除监控股票"""
        if code in self._watchlist:
            self._watchlist.remove(code)
            self._save_config()
            return True
        return False
    
    def get_watchlist(self) -> List[str]:
        """获取监控列表"""
        return list(self._watchlist)
    
    def set_signal_callback(self, callback: Callable[[TechnicalSignal], None]):
        """设置信号回调"""
        self._signal_callbacks.append(callback)
    
    def start(self):
        """启动监控"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("K线信号监控已启动")
    
    def stop(self):
        """停止监控"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("K线信号监控已停止")
    
    def _run_loop(self):
        """监控主循环"""
        # 启动时立即检测一次
        self._check_all_signals()
        
        while self._running:
            try:
                # 检测是否在交易时间（15:00-15:30 为收盘后最佳检测时间）
                now = datetime.now()
                if 15 <= now.hour <= 16:
                    self._check_all_signals()
                    # 检测完后等待较长时间
                    time.sleep(1800)  # 30分钟
                else:
                    time.sleep(self._check_interval)
            except Exception as e:
                logger.error(f"K线信号监控错误: {e}")
                time.sleep(self._check_interval)
    
    def _check_all_signals(self):
        """检测所有股票的信号"""
        for code in self._watchlist:
            try:
                signals = self._check_stock_signals(code)
                for signal in signals:
                    self._emit_signal(signal)
            except Exception as e:
                logger.error(f"检测股票 {code} 信号失败: {e}")
    
    def _fetch_kline(self, code: str, days: int = 120) -> List[KLineData]:
        """
        获取K线数据
        
        统一通过 DataManager 获取，自动处理缓存和重试
        """
        try:
            from ..core.data_manager import get_data_manager
            
            dm = get_data_manager()
            df = dm.get_kline(code, period="daily", days=days)
            
            if df is None or df.empty:
                return self._kline_cache.get(code, [])
            
            # DataManager 已经标准化列名为英文
            klines = []
            for _, row in df.iterrows():
                try:
                    # 处理日期列
                    date_val = row.get("date")
                    if date_val is None:
                        continue
                    if isinstance(date_val, str):
                        date_val = datetime.strptime(date_val[:10], "%Y-%m-%d").date()
                    elif hasattr(date_val, 'date'):
                        date_val = date_val.date() if callable(getattr(date_val, 'date')) else date_val
                    
                    kline = KLineData(
                        date=date_val,
                        open=float(row.get("open", 0)),
                        high=float(row.get("high", 0)),
                        low=float(row.get("low", 0)),
                        close=float(row.get("close", 0)),
                        volume=float(row.get("volume", 0)),
                        amount=float(row.get("amount", 0))
                    )
                    klines.append(kline)
                except Exception as e:
                    logger.debug(f"解析K线数据失败: {e}")
            
            # 按日期排序
            klines.sort(key=lambda k: k.date)
            
            # 缓存
            self._kline_cache[code] = klines
            
            return klines
            
        except Exception as e:
            logger.error(f"获取K线数据失败 {code}: {e}")
            return self._kline_cache.get(code, [])
    
    def _get_stock_name(self, code: str) -> str:
        """
        获取股票名称
        
        统一通过 DataManager 获取
        """
        if code in self._stock_names:
            return self._stock_names[code]
        
        try:
            from ..core.data_manager import get_data_manager
            name = get_data_manager().get_stock_name(code)
            if name and name != code:
                self._stock_names[code] = name
                return name
        except Exception as e:
            logger.debug(f"获取股票名称失败 {code}: {e}")
        
        return f"股票{code}"
    
    def _check_stock_signals(self, code: str) -> List[TechnicalSignal]:
        """检测单只股票的信号"""
        signals = []
        
        # 获取K线数据
        klines = self._fetch_kline(code)
        if len(klines) < 60:
            return signals
        
        # 提取收盘价等数据
        closes = [k.close for k in klines]
        highs = [k.high for k in klines]
        lows = [k.low for k in klines]
        volumes = [k.volume for k in klines]
        
        current_price = closes[-1]
        prev_close = closes[-2] if len(closes) > 1 else current_price
        change_pct = (current_price - prev_close) / prev_close * 100 if prev_close > 0 else 0
        
        stock_name = self._get_stock_name(code)
        now = datetime.now()
        
        # ========== 均线信号 ==========
        ma5 = TechnicalAnalyzer.calc_ma(closes, 5)
        ma10 = TechnicalAnalyzer.calc_ma(closes, 10)
        ma20 = TechnicalAnalyzer.calc_ma(closes, 20)
        ma60 = TechnicalAnalyzer.calc_ma(closes, 60)
        
        # MA5/MA10 金叉
        if (ma5[-2] and ma10[-2] and ma5[-1] and ma10[-1] and
            ma5[-2] <= ma10[-2] and ma5[-1] > ma10[-1]):
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MA_GOLDEN_CROSS_5_10,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MA5({ma5[-1]:.2f})上穿MA10({ma10[-1]:.2f})",
                strength=1, is_buy=True
            ))
        
        # MA5/MA10 死叉
        if (ma5[-2] and ma10[-2] and ma5[-1] and ma10[-1] and
            ma5[-2] >= ma10[-2] and ma5[-1] < ma10[-1]):
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MA_DEATH_CROSS_5_10,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MA5({ma5[-1]:.2f})下穿MA10({ma10[-1]:.2f})",
                strength=1, is_buy=False
            ))
        
        # MA5/MA20 金叉（较强信号）
        if (ma5[-2] and ma20[-2] and ma5[-1] and ma20[-1] and
            ma5[-2] <= ma20[-2] and ma5[-1] > ma20[-1]):
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MA_GOLDEN_CROSS_5_20,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MA5({ma5[-1]:.2f})上穿MA20({ma20[-1]:.2f})",
                strength=2, is_buy=True
            ))
        
        # MA5/MA20 死叉
        if (ma5[-2] and ma20[-2] and ma5[-1] and ma20[-1] and
            ma5[-2] >= ma20[-2] and ma5[-1] < ma20[-1]):
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MA_DEATH_CROSS_5_20,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MA5({ma5[-1]:.2f})下穿MA20({ma20[-1]:.2f})",
                strength=2, is_buy=False
            ))
        
        # MA20/MA60 金叉（强信号）
        if (ma20[-2] and ma60[-2] and ma20[-1] and ma60[-1] and
            ma20[-2] <= ma60[-2] and ma20[-1] > ma60[-1]):
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MA_GOLDEN_CROSS_20_60,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MA20({ma20[-1]:.2f})上穿MA60({ma60[-1]:.2f}) - 中期趋势转强",
                strength=3, is_buy=True
            ))
        
        # MA20/MA60 死叉
        if (ma20[-2] and ma60[-2] and ma20[-1] and ma60[-1] and
            ma20[-2] >= ma60[-2] and ma20[-1] < ma60[-1]):
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MA_DEATH_CROSS_20_60,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MA20({ma20[-1]:.2f})下穿MA60({ma60[-1]:.2f}) - 中期趋势转弱",
                strength=3, is_buy=False
            ))
        
        # ========== MACD信号 ==========
        dif, dea, macd_bar = TechnicalAnalyzer.calc_macd(closes)
        
        # MACD金叉
        if dif[-2] <= dea[-2] and dif[-1] > dea[-1]:
            strength = 2 if dif[-1] < 0 else 1  # 零轴下金叉更强
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MACD_GOLDEN_CROSS,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MACD金叉 DIF({dif[-1]:.3f}) DEA({dea[-1]:.3f})",
                strength=strength, is_buy=True
            ))
        
        # MACD死叉
        if dif[-2] >= dea[-2] and dif[-1] < dea[-1]:
            strength = 2 if dif[-1] > 0 else 1  # 零轴上死叉更弱
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.MACD_DEATH_CROSS,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"MACD死叉 DIF({dif[-1]:.3f}) DEA({dea[-1]:.3f})",
                strength=strength, is_buy=False
            ))
        
        # ========== KDJ信号 ==========
        k_vals, d_vals, j_vals = TechnicalAnalyzer.calc_kdj(highs, lows, closes)
        
        # KDJ金叉
        if k_vals[-2] <= d_vals[-2] and k_vals[-1] > d_vals[-1]:
            strength = 2 if k_vals[-1] < 30 else 1  # 超卖区金叉更强
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.KDJ_GOLDEN_CROSS,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"KDJ金叉 K({k_vals[-1]:.1f}) D({d_vals[-1]:.1f}) J({j_vals[-1]:.1f})",
                strength=strength, is_buy=True
            ))
        
        # KDJ死叉
        if k_vals[-2] >= d_vals[-2] and k_vals[-1] < d_vals[-1]:
            strength = 2 if k_vals[-1] > 70 else 1  # 超买区死叉更强
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.KDJ_DEATH_CROSS,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"KDJ死叉 K({k_vals[-1]:.1f}) D({d_vals[-1]:.1f}) J({j_vals[-1]:.1f})",
                strength=strength, is_buy=False
            ))
        
        # KDJ超卖
        if j_vals[-1] < 20 and j_vals[-2] >= 20:
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.KDJ_OVERSOLD,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"KDJ进入超卖区 J={j_vals[-1]:.1f}",
                strength=2, is_buy=True
            ))
        
        # KDJ超买
        if j_vals[-1] > 80 and j_vals[-2] <= 80:
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.KDJ_OVERBOUGHT,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"KDJ进入超买区 J={j_vals[-1]:.1f}",
                strength=2, is_buy=False
            ))
        
        # ========== RSI信号 ==========
        rsi = TechnicalAnalyzer.calc_rsi(closes)
        if rsi[-1] is not None and rsi[-2] is not None:
            # RSI超卖
            if rsi[-1] < 30 and rsi[-2] >= 30:
                signals.append(TechnicalSignal(
                    code=code, name=stock_name,
                    signal_type=SignalType.RSI_OVERSOLD,
                    signal_time=now, price=current_price, change_pct=change_pct,
                    description=f"RSI进入超卖区 RSI={rsi[-1]:.1f}",
                    strength=2, is_buy=True
                ))
            
            # RSI超买
            if rsi[-1] > 70 and rsi[-2] <= 70:
                signals.append(TechnicalSignal(
                    code=code, name=stock_name,
                    signal_type=SignalType.RSI_OVERBOUGHT,
                    signal_time=now, price=current_price, change_pct=change_pct,
                    description=f"RSI进入超买区 RSI={rsi[-1]:.1f}",
                    strength=2, is_buy=False
                ))
        
        # ========== 布林带信号 ==========
        upper, middle, lower = TechnicalAnalyzer.calc_boll(closes)
        if upper[-1] and lower[-1]:
            # 突破布林上轨
            if closes[-1] > upper[-1] and closes[-2] <= upper[-2]:
                signals.append(TechnicalSignal(
                    code=code, name=stock_name,
                    signal_type=SignalType.BOLL_BREAK_UPPER,
                    signal_time=now, price=current_price, change_pct=change_pct,
                    description=f"突破布林上轨 {upper[-1]:.2f}",
                    strength=2, is_buy=True  # 强势突破
                ))
            
            # 跌破布林下轨
            if closes[-1] < lower[-1] and closes[-2] >= lower[-2]:
                signals.append(TechnicalSignal(
                    code=code, name=stock_name,
                    signal_type=SignalType.BOLL_BREAK_LOWER,
                    signal_time=now, price=current_price, change_pct=change_pct,
                    description=f"跌破布林下轨 {lower[-1]:.2f}",
                    strength=2, is_buy=False
                ))
        
        # ========== 新高新低信号 ==========
        # 20日新高
        high_20 = max(highs[-20:]) if len(highs) >= 20 else max(highs)
        if closes[-1] >= high_20 and closes[-2] < max(highs[-21:-1]) if len(highs) > 20 else True:
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.NEW_HIGH_20,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"创20日新高 {high_20:.2f}",
                strength=2, is_buy=True
            ))
        
        # 60日新高
        if len(highs) >= 60:
            high_60 = max(highs[-60:])
            if closes[-1] >= high_60 and closes[-2] < max(highs[-61:-1]):
                signals.append(TechnicalSignal(
                    code=code, name=stock_name,
                    signal_type=SignalType.NEW_HIGH_60,
                    signal_time=now, price=current_price, change_pct=change_pct,
                    description=f"创60日新高 {high_60:.2f}",
                    strength=3, is_buy=True
                ))
        
        # 20日新低
        low_20 = min(lows[-20:]) if len(lows) >= 20 else min(lows)
        if closes[-1] <= low_20:
            signals.append(TechnicalSignal(
                code=code, name=stock_name,
                signal_type=SignalType.NEW_LOW_20,
                signal_time=now, price=current_price, change_pct=change_pct,
                description=f"创20日新低 {low_20:.2f}",
                strength=2, is_buy=False
            ))
        
        # ========== 成交量信号 ==========
        if len(volumes) >= 10:
            avg_vol = sum(volumes[-10:-1]) / 9  # 前9天平均成交量
            if avg_vol > 0:
                vol_ratio = volumes[-1] / avg_vol
                
                # 放量
                if vol_ratio >= 2.0:
                    signals.append(TechnicalSignal(
                        code=code, name=stock_name,
                        signal_type=SignalType.VOLUME_SURGE,
                        signal_time=now, price=current_price, change_pct=change_pct,
                        description=f"放量{vol_ratio:.1f}倍",
                        strength=2 if change_pct > 0 else 1,
                        is_buy=change_pct > 0  # 放量上涨是买入信号
                    ))
                
                # 缩量
                if vol_ratio <= 0.5:
                    signals.append(TechnicalSignal(
                        code=code, name=stock_name,
                        signal_type=SignalType.VOLUME_SHRINK,
                        signal_time=now, price=current_price, change_pct=change_pct,
                        description=f"缩量至{vol_ratio:.1f}倍",
                        strength=1,
                        is_buy=False  # 缩量通常是观望信号
                    ))
        
        return signals
    
    def _emit_signal(self, signal: TechnicalSignal):
        """发出信号"""
        # 检查冷却期
        signal_key = f"{signal.code}_{signal.signal_type.value}"
        last_trigger = self._triggered_signals.get(signal_key)
        
        if last_trigger and datetime.now() - last_trigger < self._signal_cooldown:
            return  # 冷却期内不重复触发
        
        # 记录触发时间
        self._triggered_signals[signal_key] = datetime.now()
        
        # 调用回调
        for callback in self._signal_callbacks:
            try:
                callback(signal)
            except Exception as e:
                logger.error(f"信号回调失败: {e}")
    
    def check_stock_now(self, code: str) -> List[TechnicalSignal]:
        """立即检测单只股票（手动触发）"""
        return self._check_stock_signals(code)
    
    @property
    def is_running(self) -> bool:
        return self._running


# 信号打印函数
def print_signal(signal: TechnicalSignal):
    """打印信号到控制台"""
    print(signal.signal_text)
