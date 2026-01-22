# QuantTrader - A股量化交易系统

[![测试状态](https://img.shields.io/badge/测试-通过-brightgreen)]()
[![Python](https://img.shields.io/badge/Python-3.10+-blue)]()
[![PyQt6](https://img.shields.io/badge/UI-PyQt6-green)]()
[![License](https://img.shields.io/badge/License-MIT-yellow)]()
[![Version](https://img.shields.io/badge/版本-v2.2.0-orange)]()

## 📖 项目概述

**QuantTrader** 是一款专为A股市场设计的量化交易系统，支持策略开发、历史回测、实时监控和信号提醒。

> ⚠️ **重要说明**：本系统仅支持信号提醒，不支持自动实盘交易。所有信号仅供参考。

**作者**: qiaoxinqiu  
**版本**: v2.2.0  
**最后更新**: 2026-01-22

### 核心特性

| 功能 | 描述 |
|------|------|
| 📈 **历史回测** | 真实历史数据验证策略有效性，支持万2.5手续费计算 |
| 📊 **K线监控** | 实时监控技术指标信号（均线/MACD/KDJ/RSI/布林带） |
| 🎯 **智能选股** | 全市场5000+股票自动筛选，评分排序 |
| 🔔 **实时提醒** | 声音+UI双重提醒，不主动交易 |
| 📉 **风险管理** | 仓位计算、回撤控制、Kelly公式 |
| 🤖 **买卖推荐** | 16种策略融合，智能推荐买卖时机 |
| 🔗 **数据共享** | 多模块共享行情数据，提高效率 |
| 🌙 **深色主题** | 支持明暗主题切换，护眼模式 |
| 📨 **消息推送** | 企业微信/钉钉/邮件多渠道通知 |
| 🔄 **网络健壮** | 自动重试、缓存、多数据源切换 |

## 🚀 功能特性

### ✅ 已完成功能 (v2.1.0)

| 模块 | 功能 | 状态 |
|------|------|------|
| **核心引擎** | 事件驱动架构 | ✅ 完成 |
| | 常量定义 (Exchange, OrderType, etc.) | ✅ 完成 |
| **数据模块** | 行情数据模型 (BarData, TickData) | ✅ 完成 |
| | 数据引擎 (DataEngine) | ✅ 完成 |
| | AKShare 数据适配器 | ✅ 完成 |
| | **共享数据中心 (SharedDataHub)** | ✅ **v2.0新增** |
| | **网络健壮层 (network.py)** | ✅ **v2.1新增** |
| **策略模块** | 策略基类 (StrategyBase) | ✅ 完成 |
| | 技术指标库 (MA, RSI, MACD, KDJ, BOLL) | ✅ 完成 |
| | 策略模板 (均线策略、动量策略) | ✅ 完成 |
| | 策略引擎 (StrategyEngine) | ✅ 完成 |
| **回测模块** | 回测引擎 (BacktestEngine) | ✅ 完成 |
| | 模拟经纪商 (SimulatedBroker) | ✅ 完成 |
| | 投投资组合 (Portfolio) | ✅ 完成 |
| | 绩效分析 + FIFO盈亏配对 | ✅ 完成 |
| **交易模块** | 交易引擎 (TradingEngine) | ✅ 完成 |
| | 订单管理 (OrderManager) | ✅ 完成 |
| | 持仓管理 (PositionManager) | ✅ 完成 |
| | 模拟网关 (SimulatedGateway) | ✅ 完成 |
| **风控模块** | 风控引擎 (RiskEngine) | ✅ 完成 |
| | 风控规则 (仓位限制、回撤限制) | ✅ 完成 |
| | 仓位计算器 (FixedSizer, KellySizer) | ✅ 完成 |
| **信号模块** | 信号引擎 (SignalEngine) | ✅ 完成 |
| | 全市场扫描器 (MarketScanner) | ✅ 完成 |
| | K线技术信号监控 (KLineSignalMonitor) | ✅ 完成 |
| | 股票监控 (StockMonitor) | ✅ 完成 |
| | **实时买卖推荐 (RealtimeAdvisor)** | ✅ **v2.0新增** |
| | **信号历史管理 (SignalHistoryDB)** | ✅ **v2.1新增** |
| | 板块/大盘/北向资金监控 | ✅ 完成 |
| | 通知系统 (ConsoleNotifier) | ✅ 完成 |
| **UI模块** | 主窗口 (MainWindow) | ✅ 完成 |
| | 仪表板 (Dashboard) | ✅ 完成 |
| | K线图表 (KLineChart) | ✅ 完成 |
| | 回测报告 (BacktestReportWidget) | ✅ 完成 |
| | 实时监控面板 (MonitorDashboard) | ✅ 完成 |
| | K线信号面板 (KLineSignalWidget) | ✅ 完成 |
| | **买卖推荐面板 (AdvisorWidget)** | ✅ **v2.0新增** |
| | **深色主题 (ThemeManager)** | ✅ **v2.1新增** |
| **通知模块** | 多渠道通知管理 (NotificationManager) | ✅ **v2.1新增** |
| | 企业微信/钉钉 Webhook | ✅ **v2.1新增** |
| | 邮件通知 (SMTP) | ✅ **v2.1新增** |
| | 系统托盘/声音提醒 | ✅ **v2.1新增** |
| | 智能选股面板 (SmartPickerWidget) | ✅ 完成 |

### 🌙 深色主题支持 (v2.1 新功能)

一键切换明/暗主题，支持自定义颜色配置：

```python
from src.ui.theme import get_theme_manager, toggle_theme

# 切换主题
toggle_theme()

# 获取当前主题颜色
colors = get_theme_manager().colors
print(f"背景色: {colors.bg_primary}")
print(f"涨色: {colors.price_up}")
```

### 📨 多渠道通知系统 (v2.1 新功能)

当检测到强买/强卖信号时，自动推送通知：

| 渠道 | 支持 | 配置 |
|------|------|------|
| 🔔 系统托盘 | ✅ | 默认启用 |
| 🔊 声音提醒 | ✅ | 支持自定义音频 |
| 📧 邮件 | ✅ | SMTP 配置 |
| 💬 企业微信 | ✅ | Webhook URL |
| � 钉钉 | ✅ | Webhook + 签名 |

配置文件: `config/notification.json`

```json
{
  "enabled_channels": ["system", "sound", "wechat"],
  "quiet_hours": "22:00-08:00",
  "wechat": {
    "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx"
  }
}
```

### 🔄 网络健壮层 (v2.1 新功能)

自动处理网络异常，提高系统稳定性：

```python
from src.core.network import retry, cached

# 自动重试 (指数退避)
@retry(max_attempts=3, backoff_factor=2.0)
def fetch_data():
    return akshare.stock_zh_a_spot()

# 带缓存 (5分钟)
@cached(ttl_seconds=300)
def get_kline(code):
    return akshare.stock_zh_a_hist(symbol=code)
```

### �📊 实时买卖推荐系统 (v2.0 核心功能)

基于16种策略的综合分析，生成智能买卖建议：

#### 策略体系

| 类别 | 指标 | 信号类型 |
|------|------|---------|
| **趋势类** | MA均线 | 金叉/死叉、多空排列、价格突破 |
| | MACD | 金叉/死叉、零轴穿越、顶底背离 |
| | DMI趋向 | +DI/-DI交叉、ADX趋势强度 |
| **震荡类** | KDJ | 金叉/死叉、超买超卖、J值极端 |
| | RSI | 超买超卖、中轴穿越 |
| | WR威廉 | 超买超卖区回归 |
| | CCI | 超买超卖、零轴穿越 |
| | ROC变动率 | 零轴穿越、极值判断 |
| | MTM动量 | 均线穿越、零轴穿越 |
| **通道类** | BOLL布林带 | 上下轨突破、带宽收窄 |
| **量价类** | 成交量 | 放量涨跌、缩量、量价背离 |
| | OBV能量潮 | 均线穿越、顶底背离 |
| **形态类** | K线形态 | 锤子线、吞没形态、十字星、红三兵 |
| | 支撑压力 | 接近前高前低、突破新高新低 |
| **综合类** | 趋势强度 | 多维度评分 |
| | 动量分析 | 多周期动量加速 |

#### 推荐类型

| 类型 | 置信度 | 说明 |
|------|--------|------|
| 🔴⬆️ 强烈买入 | ≥70分 | 多指标共振看多 |
| 🟡⬆️ 买入 | 55-69分 | 偏多信号 |
| ⚪➡️ 持有观望 | 45-54分 | 信号中性 |
| 🟡⬇️ 卖出 | 31-44分 | 偏空信号 |
| 🟢⬇️ 强烈卖出 | ≤30分 | 多指标共振看空 |

### 🔗 共享数据中心 (v2.0 新架构)

多个监控模块共享同一数据源，避免重复请求：

```
┌─────────────────────────────────────────────────────────┐
│                   SharedDataHub (单例)                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │ 自选股列表 │  │ 行情缓存  │  │ K线缓存  │              │
│  └──────────┘  └──────────┘  └──────────┘              │
│                       ▲                                 │
│           ┌──────────┴──────────┐                      │
│           │    Pub/Sub 机制     │                      │
│           └──────────┬──────────┘                      │
└──────────────────────┼──────────────────────────────────┘
                       │
    ┌──────────────────┼──────────────────┐
    │                  │                  │
┌───▼────┐       ┌─────▼────┐      ┌──────▼─────┐
│实时监控 │       │买卖推荐  │      │ K线信号   │
│Monitor │       │Advisor  │      │ Monitor   │
└────────┘       └──────────┘      └────────────┘
```

### 📊 K线技术信号监控

| 指标类型 | 买入信号 | 卖出信号 |
|---------|---------|---------|
| **均线** | MA5上穿MA10/MA20/MA60 | MA5下穿MA10/MA20/MA60 |
| **MACD** | DIF上穿DEA（金叉） | DIF下穿DEA（死叉） |
| **KDJ** | K上穿D + J<20超卖 | K下穿D + J>80超买 |
| **RSI** | RSI<30 超卖区 | RSI>70 超买区 |
| **布林带** | 突破上轨（强势） | 跌破下轨（弱势） |
| **价格** | 创20/60日新高 | 创20/60日新低 |
| **成交量** | 放量上涨(>2倍) | 缩量 (<0.5倍) |

### 🎯 智能选股系统

自动扫描全市场约5000+只股票，智能筛选适合买入的标的：

- **多维度筛选规则**：
  - 涨幅筛选 (1-7%)
  - 成交量筛选 (>5000万)
  - 换手率筛选 (2-25%)
  - 价格位置筛选 (日内高位)
  - 市值筛选 (30-3000亿)

- **综合评分系统**：
  - 0-100分制评分
  - ≥80分：强烈买入信号
  - ≥60分：建议买入信号
  - ≥50分：建议关注

- **实时提醒**：
  - 声音提醒
  - UI高亮显示
  - 信号详情展示

## 📁 项目结构

```
QuantTrader/
├── run_gui.py                 # 🚀 主程序入口
├── test_all_modules.py        # 🧪 综合测试
├── requirements.txt           # 📦 依赖清单
├── watchlist.json             # 📋 自选股配置
│
├── config/
│   ├── default.yaml           # ⚙️ 系统配置
│   ├── theme.json             # 🌙 主题配置
│   └── notification.json      # 📨 通知配置
│
├── docs/
│   ├── QUICK_REFERENCE.md     # 📖 快速参考
│   ├── ROADMAP.md             # 🗺️ 开发路线图
│   ├── api/README.md          # 📚 API文档
│   ├── user_guide/README.md   # 📘 用户指南
│   └── design/                # 📐 设计文档
│
├── src/
│   ├── core/                  # 🔧 核心模块
│   │   ├── constants.py       #    常量定义
│   │   ├── network.py         # ⭐ 网络健壮层 (v2.1)
│   │   ├── notification.py    # ⭐ 通知管理 (v2.1)
│   │   ├── engine/            #    事件引擎
│   │   └── data/              #    数据引擎
│   │
│   ├── strategy/              # 📈 策略模块
│   │   ├── base.py            #    策略基类
│   │   ├── indicators.py      #    技术指标
│   │   └── templates/         #    策略模板
│   │
│   ├── backtest/              # 🔄 回测模块
│   │   ├── engine.py          #    回测引擎
│   │   ├── broker.py          #    模拟经纪商
│   │   └── analyzer.py        #    绩效分析
│   │
│   ├── signal/                # 📡 信号模块
│   │   ├── shared_data_hub.py      # ⭐ 共享数据中心
│   │   ├── realtime_advisor.py     # ⭐ 买卖推荐引擎
│   │   ├── kline_signal_monitor.py # ⭐ K线信号
│   │   ├── signal_history.py       # ⭐ 信号历史 (v2.1)
│   │   ├── market_scanner.py       # ⭐ 智能选股
│   │   └── stock_monitor.py        #    个股监控
│   │
│   ├── trading/               # 💹 交易模块
│   ├── risk/                  # ⚠️ 风控模块
│   └── ui/                    # 🖥️ 界面模块
│       ├── theme.py           # ⭐ 主题管理 (v2.1)
│       ├── widgets/
│       │   ├── advisor_widget.py   # ⭐ 买卖推荐面板
│       │   └── ...
│       └── ...
│
├── tests/                     # 🧪 测试用例
└── logs/                      # 📝 运行日志
```

## 🛠️ 安装

```bash
# 克隆项目
git clone https://github.com/getwisdom/Quantitative.git

# 安装依赖
pip install -r requirements.txt
```

## 🚀 快速开始

### 启动主程序

```bash
python run_gui.py
```

### 运行测试

```bash
python test_all_modules.py
```

## 📌 开发路线图 (Roadmap)

详见 [ROADMAP.md](docs/ROADMAP.md)

### ✅ v2.1.0 已完成功能

| 优先级 | 功能 | 状态 |
|--------|------|------|
| P0 | 网络重试机制 | ✅ 已完成 |
| P0 | 本地缓存 | ✅ 已完成 |
| P1 | 信号历史记录 | ✅ 已完成 |
| P1 | 深色主题 | ✅ 已完成 |
| P2 | 消息推送 | ✅ 已完成 |

### � 下一版本计划 (v2.2.0)

| 优先级 | 功能 | 描述 |
|--------|------|------|
| P1 | 策略回测集成 | 买卖推荐策略可回测验证 |
| P1 | 多周期分析 | 支持日/周/月K线综合分析 |
| P1 | 自定义策略权重 | 用户可调整各指标权重 |
| P2 | 板块轮动分析 | 识别热点板块，联动选股 |

## 🔧 配置

编辑 `config/default.yaml` 文件：

```yaml
# 交易设置
trading:
  mode: simulation  # simulation / live
  capital: 1000000

# 风控设置
risk:
  max_position: 0.3
  max_drawdown: 0.15
  daily_loss_limit: 0.03

# 智能选股设置
scanner:
  interval: 60        # 扫描间隔(秒)
  min_change: 1.0     # 最小涨幅%
  max_change: 7.0     # 最大涨幅%
  min_amount: 5000    # 最小成交额(万)

# 买卖推荐设置
advisor:
  refresh_interval: 60  # 刷新间隔(秒)
  strong_buy_threshold: 70
  buy_threshold: 55
  sell_threshold: 45
  strong_sell_threshold: 30
```

## 📄 许可证

MIT License

## 👨‍💻 作者

**qiaoxinqiu**

---

**免责声明**: 本系统仅供学习研究使用，不构成任何投资建议。股市有风险，投资需谨慎。