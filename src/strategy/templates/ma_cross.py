# -*- coding: utf-8 -*-
"""
双均线交叉策略 (Moving Average Crossover Strategy)

经典的趋势跟踪策略，基于快慢两条均线的交叉产生交易信号：
- 金叉（快线上穿慢线）：买入信号
- 死叉（快线下穿慢线）：卖出信号

策略参数:
- fast_period: 快线周期（默认5）
- slow_period: 慢线周期（默认20）
- trade_volume: 交易手数（默认100）

使用示例:
```python
strategy_engine.add_strategy(
    strategy_class=MACrossStrategy,
    name="ma_cross_600000",
    symbols=["600000.SH"],
    settings={
        "fast_period": 5,
        "slow_period": 20,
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
from ..indicators import sma, ema, crossover, crossunder
from ...core.constants import Exchange


class MACrossStrategy(StrategyBase):
    """
    双均线交叉策略
    
    基于快慢均线的交叉产生交易信号的趋势跟踪策略。
    
    Attributes:
        fast_period: 快线周期
        slow_period: 慢线周期
        trade_volume: 每次交易数量
        use_ema: 是否使用EMA（默认使用SMA）
    """
    
    # 策略作者
    author = "QuantTrader"
    
    # 策略参数列表（可通过settings配置）
    parameters = [
        "fast_period",
        "slow_period",
        "trade_volume",
        "use_ema",
    ]
    
    # 策略变量列表（需要保存的状态）
    variables = [
        "fast_ma",
        "slow_ma",
        "pos",
        "signal_count",
    ]
    
    # 默认参数值
    fast_period: int = 5
    slow_period: int = 20
    trade_volume: int = 100
    use_ema: bool = False
    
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
        self.fast_ma: float = 0.0
        self.slow_ma: float = 0.0
        
        # 当前持仓
        self.pos: int = 0
        
        # 信号计数
        self.signal_count: int = 0
        
        # 价格缓存（用于计算均线）
        self._close_array: Dict[str, List[float]] = {s: [] for s in symbols}
        
        # 最小数据要求
        self._min_bars = max(self.fast_period, self.slow_period) + 1
    
    def on_init(self) -> None:
        """
        策略初始化
        
        加载历史数据，预计算指标值。
        """
        self.log(f"策略初始化: fast={self.fast_period}, slow={self.slow_period}")
        self.log(f"使用{'EMA' if self.use_ema else 'SMA'}均线")
    
    def on_start(self) -> None:
        """策略启动"""
        self.log("策略启动，开始接收行情")
    
    def on_bar(self, bar: BarData) -> None:
        """
        K线数据回调
        
        核心交易逻辑：
        1. 更新价格缓存
        2. 计算快慢均线
        3. 检测交叉信号
        4. 执行买卖操作
        
        Args:
            bar: K线数据
        """
        symbol = f"{bar.symbol}.{bar.exchange.value}"
        
        # 更新价格缓存
        if symbol not in self._close_array:
            self._close_array[symbol] = []
        
        self._close_array[symbol].append(bar.close)
        
        # 保持缓存大小
        max_size = self.slow_period * 2
        if len(self._close_array[symbol]) > max_size:
            self._close_array[symbol] = self._close_array[symbol][-max_size:]
        
        # 检查数据是否足够
        close_array = self._close_array[symbol]
        if len(close_array) < self._min_bars:
            self.log(f"数据不足，当前{len(close_array)}条，需要{self._min_bars}条")
            return
        
        # 转换为numpy数组
        closes = np.array(close_array)
        
        # 计算均线
        if self.use_ema:
            fast_ma_array = ema(closes, self.fast_period)
            slow_ma_array = ema(closes, self.slow_period)
        else:
            fast_ma_array = sma(closes, self.fast_period)
            slow_ma_array = sma(closes, self.slow_period)
        
        # 获取当前和前一个值
        self.fast_ma = fast_ma_array[-1]
        self.slow_ma = slow_ma_array[-1]
        
        fast_ma_prev = fast_ma_array[-2]
        slow_ma_prev = slow_ma_array[-2]
        
        # 获取当前持仓
        self.pos = self.get_pos(symbol)
        
        # 检测交叉信号
        is_golden_cross = (
            self.fast_ma > self.slow_ma and 
            fast_ma_prev <= slow_ma_prev
        )
        
        is_death_cross = (
            self.fast_ma < self.slow_ma and 
            fast_ma_prev >= slow_ma_prev
        )
        
        # 交易逻辑
        if is_golden_cross:
            # 金叉：买入信号
            self.signal_count += 1
            self.log(f"金叉信号 #{self.signal_count}: 快线={self.fast_ma:.2f}, 慢线={self.slow_ma:.2f}")
            
            if self.pos == 0:
                # 无持仓，开多
                self.buy(
                    symbol=bar.symbol,
                    price=bar.close,
                    volume=self.trade_volume,
                    exchange=bar.exchange,
                    comment="金叉开多"
                )
                self.log(f"开多: {bar.symbol} {self.trade_volume}股 @ {bar.close}")
            
            elif self.pos < 0:
                # 持有空仓，先平空再开多
                self.cover(
                    symbol=bar.symbol,
                    price=bar.close,
                    volume=abs(self.pos),
                    exchange=bar.exchange,
                    comment="金叉平空"
                )
                self.buy(
                    symbol=bar.symbol,
                    price=bar.close,
                    volume=self.trade_volume,
                    exchange=bar.exchange,
                    comment="金叉开多"
                )
                self.log(f"反手做多: {bar.symbol} @ {bar.close}")
        
        elif is_death_cross:
            # 死叉：卖出信号
            self.signal_count += 1
            self.log(f"死叉信号 #{self.signal_count}: 快线={self.fast_ma:.2f}, 慢线={self.slow_ma:.2f}")
            
            if self.pos > 0:
                # 持有多仓，平多
                self.sell(
                    symbol=bar.symbol,
                    price=bar.close,
                    volume=self.pos,
                    exchange=bar.exchange,
                    comment="死叉平多"
                )
                self.log(f"平多: {bar.symbol} {self.pos}股 @ {bar.close}")
            
            # 如果需要做空（期货/融券）
            # elif self.pos == 0:
            #     self.short(...)
    
    def on_stop(self) -> None:
        """策略停止"""
        self.log(f"策略停止，共产生{self.signal_count}个信号")
    
    def get_indicator_values(self) -> Dict[str, float]:
        """
        获取当前指标值
        
        Returns:
            指标值字典
        """
        return {
            "fast_ma": self.fast_ma,
            "slow_ma": self.slow_ma,
            "position": self.pos,
            "signals": self.signal_count,
        }
