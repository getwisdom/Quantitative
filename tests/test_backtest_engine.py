"""
回测引擎单元测试

测试内容:
1. 组合管理 (Portfolio)
2. 模拟经纪商 (SimulatedBroker)
3. 绩效分析 (PerformanceAnalyzer)
4. 回测引擎 (BacktestEngine)
5. 完整策略回测
"""

import sys
import io
from datetime import datetime, timedelta
from typing import List

# 设置 stdout 编码
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 添加项目路径
sys.path.insert(0, 'f:/Quantitative')

from src.core.constants import Direction, Offset, Exchange, Interval, OrderStatus
from src.core.data.models import BarData
from src.strategy.base import StrategyBase
from src.strategy.indicators import sma, crossover
from src.backtest.portfolio import Portfolio, PositionSide
from src.backtest.broker import SimulatedBroker, FillMode, BarSnapshot
from src.backtest.analyzer import PerformanceAnalyzer
from src.backtest.engine import BacktestEngine, BacktestConfig


def generate_test_bars(
    symbol: str = "600000",
    exchange: Exchange = Exchange.SH,
    days: int = 100,
    start_price: float = 10.0,
    volatility: float = 0.02,
) -> List[BarData]:
    """生成测试K线数据"""
    import random
    random.seed(42)  # 固定随机种子保证可重复性
    
    bars = []
    price = start_price
    base_date = datetime(2024, 1, 1)
    
    for i in range(days):
        # 生成随机价格变动
        change = random.gauss(0, volatility)
        price = price * (1 + change)
        
        # 生成OHLC
        open_price = price * (1 + random.uniform(-0.01, 0.01))
        high_price = max(open_price, price) * (1 + random.uniform(0, 0.02))
        low_price = min(open_price, price) * (1 - random.uniform(0, 0.02))
        close_price = price
        volume = random.randint(100000, 1000000)
        
        bar = BarData(
            symbol=symbol,
            exchange=exchange,
            datetime=base_date + timedelta(days=i),
            interval=Interval.DAILY,
            open=round(open_price, 2),
            high=round(high_price, 2),
            low=round(low_price, 2),
            close=round(close_price, 2),
            volume=volume,
            open_interest=0,
        )
        bars.append(bar)
    
    return bars


class SimpleMACrossStrategy(StrategyBase):
    """
    简单双均线策略（用于回测测试）
    """
    
    # 策略参数
    parameters = ["fast_period", "slow_period", "trade_volume"]
    
    # 策略变量
    variables = ["fast_ma", "slow_ma", "pos"]
    
    def __init__(
        self,
        engine,
        name: str,
        symbols: List[str],
        settings: dict = None,
    ):
        super().__init__(engine, name, symbols, settings)
        
        # 参数
        self.fast_period = 5
        self.slow_period = 20
        self.trade_volume = 100
        
        # 变量
        self.fast_ma = 0.0
        self.slow_ma = 0.0
        self.pos = 0
        
        # 历史数据
        self.close_prices = []
        
        # 应用参数
        if settings:
            for key, value in settings.items():
                if hasattr(self, key):
                    setattr(self, key, value)
    
    def on_init(self) -> None:
        """初始化"""
        self.write_log("策略初始化")
    
    def on_start(self) -> None:
        """启动"""
        self.write_log("策略启动")
    
    def on_stop(self) -> None:
        """停止"""
        self.write_log("策略停止")
    
    def on_bar(self, bar: BarData) -> None:
        """K线回调"""
        # 更新历史数据
        self.close_prices.append(bar.close)
        
        # 数据不足
        if len(self.close_prices) < self.slow_period:
            return
        
        # 计算均线
        close_array = self.close_prices[-self.slow_period:]
        self.fast_ma = sma(close_array, self.fast_period)[-1]
        self.slow_ma = sma(close_array, self.slow_period)[-1]
        
        # 获取当前持仓
        symbol = f"{bar.symbol}.{bar.exchange.value}"
        self.pos = self.get_position(symbol)
        
        # 交易逻辑
        if self.pos == 0:
            # 无持仓：金叉买入
            if self.fast_ma > self.slow_ma:
                self.buy(symbol, bar.close, self.trade_volume)
                self.write_log(f"金叉买入: {bar.close:.2f}")
        
        elif self.pos > 0:
            # 有持仓：死叉卖出
            if self.fast_ma < self.slow_ma:
                self.sell(symbol, bar.close, self.trade_volume)
                self.write_log(f"死叉卖出: {bar.close:.2f}")


