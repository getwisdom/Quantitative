# 系统设计文档 (System Design Document)

## 文档信息

| 属性 | 值 |
|------|------|
| 项目名称 | QuantTrader - 量化交易软件 |
| 文档版本 | v1.2.5 |
| 创建日期 | 2026-01-21 |
| 最后更新 | 2026-01-22 |
| 编写人员 | 开发团队 |
| 文档状态 | 已发布 |

---

## 1. 系统概述

### 1.1 设计目标

- **高性能**: 支持大规模数据处理和快速回测
- **高可靠**: 稳定运行，异常处理完善
- **可扩展**: 模块化设计，易于功能扩展
- **易维护**: 代码清晰，文档完整

### 1.2 系统架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              表示层 (Presentation Layer)                     │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                           PyQt6 界面                                  │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │   │
│  │  │ 主窗口   │  │ K线图表  │  │ 策略编辑 │  │ 回测视图 │  │ 交易面板 │    │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘    │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              业务逻辑层 (Business Layer)                     │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌─────────────┐  │
│  │   数据引擎     │  │   策略引擎     │  │   回测引擎     │  │  交易引擎   │  │
│  │  DataEngine   │  │ StrategyEngine│  │ BacktestEngine│  │ TradeEngine │  │
│  └───────────────┘  └───────────────┘  └───────────────┘  └─────────────┘  │
│                                                                              │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                   │
│  │   风险引擎     │  │   事件引擎     │  │   日志引擎     │                   │
│  │  RiskEngine   │  │  EventEngine  │  │  LogEngine    │                   │
│  └───────────────┘  └───────────────┘  └───────────────┘                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              数据访问层 (Data Access Layer)                  │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌─────────────┐  │
│  │  数据库接口    │  │  文件系统接口  │  │  缓存管理器   │  │  配置管理器 │   │
│  │ DatabaseAPI   │  │  FileSystem   │  │ CacheManager  │  │ConfigManager│  │
│  └───────────────┘  └───────────────┘  └───────────────┘  └─────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              外部接口层 (External Interface Layer)           │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                   │
│  │   数据源适配器  │  │   交易接口适配器│  │   消息推送接口 │                   │
│  │ DataAdapter   │  │ TradeAdapter  │  │ NotifyAdapter │                   │
│  │  - Tushare    │  │  - CTP        │  │  - Email      │                   │
│  │  - AKShare    │  │  - XTP        │  │  - WeChat     │                   │
│  │  - 新浪       │  │  - 模拟       │  │  - Telegram   │                   │
│  └───────────────┘  └───────────────┘  └───────────────┘                   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 模块设计

### 2.1 核心模块设计

#### 2.1.1 事件引擎 (EventEngine)

事件引擎是整个系统的核心，采用观察者模式实现模块间的解耦通信。

```python
# 事件类型定义
class EventType(Enum):
    TICK = "tick"              # 行情数据
    BAR = "bar"                # K线数据
    ORDER = "order"            # 订单事件
    TRADE = "trade"            # 成交事件
    POSITION = "position"      # 持仓更新
    ACCOUNT = "account"        # 账户更新
    LOG = "log"                # 日志事件
    TIMER = "timer"            # 定时器事件
    STRATEGY = "strategy"      # 策略事件
```

**类图**:
```
┌─────────────────────────────────────────┐
│              EventEngine                 │
├─────────────────────────────────────────┤
│ - _queue: Queue[Event]                  │
│ - _active: bool                         │
│ - _thread: Thread                       │
│ - _handlers: Dict[EventType, List]      │
├─────────────────────────────────────────┤
│ + start()                               │
│ + stop()                                │
│ + put(event: Event)                     │
│ + register(type: EventType, handler)    │
│ + unregister(type: EventType, handler)  │
└─────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────┐
│                Event                     │
├─────────────────────────────────────────┤
│ - type: EventType                       │
│ - data: Any                             │
│ - timestamp: datetime                   │
└─────────────────────────────────────────┘
```

