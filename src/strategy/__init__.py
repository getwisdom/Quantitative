# -*- coding: utf-8 -*-
"""
策略模块

提供策略开发和运行的完整框架。

包含:
- base: 策略基类和数据结构
- engine: 策略引擎
- indicators: 技术指标库
- templates: 策略模板示例

使用示例:
```python
from src.strategy import (
    StrategyEngine,
    StrategyBase,
    MACrossStrategy,
    sma, ema, macd, rsi,
)

# 创建策略引擎
strategy_engine = StrategyEngine(event_engine)

# 添加策略
strategy_engine.add_strategy(
    strategy_class=MACrossStrategy,
    name="my_strategy",
    symbols=["600000.SH"],
    settings={"fast_period": 5, "slow_period": 20}
)

# 初始化并启动
strategy_engine.init_strategy("my_strategy")
strategy_engine.start_strategy("my_strategy")
```
"""

# 策略基类和数据结构
from .base import (
    StrategyBase,
    StrategyStatus,
    Signal,
    Position,
    OrderData,
    TradeData,
)

# 策略引擎
from .engine import StrategyEngine

# 技术指标
from .indicators import (
    # 移动平均线
    sma,
    ema,
    wma,
    dema,
    tema,
    # 趋势指标
    macd,
    adx,
    # 震荡指标
    rsi,
    stoch,
    cci,
    williams_r,
    # 波动率指标
    atr,
    bollinger_bands,
    keltner_channel,
    # 成交量指标
    obv,
    vwap,
    mfi,
    # 辅助函数
    crossover,
    crossunder,
    highest,
    lowest,
    returns,
    std,
    # 结果类
    IndicatorResult,
)

# 策略模板
from .templates import (
    MACrossStrategy,
    MomentumStrategy,
)

# 别名，方便使用
Strategy = StrategyBase

__all__ = [
    # 策略引擎
    "StrategyEngine",
    # 策略基类
    "Strategy",
    "StrategyBase",
    "StrategyStatus",
    # 数据结构
    "Signal",
    "Position",
    "OrderData",
    "TradeData",
    # 策略模板
    "MACrossStrategy",
    "MomentumStrategy",
    # 移动平均线指标
    "sma",
    "ema",
    "wma",
    "dema",
    "tema",
    # 趋势指标
    "macd",
    "adx",
    # 震荡指标
    "rsi",
    "stoch",
    "cci",
    "williams_r",
    # 波动率指标
    "atr",
    "bollinger_bands",
    "keltner_channel",
    # 成交量指标
    "obv",
    "vwap",
    "mfi",
    # 辅助函数
    "crossover",
    "crossunder",
    "highest",
    "lowest",
    "returns",
    "std",
    "IndicatorResult",
]
