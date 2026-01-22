# QuantTrader 文档中心

> 版本: v1.2.5 | 更新日期: 2026-01-22

---

## 📚 文档导航

### 用户文档

| 文档 | 路径 | 描述 |
|------|------|------|
| 📖 **用户指南** | [user_guide/README.md](user_guide/README.md) | 完整的使用教程和功能说明 |
| 📋 **快速参考** | [QUICK_REFERENCE.md](QUICK_REFERENCE.md) | 技术指标速查和常用代码 |
| 📚 **API文档** | [api/README.md](api/README.md) | 模块接口和代码示例 |

### 开发文档

| 文档 | 路径 | 描述 |
|------|------|------|
| 📐 **系统设计** | [design/system_design.md](design/system_design.md) | 架构设计和模块关系 |
| 📋 **需求规格** | [design/requirements.md](design/requirements.md) | 功能需求和约束条件 |
| 📊 **开发进度** | [design/progress.md](design/progress.md) | 版本历史和待办事项 |
| 📝 **编码规范** | [design/coding_standards.md](design/coding_standards.md) | 代码风格和Git规范 |
| 🗃️ **数据库设计** | [design/database_design.md](design/database_design.md) | 数据模型和存储方案 |

---

## 🚀 快速开始

```bash
# 启动程序
python run_gui.py

# 运行测试
python test_all_modules.py
```

---

## 📊 核心功能

### 1. K线技术信号监控

```python
from src.signal.kline_signal_monitor import KLineSignalMonitor

monitor = KLineSignalMonitor()
monitor.add_stock("600519")
monitor.set_signal_callback(lambda s: print(s.signal_text))
monitor.start()
```

**支持的技术指标**:
- 均线金叉/死叉 (MA5/10/20/60)
- MACD金叉/死叉
- KDJ超买/超卖
- RSI超买/超卖
- 布林带突破
- WR/CCI超买超卖
- 新高/新低检测
- 成交量异动

### 2. 智能选股

```python
from src.signal.market_scanner import create_default_scanner

scanner = create_default_scanner()
scanner.set_signal_callback(lambda s: print(f"{s.name}: {s.score}分"))
scanner.start()
```

**筛选维度**:
- 涨幅: 1% ~ 7%
- 成交额: > 5000万
- 换手率: 2% ~ 25%
- 市值: 30亿 ~ 3000亿

**历史数据回溯** (v1.2.5新增):
```python
# 获取历史信号
signals = scanner.get_signals_by_date("2026-01-22")

# 获取高频出现股票
top_stocks = scanner.get_top_stocks(days=7, top_n=20)

# 生成每日报告
report = scanner.generate_daily_report()
```

### 3. 实时买卖推荐

```python
from src.signal.realtime_advisor import RealtimeAdvisor, get_watchlist_recommendations

advisor = RealtimeAdvisor()
advisor.add_stock("600519")
advisor.register_callback(lambda rec: print(f"{rec.code}: {rec.recommendation.value}"))
advisor.start()

# 便捷函数
recommendations = get_watchlist_recommendations()
```

**推荐维度**:
- 7种技术指标融合 (MA/MACD/KDJ/RSI/BOLL/WR/CCI)
- 置信度评分 (0-100分)
- 买入/卖出/持有建议

### 4. 历史回测

```python
from src.backtest.engine import BacktestEngine, BacktestConfig
from src.strategy.templates.ma_cross import MACrossStrategy

config = BacktestConfig(
    initial_capital=1_000_000,
    commission_rate=0.00025  # 万2.5
)

engine = BacktestEngine(config)
engine.set_strategy(MACrossStrategy, {"short_window": 5, "long_window": 20})
result = engine.run()

print(f"收益率: {result.total_return:.2%}")
print(f"夏普比率: {result.sharpe_ratio:.2f}")
```

### 5. 统一数据管理 (v1.2.5新增)

```python
from src.core.data_manager import get_data_manager, get_quote, get_kline

# 获取单例实例
dm = get_data_manager()
dm.start()

# 便捷函数
quote = get_quote("600519")
kline = get_kline("600519", period="daily", days=120)

# 订阅数据更新
dm.subscribe(
    callback=lambda quotes: print(f"收到 {len(quotes)} 只股票行情"),
    subscriber_id="my_module"
)
```

---

## 📁 项目结构

```
QuantTrader/
├── run_gui.py              # 主程序入口
├── config/                 # 配置文件
├── data/                   # 数据目录
│   └── scanner_history/    # 智能选股历史数据 (v1.2.5新增)
│       ├── signals/        # 扫描信号记录
│       ├── daily/          # 每日汇总
│       └── analysis/       # 分析报告
├── docs/                   # 文档（你在这里）
│   ├── INDEX.md            # 文档索引（本文件）
│   ├── QUICK_REFERENCE.md  # 快速参考
│   ├── api/                # API文档
│   ├── user_guide/         # 用户指南
│   └── design/             # 设计文档
├── src/                    # 源代码
│   ├── core/               # 核心模块
│   │   ├── data_manager.py # 统一数据管理 (v1.2.5)
│   │   ├── network.py      # 网络请求封装 (v1.2.5)
│   │   └── notification.py # 通知管理
│   ├── strategy/           # 策略模块
│   ├── backtest/           # 回测模块
│   ├── signal/             # 信号模块
│   ├── trading/            # 交易模块
│   ├── risk/               # 风控模块
│   └── ui/                 # 界面模块
├── tests/                  # 测试用例
└── logs/                   # 运行日志
```

---

## 🌐 网络稳定性 (v1.2.5新增)

系统采用多层容错机制确保数据获取的稳定性：

```
┌─────────────────────────────────────────────────────────────┐
│                      应用层模块                              │
│   StockMonitor / MarketScanner / RealtimeAdvisor / ...     │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    DataManager (单例)                        │
│   - 统一数据入口                                             │
│   - 智能缓存                                                 │
│   - 请求速率限制                                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                      网络层 (network.py)                     │
│   - 自动重试 (最多3次)                                       │
│   - 指数退避                                                 │
│   - 多源切换                                                 │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                        数据源                                │
│   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│   │  AKShare    │  │  东方财富    │  │  新浪财经   │         │
│   │  (主要源)   │  │  (8节点轮询) │  │  (备用源)   │         │
│   └─────────────┘  └─────────────┘  └─────────────┘        │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔗 外部资源

- [AKShare 文档](https://akshare.akfamily.xyz/) - A股数据接口
- [PyQt6 文档](https://www.riverbankcomputing.com/static/Docs/PyQt6/) - GUI框架
- [pyqtgraph 文档](https://pyqtgraph.readthedocs.io/) - K线图表

---

## ⚠️ 免责声明

本系统仅供学习研究使用，不构成任何投资建议。股市有风险，投资需谨慎。

---

*文档更新时间: 2026-01-22*