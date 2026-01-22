"""
风险规则

定义各种风险控制规则
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, date
from typing import Dict, List, Optional, Any
from enum import Enum


class RiskLevel(Enum):
    """风险级别"""
    NORMAL = "normal"           # 正常
    WARNING = "warning"         # 警告
    DANGER = "danger"           # 危险
    BLOCKED = "blocked"         # 禁止


@dataclass
class RiskCheckResult:
    """风险检查结果"""
    passed: bool                # 是否通过
    level: RiskLevel            # 风险级别
    rule_name: str              # 规则名称
    message: str                # 消息
    current_value: float = 0    # 当前值
    limit_value: float = 0      # 限制值


class RiskRule(ABC):
    """
    风险规则基类
    
    定义风险检查接口
    """
    
    def __init__(self, name: str, enabled: bool = True):
        self.name = name
        self.enabled = enabled
    
    @abstractmethod
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        """
        执行风险检查
        
        Args:
            context: 上下文信息，包含账户、持仓、订单等数据
        
        Returns:
            RiskCheckResult: 检查结果
        """
        pass


class MaxPositionRule(RiskRule):
    """
    最大持仓规则
    
    限制单个品种或总仓位不超过指定比例
    """
    
    def __init__(
        self,
        max_single_position: float = 0.3,   # 单品种最大30%
        max_total_position: float = 0.8,     # 总仓位最大80%
        name: str = "最大持仓限制",
    ):
        super().__init__(name)
        self._max_single = max_single_position
        self._max_total = max_total_position
    
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        account_equity = context.get("account_equity", 0)
        positions = context.get("positions", [])
        order = context.get("order")
        
        if not account_equity or account_equity <= 0:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.NORMAL,
                rule_name=self.name,
                message="账户权益无效",
            )
        
        # 计算当前总仓位
        total_position_value = sum(
            p.long_value + p.short_value 
            for p in positions
        )
        total_position_ratio = total_position_value / account_equity
        
        # 检查总仓位
        if total_position_ratio >= self._max_total:
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.BLOCKED,
                rule_name=self.name,
                message=f"总仓位{total_position_ratio:.1%}超过限制{self._max_total:.1%}",
                current_value=total_position_ratio,
                limit_value=self._max_total,
            )
        
        # 检查单品种仓位
        if order:
            symbol = order.get("symbol")
            order_value = order.get("value", 0)
            
            # 查找现有持仓
            current_position_value = 0
            for p in positions:
                if p.symbol == symbol:
                    current_position_value = p.long_value + p.short_value
                    break
            
            new_position_ratio = (current_position_value + order_value) / account_equity
            
            if new_position_ratio > self._max_single:
                return RiskCheckResult(
                    passed=False,
                    level=RiskLevel.BLOCKED,
                    rule_name=self.name,
                    message=f"{symbol}仓位{new_position_ratio:.1%}超过限制{self._max_single:.1%}",
                    current_value=new_position_ratio,
                    limit_value=self._max_single,
                )
        
        # 接近限制时警告
        if total_position_ratio >= self._max_total * 0.8:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.WARNING,
                rule_name=self.name,
                message=f"总仓位{total_position_ratio:.1%}接近限制",
                current_value=total_position_ratio,
                limit_value=self._max_total,
            )
        
        return RiskCheckResult(
            passed=True,
            level=RiskLevel.NORMAL,
            rule_name=self.name,
            message="仓位正常",
            current_value=total_position_ratio,
            limit_value=self._max_total,
        )


class MaxDrawdownRule(RiskRule):
    """
    最大回撤规则
    
    当回撤超过阈值时限制交易
    """
    
    def __init__(
        self,
        max_drawdown: float = 0.15,         # 最大回撤15%
        warning_drawdown: float = 0.10,      # 警告回撤10%
        name: str = "最大回撤限制",
    ):
        super().__init__(name)
        self._max_drawdown = max_drawdown
        self._warning_drawdown = warning_drawdown
    
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        current_equity = context.get("account_equity", 0)
        peak_equity = context.get("peak_equity", current_equity)
        
        if peak_equity <= 0:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.NORMAL,
                rule_name=self.name,
                message="权益数据无效",
            )
        
        # 计算回撤
        drawdown = (peak_equity - current_equity) / peak_equity
        
        if drawdown >= self._max_drawdown:
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.BLOCKED,
                rule_name=self.name,
                message=f"回撤{drawdown:.1%}超过限制{self._max_drawdown:.1%}，禁止开仓",
                current_value=drawdown,
                limit_value=self._max_drawdown,
            )
        
        if drawdown >= self._warning_drawdown:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.WARNING,
                rule_name=self.name,
                message=f"回撤{drawdown:.1%}达到警戒线",
                current_value=drawdown,
                limit_value=self._max_drawdown,
            )
        
        return RiskCheckResult(
            passed=True,
            level=RiskLevel.NORMAL,
            rule_name=self.name,
            message=f"回撤{drawdown:.1%}正常",
            current_value=drawdown,
            limit_value=self._max_drawdown,
        )


class DailyLossLimitRule(RiskRule):
    """
    日亏损限制规则
    
    当日亏损超过阈值时禁止交易
    """
    
    def __init__(
        self,
        max_daily_loss: float = 0.03,       # 日最大亏损3%
        warning_daily_loss: float = 0.02,    # 警告亏损2%
        name: str = "日亏损限制",
    ):
        super().__init__(name)
        self._max_daily_loss = max_daily_loss
        self._warning_daily_loss = warning_daily_loss
    
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        daily_pnl = context.get("daily_pnl", 0)
        start_of_day_equity = context.get("start_of_day_equity", 0)
        
        if start_of_day_equity <= 0:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.NORMAL,
                rule_name=self.name,
                message="无日初权益数据",
            )
        
        # 计算日亏损比例
        daily_loss_ratio = -daily_pnl / start_of_day_equity if daily_pnl < 0 else 0
        
        if daily_loss_ratio >= self._max_daily_loss:
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.BLOCKED,
                rule_name=self.name,
                message=f"日亏损{daily_loss_ratio:.1%}超过限制{self._max_daily_loss:.1%}，今日禁止交易",
                current_value=daily_loss_ratio,
                limit_value=self._max_daily_loss,
            )
        
        if daily_loss_ratio >= self._warning_daily_loss:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.WARNING,
                rule_name=self.name,
                message=f"日亏损{daily_loss_ratio:.1%}接近限制",
                current_value=daily_loss_ratio,
                limit_value=self._max_daily_loss,
            )
        
        return RiskCheckResult(
            passed=True,
            level=RiskLevel.NORMAL,
            rule_name=self.name,
            message="日盈亏正常",
            current_value=daily_loss_ratio,
            limit_value=self._max_daily_loss,
        )


class MaxOrdersRule(RiskRule):
    """
    最大订单数规则
    
    限制每日/每小时订单数量
    """
    
    def __init__(
        self,
        max_daily_orders: int = 50,
        max_hourly_orders: int = 10,
        name: str = "订单数量限制",
    ):
        super().__init__(name)
        self._max_daily = max_daily_orders
        self._max_hourly = max_hourly_orders
    
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        daily_orders = context.get("daily_order_count", 0)
        hourly_orders = context.get("hourly_order_count", 0)
        
        if daily_orders >= self._max_daily:
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.BLOCKED,
                rule_name=self.name,
                message=f"日订单数{daily_orders}达到限制{self._max_daily}",
                current_value=daily_orders,
                limit_value=self._max_daily,
            )
        
        if hourly_orders >= self._max_hourly:
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.BLOCKED,
                rule_name=self.name,
                message=f"小时订单数{hourly_orders}达到限制{self._max_hourly}",
                current_value=hourly_orders,
                limit_value=self._max_hourly,
            )
        
        if daily_orders >= self._max_daily * 0.8:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.WARNING,
                rule_name=self.name,
                message=f"日订单数{daily_orders}接近限制",
                current_value=daily_orders,
                limit_value=self._max_daily,
            )
        
        return RiskCheckResult(
            passed=True,
            level=RiskLevel.NORMAL,
            rule_name=self.name,
            message="订单数量正常",
            current_value=daily_orders,
            limit_value=self._max_daily,
        )


class ConsecutiveLossRule(RiskRule):
    """
    连续亏损规则
    
    连续亏损达到一定次数时暂停交易
    """
    
    def __init__(
        self,
        max_consecutive_losses: int = 5,
        cooldown_minutes: int = 60,
        name: str = "连续亏损限制",
    ):
        super().__init__(name)
        self._max_losses = max_consecutive_losses
        self._cooldown_minutes = cooldown_minutes
    
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        consecutive_losses = context.get("consecutive_losses", 0)
        last_loss_time = context.get("last_loss_time")
        
        if consecutive_losses >= self._max_losses:
            # 检查冷却时间
            if last_loss_time:
                elapsed = (datetime.now() - last_loss_time).total_seconds() / 60
                if elapsed < self._cooldown_minutes:
                    remaining = self._cooldown_minutes - elapsed
                    return RiskCheckResult(
                        passed=False,
                        level=RiskLevel.BLOCKED,
                        rule_name=self.name,
                        message=f"连续亏损{consecutive_losses}次，冷却中(剩余{remaining:.0f}分钟)",
                        current_value=consecutive_losses,
                        limit_value=self._max_losses,
                    )
            
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.DANGER,
                rule_name=self.name,
                message=f"连续亏损{consecutive_losses}次，建议暂停交易",
                current_value=consecutive_losses,
                limit_value=self._max_losses,
            )
        
        if consecutive_losses >= self._max_losses - 2:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.WARNING,
                rule_name=self.name,
                message=f"连续亏损{consecutive_losses}次，请注意风险",
                current_value=consecutive_losses,
                limit_value=self._max_losses,
            )
        
        return RiskCheckResult(
            passed=True,
            level=RiskLevel.NORMAL,
            rule_name=self.name,
            message="交易状态正常",
            current_value=consecutive_losses,
            limit_value=self._max_losses,
        )


class VolatilityRule(RiskRule):
    """
    波动率规则
    
    当市场波动率过高时限制交易
    """
    
    def __init__(
        self,
        max_volatility: float = 0.05,       # 最大日波动率5%
        warning_volatility: float = 0.03,    # 警告波动率3%
        name: str = "波动率限制",
    ):
        super().__init__(name)
        self._max_volatility = max_volatility
        self._warning_volatility = warning_volatility
    
    def check(self, context: Dict[str, Any]) -> RiskCheckResult:
        volatility = context.get("market_volatility", 0)
        
        if volatility >= self._max_volatility:
            return RiskCheckResult(
                passed=False,
                level=RiskLevel.BLOCKED,
                rule_name=self.name,
                message=f"市场波动率{volatility:.1%}过高，暂停交易",
                current_value=volatility,
                limit_value=self._max_volatility,
            )
        
        if volatility >= self._warning_volatility:
            return RiskCheckResult(
                passed=True,
                level=RiskLevel.WARNING,
                rule_name=self.name,
                message=f"市场波动率{volatility:.1%}较高，请谨慎交易",
                current_value=volatility,
                limit_value=self._max_volatility,
            )
        
        return RiskCheckResult(
            passed=True,
            level=RiskLevel.NORMAL,
            rule_name=self.name,
            message=f"市场波动率{volatility:.1%}正常",
            current_value=volatility,
            limit_value=self._max_volatility,
        )
