"""
WR (Williams %R) 和 CCI (Commodity Channel Index) 技术指标

包含:
- WR: 威廉指标 (Williams %R)
- CCI: 商品通道指数 (Commodity Channel Index)
- WR_CCI_Strategy: 基于WR/CCI的组合策略

威廉指标(WR):
- 用于衡量市场超买超卖状态
- 范围: -100 到 0
- 超买区: -20 以上
- 超卖区: -80 以下

商品通道指数(CCI):
- 用于判断价格偏离程度
- 无固定范围，但通常在 ±200 之间波动
- 超买区: +100 以上
- 超卖区: -100 以下
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from enum import Enum
import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class WRSignal(Enum):
    """WR信号类型"""
    OVERBOUGHT = "overbought"       # 超买
    OVERSOLD = "oversold"           # 超卖
    NEUTRAL = "neutral"             # 中性
    BULLISH_CROSS = "bullish_cross" # 从超卖区上穿
    BEARISH_CROSS = "bearish_cross" # 从超买区下穿


class CCISignal(Enum):
    """CCI信号类型"""
    STRONG_OVERBOUGHT = "strong_overbought"   # 强超买 (>200)
    OVERBOUGHT = "overbought"                 # 超买 (>100)
    OVERSOLD = "oversold"                     # 超卖 (<-100)
    STRONG_OVERSOLD = "strong_oversold"       # 强超卖 (<-200)
    NEUTRAL = "neutral"                       # 中性
    BULLISH_CROSS = "bullish_cross"           # 上穿0轴
    BEARISH_CROSS = "bearish_cross"           # 下穿0轴


@dataclass
class WRResult:
    """WR计算结果"""
    wr: float                       # WR值
    signal: WRSignal                # 信号类型
    is_overbought: bool             # 是否超买
    is_oversold: bool               # 是否超卖
    timestamp: Optional[str] = None # 时间戳


@dataclass
class CCIResult:
    """CCI计算结果"""
    cci: float                      # CCI值
    signal: CCISignal               # 信号类型
    typical_price: float            # 典型价格
    mean_deviation: float           # 平均偏差
    is_overbought: bool             # 是否超买
    is_oversold: bool               # 是否超卖
    timestamp: Optional[str] = None # 时间戳


class WilliamsR:
    """
    威廉指标 (Williams %R)
    
    计算公式:
    WR = (HH - Close) / (HH - LL) * (-100)
    
    其中:
    - HH: N周期内最高价
    - LL: N周期内最低价
    - Close: 当前收盘价
    
    使用方法:
    - WR > -20: 超买，考虑卖出
    - WR < -80: 超卖，考虑买入
    - 从超卖区回升: 买入信号
    - 从超买区回落: 卖出信号
    """
    
    def __init__(
        self,
        period: int = 14,
        overbought_level: float = -20,
        oversold_level: float = -80,
    ):
        """
        初始化WR指标
        
        Args:
            period: 计算周期，默认14
            overbought_level: 超买阈值，默认-20
            oversold_level: 超卖阈值，默认-80
        """
        self.period = period
        self.overbought_level = overbought_level
        self.oversold_level = oversold_level
        
        # 历史数据缓存
        self._high_buffer: List[float] = []
        self._low_buffer: List[float] = []
        self._close_buffer: List[float] = []
        self._wr_buffer: List[float] = []
    
    def reset(self):
        """重置指标"""
        self._high_buffer.clear()
        self._low_buffer.clear()
        self._close_buffer.clear()
        self._wr_buffer.clear()
    
    def update(
        self,
        high: float,
        low: float,
        close: float,
        timestamp: str = None,
    ) -> Optional[WRResult]:
        """
        更新指标（流式计算）
        
        Args:
            high: 最高价
            low: 最低价
            close: 收盘价
            timestamp: 时间戳
            
        Returns:
            WRResult 或 None（数据不足时）
        """
        self._high_buffer.append(high)
        self._low_buffer.append(low)
        self._close_buffer.append(close)
        
        # 保持缓冲区大小
        if len(self._high_buffer) > self.period + 10:
            self._high_buffer = self._high_buffer[-self.period - 10:]
            self._low_buffer = self._low_buffer[-self.period - 10:]
            self._close_buffer = self._close_buffer[-self.period - 10:]
        
        # 数据不足
        if len(self._high_buffer) < self.period:
            return None
        
        # 计算WR
        hh = max(self._high_buffer[-self.period:])
        ll = min(self._low_buffer[-self.period:])
        
        if hh == ll:
            wr = -50.0  # 避免除零，取中间值
        else:
            wr = (hh - close) / (hh - ll) * (-100)
        
        self._wr_buffer.append(wr)
        if len(self._wr_buffer) > self.period + 10:
            self._wr_buffer = self._wr_buffer[-self.period - 10:]
        
        # 判断信号
        signal = self._determine_signal(wr)
        
        return WRResult(
            wr=wr,
            signal=signal,
            is_overbought=wr > self.overbought_level,
            is_oversold=wr < self.oversold_level,
            timestamp=timestamp,
        )
    
    def _determine_signal(self, wr: float) -> WRSignal:
        """判断WR信号"""
        if len(self._wr_buffer) < 2:
            if wr > self.overbought_level:
                return WRSignal.OVERBOUGHT
            elif wr < self.oversold_level:
                return WRSignal.OVERSOLD
            else:
                return WRSignal.NEUTRAL
        
        prev_wr = self._wr_buffer[-2]
        
        # 从超卖区上穿
        if prev_wr < self.oversold_level and wr >= self.oversold_level:
            return WRSignal.BULLISH_CROSS
        
        # 从超买区下穿
        if prev_wr > self.overbought_level and wr <= self.overbought_level:
            return WRSignal.BEARISH_CROSS
        
        # 当前状态
        if wr > self.overbought_level:
            return WRSignal.OVERBOUGHT
        elif wr < self.oversold_level:
            return WRSignal.OVERSOLD
        else:
            return WRSignal.NEUTRAL
    
    def calculate(
        self,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
    ) -> np.ndarray:
        """
        批量计算WR（基于数组）
        
        Args:
            high: 最高价数组
            low: 最低价数组
            close: 收盘价数组
            
        Returns:
            WR值数组
        """
        n = len(close)
        wr = np.full(n, np.nan)
        
        for i in range(self.period - 1, n):
            hh = np.max(high[i - self.period + 1:i + 1])
            ll = np.min(low[i - self.period + 1:i + 1])
            
            if hh != ll:
                wr[i] = (hh - close[i]) / (hh - ll) * (-100)
            else:
                wr[i] = -50.0
        
        return wr
    
    def calculate_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算WR并添加到DataFrame
        
        Args:
            df: 包含 high, low, close 列的DataFrame
            
        Returns:
            添加了WR列的DataFrame
        """
        result = df.copy()
        
        high = df['high'].values if 'high' in df.columns else df['High'].values
        low = df['low'].values if 'low' in df.columns else df['Low'].values
        close = df['close'].values if 'close' in df.columns else df['Close'].values
        
        wr = self.calculate(high, low, close)
        
        result[f'WR_{self.period}'] = wr
        result['WR_overbought'] = wr > self.overbought_level
        result['WR_oversold'] = wr < self.oversold_level
        
        return result