#### 2.1.2 数据引擎 (DataEngine)

负责数据的获取、存储和分发。

```
┌─────────────────────────────────────────┐
│              DataEngine                  │
├─────────────────────────────────────────┤
│ - _event_engine: EventEngine            │
│ - _data_adapters: Dict[str, DataAdapter]│
│ - _database: Database                   │
│ - _cache: Dict[str, DataFrame]          │
├─────────────────────────────────────────┤
│ + subscribe(symbols: List[str])         │
│ + unsubscribe(symbols: List[str])       │
│ + get_history(symbol, start, end)       │
│ + download_data(symbol, start, end)     │
│ + save_data(data: DataFrame)            │
│ + load_data(symbol, start, end)         │
└─────────────────────────────────────────┘
```

#### 2.1.3 策略引擎 (StrategyEngine)

管理策略的加载、运行和生命周期。

```
┌─────────────────────────────────────────┐
│            StrategyEngine                │
├─────────────────────────────────────────┤
│ - _event_engine: EventEngine            │
│ - _strategies: Dict[str, Strategy]      │
│ - _data_engine: DataEngine              │
├─────────────────────────────────────────┤
│ + load_strategy(path: str)              │
│ + unload_strategy(name: str)            │
│ + start_strategy(name: str)             │
│ + stop_strategy(name: str)              │
│ + get_strategy(name: str) -> Strategy   │
│ + list_strategies() -> List[str]        │
└─────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────┐
│           StrategyBase                   │
├─────────────────────────────────────────┤
│ # 策略名称                              │
│ + name: str                             │
│ # 策略参数                              │
│ + parameters: Dict                      │
├─────────────────────────────────────────┤
│ + on_init()                             │
│ + on_start()                            │
│ + on_stop()                             │
│ + on_tick(tick: TickData)               │
│ + on_bar(bar: BarData)                  │
│ + on_order(order: Order)                │
│ + on_trade(trade: Trade)                │
│ + buy(symbol, price, volume)            │
│ + sell(symbol, price, volume)           │
└─────────────────────────────────────────┘
```

#### 2.1.4 回测引擎 (BacktestEngine)

基于事件驱动的高性能回测引擎。

```
┌─────────────────────────────────────────┐
│           BacktestEngine                 │
├─────────────────────────────────────────┤
│ - _strategy: StrategyBase               │
│ - _data: DataFrame                      │
│ - _portfolio: Portfolio                 │
│ - _broker: BacktestBroker               │
│ - _analyzer: PerformanceAnalyzer        │
├─────────────────────────────────────────┤
│ + set_strategy(strategy)                │
│ + set_data(data: DataFrame)             │
│ + set_capital(capital: float)           │
│ + set_commission(rate: float)           │
│ + set_slippage(slippage: float)         │
│ + run()                                 │
│ + get_result() -> BacktestResult        │
│ + generate_report() -> str              │
└─────────────────────────────────────────┘
```

#### 2.1.5 交易引擎 (TradeEngine)

处理实盘交易的订单执行。

```
┌─────────────────────────────────────────┐
│             TradeEngine                  │
├─────────────────────────────────────────┤
│ - _event_engine: EventEngine            │
│ - _trade_adapter: TradeAdapter          │
│ - _orders: Dict[str, Order]             │
│ - _positions: Dict[str, Position]       │
├─────────────────────────────────────────┤
│ + connect(config: Dict)                 │
│ + disconnect()                          │
│ + send_order(order: OrderRequest)       │
│ + cancel_order(order_id: str)           │
│ + query_orders() -> List[Order]         │
│ + query_positions() -> List[Position]   │
│ + query_account() -> Account            │
└─────────────────────────────────────────┘
```

#### 2.1.6 风险引擎 (RiskEngine)

实时风险监控和控制。