def test_portfolio():
    """测试组合管理"""
    print("\n" + "=" * 60)
    print("组合管理测试")
    print("=" * 60)
    
    # 创建组合
    portfolio = Portfolio(
        initial_capital=1_000_000.0,
        commission_rate=0.0003,
        slippage=0.0,
    )
    
    print(f"\n[初始状态]")
    print(f"  初始资金: {portfolio.initial_capital:,.2f}")
    print(f"  可用资金: {portfolio.account.available:,.2f}")
    
    # 模拟开仓
    print(f"\n[模拟买入]")
    trade = portfolio.update_trade(
        order_id="O001",
        symbol="600000",
        exchange="SH",
        direction=Direction.LONG,
        offset=Offset.OPEN,
        price=10.0,
        volume=1000,
        dt=datetime.now(),
    )
    
    print(f"  成交价格: {trade.price:.2f}")
    print(f"  成交数量: {trade.volume}")
    print(f"  手续费: {trade.commission:.2f}")
    print(f"  可用资金: {portfolio.account.available:,.2f}")
    
    # 检查持仓
    pos = portfolio.get_position("600000", "SH", PositionSide.LONG)
    print(f"\n[持仓状态]")
    print(f"  持仓数量: {pos.volume}")
    print(f"  持仓成本: {pos.cost:,.2f}")
    print(f"  平均成本: {pos.avg_price:.2f}")
    
    # 更新价格
    portfolio.update_prices({"600000": 11.0})
    print(f"\n[价格更新到 11.0]")
    print(f"  浮动盈亏: {pos.pnl:,.2f}")
    print(f"  当前权益: {portfolio.get_equity():,.2f}")
    
    # 模拟平仓
    print(f"\n[模拟卖出]")
    trade = portfolio.update_trade(
        order_id="O002",
        symbol="600000",
        exchange="SH",
        direction=Direction.SHORT,
        offset=Offset.CLOSE,
        price=11.0,
        volume=1000,
        dt=datetime.now(),
    )
    
    print(f"  成交价格: {trade.price:.2f}")
    print(f"  手续费: {trade.commission:.2f}")
    
    # 最终状态
    summary = portfolio.get_summary()
    print(f"\n[最终状态]")
    print(f"  最终权益: {summary['equity']:,.2f}")
    print(f"  总盈亏: {summary['total_pnl']:,.2f}")
    print(f"  收益率: {summary['return_rate']:.2%}")
    print(f"  总手续费: {summary['commission']:.2f}")
    
    print("\n✓ 组合管理测试通过")


def test_broker():
    """测试模拟经纪商"""
    print("\n" + "=" * 60)
    print("模拟经纪商测试")
    print("=" * 60)
    
    # 创建组合和经纪商
    portfolio = Portfolio(initial_capital=100_000.0)
    broker = SimulatedBroker(
        portfolio=portfolio,
        fill_mode=FillMode.NEXT_BAR_OPEN,
    )
    
    # 发送订单
    print("\n[发送买入订单]")
    order = broker.send_order(
        symbol="600000",
        exchange="SH",
        direction=Direction.LONG,
        offset=Offset.OPEN,
        price=10.0,
        volume=100,
        dt=datetime.now(),
    )
    
    print(f"  订单ID: {order.order_id}")
    print(f"  订单状态: {order.status.value}")
    print(f"  待成交订单数: {len(broker.pending_orders)}")
    
    # 模拟K线推送，触发撮合
    print("\n[推送K线，触发撮合]")
    bar = BarSnapshot(
        symbol="600000",
        exchange="SH",
        datetime=datetime.now(),
        open=10.1,
        high=10.5,
        low=9.9,
        close=10.2,
        volume=500000,
    )
    broker.on_bar(bar)
    
    print(f"  订单状态: {order.status.value}")
    print(f"  已成交数量: {order.traded}")
    print(f"  待成交订单数: {len(broker.pending_orders)}")
    
    # 统计
    stats = broker.get_statistics()
    print(f"\n[经纪商统计]")
    print(f"  总订单数: {stats['total_orders']}")
    print(f"  已成交: {stats['filled_orders']}")
    print(f"  成交率: {stats['fill_rate']:.0%}")
    
    print("\n✓ 模拟经纪商测试通过")


