"""
组合管理模块

提供账户和持仓管理功能
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional, List
from enum import Enum

from ..core.constants import Direction, Offset


class PositionSide(Enum):
    """持仓方向"""
    LONG = "long"       # 多头
    SHORT = "short"     # 空头


@dataclass
class PositionData:
    """持仓数据"""
    symbol: str                     # 标的代码
    exchange: str                   # 交易所
    side: PositionSide              # 持仓方向
    volume: int = 0                 # 持仓数量
    frozen: int = 0                 # 冻结数量
    cost: float = 0.0               # 持仓成本
    pnl: float = 0.0                # 持仓盈亏
    
    @property
    def available(self) -> int:
        """可用数量"""
        return self.volume - self.frozen
    
    @property
    def avg_price(self) -> float:
        """平均成本"""
        if self.volume == 0:
            return 0.0
        return self.cost / self.volume
    
    @property
    def key(self) -> str:
        """持仓唯一标识"""
        return f"{self.symbol}.{self.exchange}.{self.side.value}"


@dataclass
class AccountData:
    """账户数据"""
    balance: float = 0.0            # 账户余额
    available: float = 0.0          # 可用资金
    frozen: float = 0.0             # 冻结资金
    margin: float = 0.0             # 保证金占用
    commission: float = 0.0         # 累计手续费
    
    @property
    def equity(self) -> float:
        """账户权益"""
        return self.balance + self.margin


@dataclass
class TradeRecord:
    """成交记录"""
    trade_id: str                   # 成交ID
    order_id: str                   # 订单ID
    symbol: str                     # 标的代码
    exchange: str                   # 交易所
    direction: Direction            # 方向
    offset: Offset                  # 开平
    price: float                    # 成交价格
    volume: int                     # 成交数量
    commission: float               # 手续费
    datetime: datetime              # 成交时间
    
    @property
    def turnover(self) -> float:
        """成交金额"""
        return self.price * self.volume


@dataclass
class DailyResult:
    """每日结果"""
    date: datetime                  # 日期
    start_equity: float             # 日初权益
    end_equity: float               # 日末权益
    close_prices: Dict[str, float] = field(default_factory=dict)  # 收盘价
    trades: int = 0                 # 成交笔数
    commission: float = 0.0         # 手续费
    
    @property
    def pnl(self) -> float:
        """当日盈亏"""
        return self.end_equity - self.start_equity
    
    @property
    def return_rate(self) -> float:
        """收益率"""
        if self.start_equity == 0:
            return 0.0
        return self.pnl / self.start_equity


class Portfolio:
    """
    组合管理器
    
    管理账户资金和持仓
    """
    
    def __init__(
        self,
        initial_capital: float = 1_000_000.0,
        commission_rate: float = 0.0003,
        slippage: float = 0.0,
        size_multiplier: Dict[str, int] = None,
    ):
        """
        初始化
        
        Args:
            initial_capital: 初始资金
            commission_rate: 手续费率
            slippage: 滑点
            size_multiplier: 合约乘数 {symbol: multiplier}
        """
        self.initial_capital = initial_capital
        self.commission_rate = commission_rate
        self.slippage = slippage
        self.size_multiplier = size_multiplier or {}
        
        # 账户
        self.account = AccountData(
            balance=initial_capital,
            available=initial_capital,
        )
        
        # 持仓 {key: PositionData}
        self.positions: Dict[str, PositionData] = {}
        
        # 成交记录
        self.trades: List[TradeRecord] = []
        
        # 每日结果
        self.daily_results: List[DailyResult] = []
        
        # 权益曲线
        self.equity_curve: List[float] = [initial_capital]
        
        # 当前日期
        self.current_date: Optional[datetime] = None
        
        # 计数器
        self._trade_count = 0
    
    def reset(self) -> None:
        """重置组合"""
        self.account = AccountData(
            balance=self.initial_capital,
            available=self.initial_capital,
        )
        self.positions.clear()
        self.trades.clear()
        self.daily_results.clear()
        self.equity_curve = [self.initial_capital]
        self.current_date = None
        self._trade_count = 0
    
    def get_position(self, symbol: str, exchange: str, side: PositionSide) -> PositionData:
        """
        获取持仓
        
        如果不存在则创建空持仓
        """
        key = f"{symbol}.{exchange}.{side.value}"
        if key not in self.positions:
            self.positions[key] = PositionData(
                symbol=symbol,
                exchange=exchange,
                side=side,
            )
        return self.positions[key]
    
    def get_holding(self, symbol: str, exchange: str = "") -> int:
        """
        获取净持仓
        
        多头为正，空头为负
        """
        long_pos = self.get_position(symbol, exchange, PositionSide.LONG)
        short_pos = self.get_position(symbol, exchange, PositionSide.SHORT)
        return long_pos.volume - short_pos.volume
    
    def _get_multiplier(self, symbol: str) -> int:
        """获取合约乘数"""
        return self.size_multiplier.get(symbol, 1)
    
    def _calculate_commission(self, price: float, volume: int, symbol: str) -> float:
        """计算手续费"""
        multiplier = self._get_multiplier(symbol)
        turnover = price * volume * multiplier
        return turnover * self.commission_rate
    
    def _apply_slippage(self, price: float, direction: Direction) -> float:
        """应用滑点"""
        if direction == Direction.LONG:
            return price * (1 + self.slippage)
        else:
            return price * (1 - self.slippage)
    
    def update_trade(
        self,
        order_id: str,
        symbol: str,
        exchange: str,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: int,
        dt: datetime,
    ) -> Optional[TradeRecord]:
        """
        更新成交
        
        Returns:
            TradeRecord: 成交记录
        """
        # 应用滑点
        exec_price = self._apply_slippage(price, direction)
        
        # 计算手续费
        commission = self._calculate_commission(exec_price, volume, symbol)
        
        # 合约乘数
        multiplier = self._get_multiplier(symbol)
        
        # 成交金额
        turnover = exec_price * volume * multiplier
        
        # 确定持仓方向
        if direction == Direction.LONG:
            pos_side = PositionSide.LONG
        else:
            pos_side = PositionSide.SHORT
        
        pos = self.get_position(symbol, exchange, pos_side)
        
        # 更新持仓
        if offset == Offset.OPEN:
            # 开仓：增加持仓
            pos.volume += volume
            pos.cost += turnover
            
            # 冻结资金
            self.account.available -= turnover
            self.account.frozen += turnover
        else:
            # 平仓：减少持仓
            if pos.volume >= volume:
                # 计算盈亏
                avg_cost = pos.cost / pos.volume if pos.volume > 0 else exec_price
                if direction == Direction.LONG:
                    # 平空仓，盈亏 = (开仓价 - 平仓价) * 数量
                    pnl = (avg_cost - exec_price) * volume * multiplier
                else:
                    # 平多仓，盈亏 = (平仓价 - 开仓价) * 数量
                    pnl = (exec_price - avg_cost) * volume * multiplier
                
                # 更新持仓
                cost_release = (pos.cost / pos.volume) * volume if pos.volume > 0 else 0
                pos.volume -= volume
                pos.cost -= cost_release
                pos.pnl += pnl
                
                # 释放资金
                self.account.frozen -= cost_release
                self.account.balance += pnl
                self.account.available += cost_release + pnl
        
        # 扣除手续费
        self.account.balance -= commission
        self.account.available -= commission
        self.account.commission += commission
        
        # 生成成交ID
        self._trade_count += 1
        trade_id = f"T{self._trade_count:08d}"
        
        # 创建成交记录
        trade = TradeRecord(
            trade_id=trade_id,
            order_id=order_id,
            symbol=symbol,
            exchange=exchange,
            direction=direction,
            offset=offset,
            price=exec_price,
            volume=volume,
            commission=commission,
            datetime=dt,
        )
        
        self.trades.append(trade)
        return trade
    
    def update_prices(self, prices: Dict[str, float]) -> None:
        """
        更新价格，计算浮动盈亏
        
        Args:
            prices: {symbol: price}
        """
        total_pnl = 0.0
        
        for pos in self.positions.values():
            if pos.volume > 0 and pos.symbol in prices:
                current_price = prices[pos.symbol]
                multiplier = self._get_multiplier(pos.symbol)
                
                # 计算浮动盈亏
                if pos.side == PositionSide.LONG:
                    pos.pnl = (current_price * pos.volume * multiplier) - pos.cost
                else:
                    pos.pnl = pos.cost - (current_price * pos.volume * multiplier)
                
                total_pnl += pos.pnl
        
        # 更新账户权益
        self.account.margin = total_pnl
    
    def settle_daily(self, date: datetime, prices: Dict[str, float]) -> DailyResult:
        """
        每日结算
        
        Args:
            date: 日期
            prices: 收盘价 {symbol: price}
        """
        # 更新价格
        self.update_prices(prices)
        
        # 计算当日权益
        end_equity = self.account.balance + self.account.margin
        
        # 获取日初权益
        start_equity = self.equity_curve[-1] if self.equity_curve else self.initial_capital
        
        # 统计当日成交
        day_trades = [t for t in self.trades if t.datetime.date() == date.date()]
        
        # 创建每日结果
        result = DailyResult(
            date=date,
            start_equity=start_equity,
            end_equity=end_equity,
            close_prices=prices.copy(),
            trades=len(day_trades),
            commission=sum(t.commission for t in day_trades),
        )
        
        self.daily_results.append(result)
        self.equity_curve.append(end_equity)
        self.current_date = date
        
        return result
    
    def get_equity(self) -> float:
        """获取当前权益"""
        return self.account.balance + self.account.margin
    
    def get_summary(self) -> Dict:
        """获取组合摘要"""
        equity = self.get_equity()
        
        return {
            "initial_capital": self.initial_capital,
            "equity": equity,
            "balance": self.account.balance,
            "available": self.account.available,
            "frozen": self.account.frozen,
            "total_pnl": equity - self.initial_capital,
            "return_rate": (equity - self.initial_capital) / self.initial_capital,
            "commission": self.account.commission,
            "trade_count": len(self.trades),
            "position_count": sum(1 for p in self.positions.values() if p.volume > 0),
        }