```
┌─────────────────────────────────────────┐
│              RiskEngine                  │
├─────────────────────────────────────────┤
│ - _event_engine: EventEngine            │
│ - _rules: List[RiskRule]                │
│ - _alerts: List[Alert]                  │
├─────────────────────────────────────────┤
│ + add_rule(rule: RiskRule)              │
│ + remove_rule(rule_id: str)             │
│ + check_order(order: Order) -> bool     │
│ + check_position() -> List[Alert]       │
│ + get_risk_metrics() -> RiskMetrics     │
└─────────────────────────────────────────┘
```

---

### 2.2 数据模型设计

#### 2.2.1 行情数据模型

```python
@dataclass
class TickData:
    """Tick数据"""
    symbol: str                 # 证券代码
    exchange: str               # 交易所
    datetime: datetime          # 时间戳
    last_price: float           # 最新价
    volume: int                 # 成交量
    turnover: float             # 成交额
    open_interest: float        # 持仓量（期货）
    
    bid_price_1: float          # 买一价
    bid_volume_1: int           # 买一量
    ask_price_1: float          # 卖一价
    ask_volume_1: int           # 卖一量
    # ... 更多档位


@dataclass
class BarData:
    """K线数据"""
    symbol: str                 # 证券代码
    exchange: str               # 交易所
    datetime: datetime          # 时间戳
    interval: str               # 周期 (1m, 5m, 1h, 1d, etc.)
    
    open: float                 # 开盘价
    high: float                 # 最高价
    low: float                  # 最低价
    close: float                # 收盘价
    volume: int                 # 成交量
    turnover: float             # 成交额
```

#### 2.2.2 订单数据模型

```python
class OrderStatus(Enum):
    """订单状态"""
    PENDING = "pending"         # 待提交
    SUBMITTED = "submitted"     # 已提交
    PARTIAL = "partial"         # 部分成交
    FILLED = "filled"           # 全部成交
    CANCELLED = "cancelled"     # 已撤销
    REJECTED = "rejected"       # 被拒绝


class OrderType(Enum):
    """订单类型"""
    LIMIT = "limit"             # 限价单
    MARKET = "market"           # 市价单
    STOP = "stop"               # 止损单
    STOP_LIMIT = "stop_limit"   # 止损限价单


class Direction(Enum):
    """交易方向"""
    LONG = "long"               # 做多
    SHORT = "short"             # 做空


@dataclass
class Order:
    """订单"""
    order_id: str               # 订单ID
    symbol: str                 # 证券代码
    exchange: str               # 交易所
    direction: Direction        # 方向
    order_type: OrderType       # 类型
    price: float                # 价格
    volume: int                 # 数量
    traded: int                 # 已成交量
    status: OrderStatus         # 状态
    create_time: datetime       # 创建时间
    update_time: datetime       # 更新时间
```

#### 2.2.3 持仓数据模型

```python
@dataclass
class Position:
    """持仓"""
    symbol: str                 # 证券代码
    exchange: str               # 交易所
    direction: Direction        # 方向
    volume: int                 # 持仓量
    frozen: int                 # 冻结量
    price: float                # 持仓均价
    pnl: float                  # 持仓盈亏
    value: float                # 持仓市值
```

#### 2.2.4 账户数据模型

```python
@dataclass
class Account:
    """账户"""
    account_id: str             # 账户ID
    balance: float              # 账户余额
    available: float            # 可用资金
    frozen: float               # 冻结资金
    margin: float               # 保证金（期货）
    commission: float           # 手续费
    pnl: float                  # 当日盈亏
```

---

### 2.3 界面设计

