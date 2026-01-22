"""
仓位管理器

提供多种仓位计算策略
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional
import math


@dataclass
class PositionSize:
    """仓位计算结果"""
    volume: float               # 建议数量
    value: float                # 建议金额
    risk_amount: float          # 风险金额
    reason: str = ""            # 原因说明


class PositionSizer(ABC):
    """
    仓位计算器基类
    
    根据账户资金和风险参数计算建议仓位
    """
    
    @abstractmethod
    def calculate(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        **kwargs,
    ) -> PositionSize:
        """
        计算仓位
        
        Args:
            price: 当前价格
            account_equity: 账户权益
            stop_loss_price: 止损价格
            **kwargs: 其他参数
        
        Returns:
            PositionSize: 仓位计算结果
        """
        pass


class FixedSizer(PositionSizer):
    """
    固定数量仓位计算器
    
    每次交易固定数量
    """
    
    def __init__(self, fixed_volume: float = 100):
        """
        Args:
            fixed_volume: 固定数量
        """
        self._fixed_volume = fixed_volume
    
    def calculate(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        **kwargs,
    ) -> PositionSize:
        value = self._fixed_volume * price
        
        # 检查是否超过账户资金
        if value > account_equity:
            adjusted_volume = int(account_equity / price)
            return PositionSize(
                volume=adjusted_volume,
                value=adjusted_volume * price,
                risk_amount=0,
                reason=f"资金不足，调整数量从{self._fixed_volume}到{adjusted_volume}",
            )
        
        return PositionSize(
            volume=self._fixed_volume,
            value=value,
            risk_amount=0,
            reason="固定数量",
        )


class PercentSizer(PositionSizer):
    """
    百分比仓位计算器
    
    按账户资金的百分比计算仓位
    """
    
    def __init__(self, percent: float = 0.1, max_percent: float = 0.3):
        """
        Args:
            percent: 单次交易资金比例（0-1）
            max_percent: 最大仓位比例（0-1）
        """
        self._percent = min(max(percent, 0), 1)
        self._max_percent = min(max(max_percent, 0), 1)
    
    def calculate(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        current_position_value: float = 0,
        **kwargs,
    ) -> PositionSize:
        # 计算可用金额
        target_value = account_equity * self._percent
        max_value = account_equity * self._max_percent - current_position_value
        
        # 限制不超过最大仓位
        actual_value = min(target_value, max_value)
        
        if actual_value <= 0:
            return PositionSize(
                volume=0,
                value=0,
                risk_amount=0,
                reason="已达最大仓位限制",
            )
        
        volume = int(actual_value / price)
        
        return PositionSize(
            volume=volume,
            value=volume * price,
            risk_amount=0,
            reason=f"账户{self._percent:.0%}仓位",
        )


class RiskBasedSizer(PositionSizer):
    """
    基于风险的仓位计算器
    
    根据止损点计算，确保单笔风险不超过指定比例
    """
    
    def __init__(self, risk_percent: float = 0.02, max_percent: float = 0.2):
        """
        Args:
            risk_percent: 单笔风险比例（0-1）
            max_percent: 最大仓位比例（0-1）
        """
        self._risk_percent = min(max(risk_percent, 0), 1)
        self._max_percent = min(max(max_percent, 0), 1)
    
    def calculate(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        **kwargs,
    ) -> PositionSize:
        if stop_loss_price is None or stop_loss_price >= price:
            # 没有止损或止损无效，使用默认10%仓位
            value = account_equity * 0.1
            volume = int(value / price)
            return PositionSize(
                volume=volume,
                value=volume * price,
                risk_amount=0,
                reason="无有效止损，使用默认仓位",
            )
        
        # 计算每股风险
        risk_per_share = price - stop_loss_price
        
        # 计算允许风险金额
        max_risk = account_equity * self._risk_percent
        
        # 计算建议数量
        volume = int(max_risk / risk_per_share)
        value = volume * price
        
        # 检查是否超过最大仓位
        max_value = account_equity * self._max_percent
        if value > max_value:
            volume = int(max_value / price)
            value = volume * price
        
        return PositionSize(
            volume=volume,
            value=value,
            risk_amount=volume * risk_per_share,
            reason=f"风险{self._risk_percent:.0%}，止损{(price-stop_loss_price)/price:.1%}",
        )


class KellySizer(PositionSizer):
    """
    凯利公式仓位计算器
    
    基于历史胜率和盈亏比计算最优仓位
    Kelly % = W - (1-W)/R
    其中 W=胜率, R=盈亏比
    """
    
    def __init__(
        self,
        win_rate: float = 0.5,
        profit_loss_ratio: float = 2.0,
        kelly_fraction: float = 0.25,  # 使用凯利值的比例
        max_percent: float = 0.25,
    ):
        """
        Args:
            win_rate: 历史胜率
            profit_loss_ratio: 盈亏比
            kelly_fraction: 凯利分数（建议0.25-0.5）
            max_percent: 最大仓位比例
        """
        self._win_rate = win_rate
        self._profit_loss_ratio = profit_loss_ratio
        self._kelly_fraction = kelly_fraction
        self._max_percent = max_percent
    
    def update_statistics(self, win_rate: float, profit_loss_ratio: float):
        """更新统计数据"""
        self._win_rate = win_rate
        self._profit_loss_ratio = profit_loss_ratio
    
    def calculate(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        **kwargs,
    ) -> PositionSize:
        # 计算凯利比例
        W = self._win_rate
        R = self._profit_loss_ratio
        
        kelly = W - (1 - W) / R if R > 0 else 0
        
        # 凯利值可能为负（表示不应该交易）
        if kelly <= 0:
            return PositionSize(
                volume=0,
                value=0,
                risk_amount=0,
                reason=f"凯利值为负({kelly:.2f})，不建议交易",
            )
        
        # 使用部分凯利（更保守）
        actual_kelly = kelly * self._kelly_fraction
        
        # 限制最大仓位
        position_percent = min(actual_kelly, self._max_percent)
        
        value = account_equity * position_percent
        volume = int(value / price)
        
        return PositionSize(
            volume=volume,
            value=volume * price,
            risk_amount=0,
            reason=f"凯利值{kelly:.2%}，实际使用{position_percent:.2%}",
        )


class ATRSizer(PositionSizer):
    """
    基于ATR的仓位计算器
    
    使用ATR（平均真实波动幅度）来计算仓位
    """
    
    def __init__(
        self,
        risk_percent: float = 0.02,
        atr_multiplier: float = 2.0,
        max_percent: float = 0.2,
    ):
        """
        Args:
            risk_percent: 单笔风险比例
            atr_multiplier: ATR倍数（用于设置止损）
            max_percent: 最大仓位比例
        """
        self._risk_percent = risk_percent
        self._atr_multiplier = atr_multiplier
        self._max_percent = max_percent
    
    def calculate(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        atr: Optional[float] = None,
        **kwargs,
    ) -> PositionSize:
        if atr is None or atr <= 0:
            # 没有ATR数据，使用默认计算
            value = account_equity * 0.1
            volume = int(value / price)
            return PositionSize(
                volume=volume,
                value=volume * price,
                risk_amount=0,
                reason="无ATR数据，使用默认仓位",
            )
        
        # 计算风险距离（ATR倍数）
        risk_distance = atr * self._atr_multiplier
        
        # 计算允许风险金额
        max_risk = account_equity * self._risk_percent
        
        # 计算建议数量
        volume = int(max_risk / risk_distance)
        value = volume * price
        
        # 检查是否超过最大仓位
        max_value = account_equity * self._max_percent
        if value > max_value:
            volume = int(max_value / price)
            value = volume * price
        
        return PositionSize(
            volume=volume,
            value=value,
            risk_amount=volume * risk_distance,
            reason=f"ATR={atr:.2f}，止损距离={risk_distance:.2f}",
        )
