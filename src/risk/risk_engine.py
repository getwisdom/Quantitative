"""
风险引擎

统一的风险管理模块，协调仓位计算和风险规则检查
"""

from datetime import datetime, date
from typing import Dict, List, Optional, Any, Callable
import logging
import threading

from .position_sizer import PositionSizer, PercentSizer, PositionSize
from .risk_rules import (
    RiskRule, RiskCheckResult, RiskLevel,
    MaxPositionRule, MaxDrawdownRule, DailyLossLimitRule, MaxOrdersRule
)


class RiskEngine:
    """
    风险引擎
    
    负责：
    - 仓位计算
    - 风险规则检查
    - 订单风控过滤
    - 风险监控和报警
    """
    
    def __init__(self, event_engine=None):
        """
        初始化
        
        Args:
            event_engine: 事件引擎（可选）
        """
        self._event_engine = event_engine
        
        # 仓位计算器
        self._position_sizer: PositionSizer = PercentSizer()
        
        # 风险规则
        self._rules: List[RiskRule] = []
        
        # 状态跟踪
        self._peak_equity: float = 0
        self._start_of_day_equity: float = 0
        self._daily_pnl: float = 0
        self._daily_order_count: int = 0
        self._hourly_order_count: int = 0
        self._consecutive_losses: int = 0
        self._last_loss_time: Optional[datetime] = None
        self._current_date: date = date.today()
        self._current_hour: int = datetime.now().hour
        
        # 回调
        self._on_risk_warning: Optional[Callable] = None
        self._on_risk_blocked: Optional[Callable] = None
        
        # 日志
        self._logger = logging.getLogger(__name__)
        
        # 锁
        self._lock = threading.Lock()
        
        # 添加默认规则
        self._init_default_rules()
    
    def _init_default_rules(self):
        """初始化默认风险规则"""
        self.add_rule(MaxPositionRule())
        self.add_rule(MaxDrawdownRule())
        self.add_rule(DailyLossLimitRule())
        self.add_rule(MaxOrdersRule())
    
    # ==================== 配置 ====================
    
    def set_position_sizer(self, sizer: PositionSizer):
        """设置仓位计算器"""
        self._position_sizer = sizer
    
    def add_rule(self, rule: RiskRule):
        """添加风险规则"""
        self._rules.append(rule)
        self._logger.info(f"添加风险规则: {rule.name}")
    
    def remove_rule(self, rule_name: str):
        """移除风险规则"""
        self._rules = [r for r in self._rules if r.name != rule_name]
    
    def enable_rule(self, rule_name: str, enabled: bool = True):
        """启用/禁用规则"""
        for rule in self._rules:
            if rule.name == rule_name:
                rule.enabled = enabled
                break
    
    def set_warning_callback(self, callback: Callable[[RiskCheckResult], None]):
        """设置风险警告回调"""
        self._on_risk_warning = callback
    
    def set_blocked_callback(self, callback: Callable[[RiskCheckResult], None]):
        """设置风险阻止回调"""
        self._on_risk_blocked = callback
    
    # ==================== 仓位计算 ====================
    
    def calculate_position(
        self,
        price: float,
        account_equity: float,
        stop_loss_price: Optional[float] = None,
        **kwargs,
    ) -> PositionSize:
        """
        计算建议仓位
        
        Args:
            price: 当前价格
            account_equity: 账户权益
            stop_loss_price: 止损价格
            **kwargs: 其他参数
        
        Returns:
            PositionSize: 仓位计算结果
        """
        return self._position_sizer.calculate(
            price=price,
            account_equity=account_equity,
            stop_loss_price=stop_loss_price,
            **kwargs,
        )
    
    # ==================== 风险检查 ====================
    
    def check_order(
        self,
        symbol: str,
        price: float,
        volume: float,
        direction: str,
        account_equity: float,
        positions: List[Any] = None,
    ) -> List[RiskCheckResult]:
        """
        检查订单是否通过风险规则
        
        Args:
            symbol: 标的代码
            price: 价格
            volume: 数量
            direction: 方向
            account_equity: 账户权益
            positions: 当前持仓列表
        
        Returns:
            List[RiskCheckResult]: 检查结果列表
        """
        # 更新时间相关计数
        self._update_time_counters()
        
        # 构建上下文
        context = {
            "order": {
                "symbol": symbol,
                "price": price,
                "volume": volume,
                "direction": direction,
                "value": price * volume,
            },
            "account_equity": account_equity,
            "peak_equity": self._peak_equity,
            "start_of_day_equity": self._start_of_day_equity,
            "daily_pnl": self._daily_pnl,
            "daily_order_count": self._daily_order_count,
            "hourly_order_count": self._hourly_order_count,
            "consecutive_losses": self._consecutive_losses,
            "last_loss_time": self._last_loss_time,
            "positions": positions or [],
        }
        
        results = []
        
        for rule in self._rules:
            if not rule.enabled:
                continue
            
            try:
                result = rule.check(context)
                results.append(result)
                
                # 触发回调
                if result.level == RiskLevel.BLOCKED:
                    self._logger.warning(f"风险阻止: {result.message}")
                    if self._on_risk_blocked:
                        self._on_risk_blocked(result)
                elif result.level in [RiskLevel.WARNING, RiskLevel.DANGER]:
                    self._logger.warning(f"风险警告: {result.message}")
                    if self._on_risk_warning:
                        self._on_risk_warning(result)
                        
            except Exception as e:
                self._logger.error(f"规则检查错误 {rule.name}: {e}")
        
        return results
    
    def is_order_allowed(
        self,
        symbol: str,
        price: float,
        volume: float,
        direction: str,
        account_equity: float,
        positions: List[Any] = None,
    ) -> tuple[bool, str]:
        """
        检查订单是否允许
        
        Args:
            symbol: 标的代码
            price: 价格
            volume: 数量
            direction: 方向
            account_equity: 账户权益
            positions: 当前持仓列表
        
        Returns:
            (allowed, reason): 是否允许及原因
        """
        results = self.check_order(
            symbol=symbol,
            price=price,
            volume=volume,
            direction=direction,
            account_equity=account_equity,
            positions=positions,
        )
        
        # 检查是否有阻止规则
        for result in results:
            if not result.passed:
                return False, result.message
        
        return True, "风险检查通过"
    
    def check_all(
        self,
        account_equity: float,
        positions: List[Any] = None,
    ) -> List[RiskCheckResult]:
        """
        执行全面风险检查
        
        Args:
            account_equity: 账户权益
            positions: 当前持仓列表
        
        Returns:
            List[RiskCheckResult]: 检查结果列表
        """
        # 更新时间相关计数
        self._update_time_counters()
        
        # 构建上下文
        context = {
            "account_equity": account_equity,
            "peak_equity": self._peak_equity,
            "start_of_day_equity": self._start_of_day_equity,
            "daily_pnl": self._daily_pnl,
            "daily_order_count": self._daily_order_count,
            "hourly_order_count": self._hourly_order_count,
            "consecutive_losses": self._consecutive_losses,
            "last_loss_time": self._last_loss_time,
            "positions": positions or [],
        }
        
        results = []
        
        for rule in self._rules:
            if not rule.enabled:
                continue
            
            try:
                result = rule.check(context)
                results.append(result)
            except Exception as e:
                self._logger.error(f"规则检查错误 {rule.name}: {e}")
        
        return results
    
    # ==================== 状态更新 ====================
    
    def update_equity(self, equity: float):
        """
        更新权益
        
        Args:
            equity: 当前权益
        """
        with self._lock:
            # 更新峰值
            if equity > self._peak_equity:
                self._peak_equity = equity
            
            # 更新日初权益
            today = date.today()
            if today != self._current_date:
                self._start_of_day_equity = equity
                self._daily_pnl = 0
                self._daily_order_count = 0
                self._current_date = today
            
            # 计算日盈亏
            if self._start_of_day_equity > 0:
                self._daily_pnl = equity - self._start_of_day_equity
    
    def record_order(self):
        """记录订单"""
        with self._lock:
            self._daily_order_count += 1
            self._hourly_order_count += 1
    
    def record_trade_result(self, pnl: float):
        """
        记录交易结果
        
        Args:
            pnl: 盈亏
        """
        with self._lock:
            if pnl < 0:
                self._consecutive_losses += 1
                self._last_loss_time = datetime.now()
            else:
                self._consecutive_losses = 0
    
    def _update_time_counters(self):
        """更新时间相关计数器"""
        now = datetime.now()
        today = now.date()
        current_hour = now.hour
        
        with self._lock:
            # 新的一天
            if today != self._current_date:
                self._current_date = today
                self._daily_order_count = 0
                self._daily_pnl = 0
            
            # 新的小时
            if current_hour != self._current_hour:
                self._current_hour = current_hour
                self._hourly_order_count = 0
    
    def reset_daily(self, start_equity: float):
        """
        重置每日状态
        
        Args:
            start_equity: 日初权益
        """
        with self._lock:
            self._start_of_day_equity = start_equity
            self._daily_pnl = 0
            self._daily_order_count = 0
            self._hourly_order_count = 0
            self._current_date = date.today()
    
    def reset_all(self):
        """重置所有状态"""
        with self._lock:
            self._peak_equity = 0
            self._start_of_day_equity = 0
            self._daily_pnl = 0
            self._daily_order_count = 0
            self._hourly_order_count = 0
            self._consecutive_losses = 0
            self._last_loss_time = None
    
    # ==================== 报告 ====================
    
    def get_risk_summary(
        self,
        account_equity: float,
        positions: List[Any] = None,
    ) -> Dict[str, Any]:
        """
        获取风险摘要
        
        Args:
            account_equity: 账户权益
            positions: 当前持仓列表
        
        Returns:
            Dict: 风险摘要
        """
        results = self.check_all(account_equity, positions)
        
        # 统计各级别
        level_counts = {
            RiskLevel.NORMAL: 0,
            RiskLevel.WARNING: 0,
            RiskLevel.DANGER: 0,
            RiskLevel.BLOCKED: 0,
        }
        
        for result in results:
            level_counts[result.level] += 1
        
        # 计算回撤
        drawdown = 0
        if self._peak_equity > 0:
            drawdown = (self._peak_equity - account_equity) / self._peak_equity
        
        # 计算仓位
        total_position_value = 0
        if positions:
            total_position_value = sum(
                getattr(p, 'long_value', 0) + getattr(p, 'short_value', 0)
                for p in positions
            )
        
        position_ratio = total_position_value / account_equity if account_equity > 0 else 0
        
        return {
            "overall_level": self._get_overall_level(results),
            "level_counts": {k.value: v for k, v in level_counts.items()},
            "drawdown": drawdown,
            "peak_equity": self._peak_equity,
            "daily_pnl": self._daily_pnl,
            "daily_pnl_ratio": self._daily_pnl / self._start_of_day_equity if self._start_of_day_equity > 0 else 0,
            "position_ratio": position_ratio,
            "daily_order_count": self._daily_order_count,
            "consecutive_losses": self._consecutive_losses,
            "rules_count": len(self._rules),
            "enabled_rules": len([r for r in self._rules if r.enabled]),
            "check_results": [
                {
                    "rule": r.rule_name,
                    "passed": r.passed,
                    "level": r.level.value,
                    "message": r.message,
                }
                for r in results
            ],
        }
    
    def _get_overall_level(self, results: List[RiskCheckResult]) -> str:
        """获取整体风险级别"""
        for result in results:
            if result.level == RiskLevel.BLOCKED:
                return RiskLevel.BLOCKED.value
        
        for result in results:
            if result.level == RiskLevel.DANGER:
                return RiskLevel.DANGER.value
        
        for result in results:
            if result.level == RiskLevel.WARNING:
                return RiskLevel.WARNING.value
        
        return RiskLevel.NORMAL.value
    
    def get_rules_status(self) -> List[Dict]:
        """获取规则状态"""
        return [
            {
                "name": rule.name,
                "enabled": rule.enabled,
                "type": type(rule).__name__,
            }
            for rule in self._rules
        ]