class CommodityChannelIndex:
    """
    商品通道指数 (Commodity Channel Index - CCI)
    
    计算公式:
    TP = (High + Low + Close) / 3  (典型价格)
    MA = SMA(TP, N)                (N周期简单移动平均)
    MD = SMA(|TP - MA|, N)         (平均偏差)
    CCI = (TP - MA) / (0.015 * MD)
    
    使用方法:
    - CCI > 100: 超买区，价格高于平均水平
    - CCI < -100: 超卖区，价格低于平均水平
    - CCI > 200: 强超买，可能反转
    - CCI < -200: 强超卖，可能反转
    - CCI上穿0轴: 看涨信号
    - CCI下穿0轴: 看跌信号
    """
    
    def __init__(
        self,
        period: int = 20,
        constant: float = 0.015,
        overbought_level: float = 100,
        oversold_level: float = -100,
        strong_overbought: float = 200,
        strong_oversold: float = -200,
    ):
        """
        初始化CCI指标
        
        Args:
            period: 计算周期，默认20
            constant: 常数因子，默认0.015
            overbought_level: 超买阈值，默认100
            oversold_level: 超卖阈值，默认-100
            strong_overbought: 强超买阈值，默认200
            strong_oversold: 强超卖阈值，默认-200
        """
        self.period = period
        self.constant = constant
        self.overbought_level = overbought_level
        self.oversold_level = oversold_level
        self.strong_overbought = strong_overbought
        self.strong_oversold = strong_oversold
        
        # 历史数据缓存
        self._tp_buffer: List[float] = []
        self._cci_buffer: List[float] = []
    
    def reset(self):
        """重置指标"""
        self._tp_buffer.clear()
        self._cci_buffer.clear()
    
    def update(
        self,
        high: float,
        low: float,
        close: float,
        timestamp: str = None,
    ) -> Optional[CCIResult]:
        """
        更新指标（流式计算）
        
        Args:
            high: 最高价
            low: 最低价
            close: 收盘价
            timestamp: 时间戳
            
        Returns:
            CCIResult 或 None（数据不足时）
        """
        # 计算典型价格
        tp = (high + low + close) / 3
        self._tp_buffer.append(tp)
        
        # 保持缓冲区大小
        if len(self._tp_buffer) > self.period + 10:
            self._tp_buffer = self._tp_buffer[-self.period - 10:]
        
        # 数据不足
        if len(self._tp_buffer) < self.period:
            return None
        
        # 计算移动平均
        recent_tp = self._tp_buffer[-self.period:]
        ma = np.mean(recent_tp)
        
        # 计算平均偏差
        md = np.mean([abs(t - ma) for t in recent_tp])
        
        # 计算CCI
        if md == 0:
            cci = 0.0
        else:
            cci = (tp - ma) / (self.constant * md)
        
        self._cci_buffer.append(cci)
        if len(self._cci_buffer) > self.period + 10:
            self._cci_buffer = self._cci_buffer[-self.period - 10:]
        
        # 判断信号
        signal = self._determine_signal(cci)
        
        return CCIResult(
            cci=cci,
            signal=signal,
            typical_price=tp,
            mean_deviation=md,
            is_overbought=cci > self.overbought_level,
            is_oversold=cci < self.oversold_level,
            timestamp=timestamp,
        )
    
    def _determine_signal(self, cci: float) -> CCISignal:
        """判断CCI信号"""
        if len(self._cci_buffer) < 2:
            return self._get_state_signal(cci)
        
        prev_cci = self._cci_buffer[-2]
        
        # 上穿0轴
        if prev_cci < 0 and cci >= 0:
            return CCISignal.BULLISH_CROSS
        
        # 下穿0轴
        if prev_cci > 0 and cci <= 0:
            return CCISignal.BEARISH_CROSS
        
        return self._get_state_signal(cci)
    
    def _get_state_signal(self, cci: float) -> CCISignal:
        """获取状态信号"""
        if cci > self.strong_overbought:
            return CCISignal.STRONG_OVERBOUGHT
        elif cci > self.overbought_level:
            return CCISignal.OVERBOUGHT
        elif cci < self.strong_oversold:
            return CCISignal.STRONG_OVERSOLD
        elif cci < self.oversold_level:
            return CCISignal.OVERSOLD
        else:
            return CCISignal.NEUTRAL
    
    def calculate(
        self,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
    ) -> np.ndarray:
        """
        批量计算CCI（基于数组）
        
        Args:
            high: 最高价数组
            low: 最低价数组
            close: 收盘价数组
            
        Returns:
            CCI值数组
        """
        n = len(close)
        
        # 计算典型价格
        tp = (high + low + close) / 3
        
        cci = np.full(n, np.nan)
        
        for i in range(self.period - 1, n):
            recent_tp = tp[i - self.period + 1:i + 1]
            ma = np.mean(recent_tp)
            md = np.mean(np.abs(recent_tp - ma))
            
            if md != 0:
                cci[i] = (tp[i] - ma) / (self.constant * md)
            else:
                cci[i] = 0.0
        
        return cci
    
    def calculate_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算CCI并添加到DataFrame
        
        Args:
            df: 包含 high, low, close 列的DataFrame
            
        Returns:
            添加了CCI列的DataFrame
        """
        result = df.copy()
        
        high = df['high'].values if 'high' in df.columns else df['High'].values
        low = df['low'].values if 'low' in df.columns else df['Low'].values
        close = df['close'].values if 'close' in df.columns else df['Close'].values
        
        cci = self.calculate(high, low, close)
        tp = (high + low + close) / 3
        
        result[f'CCI_{self.period}'] = cci
        result['TP'] = tp
        result['CCI_overbought'] = cci > self.overbought_level
        result['CCI_oversold'] = cci < self.oversold_level
        
        return result


class WR_CCI_Combo:
    """
    WR + CCI 组合指标
    
    同时使用WR和CCI进行综合判断:
    - 双重超买: WR超买 + CCI超买 -> 强卖出信号
    - 双重超卖: WR超卖 + CCI超卖 -> 强买入信号
    - 背离: 价格创新高但指标未创新高 -> 反转信号
    """
    
    def __init__(
        self,
        wr_period: int = 14,
        cci_period: int = 20,
        wr_overbought: float = -20,
        wr_oversold: float = -80,
        cci_overbought: float = 100,
        cci_oversold: float = -100,
    ):
        """
        初始化组合指标
        
        Args:
            wr_period: WR周期
            cci_period: CCI周期
            wr_overbought: WR超买阈值
            wr_oversold: WR超卖阈值
            cci_overbought: CCI超买阈值
            cci_oversold: CCI超卖阈值
        """
        self.wr = WilliamsR(
            period=wr_period,
            overbought_level=wr_overbought,
            oversold_level=wr_oversold,
        )
        self.cci = CommodityChannelIndex(
            period=cci_period,
            overbought_level=cci_overbought,
            oversold_level=cci_oversold,
        )
    
    def reset(self):
        """重置指标"""
        self.wr.reset()
        self.cci.reset()
    
    def update(
        self,
        high: float,
        low: float,
        close: float,
        timestamp: str = None,
    ) -> Tuple[Optional[WRResult], Optional[CCIResult], Dict]:
        """
        更新组合指标
        
        Args:
            high: 最高价
            low: 最低价
            close: 收盘价
            timestamp: 时间戳
            
        Returns:
            (WRResult, CCIResult, 综合信号字典)
        """
        wr_result = self.wr.update(high, low, close, timestamp)
        cci_result = self.cci.update(high, low, close, timestamp)
        
        combo_signal = self._analyze_combo(wr_result, cci_result)
        
        return wr_result, cci_result, combo_signal
    
    def _analyze_combo(
        self,
        wr_result: Optional[WRResult],
        cci_result: Optional[CCIResult],
    ) -> Dict:
        """分析组合信号"""
        if wr_result is None or cci_result is None:
            return {
                "signal": "neutral",
                "strength": 0,
                "description": "数据不足",
            }
        
        wr_overbought = wr_result.is_overbought
        wr_oversold = wr_result.is_oversold
        cci_overbought = cci_result.is_overbought
        cci_oversold = cci_result.is_oversold
        
        # 双重超买 - 强卖出信号
        if wr_overbought and cci_overbought:
            return {
                "signal": "strong_sell",
                "strength": 3,
                "description": f"双重超买: WR={wr_result.wr:.1f}, CCI={cci_result.cci:.1f}",
            }
        
        # 双重超卖 - 强买入信号
        if wr_oversold and cci_oversold:
            return {
                "signal": "strong_buy",
                "strength": 3,
                "description": f"双重超卖: WR={wr_result.wr:.1f}, CCI={cci_result.cci:.1f}",
            }
        
        # 单一超买
        if wr_overbought or cci_overbought:
            indicator = "WR" if wr_overbought else "CCI"
            return {
                "signal": "sell",
                "strength": 2,
                "description": f"{indicator}超买",
            }
        
        # 单一超卖
        if wr_oversold or cci_oversold:
            indicator = "WR" if wr_oversold else "CCI"
            return {
                "signal": "buy",
                "strength": 2,
                "description": f"{indicator}超卖",
            }
        
        # WR从超卖区回升
        if wr_result.signal == WRSignal.BULLISH_CROSS:
            return {
                "signal": "buy",
                "strength": 2,
                "description": "WR从超卖区回升",
            }
        
        # WR从超买区回落
        if wr_result.signal == WRSignal.BEARISH_CROSS:
            return {
                "signal": "sell",
                "strength": 2,
                "description": "WR从超买区回落",
            }
        
        # CCI穿越0轴
        if cci_result.signal == CCISignal.BULLISH_CROSS:
            return {
                "signal": "buy",
                "strength": 1,
                "description": "CCI上穿0轴",
            }
        
        if cci_result.signal == CCISignal.BEARISH_CROSS:
            return {
                "signal": "sell",
                "strength": 1,
                "description": "CCI下穿0轴",
            }
        
        return {
            "signal": "neutral",
            "strength": 0,
            "description": "中性",
        }
    
    def calculate_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算组合指标并添加到DataFrame
        
        Args:
            df: 包含 high, low, close 列的DataFrame
            
        Returns:
            添加了WR和CCI列的DataFrame
        """
        result = df.copy()
        
        high = df['high'].values if 'high' in df.columns else df['High'].values
        low = df['low'].values if 'low' in df.columns else df['Low'].values
        close = df['close'].values if 'close' in df.columns else df['Close'].values
        
        # 计算WR
        wr = self.wr.calculate(high, low, close)
        result[f'WR_{self.wr.period}'] = wr
        
        # 计算CCI
        cci = self.cci.calculate(high, low, close)
        result[f'CCI_{self.cci.period}'] = cci
        
        # 组合信号
        n = len(close)
        signals = []
        
        for i in range(n):
            if np.isnan(wr[i]) or np.isnan(cci[i]):
                signals.append(0)
                continue
            
            wr_ob = wr[i] > self.wr.overbought_level
            wr_os = wr[i] < self.wr.oversold_level
            cci_ob = cci[i] > self.cci.overbought_level
            cci_os = cci[i] < self.cci.oversold_level
            
            if wr_ob and cci_ob:
                signals.append(-3)  # 强卖出
            elif wr_os and cci_os:
                signals.append(3)   # 强买入
            elif wr_ob or cci_ob:
                signals.append(-1)  # 卖出
            elif wr_os or cci_os:
                signals.append(1)   # 买入
            else:
                signals.append(0)   # 中性
        
        result['WR_CCI_Signal'] = signals
        
        return result


# ============ 便捷函数 ============

def calculate_wr(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    period: int = 14,
) -> np.ndarray:
    """
    计算WR指标
    
    Args:
        high: 最高价数组
        low: 最低价数组
        close: 收盘价数组
        period: 周期
        
    Returns:
        WR值数组
    """
    wr = WilliamsR(period=period)
    return wr.calculate(high, low, close)


def calculate_cci(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    period: int = 20,
) -> np.ndarray:
    """
    计算CCI指标
    
    Args:
        high: 最高价数组
        low: 最低价数组
        close: 收盘价数组
        period: 周期
        
    Returns:
        CCI值数组
    """
    cci = CommodityChannelIndex(period=period)
    return cci.calculate(high, low, close)


def add_wr_cci_to_df(
    df: pd.DataFrame,
    wr_period: int = 14,
    cci_period: int = 20,
) -> pd.DataFrame:
    """
    向DataFrame添加WR和CCI指标
    
    Args:
        df: 包含OHLC数据的DataFrame
        wr_period: WR周期
        cci_period: CCI周期
        
    Returns:
        添加了指标的DataFrame
    """
    combo = WR_CCI_Combo(wr_period=wr_period, cci_period=cci_period)
    return combo.calculate_df(df)