#### 2.3.1 主窗口布局

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 文件(F)  编辑(E)  视图(V)  策略(S)  交易(T)  工具(O)  帮助(H)               │
├─────────────────────────────────────────────────────────────────────────────┤
│ [新建] [打开] [保存] | [运行] [停止] | [回测] | [设置]                       │
├────────────┬────────────────────────────────────────────────────────────────┤
│            │                                                                 │
│  导航面板   │                      主工作区                                   │
│            │  ┌─────────────────────────────────────────────────────────┐  │
│  ├─行情     │  │                                                         │  │
│  │  ├─A股   │  │                      K线图表                            │  │
│  │  ├─期货  │  │                                                         │  │
│  │  └─基金  │  │                                                         │  │
│  ├─策略     │  └─────────────────────────────────────────────────────────┘  │
│  │  ├─策略1 │  ┌───────────────────┬───────────────────────────────────┐  │
│  │  └─策略2 │  │                   │                                    │  │
│  ├─回测     │  │     持仓列表       │            交易记录                 │  │
│  └─交易     │  │                   │                                    │  │
│            │  └───────────────────┴───────────────────────────────────┘  │
├────────────┴────────────────────────────────────────────────────────────────┤
│ 就绪 | 连接状态: 已连接 | CPU: 5% | 内存: 256MB | 2026-01-21 14:30:00       │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 2.3.2 组件层次结构

```
MainWindow
├── MenuBar
│   ├── FileMenu
│   ├── EditMenu
│   ├── ViewMenu
│   ├── StrategyMenu
│   ├── TradeMenu
│   ├── ToolsMenu
│   └── HelpMenu
├── ToolBar
├── CentralWidget
│   ├── NavigationPanel (QTreeView)
│   └── WorkspaceStack (QStackedWidget)
│       ├── MarketView
│       │   ├── CandlestickChart
│       │   ├── VolumeChart
│       │   └── IndicatorCharts
│       ├── StrategyView
│       │   ├── CodeEditor
│       │   └── ParameterPanel
│       ├── BacktestView
│       │   ├── ResultChart
│       │   └── StatisticsPanel
│       └── TradeView
│           ├── PositionTable
│           ├── OrderTable
│           └── TradeTable
├── DockWidgets
│   ├── LogPanel
│   ├── WatchlistPanel
│   └── AccountPanel
└── StatusBar
```

---

## 3. 技术选型

### 3.1 核心依赖

| 组件 | 版本 | 用途 |
|------|------|------|
| Python | 3.10+ | 开发语言 |
| PyQt6 | 6.5+ | GUI框架 |
| pandas | 2.0+ | 数据处理 |
| numpy | 1.24+ | 数值计算 |
| SQLAlchemy | 2.0+ | ORM框架 |
| pyqtgraph | 0.13+ | 高性能图表 |

### 3.2 开发工具

| 工具 | 用途 |
|------|------|
| VS Code / PyCharm | IDE |
| Git | 版本控制 |
| pytest | 单元测试 |
| Black | 代码格式化 |
| mypy | 类型检查 |
| Sphinx | 文档生成 |

---

## 4. 目录结构设计

