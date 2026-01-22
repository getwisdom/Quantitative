"""
绩效分析模块

提供回测结果分析和报告生成功能

包含:
- BacktestResult: 回测结果数据类
- PerformanceAnalyzer: 绩效分析器
- SlippageTracker: 滑点跟踪器
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum
import math
import logging

import numpy as np

from .portfolio import Portfolio, TradeRecord, DailyResult

logger = logging.getLogger(__name__)


@dataclass
class BacktestResult:
    """回测结果"""
    # 基本信息
    strategy_name: str              # 策略名称
    start_date: datetime            # 开始日期
    end_date: datetime              # 结束日期
    duration_days: int              # 回测天数
    
    # 资金
    initial_capital: float          # 初始资金
    final_equity: float             # 最终权益
    
    # 收益
    total_return: float             # 总收益率
    annual_return: float            # 年化收益率
    
    # 风险
    max_drawdown: float             # 最大回撤
    max_drawdown_duration: int      # 最大回撤持续天数
    volatility: float               # 波动率（年化）
    
    # 风险调整收益
    sharpe_ratio: float             # 夏普比率
    sortino_ratio: float            # 索提诺比率
    calmar_ratio: float             # 卡玛比率
    
    # 交易统计
    total_trades: int               # 总交易次数
    winning_trades: int             # 盈利交易次数
    losing_trades: int              # 亏损交易次数
    win_rate: float                 # 胜率
    
    # 盈亏
    total_pnl: float                # 总盈亏
    gross_profit: float             # 总利润
    gross_loss: float               # 总亏损
    profit_factor: float            # 盈亏比
    
    # 平均
    avg_trade_pnl: float            # 平均每笔盈亏
    avg_winning_trade: float        # 平均盈利
    avg_losing_trade: float         # 平均亏损
    avg_trade_duration: float       # 平均持仓时间（天）
    
    # 最大
    max_consecutive_wins: int       # 最大连续盈利次数
    max_consecutive_losses: int     # 最大连续亏损次数
    largest_winning_trade: float    # 最大单笔盈利
    largest_losing_trade: float     # 最大单笔亏损
    
    # 费用
    total_commission: float         # 总手续费
    total_slippage: float           # 总滑点成本
    
    # 曲线数据
    equity_curve: List[float] = field(default_factory=list)         # 权益曲线
    drawdown_curve: List[float] = field(default_factory=list)       # 回撤曲线
    daily_returns: List[float] = field(default_factory=list)        # 日收益率
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "策略名称": self.strategy_name,
            "开始日期": self.start_date.strftime("%Y-%m-%d") if self.start_date else "",
            "结束日期": self.end_date.strftime("%Y-%m-%d") if self.end_date else "",
            "回测天数": self.duration_days,
            "初始资金": f"{self.initial_capital:,.2f}",
            "最终权益": f"{self.final_equity:,.2f}",
            "总收益率": f"{self.total_return:.2%}",
            "年化收益率": f"{self.annual_return:.2%}",
            "最大回撤": f"{self.max_drawdown:.2%}",
            "最大回撤天数": self.max_drawdown_duration,
            "年化波动率": f"{self.volatility:.2%}",
            "夏普比率": f"{self.sharpe_ratio:.2f}",
            "索提诺比率": f"{self.sortino_ratio:.2f}",
            "卡玛比率": f"{self.calmar_ratio:.2f}",
            "总交易次数": self.total_trades,
            "盈利次数": self.winning_trades,
            "亏损次数": self.losing_trades,
            "胜率": f"{self.win_rate:.2%}",
            "总盈亏": f"{self.total_pnl:,.2f}",
            "盈亏比": f"{self.profit_factor:.2f}",
            "平均每笔盈亏": f"{self.avg_trade_pnl:,.2f}",
            "最大连续盈利": self.max_consecutive_wins,
            "最大连续亏损": self.max_consecutive_losses,
            "总手续费": f"{self.total_commission:,.2f}",
        }
    
    def print_report(self) -> str:
        """生成文本报告"""
        lines = [
            "=" * 60,
            f"回测报告: {self.strategy_name}",
            "=" * 60,
            "",
            "【基本信息】",
            f"  回测期间: {self.start_date.strftime('%Y-%m-%d') if self.start_date else 'N/A'} ~ {self.end_date.strftime('%Y-%m-%d') if self.end_date else 'N/A'}",
            f"  回测天数: {self.duration_days} 天",
            "",
            "【资金状况】",
            f"  初始资金: {self.initial_capital:>15,.2f}",
            f"  最终权益: {self.final_equity:>15,.2f}",
            f"  总盈亏:   {self.total_pnl:>15,.2f}",
            "",
            "【收益指标】",
            f"  总收益率:   {self.total_return:>10.2%}",
            f"  年化收益率: {self.annual_return:>10.2%}",
            "",
            "【风险指标】",
            f"  最大回撤:     {self.max_drawdown:>10.2%}",
            f"  最大回撤天数: {self.max_drawdown_duration:>10} 天",
            f"  年化波动率:   {self.volatility:>10.2%}",
            "",
            "【风险调整收益】",
            f"  夏普比率:   {self.sharpe_ratio:>10.2f}",
            f"  索提诺比率: {self.sortino_ratio:>10.2f}",
            f"  卡玛比率:   {self.calmar_ratio:>10.2f}",
            "",
            "【交易统计】",
            f"  总交易次数: {self.total_trades:>10}",
            f"  盈利次数:   {self.winning_trades:>10}",
            f"  亏损次数:   {self.losing_trades:>10}",
            f"  胜率:       {self.win_rate:>10.2%}",
            "",
            "【盈亏分析】",
            f"  总利润:     {self.gross_profit:>15,.2f}",
            f"  总亏损:     {self.gross_loss:>15,.2f}",
            f"  盈亏比:     {self.profit_factor:>15.2f}",
            f"  平均盈利:   {self.avg_winning_trade:>15,.2f}",
            f"  平均亏损:   {self.avg_losing_trade:>15,.2f}",
            "",
            "【极值统计】",
            f"  最大单笔盈利: {self.largest_winning_trade:>15,.2f}",
            f"  最大单笔亏损: {self.largest_losing_trade:>15,.2f}",
            f"  最大连续盈利: {self.max_consecutive_wins:>15}",
            f"  最大连续亏损: {self.max_consecutive_losses:>15}",
            "",
            "【费用统计】",
            f"  总手续费: {self.total_commission:>15,.2f}",
            "",
            "=" * 60,
        ]
        return "\n".join(lines)


class PerformanceAnalyzer:
    """
    绩效分析器
    
    分析回测结果，计算各类指标
    """
    
    def __init__(
        self,
        risk_free_rate: float = 0.03,
        trading_days: int = 252,
    ):
        """
        初始化
        
        Args:
            risk_free_rate: 无风险利率（年化）
            trading_days: 年交易天数
        """
        self.risk_free_rate = risk_free_rate
        self.trading_days = trading_days
    
    def analyze(
        self,
        portfolio: Portfolio,
        strategy_name: str = "Strategy",
        start_date: datetime = None,
        end_date: datetime = None,
    ) -> BacktestResult:
        """
        分析组合绩效
        
        Args:
            portfolio: 组合对象
            strategy_name: 策略名称
            start_date: 开始日期
            end_date: 结束日期
        
        Returns:
            BacktestResult: 回测结果
        """
        # 基本信息
        initial_capital = portfolio.initial_capital
        equity_curve = portfolio.equity_curve
        trades = portfolio.trades
        daily_results = portfolio.daily_results
        
        # 确定日期范围
        if daily_results:
            if not start_date:
                start_date = daily_results[0].date
            if not end_date:
                end_date = daily_results[-1].date
        
        duration_days = (end_date - start_date).days if start_date and end_date else 0
        
        # 最终权益
        final_equity = equity_curve[-1] if equity_curve else initial_capital
        
        # 收益率计算
        total_return = (final_equity - initial_capital) / initial_capital
        
        # 年化收益率
        if duration_days > 0:
            annual_return = (1 + total_return) ** (365 / duration_days) - 1
        else:
            annual_return = 0.0
        
        # 日收益率
        daily_returns = self._calculate_daily_returns(equity_curve)
        
        # 回撤分析
        drawdown_curve, max_drawdown, max_dd_duration = self._calculate_drawdown(equity_curve)
        
        # 波动率（年化）
        volatility = self._calculate_volatility(daily_returns)
        
        # 风险调整收益
        sharpe_ratio = self._calculate_sharpe_ratio(daily_returns)
        sortino_ratio = self._calculate_sortino_ratio(daily_returns)
        calmar_ratio = self._calculate_calmar_ratio(annual_return, max_drawdown)
        
        # 交易分析
        trade_stats = self._analyze_trades(trades)
        
        return BacktestResult(
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            duration_days=duration_days,
            initial_capital=initial_capital,
            final_equity=final_equity,
            total_return=total_return,
            annual_return=annual_return,
            max_drawdown=max_drawdown,
            max_drawdown_duration=max_dd_duration,
            volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            calmar_ratio=calmar_ratio,
            total_trades=trade_stats["total_trades"],
            winning_trades=trade_stats["winning_trades"],
            losing_trades=trade_stats["losing_trades"],
            win_rate=trade_stats["win_rate"],
            total_pnl=final_equity - initial_capital,
            gross_profit=trade_stats["gross_profit"],
            gross_loss=trade_stats["gross_loss"],
            profit_factor=trade_stats["profit_factor"],
            avg_trade_pnl=trade_stats["avg_trade_pnl"],
            avg_winning_trade=trade_stats["avg_winning_trade"],
            avg_losing_trade=trade_stats["avg_losing_trade"],
            avg_trade_duration=trade_stats["avg_trade_duration"],
            max_consecutive_wins=trade_stats["max_consecutive_wins"],
            max_consecutive_losses=trade_stats["max_consecutive_losses"],
            largest_winning_trade=trade_stats["largest_winning_trade"],
            largest_losing_trade=trade_stats["largest_losing_trade"],
            total_commission=portfolio.account.commission,
            total_slippage=0.0,  # TODO: 跟踪滑点
            equity_curve=equity_curve,
            drawdown_curve=drawdown_curve,
            daily_returns=daily_returns,
        )
    
    def _calculate_daily_returns(self, equity_curve: List[float]) -> List[float]:
        """计算日收益率"""
        if len(equity_curve) < 2:
            return []
        
        returns = []
        for i in range(1, len(equity_curve)):
            if equity_curve[i-1] != 0:
                ret = (equity_curve[i] - equity_curve[i-1]) / equity_curve[i-1]
                returns.append(ret)
        
        return returns
    
    def _calculate_drawdown(
        self,
        equity_curve: List[float],
    ) -> Tuple[List[float], float, int]:
        """
        计算回撤
        
        Returns:
            drawdown_curve: 回撤曲线
            max_drawdown: 最大回撤
            max_duration: 最大回撤持续天数
        """
        if not equity_curve:
            return [], 0.0, 0
        
        # 计算回撤曲线
        peak = equity_curve[0]
        drawdown_curve = []
        
        for equity in equity_curve:
            peak = max(peak, equity)
            dd = (peak - equity) / peak if peak > 0 else 0
            drawdown_curve.append(dd)
        
        max_drawdown = max(drawdown_curve) if drawdown_curve else 0.0
        
        # 计算最大回撤持续天数
        max_duration = 0
        current_duration = 0
        
        for dd in drawdown_curve:
            if dd > 0:
                current_duration += 1
                max_duration = max(max_duration, current_duration)
            else:
                current_duration = 0
        
        return drawdown_curve, max_drawdown, max_duration
    
    def _calculate_volatility(self, daily_returns: List[float]) -> float:
        """计算年化波动率"""
        if len(daily_returns) < 2:
            return 0.0
        
        std = np.std(daily_returns, ddof=1)
        return std * math.sqrt(self.trading_days)
    
    def _calculate_sharpe_ratio(self, daily_returns: List[float]) -> float:
        """
        计算夏普比率
        
        Sharpe = (年化收益 - 无风险利率) / 年化波动率
        """
        if len(daily_returns) < 2:
            return 0.0
        
        # 日无风险利率
        daily_rf = self.risk_free_rate / self.trading_days
        
        # 超额收益
        excess_returns = [r - daily_rf for r in daily_returns]
        
        mean_excess = np.mean(excess_returns)
        std_excess = np.std(excess_returns, ddof=1)
        
        if std_excess == 0:
            return 0.0
        
        # 年化
        return (mean_excess / std_excess) * math.sqrt(self.trading_days)
    
    def _calculate_sortino_ratio(self, daily_returns: List[float]) -> float:
        """
        计算索提诺比率
        
        使用下行波动率代替标准差
        """
        if len(daily_returns) < 2:
            return 0.0
        
        # 日无风险利率
        daily_rf = self.risk_free_rate / self.trading_days
        
        # 超额收益
        excess_returns = [r - daily_rf for r in daily_returns]
        
        # 下行收益
        downside_returns = [r for r in excess_returns if r < 0]
        
        if not downside_returns:
            return float('inf') if np.mean(excess_returns) > 0 else 0.0
        
        mean_excess = np.mean(excess_returns)
        downside_std = np.std(downside_returns, ddof=1)
        
        if downside_std == 0:
            return 0.0
        
        return (mean_excess / downside_std) * math.sqrt(self.trading_days)
    
    def _calculate_calmar_ratio(
        self,
        annual_return: float,
        max_drawdown: float,
    ) -> float:
        """
        计算卡玛比率
        
        Calmar = 年化收益 / 最大回撤
        """
        if max_drawdown == 0:
            return float('inf') if annual_return > 0 else 0.0
        
        return annual_return / max_drawdown
    
    def _analyze_trades(self, trades: List[TradeRecord]) -> Dict:
        """分析交易记录"""
        if not trades:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "gross_profit": 0.0,
                "gross_loss": 0.0,
                "profit_factor": 0.0,
                "avg_trade_pnl": 0.0,
                "avg_winning_trade": 0.0,
                "avg_losing_trade": 0.0,
                "avg_trade_duration": 0.0,
                "max_consecutive_wins": 0,
                "max_consecutive_losses": 0,
                "largest_winning_trade": 0.0,
                "largest_losing_trade": 0.0,
            }
        
        # 配对交易计算盈亏
        # 简化处理：按时间排序，计算每对开平仓的盈亏
        pnl_list = []
        
        # 按标的分组
        symbol_trades: Dict[str, List[TradeRecord]] = {}
        for trade in trades:
            key = trade.symbol
            if key not in symbol_trades:
                symbol_trades[key] = []
            symbol_trades[key].append(trade)
        
        # 计算每个标的的交易盈亏
        for symbol, symbol_trade_list in symbol_trades.items():
            position = 0
            cost = 0.0
            
            for trade in sorted(symbol_trade_list, key=lambda x: x.datetime):
                if trade.offset.value == "open":
                    # 开仓
                    if trade.direction.value == "long":
                        position += trade.volume
                        cost += trade.price * trade.volume
                    else:
                        position -= trade.volume
                        cost -= trade.price * trade.volume
                else:
                    # 平仓
                    if trade.direction.value == "long":
                        # 平空
                        if position < 0:
                            avg_cost = abs(cost / position) if position != 0 else trade.price
                            pnl = (avg_cost - trade.price) * trade.volume - trade.commission
                            pnl_list.append(pnl)
                            position += trade.volume
                            cost += trade.price * trade.volume
                    else:
                        # 平多
                        if position > 0:
                            avg_cost = cost / position if position != 0 else trade.price
                            pnl = (trade.price - avg_cost) * trade.volume - trade.commission
                            pnl_list.append(pnl)
                            position -= trade.volume
                            cost -= trade.price * trade.volume
        
        # 如果没有完整的开平仓对，使用交易次数
        if not pnl_list:
            return {
                "total_trades": len(trades),
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "gross_profit": 0.0,
                "gross_loss": 0.0,
                "profit_factor": 0.0,
                "avg_trade_pnl": 0.0,
                "avg_winning_trade": 0.0,
                "avg_losing_trade": 0.0,
                "avg_trade_duration": 0.0,
                "max_consecutive_wins": 0,
                "max_consecutive_losses": 0,
                "largest_winning_trade": 0.0,
                "largest_losing_trade": 0.0,
            }
        
        # 统计
        winning_pnl = [p for p in pnl_list if p > 0]
        losing_pnl = [p for p in pnl_list if p < 0]
        
        total_trades = len(pnl_list)
        winning_trades = len(winning_pnl)
        losing_trades = len(losing_pnl)
        
        win_rate = winning_trades / total_trades if total_trades > 0 else 0.0
        
        gross_profit = sum(winning_pnl)
        gross_loss = abs(sum(losing_pnl))
        
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        avg_trade_pnl = sum(pnl_list) / total_trades if total_trades > 0 else 0.0
        avg_winning_trade = gross_profit / winning_trades if winning_trades > 0 else 0.0
        avg_losing_trade = gross_loss / losing_trades if losing_trades > 0 else 0.0
        
        # 连续盈亏
        max_consecutive_wins = 0
        max_consecutive_losses = 0
        current_wins = 0
        current_losses = 0
        
        for pnl in pnl_list:
            if pnl > 0:
                current_wins += 1
                current_losses = 0
                max_consecutive_wins = max(max_consecutive_wins, current_wins)
            elif pnl < 0:
                current_losses += 1
                current_wins = 0
                max_consecutive_losses = max(max_consecutive_losses, current_losses)
        
        largest_winning_trade = max(winning_pnl) if winning_pnl else 0.0
        largest_losing_trade = min(losing_pnl) if losing_pnl else 0.0
        
        return {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": win_rate,
            "gross_profit": gross_profit,
            "gross_loss": gross_loss,
            "profit_factor": profit_factor,
            "avg_trade_pnl": avg_trade_pnl,
            "avg_winning_trade": avg_winning_trade,
            "avg_losing_trade": avg_losing_trade,
            "avg_trade_duration": 0.0,  # TODO: 需要开平仓配对计算
            "max_consecutive_wins": max_consecutive_wins,
            "max_consecutive_losses": max_consecutive_losses,
            "largest_winning_trade": largest_winning_trade,
            "largest_losing_trade": largest_losing_trade,
        }
