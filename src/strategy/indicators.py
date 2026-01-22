# -*- coding: utf-8 -*-
"""
技术指标库

提供常用的技术分析指标计算函数。

所有函数都支持:
- List[float] 输入
- numpy.ndarray 输入
- pandas.Series 输入

Author: QuantTrader Team
Date: 2026-01-21
"""

from typing import List, Union, Tuple, Optional
from dataclasses import dataclass
import numpy as np

# 类型别名
ArrayLike = Union[List[float], np.ndarray]


def _to_array(data: ArrayLike) -> np.ndarray:
    """将输入转换为numpy数组"""
    if isinstance(data, np.ndarray):
        return data.astype(float)
    return np.array(data, dtype=float)


# ==================== 移动平均线 ====================

def sma(data: ArrayLike, period: int) -> np.ndarray:
    """
    简单移动平均线 (Simple Moving Average)
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        SMA序列（前period-1个值为nan）
    
    Example:
        >>> sma([1, 2, 3, 4, 5], 3)
        array([nan, nan, 2., 3., 4.])
    """
    arr = _to_array(data)
    result = np.full(len(arr), np.nan)
    
    if len(arr) < period:
        return result
    
    # 使用cumsum优化计算
    cumsum = np.cumsum(arr)
    result[period-1:] = (cumsum[period-1:] - np.concatenate([[0], cumsum[:-period]])) / period
    
    return result


def ema(data: ArrayLike, period: int) -> np.ndarray:
    """
    指数移动平均线 (Exponential Moving Average)
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        EMA序列
        
    Example:
        >>> ema([1, 2, 3, 4, 5], 3)
    """
    arr = _to_array(data)
    result = np.full(len(arr), np.nan)
    
    if len(arr) < period:
        return result
    
    alpha = 2 / (period + 1)
    
    # 第一个值使用SMA
    result[period-1] = np.mean(arr[:period])
    
    # 递归计算EMA
    for i in range(period, len(arr)):
        result[i] = alpha * arr[i] + (1 - alpha) * result[i-1]
    
    return result


def wma(data: ArrayLike, period: int) -> np.ndarray:
    """
    加权移动平均线 (Weighted Moving Average)
    
    权重随时间线性增加，最新数据权重最大。
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        WMA序列
    """
    arr = _to_array(data)
    result = np.full(len(arr), np.nan)
    
    if len(arr) < period:
        return result
    
    weights = np.arange(1, period + 1)
    weight_sum = weights.sum()
    
    for i in range(period - 1, len(arr)):
        result[i] = np.sum(arr[i-period+1:i+1] * weights) / weight_sum
    
    return result


def dema(data: ArrayLike, period: int) -> np.ndarray:
    """
    双指数移动平均线 (Double Exponential Moving Average)
    
    DEMA = 2 * EMA - EMA(EMA)
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        DEMA序列
    """
    ema1 = ema(data, period)
    ema2 = ema(ema1, period)
    return 2 * ema1 - ema2


def tema(data: ArrayLike, period: int) -> np.ndarray:
    """
    三重指数移动平均线 (Triple Exponential Moving Average)
    
    TEMA = 3 * EMA - 3 * EMA(EMA) + EMA(EMA(EMA))
    
    Args:
        data: 价格序列
        period: 周期
        
    Returns:
        TEMA序列
    """
    ema1 = ema(data, period)
    ema2 = ema(ema1, period)
    ema3 = ema(ema2, period)
    return 3 * ema1 - 3 * ema2 + ema3


# ==================== 趋势指标 ====================

