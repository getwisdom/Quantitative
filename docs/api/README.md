# QuantTrader API 参考文档

> 版本: v1.2.5 | 更新日期: 2026-01-22

---

## 目录

1. [核心模块](#核心模块)
2. [数据模块](#数据模块)
3. [策略模块](#策略模块)
4. [回测模块](#回测模块)
5. [信号模块](#信号模块)
6. [交易模块](#交易模块)
7. [风控模块](#风控模块)
8. [通知模块](#通知模块)

---

## 核心模块

### EventEngine - 事件引擎

**模块路径**: `src.core.engine.event_engine`

```python
from src.core.engine import EventEngine, Event, EventType

# 创建事件引擎
engine = EventEngine()

# 注册事件处理器
def on_bar(event: Event):
    bar = event.data
    print(f"收到K线: {bar.symbol} @ {bar.close}")

engine.register(EventType.BAR, on_bar)

# 启动引擎
engine.start()

# 发送事件
event = Event(type=EventType.BAR, data=bar_data)
engine.put(event)

# 停止引擎
engine.stop()
```

**方法列表**:

| 方法 | 参数 | 返回值 | 说明 |
|------|------|--------|------|
| `start()` | - | None | 启动事件引擎 |
| `stop()` | - | None | 停止事件引擎 |
| `put(event)` | Event | None | 发送事件 |
| `register(type, handler)` | EventType, Callable | None | 注册事件处理器 |
| `unregister(type, handler)` | EventType, Callable | None | 注销事件处理器 |
| `register_general(handler)` | Callable | None | 注册通用处理器 |
| `get_stats()` | - | Dict | 获取统计信息 |

### DataManager - 统一数据管理器 (v1.2.5新增)

**模块路径**: `src.core.data_manager`

```python
from src.core.data_manager import (
    DataManager, 
    get_data_manager,
    get_quote, 
    get_kline, 
    get_stock_name,
    get_watchlist
)

# 获取单例实例
dm = get_data_manager()

# 启动数据服务
dm.start(refresh_interval=3.0)

# 获取实时行情
quote = dm.get_quote("600519")
print(f"最新价: {quote.price}, 涨跌: {quote.change_pct:.2f}%")

# 批量获取行情
quotes = dm.get_quotes(["600519", "000858", "601318"])

# 获取K线数据
kline = dm.get_kline("600519", period="daily", days=120)

# 自选股管理
dm.add_to_watchlist("600519")
dm.remove_from_watchlist("000001")
watchlist = dm.get_watchlist()

# 订阅数据更新
def on_quote_update(quotes):
    for code, quote in quotes.items():
        print(f"{code}: {quote.price}")

dm.subscribe(callback=on_quote_update, subscriber_id="my_module")

# 便捷函数
quote = get_quote("600519")
kline = get_kline("600519", period="daily", days=60)
name = get_stock_name("600519")  # 返回: "贵州茅台酒"
```

**StockQuote 数据类**:

```python
@dataclass
class StockQuote:
    code: str           # 股票代码
    name: str           # 股票名称
    price: float        # 最新价
    open: float         # 开盘价
    high: float         # 最高价
    low: float          # 最低价
    pre_close: float    # 昨收价
    volume: int         # 成交量(股)
    amount: float       # 成交额(元)
    bid_price: float    # 买一价
    ask_price: float    # 卖一价
    timestamp: datetime # 时间戳
    
    @property
    def change(self) -> float:      # 涨跌额
    @property
    def change_pct(self) -> float:  # 涨跌幅
    @property
    def amplitude(self) -> float:   # 振幅
    @property
    def is_limit_up(self) -> bool:  # 是否涨停
    @property
    def is_limit_down(self) -> bool: # 是否跌停
```

### 网络请求封装 (v1.2.5新增)

**模块路径**: `src.core.network`

```python
from src.core.network import (
    retry,           # 重试装饰器
    cached,          # 缓存装饰器
    RequestCache,    # 请求缓存类
    MultiSourceFetcher,  # 多源获取器
    get_stock_history_cached,
    get_realtime_quotes_cached
)

# 使用重试装饰器
@retry(max_retries=3, delay=1.0, backoff=2.0)
def fetch_data():
    return requests.get("https://api.example.com/data")

# 使用缓存装饰器
@cached(ttl=60)  # 缓存60秒
def get_stock_info(code: str):
    return akshare.stock_individual_info_em(symbol=code)

# 多源数据获取
fetcher = MultiSourceFetcher()
fetcher.register_source("akshare", akshare_fetch_func, priority=1)
fetcher.register_source("sina", sina_fetch_func, priority=2)
data = fetcher.fetch("600519")  # 自动故障切换
```

---

## 数据模块

### DataEngine - 数据引擎

**模块路径**: `src.core.data.data_engine`

```python
from src.core.data import DataEngine
from src.core.data.adapters import AKShareAdapter
from src.core.constants import Exchange, Interval
from datetime import datetime

# 创建数据引擎
engine = DataEngine()

# 添加适配器
adapter = AKShareAdapter()
engine.add_adapter(adapter, is_default=True)

# 启动引擎
engine.start()

# 连接数据源
engine.connect_adapter("akshare")

# 获取历史数据
bars = engine.get_history(
    symbol="600519",
    exchange=Exchange.SSE,
    interval=Interval.DAILY,
    start=datetime(2024, 1, 1),
    end=datetime(2024, 12, 31)
)

# 获取DataFrame格式
df = engine.get_history_df("600519", Exchange.SSE, Interval.DAILY, start, end)

# 获取合约列表
contracts = engine.get_all_contracts(Exchange.SSE)
```

### BarData - K线数据模型

**模块路径**: `src.core.data.models`

```python
from dataclasses import dataclass
from datetime import datetime
from src.core.constants import Exchange, Interval

@dataclass
class BarData:
    symbol: str              # 股票代码
    exchange: Exchange       # 交易所
    datetime: datetime       # 时间
    interval: Interval       # K线周期
    open: float              # 开盘价
    high: float              # 最高价
    low: float               # 最低价
    close: float             # 收盘价
    volume: int              # 成交量
    open_interest: int = 0   # 持仓量（期货）
    amount: float = 0.0      # 成交额
```

---

## 策略模块

### StrategyBase - 策略基类

**模块路径**: `src.strategy.base`

```python
from src.strategy.base import StrategyBase
from src.core.data.models import BarData

class MyStrategy(StrategyBase):
    """自定义策略"""
    
    # 策略参数
    parameters = ["fast_period", "slow_period"]
    
    def __init__(self, engine, name, symbols, settings=None):
        super().__init__(engine, name, symbols, settings)
        self.fast_period = settings.get("fast_period", 5)
        self.slow_period = settings.get("slow_period", 20)
        self.fast_ma = []
        self.slow_ma = []
    
    def on_init(self):
        """初始化回调"""
        self.log("策略初始化")
    
    def on_start(self):
        """启动回调"""
        self.log("策略启动")
    
    def on_stop(self):
        """停止回调"""
        self.log("策略停止")
    
    def on_bar(self, bar: BarData):
        """K线回调 - 核心交易逻辑"""
        # 更新均线
        self.update_ma(bar.close)
        
        # 检查信号
        if self.check_golden_cross():
            self.buy(bar.symbol, bar.close, 100)
        elif self.check_death_cross():
            self.sell(bar.symbol, bar.close, 100)
    
    def on_tick(self, tick):
        """Tick回调"""
        pass
```

**方法列表**:

| 方法 | 参数 | 返回值 | 说明 |
|------|------|--------|------|
| `buy(symbol, price, volume)` | str, float, int | str | 买入，返回订单ID |
| `sell(symbol, price, volume)` | str, float, int | str | 卖出，返回订单ID |
| `get_pos(symbol)` | str | int | 获取持仓数量 |
| `cancel_order(order_id)` | str | bool | 撤销订单 |
| `log(msg)` | str | None | 记录日志 |

### 技术指标库

**模块路径**: `src.strategy.indicators`

```python
from src.strategy.indicators import (
    sma, ema, wma,           # 移动平均线
    macd, rsi,               # 趋势/震荡指标
    bollinger_bands, atr,    # 波动率指标
    crossover, crossunder,   # 交叉判断
    highest, lowest          # 区间极值
)

# 计算SMA
ma5 = sma(closes, 5)
ma20 = sma(closes, 20)

# 计算MACD
dif, dea, macd_bar = macd(closes, 12, 26, 9)

# 计算RSI
rsi14 = rsi(closes, 14)

# 计算布林带
upper, middle, lower = bollinger_bands(closes, 20, 2.0)

# 判断金叉
if crossover(ma5, ma20):
    print("金叉信号")
```

**指标函数列表**:

| 函数 | 参数 | 返回值 | 说明 |
|------|------|--------|------|
| `sma(data, period)` | List, int | List | 简单移动平均 |
| `ema(data, period)` | List, int | List | 指数移动平均 |
| `wma(data, period)` | List, int | List | 加权移动平均 |
| `macd(data, fast, slow, signal)` | List, int, int, int | Tuple | MACD指标 |
| `rsi(data, period)` | List, int | List | RSI指标 |
| `bollinger_bands(data, period, std)` | List, int, float | Tuple | 布林带 |
| `atr(high, low, close, period)` | List, List, List, int | List | 真实波幅 |
| `crossover(a, b)` | List, List | bool | 上穿判断 |
| `crossunder(a, b)` | List, List | bool | 下穿判断 |

---

## 回测模块

### BacktestEngine - 回测引擎

**模块路径**: `src.backtest.engine`

```python
from src.backtest.engine import BacktestEngine, BacktestConfig
from src.backtest.broker import FillMode
from src.strategy.templates.ma_cross import MACrossStrategy
from src.core.constants import Exchange
from datetime import datetime

# 配置回测
config = BacktestConfig(
    initial_capital=1_000_000,   # 初始资金
    commission_rate=0.00025,     # 佣金率（万2.5）
    slippage=0.0001,             # 滑点
    fill_mode=FillMode.NEXT_BAR_OPEN,  # 撮合模式
)

# 创建回测引擎
engine = BacktestEngine(config)

# 设置策略
engine.set_strategy(
    MACrossStrategy,
    settings={"short_window": 5, "long_window": 20}
)

# 添加数据
engine.add_data("600519", Exchange.SSE, bars)

# 运行回测
result = engine.run(
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 12, 31),
    show_progress=True
)

# 查看结果
print(f"总收益率: {result.total_return:.2%}")
print(f"夏普比率: {result.sharpe_ratio:.2f}")
print(f"最大回撤: {result.max_drawdown:.2%}")
print(f"胜率: {result.win_rate:.2%}")
```

### BacktestResult - 回测结果

```python
@dataclass
class BacktestResult:
    # 基本信息
    strategy_name: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_capital: float
    
    # 收益指标
    total_return: float          # 总收益率
    annual_return: float         # 年化收益率
    
    # 风险指标
    max_drawdown: float          # 最大回撤
    max_drawdown_duration: int   # 最大回撤持续天数
    volatility: float            # 年化波动率
    
    # 风险调整收益
    sharpe_ratio: float          # 夏普比率
    sortino_ratio: float         # 索提诺比率
    calmar_ratio: float          # 卡玛比率
    
    # 交易统计
    total_trades: int            # 总交易次数
    win_rate: float              # 胜率
    profit_factor: float         # 盈亏比
    avg_profit: float            # 平均盈利
    avg_loss: float              # 平均亏损
    max_consecutive_wins: int    # 最大连胜
    max_consecutive_losses: int  # 最大连亏
```

---

## 信号模块

### MarketScanner - 智能选股 (v1.2.5增强)

**模块路径**: `src.signal.market_scanner`

```python
from src.signal.market_scanner import (
    MarketScanner,
    create_default_scanner,
    TradingSignal,
    FilterRule,
    PriceChangeFilter,
    VolumeFilter
)

# 创建默认扫描器
scanner = create_default_scanner()

# 或自定义配置
scanner = MarketScanner(scan_interval=30, save_history=True)

# 添加自定义过滤规则
scanner.add_filter(PriceChangeFilter(min_change=1.0, max_change=7.0))
scanner.add_filter(VolumeFilter(min_amount=5000))  # 成交额>5000万

# 设置信号回调
def on_signal(signal: TradingSignal):
    print(f"{signal.name} [{signal.code}]: {signal.score}分")
    print(f"  涨幅: {signal.change_pct:.2f}%")
    print(f"  成交额: {signal.amount/10000:.0f}万")
    print(f"  理由: {signal.reasons}")

scanner.set_signal_callback(on_signal)

# 启动扫描
scanner.start()

# 手动执行一次扫描
results = scanner.scan()
```

**历史数据API (v1.2.5新增)**:

```python
# 获取有历史数据的日期列表
dates = scanner.get_history_dates()
# 返回: ['2026-01-20', '2026-01-21', '2026-01-22']

# 获取每日汇总
summary = scanner.get_daily_summary("2026-01-22")
# 返回: {
#     'date': '2026-01-22',
#     'total_signals': 45,
#     'unique_stocks': 38,
#     'scan_count': 16,
#     'avg_score': 72.5,
#     'top_stocks': ['600519', '000858', ...]
# }

# 获取指定日期的全部信号
signals = scanner.get_signals_by_date("2026-01-22")

# 获取个股历史信号
stock_signals = scanner.get_stock_signal_history("600519", days=30)

# 获取高频出现股票排行
top_stocks = scanner.get_top_stocks(days=7, top_n=20)
# 返回: [
#     {'code': '600519', 'name': '贵州茅台酒', 'count': 12, 'avg_score': 78.5},
#     {'code': '000858', 'name': '五粮液', 'count': 10, 'avg_score': 75.2},
#     ...
# ]

# 生成每日分析报告
report = scanner.generate_daily_report("2026-01-22")
print(report)

# 清理过期历史数据
deleted_count = scanner.clean_old_history(keep_days=90)
```

**数据存储结构**:

```
data/scanner_history/
├── signals/                    # 原始信号记录
│   ├── 2026-01-22_143548.json  # 时间戳命名
│   ├── 2026-01-22_143657.json
│   └── ...
├── daily/                      # 每日汇总
│   ├── 2026-01-20.json
│   ├── 2026-01-21.json
│   └── 2026-01-22.json
└── analysis/                   # 分析报告
    └── report_2026-01-22.txt
```

### RealtimeAdvisor - 实时买卖推荐

**模块路径**: `src.signal.realtime_advisor`

```python
from src.signal.realtime_advisor import (
    RealtimeAdvisor,
    TradeRecommendation,
    RecommendationType,
    AdvisorConfig,
    get_advisor,
    analyze_stock,
    get_watchlist_recommendations
)

# 创建推荐器
config = AdvisorConfig(
    min_confidence=60,      # 最低置信度
    strong_buy_threshold=80,  # 强烈买入阈值
    strong_sell_threshold=20  # 强烈卖出阈值
)
advisor = RealtimeAdvisor(config)

# 添加监控股票
advisor.add_stock("600519")
advisor.add_stock("000858")

# 注册推荐回调
def on_recommendation(rec: TradeRecommendation):
    print(f"{rec.icon} [{rec.code}] {rec.name}")
    print(f"  推荐: {rec.recommendation.value}")
    print(f"  置信度: {rec.confidence}%")
    print(f"  理由: {rec.reasons}")
    print(f"  风险提示: {rec.risks}")

advisor.register_callback(on_recommendation)

# 启动自动分析
advisor.start()

# 获取全部推荐
recommendations = advisor.get_recommendations()

# 只获取买入推荐
buy_recs = advisor.get_buy_recommendations()

# 只获取卖出推荐
sell_recs = advisor.get_sell_recommendations()

# 便捷函数
rec = analyze_stock("600519")
all_recs = get_watchlist_recommendations()
```

**TradeRecommendation 数据类**:

```python
@dataclass
class TradeRecommendation:
    code: str                          # 股票代码
    name: str                          # 股票名称
    recommendation: RecommendationType # 推荐类型
    confidence: float                  # 置信度 (0-100)
    score: float                       # 综合评分
    price: float                       # 当前价格
    reasons: List[str]                 # 推荐理由
    risks: List[str]                   # 风险提示
    signals: List[SignalDetail]        # 信号详情
    timestamp: datetime                # 分析时间
    
    @property
    def is_buy(self) -> bool:          # 是否买入建议
    @property
    def is_sell(self) -> bool:         # 是否卖出建议
    @property
    def icon(self) -> str:             # 推荐图标

class RecommendationType(Enum):
    STRONG_BUY = "强烈买入"    # 置信度 >= 80
    BUY = "买入"              # 置信度 60-80
    HOLD = "持有"             # 置信度 40-60
    SELL = "卖出"             # 置信度 20-40
    STRONG_SELL = "强烈卖出"  # 置信度 < 20
```

### KLineSignalMonitor - K线信号监控

**模块路径**: `src.signal.kline_signal_monitor`

```python
from src.signal.kline_signal_monitor import (
    KLineSignalMonitor, 
    TechnicalSignal, 
    SignalType
)

# 创建监控器
monitor = KLineSignalMonitor(check_interval=60)

# 添加监控股票
monitor.add_stock("600519")  # 贵州茅台
monitor.add_stock("000858")  # 五粮液

# 设置信号回调
def on_signal(signal: TechnicalSignal):
    print(f"{signal.icon} [{signal.code}] {signal.name}")
    print(f"  信号: {signal.signal_type.value}")
    print(f"  价格: {signal.price:.2f}")
    print(f"  涨跌: {signal.change_pct:+.2f}%")
    print(f"  建议: {'买入' if signal.is_buy else '卖出'}")
    print(f"  强度: {signal.strength}")

monitor.set_signal_callback(on_signal)

# 启动后台监控
monitor.start()

# 手动检测单只股票
signals = monitor.check_stock_now("600519")
for signal in signals:
    print(signal.signal_text)

# 停止监控
monitor.stop()
```

---

## 通知模块 (v1.2.5新增)

### NotificationManager - 通知管理器

**模块路径**: `src.core.notification`

```python
from src.core.notification import (
    NotificationManager,
    NotificationConfig,
    NotificationLevel,
    NotificationChannel,
    get_notification_manager,
    notify,
    notify_info,
    notify_warning,
    notify_error,
    notify_success
)

# 获取通知管理器
nm = get_notification_manager()

# 配置通知渠道
config = NotificationConfig(
    # 桌面通知
    enable_desktop=True,
    
    # 微信推送 (Server酱)
    enable_wechat=True,
    wechat_sendkey="your_sendkey",
    
    # 钉钉机器人
    enable_dingtalk=True,
    dingtalk_webhook="https://oapi.dingtalk.com/robot/...",
    dingtalk_secret="your_secret",
    
    # 邮件通知
    enable_email=True,
    email_smtp_server="smtp.qq.com",
    email_smtp_port=587,
    email_sender="your_email@qq.com",
    email_password="your_password",
    email_receivers=["receiver@example.com"],
    
    # 免打扰时间
    quiet_start_time="22:00",
    quiet_end_time="08:00"
)

nm = NotificationManager(config)
nm.start()

# 发送通知
nm.notify(
    title="交易信号",
    message="600519 贵州茅台酒 触发MACD金叉信号",
    level=NotificationLevel.INFO,
    channels=[NotificationChannel.DESKTOP, NotificationChannel.WECHAT]
)

# 发送交易信号通知
nm.notify_signal(
    signal=trading_signal,
    channels=[NotificationChannel.ALL]
)

# 便捷函数
notify_info("系统提示", "回测任务已完成")
notify_warning("风险提醒", "持仓接近止损位")
notify_error("系统错误", "数据获取失败")
notify_success("交易成功", "买入 600519 100股")
```

---

## 常量定义

**模块路径**: `src.core.constants`

```python
from src.core.constants import (
    Exchange,      # 交易所
    Direction,     # 交易方向
    Offset,        # 开平方向
    OrderType,     # 订单类型
    OrderStatus,   # 订单状态
    Interval,      # K线周期
    EventType      # 事件类型
)

# 交易所
Exchange.SSE      # 上海证券交易所
Exchange.SZSE     # 深圳证券交易所

# 交易方向
Direction.LONG    # 做多
Direction.SHORT   # 做空

# 开平方向
Offset.OPEN       # 开仓
Offset.CLOSE      # 平仓

# 订单类型
OrderType.LIMIT   # 限价单
OrderType.MARKET  # 市价单

# K线周期
Interval.MINUTE   # 1分钟
Interval.HOUR     # 1小时
Interval.DAILY    # 日线
Interval.WEEKLY   # 周线
```

---

## 使用示例

### 完整回测示例

```python
from src.backtest.engine import BacktestEngine, BacktestConfig
from src.strategy.templates.ma_cross import MACrossStrategy
from src.core.data import DataEngine
from src.core.data.adapters import AKShareAdapter
from src.core.constants import Exchange, Interval
from datetime import datetime

# 1. 获取历史数据
data_engine = DataEngine()
data_engine.add_adapter(AKShareAdapter(), is_default=True)
data_engine.start()
data_engine.connect_adapter("akshare")

bars = data_engine.get_history(
    symbol="600519",
    exchange=Exchange.SSE,
    interval=Interval.DAILY,
    start=datetime(2023, 1, 1),
    end=datetime(2024, 12, 31)
)

# 2. 配置回测
config = BacktestConfig(
    initial_capital=1_000_000,
    commission_rate=0.00025,  # 万2.5
)

# 3. 运行回测
engine = BacktestEngine(config)
engine.set_strategy(MACrossStrategy, {"short_window": 5, "long_window": 20})
engine.add_data("600519", Exchange.SSE, bars)
result = engine.run()

# 4. 输出结果
print(result.print_report())
```

### K线信号监控示例

```python
from src.signal.kline_signal_monitor import KLineSignalMonitor
import time

# 创建监控器
monitor = KLineSignalMonitor()

# 添加自选股
watchlist = ["600519", "000858", "601318", "000001"]
for code in watchlist:
    monitor.add_stock(code)

# 设置信号回调
def on_signal(signal):
    print(f"\n{'='*50}")
    print(f"📊 技术信号提醒")
    print(f"{'='*50}")
    print(signal.signal_text)
    print(f"描述: {signal.description}")
    print(f"建议: {'👆 考虑买入' if signal.is_buy else '👇 考虑卖出'}")

monitor.set_signal_callback(on_signal)

# 启动监控
monitor.start()

# 保持运行
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    monitor.stop()
    print("监控已停止")
```

### 智能选股历史分析示例 (v1.2.5新增)

```python
from src.signal.market_scanner import create_default_scanner
from datetime import datetime, timedelta

# 创建扫描器
scanner = create_default_scanner()

# 获取过去7天的高频股票
top_stocks = scanner.get_top_stocks(days=7, top_n=10)

print("=== 近7天热门股票 ===")
for i, stock in enumerate(top_stocks, 1):
    print(f"{i}. {stock['code']} {stock['name']}")
    print(f"   出现次数: {stock['count']}")
    print(f"   平均评分: {stock['avg_score']:.1f}")
    print()

# 分析特定股票的历史信号
signals = scanner.get_stock_signal_history("600519", days=30)
print(f"\n=== 600519 近30天信号 ({len(signals)}条) ===")
for signal in signals[:5]:  # 显示最近5条
    print(f"{signal.timestamp}: 评分{signal.score}, {signal.reasons[0]}")

# 生成今日报告
report = scanner.generate_daily_report()
print(report)

# 定期清理历史数据
deleted = scanner.clean_old_history(keep_days=90)
print(f"已清理 {deleted} 条过期数据")
```

### 多模块协同示例 (v1.2.5新增)

```python
from src.core.data_manager import get_data_manager
from src.signal.market_scanner import create_default_scanner
from src.signal.realtime_advisor import RealtimeAdvisor
from src.core.notification import notify_info

# 启动统一数据管理
dm = get_data_manager()
dm.start()

# 启动智能选股
scanner = create_default_scanner()

def on_scanner_signal(signal):
    # 选股信号触发后，加入买卖推荐分析
    advisor.add_stock(signal.code)
    notify_info("选股信号", f"{signal.name} 评分:{signal.score}")

scanner.set_signal_callback(on_scanner_signal)
scanner.start()

# 启动买卖推荐
advisor = RealtimeAdvisor()

def on_recommendation(rec):
    if rec.confidence >= 80:
        notify_info(
            f"强烈{rec.recommendation.value}",
            f"{rec.name} 置信度:{rec.confidence}%"
        )

advisor.register_callback(on_recommendation)
advisor.start()

# 所有模块共享DataManager的数据
# 无需各自独立获取，减少网络请求
```

---

*API文档更新时间: 2026-01-22*