```
QuantTrader/
├── main.py                     # 程序入口
├── requirements.txt            # 依赖列表
├── setup.py                    # 安装脚本
├── README.md                   # 项目说明
├── LICENSE                     # 许可证
│
├── config/                     # 配置文件
│   ├── default.yaml           # 默认配置
│   ├── logging.yaml           # 日志配置
│   └── strategies/            # 策略配置
│
├── docs/                       # 文档
│   ├── design/                # 设计文档
│   ├── api/                   # API文档
│   └── user_guide/            # 用户手册
│
├── src/                        # 源代码
│   ├── __init__.py
│   │
│   ├── core/                  # 核心模块
│   │   ├── __init__.py
│   │   ├── engine/            # 引擎
│   │   │   ├── __init__.py
│   │   │   ├── event_engine.py
│   │   │   ├── data_engine.py
│   │   │   ├── strategy_engine.py
│   │   │   ├── backtest_engine.py
│   │   │   ├── trade_engine.py
│   │   │   └── risk_engine.py
│   │   ├── data/              # 数据
│   │   │   ├── __init__.py
│   │   │   ├── models.py
│   │   │   ├── database.py
│   │   │   └── adapters/
│   │   │       ├── __init__.py
│   │   │       ├── base.py
│   │   │       ├── tushare_adapter.py
│   │   │       └── akshare_adapter.py
│   │   └── constants.py       # 常量定义
│   │
│   ├── strategy/              # 策略模块
│   │   ├── __init__.py
│   │   ├── base.py            # 策略基类
│   │   ├── indicators.py      # 技术指标
│   │   └── templates/         # 策略模板
│   │       ├── __init__.py
│   │       ├── ma_cross.py
│   │       └── momentum.py
│   │
│   ├── backtest/              # 回测模块
│   │   ├── __init__.py
│   │   ├── broker.py          # 模拟经纪商
│   │   ├── portfolio.py       # 组合管理
│   │   └── analyzer.py        # 结果分析
│   │
│   ├── trade/                 # 交易模块
│   │   ├── __init__.py
│   │   ├── adapters/          # 交易接口
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── ctp_adapter.py
│   │   │   └── simulation.py
│   │   └── order_manager.py   # 订单管理
│   │
│   ├── ui/                    # 界面模块
│   │   ├── __init__.py
│   │   ├── main_window.py     # 主窗口
│   │   ├── widgets/           # 自定义组件
│   │   │   ├── __init__.py
│   │   │   ├── chart.py       # K线图表
│   │   │   ├── code_editor.py # 代码编辑器
│   │   │   └── data_table.py  # 数据表格
│   │   ├── views/             # 视图页面
│   │   │   ├── __init__.py
│   │   │   ├── market_view.py
│   │   │   ├── strategy_view.py
│   │   │   ├── backtest_view.py
│   │   │   └── trade_view.py
│   │   ├── dialogs/           # 对话框
│   │   │   ├── __init__.py
│   │   │   ├── settings.py
│   │   │   └── about.py
│   │   ├── resources/         # 资源文件
│   │   │   ├── icons/
│   │   │   ├── styles/
│   │   │   └── resources.qrc
│   │   └── themes/            # 主题
│   │       ├── __init__.py
│   │       ├── light.py
│   │       └── dark.py
│   │
│   └── utils/                 # 工具模块
│       ├── __init__.py
│       ├── logger.py          # 日志
│       ├── config.py          # 配置
│       ├── crypto.py          # 加密
│       └── helpers.py         # 辅助函数
│
├── tests/                      # 测试代码
│   ├── __init__.py
│   ├── test_event_engine.py
│   ├── test_data_engine.py
│   ├── test_strategy.py
│   └── test_backtest.py
│
├── data/                       # 数据目录
│   ├── market/                # 行情数据
│   └── backtest/              # 回测结果
│
├── logs/                       # 日志目录
│
└── strategies/                 # 用户策略目录
    └── my_strategy.py
```

---

## 5. 接口设计

### 5.1 数据源接口规范

```python
from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime
import pandas as pd


class DataAdapterBase(ABC):
    """数据源适配器基类"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """数据源名称"""
        pass
    
    @abstractmethod
    def connect(self, **kwargs) -> bool:
        """连接数据源"""
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """断开连接"""
        pass
    
    @abstractmethod
    def get_history(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """获取历史数据"""
        pass
    
    @abstractmethod
    def subscribe(
        self,
        symbols: List[str],
        callback: callable
    ) -> bool:
        """订阅实时行情"""
        pass
    
    @abstractmethod
    def unsubscribe(self, symbols: List[str]) -> bool:
        """取消订阅"""
        pass
```

### 5.2 策略接口规范