def test_analyzer():
    """测试绩效分析"""
    print("\n" + "=" * 60)
    print("绩效分析测试")
    print("=" * 60)
    
    # 创建组合并模拟交易
    portfolio = Portfolio(initial_capital=100_000.0)
    
    # 模拟每日权益变化
    import random
    random.seed(42)
    
    base_date = datetime(2024, 1, 1)
    equity = 100_000.0
    
    for i in range(100):
        # 随机日收益
        daily_return = random.gauss(0.001, 0.02)
        equity = equity * (1 + daily_return)
        
        # 记录
        result = portfolio.settle_daily(
            date=base_date + timedelta(days=i),
            prices={},
        )
        portfolio.equity_curve[-1] = equity
    
    # 分析
    analyzer = PerformanceAnalyzer()
    result = analyzer.analyze(
        portfolio=portfolio,
        strategy_name="TestStrategy",
        start_date=base_date,
        end_date=base_date + timedelta(days=99),
    )
    
    print(f"\n[绩效指标]")
    print(f"  总收益率: {result.total_return:.2%}")
    print(f"  年化收益率: {result.annual_return:.2%}")
    print(f"  最大回撤: {result.max_drawdown:.2%}")
    print(f"  夏普比率: {result.sharpe_ratio:.2f}")
    print(f"  索提诺比率: {result.sortino_ratio:.2f}")
    print(f"  年化波动率: {result.volatility:.2%}")
    
    print("\n✓ 绩效分析测试通过")


def test_backtest_engine():
    """测试回测引擎"""
    print("\n" + "=" * 60)
    print("回测引擎测试")
    print("=" * 60)
    
    # 生成测试数据
    print("\n[生成测试数据]")
    bars = generate_test_bars(
        symbol="600000",
        exchange=Exchange.SH,
        days=200,
        start_price=10.0,
    )
    print(f"  生成 {len(bars)} 根K线")
    print(f"  日期范围: {bars[0].datetime.date()} ~ {bars[-1].datetime.date()}")
    print(f"  价格范围: {min(b.close for b in bars):.2f} ~ {max(b.close for b in bars):.2f}")
    
    # 创建回测引擎
    print("\n[创建回测引擎]")
    config = BacktestConfig(
        initial_capital=1_000_000.0,
        commission_rate=0.0003,
        slippage=0.0001,
    )
    engine = BacktestEngine(config)
    
    # 设置策略
    engine.set_strategy(
        SimpleMACrossStrategy,
        settings={
            "fast_period": 5,
            "slow_period": 20,
            "trade_volume": 1000,
        }
    )
    print("  策略: SimpleMACrossStrategy")
    print("  参数: fast=5, slow=20, volume=1000")
    
    # 添加数据
    engine.add_data("600000", Exchange.SH, bars)
    
    # 运行回测
    print("\n[运行回测]")
    result = engine.run(show_progress=False)
    
    # 输出结果
    print("\n[回测完成]")
    print(f"  初始资金: {result.initial_capital:,.2f}")
    print(f"  最终权益: {result.final_equity:,.2f}")
    print(f"  总收益率: {result.total_return:.2%}")
    print(f"  年化收益率: {result.annual_return:.2%}")
    print(f"  最大回撤: {result.max_drawdown:.2%}")
    print(f"  夏普比率: {result.sharpe_ratio:.2f}")
    print(f"  总交易次数: {result.total_trades}")
    print(f"  胜率: {result.win_rate:.2%}")
    
    # 检查统计
    stats = engine.get_statistics()
    print(f"\n[引擎统计]")
    print(f"  处理K线数: {stats['bar_count']}")
    print(f"  信号数: {stats['signal_count']}")
    print(f"  成交数: {stats['trade_count']}")
    
    print("\n✓ 回测引擎测试通过")


