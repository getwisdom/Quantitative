# QuantTrader 用户指南

## 目录

1. [系统概述](#系统概述)
2. [安装与配置](#安装与配置)
3. [功能模块详解](#功能模块详解)
4. [技术指标说明](#技术指标说明)
5. [使用教程](#使用教程)
6. [API参考](#api参考)
7. [常见问题](#常见问题)

---

## 系统概述

**QuantTrader** 是一款专为A股市场设计的量化交易系统，提供以下核心功能：

| 功能类型 | 描述 |
|---------|------|
| 📈 历史回测 | 使用真实历史数据验证策略有效性 |
| 📊 K线监控 | 实时监控技术指标信号（均线、MACD、KDJ等） |
| 🎯 智能选股 | 全市场5000+股票自动筛选 |
| 🔔 实时提醒 | 声音+UI双重提醒，不主动交易 |
| 📉 风险管理 | 仓位计算、回撤控制 |
| 💡 买卖推荐 | 基于多指标融合的智能买卖建议 |

### 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                           UI 层                                 │
│  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐       │
│  │ 仪表板    │ │ K线图表   │ │ 智能选股  │ │ K线信号   │       │
│  │ Dashboard │ │ KLineChart│ │SmartPicker│ │KLineSignal│       │
│  └───────────┘ └───────────┘ └───────────┘ └───────────┘       │
└───────────────────────────┬─────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────────┐
│                      事件引擎 (Event Engine)                     │
│                   发布/订阅模式，异步消息处理                      │
└───────────────────────────┬─────────────────────────────────────┘
                            │
         ┌──────────────────┼──────────────────┐
         │                  │                  │
┌────────▼────────┐  ┌──────▼──────┐  ┌────────▼────────┐
│   策略引擎       │  │  信号引擎   │  │    交易引擎      │
│ Strategy Engine │  │Signal Engine│  │ Trading Engine  │
└────────┬────────┘  └──────┬──────┘  └────────┬────────┘
         │                  │                  │
┌────────▼────────┐  ┌──────▼──────┐  ┌────────▼────────┐
│   回测引擎       │  │ K线信号监控 │  │    风控引擎      │
│ Backtest Engine │  │ KLineMonitor│  │  Risk Engine    │
└─────────────────┘  └─────────────┘  └─────────────────┘
```

---

## 安装与配置

### 环境要求

- Python 3.10+
- Windows / Linux / macOS
- 内存 >= 4GB

### 安装步骤

```bash
# 1. 克隆项目
git clone https://github.com/yourrepo/quanttrader.git
cd quanttrader

# 2. 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows

# 3. 安装依赖
pip install -r requirements.txt
```

### 依赖说明

| 包名 | 版本 | 用途 |
|------|------|------|
| PyQt6 | >= 6.0 | GUI界面 |
| akshare | >= 1.10 | A股数据获取 |
| pandas | >= 1.5 | 数据处理 |
| numpy | >= 1.24 | 数值计算 |
| pyqtgraph | >= 0.13 | K线图表 |

### 配置文件

编辑 `config/default.yaml`：

```yaml
# 交易设置
trading:
  mode: simulation        # simulation(模拟) / live(实盘)
  initial_capital: 1000000  # 初始资金
  commission_rate: 0.00025  # 手续费率 (万2.5)

# 风控设置
risk:
  max_position: 0.3       # 单票最大仓位 30%
  max_drawdown: 0.15      # 最大回撤限制 15%
  daily_loss_limit: 0.03  # 日亏损限制 3%

# 智能选股设置
scanner:
  interval: 60            # 扫描间隔（秒）
  min_change: 1.0         # 最小涨幅 %
  max_change: 7.0         # 最大涨幅 %
  min_amount: 5000        # 最小成交额（万）
  min_turnover: 2.0       # 最小换手率 %
  max_turnover: 25.0      # 最大换手率 %

# K线监控设置
kline_monitor:
  check_interval: 60      # 检测间隔（秒）
  signal_cooldown: 24     # 同一信号冷却时间（小时）
```

---

## 功能模块详解

### 1. 历史回测模块

#### 功能特点

- ✅ 真实历史数据回测（通过 akshare 获取）
- ✅ 精确手续费计算（支持万2.5等自定义费率）
- ✅ FIFO盈亏配对计算
- ✅ 完整绩效报告（收益率、夏普比、最大回撤等）

#### 核心类：`BacktestEngine`

```python
from src.backtest.engine import BacktestEngine
from src.strategy.templates.ma_cross import MACrossStrategy

# 创建回测引擎
engine = BacktestEngine(
    initial_capital=1000000,   # 初始资金100万
    commission_rate=0.00025    # 手续费万2.5
)

# 设置策略
strategy = MACrossStrategy(short_window=5, long_window=20)
engine.set_strategy(strategy)

# 加载数据并运行回测
engine.load_data("600519", "20240101", "20250101")
result = engine.run()

# 查看报告
print(f"总收益率: {result.total_return:.2%}")
print(f"夏普比率: {result.sharpe_ratio:.2f}")
print(f"最大回撤: {result.max_drawdown:.2%}")
```

#### 手续费计算规则

| 费用类型 | 费率 | 最低收费 | 说明 |
|---------|------|---------|------|
| 佣金 | 万2.5 (0.00025) | ￥5 | 买卖双向收取 |
| 印花税 | 千1 (0.001) | - | 仅卖出收取 |
| 过户费 | 万0.2 (0.00002) | - | 上海市场 |

#### 盈亏计算（FIFO配对）

```python
# 示例：
# 买入 100股 @ 10元 -> 成本 1000 + 5(佣金) = 1005元
# 买入 100股 @ 12元 -> 成本 1200 + 5(佣金) = 1205元
# 卖出 150股 @ 15元 -> 
#   - 配对第一笔100股: 盈利 = (15-10)*100 = 500元
#   - 配对第二笔50股:  盈利 = (15-12)*50 = 150元
#   - 总盈利 = 650元 - 卖出佣金 - 印花税
```

---

### 2. K线信号监控模块

#### 功能特点

- ✅ 基于日K线的技术指标分析
- ✅ 多种指标组合：均线、MACD、KDJ、RSI、布林带
- ✅ 24小时信号冷却机制（防止重复提醒）
- ✅ 信号强度分级（1-3级）
- ✅ 只提醒不交易

#### 核心类：`KLineSignalMonitor`

```python
from src.signal.kline_signal_monitor import KLineSignalMonitor

# 创建监控器
monitor = KLineSignalMonitor(check_interval=60)

# 添加监控股票
monitor.add_stock("600519")  # 贵州茅台
monitor.add_stock("000858")  # 五粮液

# 设置信号回调
def on_signal(signal):
    print(f"{signal.icon} {signal.code} {signal.signal_type.value}")
    print(f"  建议: {'买入' if signal.is_buy else '卖出'}")
    print(f"  强度: {'★' * signal.strength}")

monitor.set_signal_callback(on_signal)

# 启动监控（后台线程）
monitor.start()
```

#### 支持的技术指标

| 指标类型 | 买入信号 | 卖出信号 |
|---------|---------|---------|
| **均线** | MA5上穿MA10/MA20/MA60 | MA5下穿MA10/MA20/MA60 |
| **MACD** | DIF上穿DEA（金叉） | DIF下穿DEA（死叉） |
| **KDJ** | K上穿D + J<20超卖 | K下穿D + J>80超买 |
| **RSI** | RSI<30 超卖区 | RSI>70 超买区 |
| **布林带** | 突破上轨（强势） | 跌破下轨（弱势） |
| **价格** | 创20/60日新高 | 创20/60日新低 |
| **成交量** | 放量上涨(>2倍) | 缩量 (<0.5倍) |

#### 信号强度说明

| 强度 | 图标 | 含义 |
|-----|------|------|
| 1级 | 🟡(买) / 🔵(卖) | 弱信号，可关注 |
| 2级 | 🔴(买) / 🟢(卖) | 中等信号，建议操作 |
| 3级 | 🔴(买) / 🟢(卖) | 强信号，重点关注 |

---

### 3. 智能选股模块

#### 功能特点

- ✅ 全市场扫描（5000+股票）
- ✅ 多维度筛选规则
- ✅ 0-100分评分系统
- ✅ 实时声音提醒

#### 核心类：`MarketScanner`

```python
from src.signal.market_scanner import create_default_scanner

# 创建默认扫描器
scanner = create_default_scanner()

# 设置回调
scanner.set_signal_callback(lambda s: print(f"发现: {s.name} 评分{s.score}"))

# 启动扫描
scanner.start()
```

#### 筛选规则

| 规则 | 条件 | 评分权重 |
|-----|------|---------|
| 涨幅 | 1% ~ 7% | 20% |
| 成交额 | > 5000万 | 15% |
| 换手率 | 2% ~ 25% | 15% |
| 价格位置 | 日内高位 | 20% |
| 市值 | 30亿 ~ 3000亿 | 15% |
| 技术形态 | 均线多头 | 15% |

#### 评分等级

| 评分范围 | 等级 | 建议 |
|---------|------|------|
| ≥ 80分 | ⭐⭐⭐ | 强烈关注 |
| 60-79分 | ⭐⭐ | 建议关注 |
| 50-59分 | ⭐ | 可以观望 |
| < 50分 | - | 不推荐 |

---

### 4. 买卖推荐模块 (NEW!)

#### 功能特点

- ✅ **多指标融合分析** - 综合7种技术指标（MA/MACD/KDJ/RSI/BOLL/WR/CCI）
- ✅ **智能置信度评分** - 0-100分量化推荐强度
- ✅ **自选股自动分析** - 基于 `watchlist.json` 自动加载关注股票
- ✅ **买卖理由透明化** - 展示推荐依据和潜在风险
- ✅ **实时/手动刷新** - 支持后台持续分析或手动触发

#### 核心类：`RealtimeAdvisor`

```python
from src.signal.realtime_advisor import (
    RealtimeAdvisor, 
    analyze_stock,
    get_watchlist_recommendations
)

# 方式1：分析单只股票
rec = analyze_stock("600519")
print(f"股票: {rec.code} {rec.name}")
print(f"推荐: {rec.recommendation.value}")  # 强烈买入/买入/持有/卖出/强烈卖出
print(f"置信度: {rec.confidence:.0f}%")
print(f"买入理由: {', '.join(rec.reasons)}")
print(f"风险提示: {', '.join(rec.risks)}")

# 方式2：分析整个自选股列表
recommendations = get_watchlist_recommendations()
for rec in recommendations:
    if rec.is_strong_signal:
        print(f"⚡ {rec.code} {rec.recommendation.value} (置信度: {rec.confidence:.0f}%)")

# 方式3：使用推荐引擎
advisor = RealtimeAdvisor()
advisor.add_stock("000001")
advisor.add_stock("600036")
advisor.start()  # 后台持续分析
```

#### 推荐类型说明

| 推荐类型 | 置信度范围 | 含义 | 图标 |
|---------|-----------|------|------|
| 强烈买入 | ≥ 70分 | 多个指标共振看多 | 🔴⬆️ |
| 买入 | 55-69分 | 偏多信号 | 🟡⬆️ |
| 持有观望 | 45-54分 | 信号中性 | ⚪➡️ |
| 卖出 | 30-44分 | 偏空信号 | 🟡⬇️ |
| 强烈卖出 | < 30分 | 多个指标共振看空 | 🟢⬇️ |

#### 指标权重配置

系统默认权重（可通过 `AdvisorConfig` 自定义）：

| 指标 | 权重 | 说明 |
|-----|------|------|
| MA (均线) | 20% | 短期均线与长期均线交叉 |
| MACD | 20% | 金叉/死叉，零轴位置加权 |
| KDJ | 15% | K/D交叉，J值超买超卖 |
| RSI | 15% | 相对强弱，超买超卖区域 |
| BOLL | 15% | 布林带突破，带宽变化 |
| WR | 10% | 威廉指标超买超卖 |
| CCI | 5% | 商品通道指数，极值信号 |

#### 使用示例：自定义配置

```python
from src.signal.realtime_advisor import RealtimeAdvisor, AdvisorConfig

# 创建自定义配置
config = AdvisorConfig(
    weights={
        'ma': 0.25,    # 增加均线权重
        'macd': 0.25,
        'kdj': 0.15,
        'rsi': 0.15,
        'boll': 0.10,
        'wr': 0.05,
        'cci': 0.05,
    },
    strong_buy_threshold=75,   # 调高强烈买入阈值
    strong_sell_threshold=25,
)

advisor = RealtimeAdvisor(config=config)
```

---

### 5. 共享数据中心 (NEW!)

系统新增**共享数据中心 (SharedDataHub)**，用于统一管理所有监控模块的股票数据，避免重复获取，提高效率和一致性。

#### 功能特点

- ✅ **统一自选股管理** - 所有模块共享同一份 `watchlist.json`
- ✅ **实时行情共享** - 批量获取后分发给各订阅者，避免重复请求
- ✅ **K线数据缓存** - 技术指标计算数据共享，带过期机制
- ✅ **事件广播** - 数据更新时自动通知所有监控模块

#### 数据共享架构

```
                    ┌──────────────────────────────┐
                    │     SharedDataHub (单例)      │
                    │  - 统一获取实时行情           │
                    │  - 管理watchlist.json         │
                    │  - K线数据缓存               │
                    └──────────┬───────────────────┘
                               │ 数据广播
         ┌─────────────────────┼─────────────────────┐
         │                     │                     │
         ▼                     ▼                     ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   StockMonitor  │  │ KLineSignalMon  │  │ RealtimeAdvisor │
│   (个股监控)    │  │   (K线信号)     │  │   (买卖推荐)    │
└─────────────────┘  └─────────────────┘  └─────────────────┘
```

#### 使用方式

```python
from src.signal.shared_data_hub import (
    get_shared_hub, 
    get_shared_quote, 
    get_shared_kline,
    SubscriberType
)

# 获取共享数据中心实例
hub = get_shared_hub()

# 启动数据服务
hub.start(refresh_interval=3.0)  # 3秒刷新一次

# 获取自选股列表
watchlist = hub.get_watchlist()
print(f"自选股: {watchlist}")

# 获取单只股票行情
quote = hub.get_quote("600519")
if quote:
    print(f"{quote.name}: {quote.price} ({quote.change_pct:+.2f}%)")

# 获取K线数据（带缓存）
df = hub.get_kline("600519", period="daily", days=120)

# 订阅行情更新
def on_quote_update(quotes):
    for code, q in quotes.items():
        print(f"{q.name}: {q.price}")

hub.subscribe(
    subscriber_id="my_module",
    subscriber_type=SubscriberType.CUSTOM,
    on_quote_update=on_quote_update
)

# 查看服务状态
status = hub.get_status()
print(f"订阅者: {status['subscriber_count']} 个")
print(f"自选股: {status['watchlist_count']} 只")
```

#### 已集成的模块

| 模块 | 状态 | 说明 |
|------|------|------|
| `StockMonitor` | ✅ 已集成 | 接收共享行情，检测预警 |
| `KLineSignalMonitor` | ✅ 已集成 | 同步自选股列表 |
| `RealtimeAdvisor` | ✅ 已集成 | 使用共享K线数据进行分析 |

#### 便捷函数

```python
# 快捷获取共享行情
from src.signal import get_shared_quote, get_shared_kline

quote = get_shared_quote("600519")
kline = get_shared_kline("600519", period="daily")
```

---

### 6. 风控模块

#### 功能特点

- ✅ 单票最大仓位限制
- ✅ 最大回撤控制
- ✅ 日亏损限制
- ✅ Kelly公式仓位计算

#### 核心类：`RiskEngine`

```python
from src.risk.risk_engine import RiskEngine
from src.risk.position_sizer import KellySizer

# 创建风控引擎
risk_engine = RiskEngine(
    max_position=0.3,      # 单票最大30%
    max_drawdown=0.15,     # 最大回撤15%
    daily_loss_limit=0.03  # 日亏损3%
)

# 使用Kelly公式计算仓位
sizer = KellySizer(win_rate=0.55, win_loss_ratio=1.5)
position_size = sizer.calculate(capital=1000000, price=100)
```

---

## 技术指标说明

### 均线 (Moving Average)

```
MA(N) = SUM(CLOSE, N) / N

- MA5:  5日均线（短期趋势）
- MA10: 10日均线（短期趋势）
- MA20: 20日均线（中期趋势）
- MA60: 60日均线（长期趋势）
```

**金叉买入信号**: 短期均线从下方上穿长期均线
**死叉卖出信号**: 短期均线从上方下穿长期均线

### MACD (指数平滑异同移动平均线)

```
EMA(N) = (CLOSE - 前EMA) × 2/(N+1) + 前EMA

DIF = EMA12 - EMA26    (快线)
DEA = EMA9(DIF)        (慢线)
MACD柱 = 2 × (DIF - DEA)
```

**金叉**: DIF上穿DEA，零轴下金叉更有效
**死叉**: DIF下穿DEA，零轴上死叉更有效

### KDJ (随机指标)

```
RSV = (CLOSE - LOW9) / (HIGH9 - LOW9) × 100
K = 2/3 × 前K + 1/3 × RSV
D = 2/3 × 前D + 1/3 × K
J = 3×K - 2×D
```

| J值范围 | 状态 |
|--------|------|
| J < 20 | 超卖区（考虑买入） |
| 20 ≤ J ≤ 80 | 正常区间 |
| J > 80 | 超买区（考虑卖出） |

### RSI (相对强弱指标)

```
RS = N日内上涨平均值 / N日内下跌平均值
RSI = 100 - 100/(1+RS)
```

| RSI范围 | 状态 |
|--------|------|
| RSI < 30 | 超卖 |
| 30 ≤ RSI ≤ 70 | 正常 |
| RSI > 70 | 超买 |

### 布林带 (Bollinger Bands)

```
中轨 = MA20
上轨 = MA20 + 2×标准差
下轨 = MA20 - 2×标准差
```

**突破上轨**: 强势信号，可能继续上涨
**跌破下轨**: 弱势信号，可能继续下跌
**带宽收窄**: 变盘信号，即将选择方向

---

## 使用教程

### 启动主程序

```bash
python run_gui.py
```

### 界面操作

#### 1. K线信号监控面板

1. 点击左侧导航栏的 **"📊 实时监控"**
2. 切换到 **"📊 K线信号"** 标签页
3. 在输入框输入股票代码（如：600519）
4. 点击 **"添加"** 按钮
5. 点击 **"手动检测"** 立即分析，或点击 **"启动监控"** 后台持续监控

#### 2. 智能选股面板

1. 点击左侧导航栏的 **"🎯 智能选股"**
2. 点击 **"开始扫描"** 按钮
3. 系统自动扫描全市场股票
4. 高评分股票会自动提示

#### 3. 历史回测

1. 点击左侧导航栏的 **"📈 策略回测"**
2. 选择股票代码和时间范围
3. 选择策略（如：均线策略）
4. 点击 **"开始回测"**
5. 查看绩效报告和收益曲线

#### 4. 买卖推荐面板 (NEW!)

1. 点击顶部导航栏的 **"💡 买卖推荐"**
2. 系统自动加载 `watchlist.json` 中的自选股
3. 点击 **"🔄 刷新"** 获取最新推荐
4. 使用筛选器查看不同类型的推荐：
   - **全部**: 显示所有股票
   - **买入信号**: 置信度 ≥ 55
   - **卖出信号**: 置信度 ≤ 45
   - **强烈信号**: 强烈买入或强烈卖出
5. 点击表格行查看详细信号分析
6. 右键菜单可查看K线图或复制股票代码

**UI界面说明**：

| 列名 | 说明 |
|-----|------|
| 代码 | 股票代码 |
| 名称 | 股票名称 |
| 价格 | 当前价格 |
| 涨跌幅 | 今日涨跌幅 |
| 推荐 | 买卖推荐类型 |
| 置信度 | 推荐强度 (0-100) |
| 理由 | 主要买入/卖出理由 |
| 风险 | 潜在风险提示 |

---

## API参考

### 数据模型

#### BarData - K线数据

```python
@dataclass
class BarData:
    symbol: str          # 股票代码
    datetime: datetime   # 时间
    open: float          # 开盘价
    high: float          # 最高价
    low: float           # 最低价
    close: float         # 收盘价
    volume: float        # 成交量
    amount: float        # 成交额
```

#### TechnicalSignal - 技术信号

```python
@dataclass
class TechnicalSignal:
    code: str                    # 股票代码
    name: str                    # 股票名称
    signal_type: SignalType      # 信号类型
    signal_time: datetime        # 信号时间
    price: float                 # 当前价格
    change_pct: float            # 涨跌幅
    description: str             # 信号描述
    strength: int                # 信号强度 1-3
    is_buy: bool                 # 是否买入信号
```

### 主要接口

#### KLineSignalMonitor

| 方法 | 说明 |
|-----|------|
| `add_stock(code)` | 添加监控股票 |
| `remove_stock(code)` | 移除监控股票 |
| `get_watchlist()` | 获取监控列表 |
| `set_signal_callback(func)` | 设置信号回调 |
| `start()` | 启动后台监控 |
| `stop()` | 停止监控 |
| `check_stock_now(code)` | 立即检测单只股票 |

#### BacktestEngine

| 方法 | 说明 |
|-----|------|
| `set_strategy(strategy)` | 设置回测策略 |
| `load_data(symbol, start, end)` | 加载历史数据 |
| `run()` | 执行回测 |
| `get_result()` | 获取回测结果 |

---

## 常见问题

### Q1: 数据获取失败怎么办？

**A**: 系统使用 akshare 获取数据，请检查：
1. 网络连接是否正常
2. akshare 是否为最新版本：`pip install akshare --upgrade`
3. 股票代码格式是否正确（6位数字）

### Q2: 信号为什么不重复提醒？

**A**: 系统设置了24小时信号冷却机制，同一股票的同一类型信号在24小时内只提醒一次，避免频繁打扰。

### Q3: 手续费计算准确吗？

**A**: 系统默认使用万2.5佣金率（最低5元），千1印花税（仅卖出），可在配置文件中自定义。

### Q4: 支持实盘交易吗？

**A**: 当前版本仅支持模拟交易和信号提醒，**不支持**自动实盘交易。所有信号仅供参考，投资决策需自行判断。

### Q5: 如何添加自定义策略？

**A**: 继承 `StrategyBase` 类：

```python
from src.strategy.base import StrategyBase

class MyStrategy(StrategyBase):
    def on_bar(self, bar):
        # 实现你的交易逻辑
        if self.should_buy():
            self.buy(bar.close, 100)
        elif self.should_sell():
            self.sell(bar.close, 100)
```

---

## 更新日志

### v1.2.4 (2026-01-22) - 当前版本

- ✨ 新增：**自选股实时买卖推荐系统**
- ✨ 新增：`RealtimeAdvisor` 推荐引擎（多指标融合）
- ✨ 新增：`RecommendationWidget` 推荐面板UI
- ✨ 新增：7种技术指标加权评分（MA/MACD/KDJ/RSI/BOLL/WR/CCI）
- ✨ 新增：买入理由 + 风险提示透明展示
- ✨ 新增：滑点跟踪器 `SlippageTracker`
- ✨ 新增：WR/CCI 技术指标
- 🔧 优化：主界面新增"💡 买卖推荐"标签页

### v1.2.2 (2026-01-21)

- ✨ 新增：HTML/PDF报告导出
- ✨ 新增：预警设置对话框
- ✨ 新增：多渠道通知引擎（Telegram/微信/邮件）
- ✨ 新增：副图指标可视化（MACD/RSI/KDJ）

### v1.2.0 (2026-01-21)

- ✨ 新增：K线技术信号监控模块
- ✨ 新增：MACD/KDJ/RSI/布林带指标检测
- ✨ 新增：信号强度分级系统
- 🔧 优化：手续费计算精度（万2.5）
- 🔧 优化：FIFO盈亏配对逻辑

### v1.1.0 (2026-01-20)

- ✨ 新增：智能选股模块
- ✨ 新增：全市场扫描器
- 🔧 优化：回测引擎性能

### v1.0.0 (2026-01-15)

- 🎉 首次发布
- ✨ 核心功能：回测、策略、风控、UI

---

## 免责声明

⚠️ **重要提示**：

1. 本系统仅供学习研究使用，不构成任何投资建议
2. 股市有风险，投资需谨慎
3. 所有技术指标信号仅供参考，不保证盈利
4. 使用本系统进行投资决策的后果由用户自行承担

---

## 联系方式

- 📧 Email: support@quanttrader.com
- 📖 文档: https://docs.quanttrader.com
- 🐛 Issue: https://github.com/yourrepo/quanttrader/issues

---

*文档更新时间: 2026-01-21*