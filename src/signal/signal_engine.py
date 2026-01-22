# -*- coding: utf-8 -*-
"""
信号引擎模块

负责实时监控行情数据，基于策略逻辑生成买卖信号。

核心功能:
1. 实时行情监控
2. 技术指标计算
3. 信号条件判断
4. 信号生成与推送

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Callable, Any, Tuple
import logging

from .data_feed import RealtimeDataFeed, RealtimeQuote, DataSource

logger = logging.getLogger(__name__)


class SignalType(Enum):
    """信号类型"""
    BUY = "买入"                  # 买入信号
    SELL = "卖出"                 # 卖出信号
    STRONG_BUY = "强烈买入"       # 强烈买入
    STRONG_SELL = "强烈卖出"      # 强烈卖出
    HOLD = "持有"                 # 持有/观望
    STOP_LOSS = "止损"            # 止损信号
    TAKE_PROFIT = "止盈"          # 止盈信号


class SignalStrength(Enum):
    """信号强度"""
    WEAK = 1                      # 弱信号
    MEDIUM = 2                    # 中等信号
    STRONG = 3                    # 强信号
    VERY_STRONG = 4               # 极强信号


@dataclass
class TradingSignal:
    """
    交易信号
    
    包含完整的信号信息，用于通知用户或自动执行。
    """
    symbol: str                   # 股票代码
    name: str                     # 股票名称
    signal_type: SignalType       # 信号类型
    strength: SignalStrength      # 信号强度
    price: float                  # 当前价格
    target_price: float = 0.0     # 目标价格
    stop_loss: float = 0.0        # 止损价格
    reason: str = ""              # 信号原因
    strategy: str = ""            # 策略名称
    timestamp: datetime = field(default_factory=datetime.now)
    indicators: Dict[str, float] = field(default_factory=dict)  # 相关指标值
    
    @property
    def is_buy_signal(self) -> bool:
        """是否为买入类信号"""
        return self.signal_type in [SignalType.BUY, SignalType.STRONG_BUY]
    
    @property
    def is_sell_signal(self) -> bool:
        """是否为卖出类信号"""
        return self.signal_type in [SignalType.SELL, SignalType.STRONG_SELL, 
                                    SignalType.STOP_LOSS, SignalType.TAKE_PROFIT]
    
    @property
    def signal_icon(self) -> str:
        """获取信号图标"""
        icons = {
            SignalType.BUY: "[买]",
            SignalType.SELL: "[卖]",
            SignalType.STRONG_BUY: "[强买]",
            SignalType.STRONG_SELL: "[强卖]",
            SignalType.HOLD: "[持有]",
            SignalType.STOP_LOSS: "[止损]",
            SignalType.TAKE_PROFIT: "[止盈]",
        }
        return icons.get(self.signal_type, "[信号]")
    
    def to_message(self) -> str:
        """转换为通知消息"""
        lines = [
            f"{self.signal_icon} {self.signal_type.value}信号",
            f"股票: {self.symbol} {self.name}",
            f"价格: {self.price:.2f}",
        ]
        
        if self.target_price > 0:
            lines.append(f"目标价: {self.target_price:.2f}")
        if self.stop_loss > 0:
            lines.append(f"止损价: {self.stop_loss:.2f}")
        if self.reason:
            lines.append(f"原因: {self.reason}")
        if self.strategy:
            lines.append(f"策略: {self.strategy}")
        
        lines.append(f"时间: {self.timestamp.strftime('%H:%M:%S')}")
        
        return "\n".join(lines)
    
    def __repr__(self) -> str:
        return f"TradingSignal({self.symbol} {self.signal_type.value} @{self.price:.2f})"


class SignalRule(ABC):
    """
    信号规则基类
    
    所有信号生成规则都应该继承此类。
    """
    
    name: str = "基础规则"
    
    @abstractmethod
    def check(self, quote: RealtimeQuote, history: List[RealtimeQuote]) -> Optional[TradingSignal]:
        """
        检查是否满足信号条件
        
        Args:
            quote: 当前行情
            history: 历史行情列表
            
        Returns:
            满足条件返回信号，否则返回None
        """
        pass


class PriceBreakoutRule(SignalRule):
    """
    价格突破规则
    
    当价格突破指定均线或前高/前低时产生信号。
    """
    
    name = "价格突破"
    
    def __init__(self, breakout_pct: float = 2.0, confirm_bars: int = 1):
        """
        Args:
            breakout_pct: 突破幅度阈值(%)
            confirm_bars: 确认K线数量
        """
        self.breakout_pct = breakout_pct
        self.confirm_bars = confirm_bars
    
    def check(self, quote: RealtimeQuote, history: List[RealtimeQuote]) -> Optional[TradingSignal]:
        # 价格涨幅超过阈值
        if quote.change_pct >= self.breakout_pct:
            strength = SignalStrength.STRONG if quote.change_pct >= self.breakout_pct * 2 else SignalStrength.MEDIUM
            
            return TradingSignal(
                symbol=quote.symbol,
                name=quote.name,
                signal_type=SignalType.BUY,
                strength=strength,
                price=quote.price,
                target_price=quote.price * 1.05,  # 目标5%
                stop_loss=quote.price * 0.97,     # 止损3%
                reason=f"价格上涨{quote.change_pct:.2f}%，突破阈值{self.breakout_pct}%",
                strategy=self.name,
                indicators={'change_pct': quote.change_pct}
            )
        
        # 价格跌幅超过阈值（反向信号）
        elif quote.change_pct <= -self.breakout_pct:
            strength = SignalStrength.STRONG if quote.change_pct <= -self.breakout_pct * 2 else SignalStrength.MEDIUM
            
            return TradingSignal(
                symbol=quote.symbol,
                name=quote.name,
                signal_type=SignalType.SELL,
                strength=strength,
                price=quote.price,
                reason=f"价格下跌{quote.change_pct:.2f}%，跌破阈值-{self.breakout_pct}%",
                strategy=self.name,
                indicators={'change_pct': quote.change_pct}
            )
        
        return None


class VolumeBreakoutRule(SignalRule):
    """
    成交量突破规则
    
    当成交量异常放大时产生信号。
    """
    
    name = "量能突破"
    
    def __init__(self, volume_multiple: float = 2.0):
        """
        Args:
            volume_multiple: 成交量倍数阈值
        """
        self.volume_multiple = volume_multiple
        self._avg_volumes: Dict[str, float] = {}
    
    def update_avg_volume(self, symbol: str, avg_volume: float):
        """更新平均成交量"""
        self._avg_volumes[symbol] = avg_volume
    
    def check(self, quote: RealtimeQuote, history: List[RealtimeQuote]) -> Optional[TradingSignal]:
        avg_vol = self._avg_volumes.get(quote.symbol, 0)
        
        if avg_vol <= 0:
            return None
        
        volume_ratio = quote.volume / avg_vol
        
        if volume_ratio >= self.volume_multiple:
            # 放量上涨
            if quote.change_pct > 0:
                return TradingSignal(
                    symbol=quote.symbol,
                    name=quote.name,
                    signal_type=SignalType.STRONG_BUY if volume_ratio >= 3 else SignalType.BUY,
                    strength=SignalStrength.STRONG if volume_ratio >= 3 else SignalStrength.MEDIUM,
                    price=quote.price,
                    target_price=quote.price * 1.08,
                    stop_loss=quote.price * 0.95,
                    reason=f"放量上涨，成交量为均量的{volume_ratio:.1f}倍",
                    strategy=self.name,
                    indicators={'volume_ratio': volume_ratio, 'change_pct': quote.change_pct}
                )
            # 放量下跌
            elif quote.change_pct < 0:
                return TradingSignal(
                    symbol=quote.symbol,
                    name=quote.name,
                    signal_type=SignalType.STRONG_SELL if volume_ratio >= 3 else SignalType.SELL,
                    strength=SignalStrength.STRONG if volume_ratio >= 3 else SignalStrength.MEDIUM,
                    price=quote.price,
                    reason=f"放量下跌，成交量为均量的{volume_ratio:.1f}倍",
                    strategy=self.name,
                    indicators={'volume_ratio': volume_ratio, 'change_pct': quote.change_pct}
                )
        
        return None


class MACrossoverRule(SignalRule):
    """
    均线交叉规则
    
    基于短期和长期均线的交叉产生信号。
    需要配合历史数据使用。
    """
    
    name = "均线交叉"
    
    def __init__(self, fast_period: int = 5, slow_period: int = 20):
        """
        Args:
            fast_period: 快线周期
            slow_period: 慢线周期
        """
        self.fast_period = fast_period
        self.slow_period = slow_period
        # 缓存每个股票的均线状态
        self._ma_status: Dict[str, Dict] = {}
    
    def update_ma(self, symbol: str, fast_ma: float, slow_ma: float):
        """更新均线值"""
        prev = self._ma_status.get(symbol, {})
        self._ma_status[symbol] = {
            'prev_fast': prev.get('fast_ma', fast_ma),
            'prev_slow': prev.get('slow_ma', slow_ma),
            'fast_ma': fast_ma,
            'slow_ma': slow_ma
        }
    
    def check(self, quote: RealtimeQuote, history: List[RealtimeQuote]) -> Optional[TradingSignal]:
        status = self._ma_status.get(quote.symbol)
        if not status:
            return None
        
        prev_fast = status['prev_fast']
        prev_slow = status['prev_slow']
        curr_fast = status['fast_ma']
        curr_slow = status['slow_ma']
        
        # 金叉：快线从下方穿越慢线
        if prev_fast <= prev_slow and curr_fast > curr_slow:
            return TradingSignal(
                symbol=quote.symbol,
                name=quote.name,
                signal_type=SignalType.BUY,
                strength=SignalStrength.STRONG,
                price=quote.price,
                target_price=quote.price * 1.10,
                stop_loss=curr_slow * 0.98,
                reason=f"MA{self.fast_period}上穿MA{self.slow_period}，形成金叉",
                strategy=self.name,
                indicators={'fast_ma': curr_fast, 'slow_ma': curr_slow}
            )
        
        # 死叉：快线从上方穿越慢线
        elif prev_fast >= prev_slow and curr_fast < curr_slow:
            return TradingSignal(
                symbol=quote.symbol,
                name=quote.name,
                signal_type=SignalType.SELL,
                strength=SignalStrength.STRONG,
                price=quote.price,
                reason=f"MA{self.fast_period}下穿MA{self.slow_period}，形成死叉",
                strategy=self.name,
                indicators={'fast_ma': curr_fast, 'slow_ma': curr_slow}
            )
        
        return None


class RSIRule(SignalRule):
    """
    RSI超买超卖规则
    
    当RSI进入超买或超卖区域时产生信号。
    """
    
    name = "RSI超买超卖"
    
    def __init__(self, overbought: float = 80, oversold: float = 20):
        """
        Args:
            overbought: 超买阈值
            oversold: 超卖阈值
        """
        self.overbought = overbought
        self.oversold = oversold
        self._rsi_values: Dict[str, float] = {}
    
    def update_rsi(self, symbol: str, rsi: float):
        """更新RSI值"""
        self._rsi_values[symbol] = rsi
    
    def check(self, quote: RealtimeQuote, history: List[RealtimeQuote]) -> Optional[TradingSignal]:
        rsi = self._rsi_values.get(quote.symbol)
        if rsi is None:
            return None
        
        # 超卖区域 - 买入信号
        if rsi <= self.oversold:
            return TradingSignal(
                symbol=quote.symbol,
                name=quote.name,
                signal_type=SignalType.BUY,
                strength=SignalStrength.MEDIUM,
                price=quote.price,
                target_price=quote.price * 1.05,
                stop_loss=quote.price * 0.97,
                reason=f"RSI={rsi:.1f}进入超卖区域(<{self.oversold})，可能反弹",
                strategy=self.name,
                indicators={'rsi': rsi}
            )
        
        # 超买区域 - 卖出信号
        elif rsi >= self.overbought:
            return TradingSignal(
                symbol=quote.symbol,
                name=quote.name,
                signal_type=SignalType.SELL,
                strength=SignalStrength.MEDIUM,
                price=quote.price,
                reason=f"RSI={rsi:.1f}进入超买区域(>{self.overbought})，注意回调风险",
                strategy=self.name,
                indicators={'rsi': rsi}
            )
        
        return None


class SignalEngine:
    """
    信号引擎
    
    负责管理信号规则、监控行情、生成并分发交易信号。
    
    使用示例:
    ```python
    engine = SignalEngine()
    
    # 添加监控股票
    engine.add_symbols(['600000.SH', '000001.SZ'])
    
    # 添加信号规则
    engine.add_rule(PriceBreakoutRule(breakout_pct=3.0))
    engine.add_rule(VolumeBreakoutRule(volume_multiple=2.0))
    
    # 设置信号回调
    engine.set_signal_callback(lambda signal: print(signal.to_message()))
    
    # 启动监控
    engine.start()
    ```
    """
    
    def __init__(
        self,
        data_source: DataSource = DataSource.SINA,
        refresh_interval: float = 5.0
    ):
        """
        初始化信号引擎
        
        Args:
            data_source: 数据源
            refresh_interval: 刷新间隔（秒）
        """
        self._data_source = data_source
        self._refresh_interval = refresh_interval
        
        # 数据订阅服务
        self._data_feed = RealtimeDataFeed(
            source=data_source,
            refresh_interval=refresh_interval
        )
        
        # 信号规则列表
        self._rules: List[SignalRule] = []
        
        # 信号回调函数
        self._signal_callbacks: List[Callable[[TradingSignal], None]] = []
        
        # 历史行情缓存: symbol -> List[RealtimeQuote]
        self._quote_history: Dict[str, List[RealtimeQuote]] = {}
        self._history_max_size = 100
        
        # 信号历史记录
        self._signal_history: List[TradingSignal] = []
        self._signal_max_size = 500
        
        # 信号去重：防止短时间内重复发送相同信号
        self._last_signals: Dict[str, Tuple[SignalType, datetime]] = {}
        self._signal_cooldown = timedelta(minutes=5)  # 5分钟冷却时间
        
        # 运行状态
        self._running = False
        
        logger.info("信号引擎初始化完成")
    
    def add_symbols(self, symbols: List[str]) -> None:
        """添加监控股票"""
        self._data_feed.subscribe(symbols)
        for symbol in symbols:
            if symbol not in self._quote_history:
                self._quote_history[symbol] = []
    
    def remove_symbols(self, symbols: List[str]) -> None:
        """移除监控股票"""
        self._data_feed.unsubscribe(symbols)
    
    def add_rule(self, rule: SignalRule) -> None:
        """添加信号规则"""
        self._rules.append(rule)
        logger.info(f"添加信号规则: {rule.name}")
    
    def remove_rule(self, rule_name: str) -> None:
        """移除信号规则"""
        self._rules = [r for r in self._rules if r.name != rule_name]
    
    def set_signal_callback(self, callback: Callable[[TradingSignal], None]) -> None:
        """设置信号回调"""
        self._signal_callbacks.append(callback)
    
    def get_signal_history(self, symbol: str = None, limit: int = 50) -> List[TradingSignal]:
        """获取信号历史"""
        if symbol:
            signals = [s for s in self._signal_history if s.symbol == symbol]
        else:
            signals = self._signal_history
        return signals[-limit:]
    
    def start(self) -> None:
        """启动信号监控"""
        if self._running:
            return
        
        # 设置行情回调
        self._data_feed.set_callback(self._on_quote)
        
        # 启动数据订阅
        self._data_feed.start()
        
        self._running = True
        logger.info("信号监控已启动")
    
    def stop(self) -> None:
        """停止信号监控"""
        self._running = False
        self._data_feed.stop()
        logger.info("信号监控已停止")
    
    def _on_quote(self, quote: RealtimeQuote) -> None:
        """处理实时行情"""
        # 更新历史缓存
        if quote.symbol not in self._quote_history:
            self._quote_history[quote.symbol] = []
        
        history = self._quote_history[quote.symbol]
        history.append(quote)
        
        # 限制历史大小
        if len(history) > self._history_max_size:
            self._quote_history[quote.symbol] = history[-self._history_max_size:]
        
        # 检查所有规则
        for rule in self._rules:
            try:
                signal = rule.check(quote, history)
                if signal:
                    self._process_signal(signal)
            except Exception as e:
                logger.error(f"规则 {rule.name} 检查失败: {e}")
    
    def _process_signal(self, signal: TradingSignal) -> None:
        """处理生成的信号"""
        # 检查冷却时间（防重复）
        key = f"{signal.symbol}_{signal.signal_type.value}"
        last = self._last_signals.get(key)
        
        if last:
            last_type, last_time = last
            if datetime.now() - last_time < self._signal_cooldown:
                logger.debug(f"信号 {key} 在冷却期内，跳过")
                return
        
        # 记录信号
        self._last_signals[key] = (signal.signal_type, datetime.now())
        self._signal_history.append(signal)
        
        # 限制历史大小
        if len(self._signal_history) > self._signal_max_size:
            self._signal_history = self._signal_history[-self._signal_max_size:]
        
        # 触发回调
        for callback in self._signal_callbacks:
            try:
                callback(signal)
            except Exception as e:
                logger.error(f"信号回调执行失败: {e}")
        
        logger.info(f"产生信号: {signal}")
    
    @property
    def is_running(self) -> bool:
        """是否正在运行"""
        return self._running
    
    @property
    def monitored_symbols(self) -> List[str]:
        """获取监控中的股票列表"""
        return self._data_feed.subscribed_symbols
    
    @property
    def rules(self) -> List[SignalRule]:
        """获取信号规则列表"""
        return self._rules.copy()


# ==================== 预设策略 ====================

def create_momentum_engine(symbols: List[str]) -> SignalEngine:
    """
    创建动量策略信号引擎
    
    监控价格突破和成交量放大的股票。
    """
    engine = SignalEngine(refresh_interval=5.0)
    engine.add_symbols(symbols)
    engine.add_rule(PriceBreakoutRule(breakout_pct=3.0))
    engine.add_rule(VolumeBreakoutRule(volume_multiple=2.0))
    return engine


def create_mean_reversion_engine(symbols: List[str]) -> SignalEngine:
    """
    创建均值回归策略信号引擎
    
    监控RSI超买超卖区域的股票。
    """
    engine = SignalEngine(refresh_interval=5.0)
    engine.add_symbols(symbols)
    engine.add_rule(RSIRule(overbought=75, oversold=25))
    return engine


def create_trend_following_engine(symbols: List[str]) -> SignalEngine:
    """
    创建趋势跟踪策略信号引擎
    
    监控均线交叉信号。
    """
    engine = SignalEngine(refresh_interval=10.0)
    engine.add_symbols(symbols)
    engine.add_rule(MACrossoverRule(fast_period=5, slow_period=20))
    return engine