def test_full_backtest():
    """完整回测测试"""
    print("\n" + "=" * 60)
    print("完整策略回测演示")
    print("=" * 60)
    
    # 生成趋势性数据（更容易盈利）
    print("\n[生成趋势性测试数据]")
    
    import random
    random.seed(123)
    
    bars = []
    price = 10.0
    base_date = datetime(2024, 1, 1)
    
    # 生成带趋势的数据
    for i in range(250):  # 一年
        # 趋势 + 噪声
        if i < 50:
            trend = 0.002  # 上涨
        elif i < 100:
            trend = -0.001  # 小幅下跌
        elif i < 180:
            trend = 0.003  # 强势上涨
        else:
            trend = -0.002  # 下跌
        
        change = trend + random.gauss(0, 0.015)
        price = price * (1 + change)
        
        open_price = price * (1 + random.uniform(-0.005, 0.005))
        high_price = max(open_price, price) * (1 + random.uniform(0, 0.01))
        low_price = min(open_price, price) * (1 - random.uniform(0, 0.01))
        
        bar = BarData(
            symbol="600000",
            exchange=Exchange.SH,
            datetime=base_date + timedelta(days=i),
            interval=Interval.DAILY,
            open=round(open_price, 2),
            high=round(high_price, 2),
            low=round(low_price, 2),
            close=round(price, 2),
            volume=random.randint(500000, 2000000),
            open_interest=0,
        )
        bars.append(bar)
    
    print(f"  数据点数: {len(bars)}")
    print(f"  起始价格: {bars[0].close:.2f}")
    print(f"  结束价格: {bars[-1].close:.2f}")
    print(f"  买入持有收益: {(bars[-1].close / bars[0].close - 1):.2%}")
    
    # 回测
    print("\n[运行回测]")
    config = BacktestConfig(
        initial_capital=1_000_000.0,
        commission_rate=0.0003,
        slippage=0.0001,
    )
    
    engine = BacktestEngine(config)
    engine.set_strategy(SimpleMACrossStrategy, {
        "fast_period": 5,
        "slow_period": 20,
        "trade_volume": 5000,  # 每次买入5000股
    })
    engine.add_data("600000", Exchange.SH, bars)
    
    # 禁用日志，只显示最终结果
    logs = []
    engine.on_log_callback = lambda msg: logs.append(msg)
    
    result = engine.run(show_progress=False)
    
    # 输出报告
    print(result.print_report())
    
    # 显示交易记录
    trades = engine.get_trades()
    if trades:
        print(f"\n[交易记录 (前10笔)]")
        for i, trade in enumerate(trades[:10]):
            print(f"  {i+1}. {trade.datetime.strftime('%Y-%m-%d')} | "
                  f"{trade.direction.value} {trade.offset.value} | "
                  f"价格: {trade.price:.2f} | 数量: {trade.volume}")
    
    print("\n✓ 完整回测测试通过")


def main():
    """运行所有测试"""
    print("🚀 QuantTrader 回测引擎单元测试 🚀")
    
    try:
        # 测试组合管理
        test_portfolio()
        
        # 测试模拟经纪商
        test_broker()
        
        # 测试绩效分析
        test_analyzer()
        
        # 测试回测引擎
        test_backtest_engine()
        
        # 完整回测演示
        test_full_backtest()
        
        print("\n" + "=" * 60)
        print("所有测试完成!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
