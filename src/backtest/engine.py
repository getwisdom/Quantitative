"""
回测引擎模块

提供事件驱动的策略回测功能
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Type, Any, Callable
from dataclasses import dataclass
import time

from ..core.constants import Direction, Offset, Exchange, Interval
from ..core.data.models import BarData
from ..strategy.base import StrategyBase, Signal, StrategyStatus
from .portfolio import Portfolio
from .broker import SimulatedBroker, BarSnapshot, FillMode, Order
from .analyzer import PerformanceAnalyzer, BacktestResult


@dataclass
class BacktestConfig:
    """回测配置"""
    # 资金设置
    initial_capital: float = 1_000_000.0    # 初始资金
    commission_rate: float = 0.0003         # 手续费率
    slippage: float = 0.0001                # 滑点
    
    # 撮合设置
    fill_mode: FillMode = FillMode.NEXT_BAR_OPEN  # 成交模式
    volume_limit: float = 0.1               # 成交量限制
    
    # 回测设置
    size_multiplier: Dict[str, int] = None  # 合约乘数
    
    # 分析设置
    risk_free_rate: float = 0.03            # 无风险利率
    trading_days: int = 252                 # 年交易天数


class BacktestEngine:
    """
    回测引擎
    
    事件驱动的策略回测框架
    """
    
    def __init__(self, config: BacktestConfig = None):
        """
        初始化
        
        Args:
            config: 回测配置
        """
        self.config = config or BacktestConfig()
        
        # 组合管理器
        self.portfolio = Portfolio(
            initial_capital=self.config.initial_capital,
            commission_rate=self.config.commission_rate,
            slippage=self.config.slippage,
            size_multiplier=self.config.size_multiplier,
        )
        
        # 模拟经纪商
        self.broker = SimulatedBroker(
            portfolio=self.portfolio,
            fill_mode=self.config.fill_mode,
            volume_limit=self.config.volume_limit,
            fill_callback=self._on_order_filled,
            reject_callback=self._on_order_rejected,
        )
        
        # 绩效分析器
        self.analyzer = PerformanceAnalyzer(
            risk_free_rate=self.config.risk_free_rate,
            trading_days=self.config.trading_days,
        )
        
        # 策略实例
        self.strategy: Optional[StrategyBase] = None
        self.strategy_class: Optional[Type[StrategyBase]] = None
        self.strategy_settings: Dict = {}
        
        # 历史数据
        self.history_data: Dict[str, List[BarData]] = {}
        
        # 回测状态
        self.is_running = False
        self.current_datetime: Optional[datetime] = None
        
        # 回调
        self.on_bar_callback: Optional[Callable[[BarData], None]] = None
        self.on_trade_callback: Optional[Callable[[Order], None]] = None
        self.on_log_callback: Optional[Callable[[str], None]] = None
        
        # 统计
        self.bar_count = 0
        self.signal_count = 0
    
    def set_strategy(
        self,
        strategy_class: Type[StrategyBase],
        settings: Dict = None,
    ) -> None:
        """
        设置策略
        
        Args:
            strategy_class: 策略类
            settings: 策略参数
        """
        self.strategy_class = strategy_class
        self.strategy_settings = settings or {}
    
    def add_data(
        self,
        symbol: str,
        exchange: Exchange,
        bars: List[BarData],
    ) -> None:
        """
        添加历史数据
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            bars: K线数据列表
        """
        key = f"{symbol}.{exchange.value}"
        
        # 按时间排序
        sorted_bars = sorted(bars, key=lambda x: x.datetime)
        self.history_data[key] = sorted_bars
        
        self._log(f"添加数据: {key}, {len(sorted_bars)} 根K线")
    
    def add_data_df(
        self,
        symbol: str,
        exchange: Exchange,
        df,  # pandas DataFrame
        interval: Interval = Interval.DAILY,
    ) -> None:
        """
        从DataFrame添加数据
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            df: DataFrame，需包含 datetime, open, high, low, close, volume 列
            interval: K线周期
        """
        bars = []
        
        for _, row in df.iterrows():
            bar = BarData(
                symbol=symbol,
                exchange=exchange,
                datetime=row['datetime'] if 'datetime' in row else row.name,
                interval=interval,
                open=float(row['open']),
                high=float(row['high']),
                low=float(row['low']),
                close=float(row['close']),
                volume=int(row.get('volume', 0)),
                open_interest=int(row.get('open_interest', 0)),
            )
            bars.append(bar)
        
        self.add_data(symbol, exchange, bars)
    
    def _merge_and_sort_bars(self) -> List[BarData]:
        """合并并排序所有K线数据"""
        all_bars = []
        for bars in self.history_data.values():
            all_bars.extend(bars)
        
        return sorted(all_bars, key=lambda x: x.datetime)
    
    def _create_strategy(self) -> StrategyBase:
        """创建策略实例"""
        # 获取订阅的标的
        symbols = list(self.history_data.keys())
        
        # 创建策略
        strategy = self.strategy_class(
            engine=self,
            name="backtest_strategy",
            symbols=symbols,
            settings=self.strategy_settings,
        )
        
        return strategy
    
    def run(
        self,
        start_date: datetime = None,
        end_date: datetime = None,
        show_progress: bool = True,
    ) -> BacktestResult:
        """
        运行回测
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            show_progress: 是否显示进度
        
        Returns:
            BacktestResult: 回测结果
        """
        if not self.strategy_class:
            raise ValueError("请先设置策略: set_strategy()")
        
        if not self.history_data:
            raise ValueError("请先添加数据: add_data()")
        
        self._log("=" * 50)
        self._log("开始回测")
        self._log("=" * 50)
        
        start_time = time.time()
        
        # 重置状态
        self._reset()
        
        # 创建策略
        self.strategy = self._create_strategy()
        
        # 初始化策略
        self._log(f"初始化策略: {self.strategy_class.__name__}")
        self.strategy._set_status(StrategyStatus.INITED)
        self.strategy.on_init()
        
        # 启动策略
        self.strategy._set_status(StrategyStatus.RUNNING)
        self.strategy.on_start()
        self.is_running = True
        
        # 合并所有K线
        all_bars = self._merge_and_sort_bars()
        
        # 过滤日期范围
        if start_date:
            all_bars = [b for b in all_bars if b.datetime >= start_date]
        if end_date:
            all_bars = [b for b in all_bars if b.datetime <= end_date]
        
        total_bars = len(all_bars)
        self._log(f"数据范围: {all_bars[0].datetime} ~ {all_bars[-1].datetime}")
        self._log(f"总K线数: {total_bars}")
        
        # 按日期分组
        daily_bars: Dict[datetime, List[BarData]] = {}
        for bar in all_bars:
            date = bar.datetime.replace(hour=0, minute=0, second=0, microsecond=0)
            if date not in daily_bars:
                daily_bars[date] = []
            daily_bars[date].append(bar)
        
        # 遍历每一天
        dates = sorted(daily_bars.keys())
        
        for i, date in enumerate(dates):
            self.current_datetime = date
            bars = daily_bars[date]
            
            # 处理当日K线
            for bar in bars:
                self._process_bar(bar)
            
            # 日终结算
            prices = {
                f"{b.symbol}": b.close 
                for b in bars
            }
            self.portfolio.settle_daily(date, prices)
            
            # 显示进度
            if show_progress and (i + 1) % 50 == 0:
                progress = (i + 1) / len(dates) * 100
                equity = self.portfolio.get_equity()
                self._log(f"进度: {progress:.1f}% | 日期: {date.strftime('%Y-%m-%d')} | 权益: {equity:,.2f}")
        
        # 停止策略
        self.strategy._set_status(StrategyStatus.STOPPED)
        self.strategy.on_stop()
        self.is_running = False
        
        elapsed = time.time() - start_time
        self._log(f"\n回测完成，耗时: {elapsed:.2f} 秒")
        
        # 分析结果
        result = self.analyzer.analyze(
            portfolio=self.portfolio,
            strategy_name=self.strategy_class.__name__,
            start_date=dates[0] if dates else None,
            end_date=dates[-1] if dates else None,
        )
        
        self._log(result.print_report())
        
        return result
    
    def _reset(self) -> None:
        """重置回测状态"""
        self.portfolio.reset()
        self.broker.reset()
        self.bar_count = 0
        self.signal_count = 0
        self.is_running = False
        self.current_datetime = None
    
    def _process_bar(self, bar: BarData) -> None:
        """处理K线"""
        self.bar_count += 1
        self.current_datetime = bar.datetime
        
        # 创建K线快照用于撮合
        bar_snapshot = BarSnapshot(
            symbol=bar.symbol,
            exchange=bar.exchange.value,
            datetime=bar.datetime,
            open=bar.open,
            high=bar.high,
            low=bar.low,
            close=bar.close,
            volume=bar.volume,
        )
        
        # 先撮合待成交订单
        self.broker.on_bar(bar_snapshot)
        
        # 再推送K线给策略
        self.strategy.on_bar(bar)
        
        # 回调
        if self.on_bar_callback:
            self.on_bar_callback(bar)
    
    def _on_order_filled(self, order: Order) -> None:
        """订单成交回调"""
        self._log(
            f"成交: {order.symbol} | "
            f"{order.direction.value} {order.offset.value} | "
            f"价格: {order.price:.2f} | 数量: {order.volume}"
        )
        
        if self.on_trade_callback:
            self.on_trade_callback(order)
    
    def _on_order_rejected(self, order: Order, reason: str) -> None:
        """订单拒绝回调"""
        self._log(f"订单拒绝: {order.symbol} | 原因: {reason}")
    
    def _log(self, msg: str) -> None:
        """记录日志"""
        if self.on_log_callback:
            self.on_log_callback(msg)
        else:
            print(msg)
    
    # =========================================================================
    # 策略接口（供策略调用）
    # =========================================================================
    
    def send_order(
        self,
        strategy: StrategyBase,
        symbol: str,
        direction: Direction,
        offset: Offset,
        price: float,
        volume: int,
    ) -> Optional[str]:
        """
        发送订单（策略接口）
        
        Returns:
            str: 订单ID
        """
        # 解析交易所
        if "." in symbol:
            sym, exch = symbol.split(".")
        else:
            sym = symbol
            exch = ""
        
        order = self.broker.send_order(
            symbol=sym,
            exchange=exch,
            direction=direction,
            offset=offset,
            price=price,
            volume=volume,
            dt=self.current_datetime,
        )
        
        if order:
            self.signal_count += 1
            return order.order_id
        
        return None
    
    def cancel_order(self, strategy: StrategyBase, order_id: str) -> bool:
        """撤销订单（策略接口）"""
        return self.broker.cancel_order(order_id)
    
    def get_position(self, strategy: StrategyBase, symbol: str) -> int:
        """获取持仓（策略接口）"""
        if "." in symbol:
            sym, exch = symbol.split(".")
        else:
            sym = symbol
            exch = ""
        
        return self.portfolio.get_holding(sym, exch)
    
    def get_account(self, strategy: StrategyBase) -> Dict:
        """获取账户（策略接口）"""
        return self.portfolio.get_summary()
    
    def write_log(self, strategy: StrategyBase, msg: str) -> None:
        """记录策略日志"""
        self._log(f"[{strategy.name}] {msg}")
    
    # =========================================================================
    # 便捷方法
    # =========================================================================
    
    def get_equity_curve(self) -> List[float]:
        """获取权益曲线"""
        return self.portfolio.equity_curve
    
    def get_trades(self) -> List:
        """获取成交记录"""
        return self.portfolio.trades
    
    def get_daily_results(self) -> List:
        """获取每日结果"""
        return self.portfolio.daily_results
    
    def get_statistics(self) -> Dict:
        """获取回测统计"""
        return {
            "bar_count": self.bar_count,
            "signal_count": self.signal_count,
            "trade_count": len(self.portfolio.trades),
            "portfolio": self.portfolio.get_summary(),
            "broker": self.broker.get_statistics(),
        }