```python
from abc import ABC, abstractmethod
from typing import Dict, Any


class StrategyBase(ABC):
    """策略基类"""
    
    # 策略名称
    name: str = "BaseStrategy"
    
    # 策略参数
    parameters: Dict[str, Any] = {}
    
    def __init__(self, engine: "StrategyEngine"):
        self.engine = engine
        self.inited = False
        self.trading = False
    
    @abstractmethod
    def on_init(self) -> None:
        """策略初始化回调"""
        pass
    
    @abstractmethod
    def on_start(self) -> None:
        """策略启动回调"""
        pass
    
    @abstractmethod
    def on_stop(self) -> None:
        """策略停止回调"""
        pass
    
    @abstractmethod
    def on_tick(self, tick: "TickData") -> None:
        """Tick数据回调"""
        pass
    
    @abstractmethod
    def on_bar(self, bar: "BarData") -> None:
        """K线数据回调"""
        pass
    
    def on_order(self, order: "Order") -> None:
        """订单状态回调"""
        pass
    
    def on_trade(self, trade: "Trade") -> None:
        """成交回调"""
        pass
    
    # 交易接口
    def buy(self, symbol: str, price: float, volume: int) -> str:
        """买入"""
        return self.engine.send_order(symbol, Direction.LONG, price, volume)
    
    def sell(self, symbol: str, price: float, volume: int) -> str:
        """卖出"""
        return self.engine.send_order(symbol, Direction.SHORT, price, volume)
    
    def cancel_order(self, order_id: str) -> None:
        """撤销订单"""
        self.engine.cancel_order(order_id)
```

### 5.3 交易接口规范

```python
from abc import ABC, abstractmethod
from typing import List, Optional


class TradeAdapterBase(ABC):
    """交易接口适配器基类"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """接口名称"""
        pass
    
    @abstractmethod
    def connect(self, config: Dict) -> bool:
        """连接交易接口"""
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """断开连接"""
        pass
    
    @abstractmethod
    def send_order(self, request: "OrderRequest") -> str:
        """发送订单，返回订单ID"""
        pass
    
    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """撤销订单"""
        pass
    
    @abstractmethod
    def query_orders(self) -> List["Order"]:
        """查询订单"""
        pass
    
    @abstractmethod
    def query_positions(self) -> List["Position"]:
        """查询持仓"""
        pass
    
    @abstractmethod
    def query_account(self) -> "Account":
        """查询账户"""
        pass
```

---

## 6. 安全设计

### 6.1 敏感信息加密

```python
# 使用cryptography库加密API密钥
from cryptography.fernet import Fernet

class SecureStorage:
    """安全存储"""
    
    def __init__(self, key_file: str):
        self._load_key(key_file)
    
    def encrypt(self, data: str) -> bytes:
        """加密数据"""
        return self.cipher.encrypt(data.encode())
    
    def decrypt(self, data: bytes) -> str:
        """解密数据"""
        return self.cipher.decrypt(data).decode()
```

### 6.2 操作日志审计

所有关键操作都记录到审计日志：
- 登录/登出
- 订单操作
- 策略启停
- 配置修改

---

## 7. 错误处理

### 7.1 异常层次结构

```python
class QuantTraderError(Exception):
    """基础异常类"""
    pass

class DataError(QuantTraderError):
    """数据相关异常"""
    pass

class StrategyError(QuantTraderError):
    """策略相关异常"""
    pass

class TradeError(QuantTraderError):
    """交易相关异常"""
    pass

class ConnectionError(QuantTraderError):
    """连接相关异常"""
    pass
```

### 7.2 错误恢复策略

| 场景 | 处理策略 |
|------|----------|
| 数据源断连 | 自动重连，最多重试3次 |
| 交易接口异常 | 暂停策略，发送告警 |
| 策略运行错误 | 记录日志，隔离策略 |
| 内存不足 | 清理缓存，降级运行 |

---

## 8. 修订历史

| 版本 | 日期 | 修改内容 | 作者 |
|------|------|----------|------|
| v1.0.0 | 2026-01-21 | 初始版本 | 开发团队 |