def macd(
    data: ArrayLike,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    MACD指标 (Moving Average Convergence Divergence)
    
    Args:
        data: 价格序列
        fast_period: 快线周期（默认12）
        slow_period: 慢线周期（默认26）
        signal_period: 信号线周期（默认9）
        
    Returns:
        (dif, dea, macd_hist)
        - dif: 快线减慢线
        - dea: dif的EMA（信号线）
        - macd_hist: 柱状图 (dif - dea) * 2
    """
    fast_ema = ema(data, fast_period)
    slow_ema = ema(data, slow_period)
    
    dif = fast_ema - slow_ema
    dea = ema(dif, signal_period)
    macd_hist = (dif - dea) * 2
    
    return dif, dea, macd_hist


def adx(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    period: int = 14
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    ADX指标 (Average Directional Index)
    
    衡量趋势强度的指标。
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        period: 周期（默认14）
        
    Returns:
        (adx, plus_di, minus_di)
        - adx: 平均趋向指数
        - plus_di: +DI
        - minus_di: -DI
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    n = len(c)
    
    # True Range
    tr = np.zeros(n)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(
            h[i] - l[i],
            abs(h[i] - c[i-1]),
            abs(l[i] - c[i-1])
        )
    
    # +DM, -DM
    plus_dm = np.zeros(n)
    minus_dm = np.zeros(n)
    
    for i in range(1, n):
        up_move = h[i] - h[i-1]
        down_move = l[i-1] - l[i]
        
        if up_move > down_move and up_move > 0:
            plus_dm[i] = up_move
        if down_move > up_move and down_move > 0:
            minus_dm[i] = down_move
    
    # 平滑
    atr = ema(tr, period)
    plus_di = 100 * ema(plus_dm, period) / atr
    minus_di = 100 * ema(minus_dm, period) / atr
    
    # DX
    dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10)
    
    # ADX
    adx_result = ema(dx, period)
    
    return adx_result, plus_di, minus_di


# ==================== 震荡指标 ====================

def rsi(data: ArrayLike, period: int = 14) -> np.ndarray:
    """
    RSI指标 (Relative Strength Index)
    
    Args:
        data: 价格序列
        period: 周期（默认14）
        
    Returns:
        RSI序列（0-100）
    """
    arr = _to_array(data)
    n = len(arr)
    result = np.full(n, np.nan)
    
    if n < period + 1:
        return result
    
    # 计算涨跌幅
    delta = np.diff(arr)
    gains = np.where(delta > 0, delta, 0)
    losses = np.where(delta < 0, -delta, 0)
    
    # 初始平均
    avg_gain = np.mean(gains[:period])
    avg_loss = np.mean(losses[:period])
    
    if avg_loss == 0:
        result[period] = 100
    else:
        rs = avg_gain / avg_loss
        result[period] = 100 - (100 / (1 + rs))
    
    # 递归计算
    for i in range(period, n - 1):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        
        if avg_loss == 0:
            result[i + 1] = 100
        else:
            rs = avg_gain / avg_loss
            result[i + 1] = 100 - (100 / (1 + rs))
    
    return result


def stoch(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    k_period: int = 14,
    d_period: int = 3
) -> Tuple[np.ndarray, np.ndarray]:
    """
    随机指标 (Stochastic Oscillator)
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        k_period: K值周期（默认14）
        d_period: D值周期（默认3）
        
    Returns:
        (k, d)
        - k: %K值（快线）
        - d: %D值（慢线，K的SMA）
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    n = len(c)
    
    k = np.full(n, np.nan)
    
    for i in range(k_period - 1, n):
        highest = np.max(h[i-k_period+1:i+1])
        lowest = np.min(l[i-k_period+1:i+1])
        
        if highest == lowest:
            k[i] = 50
        else:
            k[i] = 100 * (c[i] - lowest) / (highest - lowest)
    
    d = sma(k, d_period)
    
    return k, d


def cci(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    period: int = 20
) -> np.ndarray:
    """
    CCI指标 (Commodity Channel Index)
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        period: 周期（默认20）
        
    Returns:
        CCI序列
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    
    # 典型价格
    tp = (h + l + c) / 3
    
    # TP的SMA
    tp_sma = sma(tp, period)
    
    # 平均绝对偏差
    n = len(tp)
    mad = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        mad[i] = np.mean(np.abs(tp[i-period+1:i+1] - tp_sma[i]))
    
    # CCI
    cci_result = (tp - tp_sma) / (0.015 * mad + 1e-10)
    
    return cci_result


def williams_r(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    period: int = 14
) -> np.ndarray:
    """
    威廉指标 (Williams %R)
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        period: 周期（默认14）
        
    Returns:
        Williams %R序列（-100 到 0）
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    n = len(c)
    
    result = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        highest = np.max(h[i-period+1:i+1])
        lowest = np.min(l[i-period+1:i+1])
        
        if highest == lowest:
            result[i] = -50
        else:
            result[i] = -100 * (highest - c[i]) / (highest - lowest)
    
    return result


# ==================== 波动率指标 ====================

def atr(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    period: int = 14
) -> np.ndarray:
    """
    ATR指标 (Average True Range)
    
    衡量价格波动率的指标。
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        period: 周期（默认14）
        
    Returns:
        ATR序列
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    n = len(c)
    
    # True Range
    tr = np.zeros(n)
    tr[0] = h[0] - l[0]
    
    for i in range(1, n):
        tr[i] = max(
            h[i] - l[i],
            abs(h[i] - c[i-1]),
            abs(l[i] - c[i-1])
        )
    
    return ema(tr, period)


def bollinger_bands(
    data: ArrayLike,
    period: int = 20,
    num_std: float = 2.0
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    布林带 (Bollinger Bands)
    
    Args:
        data: 价格序列
        period: 周期（默认20）
        num_std: 标准差倍数（默认2）
        
    Returns:
        (upper, middle, lower)
        - upper: 上轨
        - middle: 中轨（SMA）
        - lower: 下轨
    """
    arr = _to_array(data)
    n = len(arr)
    
    middle = sma(arr, period)
    
    # 计算标准差
    std = np.full(n, np.nan)
    for i in range(period - 1, n):
        std[i] = np.std(arr[i-period+1:i+1], ddof=0)
    
    upper = middle + num_std * std
    lower = middle - num_std * std
    
    return upper, middle, lower


def keltner_channel(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    ema_period: int = 20,
    atr_period: int = 10,
    atr_mult: float = 2.0
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    肯特纳通道 (Keltner Channel)
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        ema_period: EMA周期（默认20）
        atr_period: ATR周期（默认10）
        atr_mult: ATR倍数（默认2）
        
    Returns:
        (upper, middle, lower)
    """
    c = _to_array(close)
    
    middle = ema(c, ema_period)
    atr_value = atr(high, low, close, atr_period)
    
    upper = middle + atr_mult * atr_value
    lower = middle - atr_mult * atr_value
    
    return upper, middle, lower


# ==================== 成交量指标 ====================

def obv(close: ArrayLike, volume: ArrayLike) -> np.ndarray:
    """
    OBV指标 (On Balance Volume)
    
    能量潮指标，通过成交量变化判断趋势。
    
    Args:
        close: 收盘价序列
        volume: 成交量序列
        
    Returns:
        OBV序列
    """
    c = _to_array(close)
    v = _to_array(volume)
    n = len(c)
    
    result = np.zeros(n)
    result[0] = v[0]
    
    for i in range(1, n):
        if c[i] > c[i-1]:
            result[i] = result[i-1] + v[i]
        elif c[i] < c[i-1]:
            result[i] = result[i-1] - v[i]
        else:
            result[i] = result[i-1]
    
    return result


def vwap(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    volume: ArrayLike
) -> np.ndarray:
    """
    VWAP (Volume Weighted Average Price)
    
    成交量加权平均价格。
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        volume: 成交量序列
        
    Returns:
        VWAP序列
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    v = _to_array(volume)
    
    # 典型价格
    tp = (h + l + c) / 3
    
    # 累计
    cum_tp_vol = np.cumsum(tp * v)
    cum_vol = np.cumsum(v)
    
    return cum_tp_vol / (cum_vol + 1e-10)


def mfi(
    high: ArrayLike,
    low: ArrayLike,
    close: ArrayLike,
    volume: ArrayLike,
    period: int = 14
) -> np.ndarray:
    """
    MFI指标 (Money Flow Index)
    
    资金流量指标，类似于考虑成交量的RSI。
    
    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        volume: 成交量序列
        period: 周期（默认14）
        
    Returns:
        MFI序列（0-100）
    """
    h = _to_array(high)
    l = _to_array(low)
    c = _to_array(close)
    v = _to_array(volume)
    n = len(c)
    
    result = np.full(n, np.nan)
    
    # 典型价格
    tp = (h + l + c) / 3
    
    # 资金流量
    mf = tp * v
    
    # 正负资金流
    pos_mf = np.zeros(n)
    neg_mf = np.zeros(n)
    
    for i in range(1, n):
        if tp[i] > tp[i-1]:
            pos_mf[i] = mf[i]
        elif tp[i] < tp[i-1]:
            neg_mf[i] = mf[i]
    
    # 计算MFI
    for i in range(period, n):
        pos_sum = np.sum(pos_mf[i-period+1:i+1])
        neg_sum = np.sum(neg_mf[i-period+1:i+1])
        
        if neg_sum == 0:
            result[i] = 100
        else:
            mf_ratio = pos_sum / neg_sum
            result[i] = 100 - (100 / (1 + mf_ratio))
    
    return result


# ==================== 辅助函数 ====================

def crossover(series1: ArrayLike, series2: ArrayLike) -> np.ndarray:
    """
    检测金叉（series1上穿series2）
    
    Args:
        series1: 序列1
        series2: 序列2
        
    Returns:
        布尔数组，True表示发生金叉
    """
    s1 = _to_array(series1)
    s2 = _to_array(series2)
    
    # 当前s1 > s2 且 前一刻 s1 <= s2
    cross = np.zeros(len(s1), dtype=bool)
    cross[1:] = (s1[1:] > s2[1:]) & (s1[:-1] <= s2[:-1])
    
    return cross


def crossunder(series1: ArrayLike, series2: ArrayLike) -> np.ndarray:
    """
    检测死叉（series1下穿series2）
    
    Args:
        series1: 序列1
        series2: 序列2
        
    Returns:
        布尔数组，True表示发生死叉
    """
    s1 = _to_array(series1)
    s2 = _to_array(series2)
    
    # 当前s1 < s2 且 前一刻 s1 >= s2
    cross = np.zeros(len(s1), dtype=bool)
    cross[1:] = (s1[1:] < s2[1:]) & (s1[:-1] >= s2[:-1])
    
    return cross


def highest(data: ArrayLike, period: int) -> np.ndarray:
    """
    周期内最高值
    
    Args:
        data: 数据序列
        period: 周期
        
    Returns:
        滚动最高值序列
    """
    arr = _to_array(data)
    n = len(arr)
    result = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        result[i] = np.max(arr[i-period+1:i+1])
    
    return result


def lowest(data: ArrayLike, period: int) -> np.ndarray:
    """
    周期内最低值
    
    Args:
        data: 数据序列
        period: 周期
        
    Returns:
        滚动最低值序列
    """
    arr = _to_array(data)
    n = len(arr)
    result = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        result[i] = np.min(arr[i-period+1:i+1])
    
    return result


def returns(data: ArrayLike, period: int = 1) -> np.ndarray:
    """
    计算收益率
    
    Args:
        data: 价格序列
        period: 周期（默认1，即日收益率）
        
    Returns:
        收益率序列
    """
    arr = _to_array(data)
    n = len(arr)
    result = np.full(n, np.nan)
    
    result[period:] = (arr[period:] - arr[:-period]) / arr[:-period]
    
    return result


def std(data: ArrayLike, period: int) -> np.ndarray:
    """
    滚动标准差
    
    Args:
        data: 数据序列
        period: 周期
        
    Returns:
        滚动标准差序列
    """
    arr = _to_array(data)
    n = len(arr)
    result = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        result[i] = np.std(arr[i-period+1:i+1], ddof=1)
    
    return result


# ==================== 数据类 ====================

@dataclass
class IndicatorResult:
    """指标计算结果"""
    name: str
    values: np.ndarray
    params: dict
    
    def last(self) -> float:
        """获取最新值"""
        return self.values[-1] if len(self.values) > 0 else np.nan
    
    def __getitem__(self, index: int) -> float:
        return self.values[index]
    
    def __len__(self) -> int:
        return len(self.values)
