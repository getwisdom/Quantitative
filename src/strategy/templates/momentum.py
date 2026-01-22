# -*- coding: utf-8 -*-
"""
动量策略 (Momentum Strategy)

基于价格动量的趋势跟踪策略。

核心思想：
- 计算N日收益率作为动量指标
- 动量为正且突破阈值：买入
- 动量为负且跌破阈值：卖出

策略参数:
- momentum_period: 动量周期（默认20）
- entry_threshold: 入场阈值（默认0.05，即5%）
- exit_threshold: 出场阈值（默认-0.02，即-2%）
- trade_volume: 交易手数（默认100）

使用示例:
```python
strategy_engine.add_strategy(
    strategy_class=MomentumStrategy,
    name="momentum_600519",
    symbols=["600519.SH"],
    settings={
        "momentum_period": 20,
        "entry_threshold": 0.05,
        "trade_volume": 100
    }
)
```

Author: QuantTrader Team
Date: 2026-01-21
"""

from typing import List, Optional, Dict, Any
import numpy as np

from ..base import StrategyBase, BarData
from ..indicators import returns, rsi, sma
from ...core.constants import Exchange


class MomentumStrategy(StrategyBase):
    """
    动量策略
    
    基于价格动量和RSI的组合策略。
    
    入场条件:
    - N日收益率 > entry_threshold
    - RSI未超买（< 80）
    
    出场条件:
    - N日收益率 < exit_threshold
    - 或 RSI超买（> 80）后回落
    
    Attributes:
        momentum_period: 动量周期
        entry_threshold: 入场阈值
        exit_threshold: 出场阈值
        rsi_period: RSI周期
        rsi_overbought: RSI超买阈值
        rsi_oversold: RSI超卖阈值
    """
    
    # 策略作者
    author = "QuantTrader"
    
    # 策略参数
    parameters = [
        "momentum_period",
        "entry_threshold",
        "exit_threshold",
        "rsi_period",
        "rsi_overbought",
        "rsi_oversold",
        "trade_volume",
    ]
    
    # 策略变量
    variables = [
        "momentum",
        "rsi_value",
        "pos",
        "entry_price",
        "signal_count",
    ]
    
    # 默认参数
    momentum_period: int = 20
    entry_threshold: float = 0.05      # 5%
    exit_threshold: float = -0.02      # -2%
    rsi_period: int = 14
    rsi_overbought: float = 80.0
    rsi_oversold: float = 20.0
    trade_volume: int = 100
    
    def __init__(
        self,
        strategy_engine: Any,
        name: str,
        symbols: List[str],
        settings: Optional[Dict[str, Any]] = None
    ):
        """初始化策略"""
        super().__init__(strategy_engine, name, symbols, settings)
        
        # 当前指标值
        self.momentum: float = 0.0
        self.rsi_value: float = 50.0
        
        # 持仓状态
        self.pos: int = 0
        self.entry_price: float = 0.0
        
        # 信号计数
        self.signal_count: int = 0
        
        # 价格缓存
        self._close_array: Dict[str, List[float]] = {s: [] for s in symbols}
        
        # 最小数据要求
        self._min_bars = max(self.momentum_period, self.rsi_period) + 5
        
        # RSI前值（用于检测回落）
        self._prev_rsi: float = 50.0
        self._was_overbought: bool = False
    
    def on_init(self) -> None:
        """策略初始化"""
        self.log(f"策略初始化")
        self.log(f"动量周期: {self.momentum_period}, 入场阈值: {self.entry_threshold:.1%}")
        self.log(f"RSI周期: {self.rsi_period}, 超买: {self.rsi_overbought}, 超卖: {self.rsi_oversold}")
    
    def on_start(self) -> None:
        """策略启动"""
        self.log("策略启动，开始接收行情")
    
    def on_bar(self, bar: BarData) -> None:
        """
        K线数据回调
        
        Args:
            bar: K线数据
        """
        symbol = f"{bar.symbol}.{bar.exchange.value}"
        
        # 更新价格缓存
        if symbol not in self._close_array:
            self._close_array[symbol] = []
        
        self._close_array[symbol].append(bar.close)
        
        # 保持缓存大小
        max_size = max(self.momentum_period, self.rsi_period) * 3
        if len(self._close_array[symbol]) > max_size:
            self._close_array[symbol] = self._close_array[symbol][-max_size:]
        
        # 检查数据是否足够
        close_array = self._close_array[symbol]
        if len(close_array) < self._min_bars:
            return
        
        # 计算指标
        closes = np.array(close_array)
        
        # 动量：N日收益率
        momentum_array = returns(closes, self.momentum_period)
        self.momentum = momentum_array[-1]
        
        # RSI
        rsi_array = rsi(closes, self.rsi_period)
        self._prev_rsi = self.rsi_value
        self.rsi_value = rsi_array[-1]
        
        # 检测RSI超买后回落
        if self._prev_rsi >= self.rsi_overbought:
            self._was_overbought = True
        
        rsi_pullback = (
            self._was_overbought and 
            self.rsi_value < self.rsi_overbought - 5
        )
        
        if rsi_pullback:
            self._was_overbought = False
        
        # 获取持仓
        self.pos = self.get_pos(symbol)
        
        # 入场逻辑
        if self.pos == 0:
            # 无持仓，检查入场条件
            entry_signal = (
                self.momentum > self.entry_threshold and
                self.rsi_value < self.rsi_overbought and
                self.rsi_value > self.rsi_oversold
            )
            
            if entry_signal:
                self.signal_count += 1
                self.log(
                    f"入场信号 #{self.signal_count}: "
                    f"动量={self.momentum:.2%}, RSI={self.rsi_value:.1f}"
                )
                
                self.buy(
                    symbol=bar.symbol,
                    price=bar.close,
                    volume=self.trade_volume,
                    exchange=bar.exchange,
                    comment=f"动量入场 mom={self.momentum:.2%}"
                )
                self.entry_price = bar.close
                self.log(f"开多: {bar.symbol} {self.trade_volume}股 @ {bar.close}")
        
        # 出场逻辑
        elif self.pos > 0:
            # 持有多仓，检查出场条件
            exit_signal = (
                self.momentum < self.exit_threshold or  # 动量转负
                rsi_pullback or                          # RSI超买回落
                self.rsi_value < self.rsi_oversold       # RSI超卖（极端情况）
            )
            
            # 止损检查
            pnl_pct = (bar.close - self.entry_price) / self.entry_price
            stop_loss = pnl_pct < -0.05  # 5%止损
            
            if exit_signal or stop_loss:
                exit_reason = "止损" if stop_loss else "动量出场"
                self.signal_count += 1
                self.log(
                    f"出场信号 #{self.signal_count}: {exit_reason}, "
                    f"动量={self.momentum:.2%}, RSI={self.rsi_value:.1f}"
                )
                
                self.sell(
                    symbol=bar.symbol,
                    price=bar.close,
                    volume=self.pos,
                    exchange=bar.exchange,
                    comment=exit_reason
                )
                
                pnl = (bar.close - self.entry_price) * self.pos
                self.log(f"平多: {bar.symbol} @ {bar.close}, 盈亏: {pnl:.2f}")
                self.entry_price = 0.0
    
    def on_stop(self) -> None:
        """策略停止"""
        self.log(f"策略停止，共产生{self.signal_count}个信号")
    
    def get_indicator_values(self) -> Dict[str, Any]:
        """获取当前指标值"""
        return {
            "momentum": self.momentum,
            "rsi": self.rsi_value,
            "position": self.pos,
            "entry_price": self.entry_price,
            "signals": self.signal_count,
        }
