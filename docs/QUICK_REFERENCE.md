# QuantTrader 快速参考手册

> 最后更新: 2026-01-21 | 版本: v1.2.0

---

## 🚀 快速启动

```bash
# 启动主程序
python run_gui.py

# 运行测试
python test_all_modules.py
```

---

## 📊 技术指标速查表

### 均线 (MA)

| 均线 | 周期 | 含义 |
|-----|------|------|
| MA5 | 5日 | 短期趋势，敏感度高 |
| MA10 | 10日 | 短期趋势 |
| MA20 | 20日 | 中期趋势（月线） |
| MA60 | 60日 | 长期趋势（季线） |

**信号**：
- ✅ 金叉（买）：短期MA上穿长期MA
- ❌ 死叉（卖）：短期MA下穿长期MA

### MACD

| 指标 | 计算公式 | 含义 |
|-----|---------|------|
| DIF | EMA12 - EMA26 | 快线 |
| DEA | EMA9(DIF) | 慢线 |
| MACD柱 | 2 × (DIF - DEA) | 能量柱 |

**信号**：
- ✅ 金叉（DIF上穿DEA）：买入信号
- ❌ 死叉（DIF下穿DEA）：卖出信号
- 🔺 零轴下金叉：强买入信号
- 🔻 零轴上死叉：强卖出信号

### KDJ

| 指标 | 计算 | 含义 |
|-----|------|------|
| K | 2/3×前K + 1/3×RSV | 快线 |
| D | 2/3×前D + 1/3×K | 慢线 |
| J | 3K - 2D | 灵敏度最高 |

**区间判断**：
| J值 | 状态 | 操作建议 |
|-----|------|---------|
| < 20 | 超卖 | 考虑买入 |
| 20-80 | 正常 | 观望 |
| > 80 | 超买 | 考虑卖出 |

### RSI

| RSI值 | 状态 | 操作建议 |
|-------|------|---------|
| < 30 | 超卖 | 买入机会 |
| 30-70 | 正常 | 观望 |
| > 70 | 超买 | 卖出机会 |

### 布林带 (BOLL)

```
中轨 = MA20
上轨 = MA20 + 2×标准差
下轨 = MA20 - 2×标准差
```

| 位置 | 含义 | 操作建议 |
|-----|------|---------|
| 突破上轨 | 强势 | 追涨或止盈 |
| 触及下轨 | 弱势 | 抄底或止损 |
| 带宽收窄 | 变盘 | 准备操作 |

---

## 💰 手续费计算

### 费率表

| 费用类型 | 费率 | 最低 | 方向 |
|---------|------|------|------|
| 佣金 | 万2.5 (0.00025) | ￥5 | 买+卖 |
| 印花税 | 千1 (0.001) | - | 仅卖 |
| 过户费 | 万0.2 (0.00002) | - | 买+卖 |

### 计算示例

```
买入: 1000股 × 10元 = 10,000元
  佣金: max(10000×0.00025, 5) = ￥5
  过户费: 10000×0.00002 = ￥0.2
  总费用: ￥5.2

卖出: 1000股 × 12元 = 12,000元
  佣金: max(12000×0.00025, 5) = ￥5
  印花税: 12000×0.001 = ￥12
  过户费: 12000×0.00002 = ￥0.24
  总费用: ￥17.24
```

---

## 🔔 信号强度说明

| 强度 | 图标 | 含义 | 建议 |
|-----|------|------|------|
| 1级 | 🟡(买)/🔵(卖) | 弱信号 | 观望 |
| 2级 | 🔴(买)/🟢(卖) | 中等信号 | 可操作 |
| 3级 | 🔴(买)/🟢(卖) | 强信号 | 重点关注 |

---

## 📈 智能选股评分标准

| 评分 | 等级 | 建议 |
|-----|------|------|
| ≥ 80 | ⭐⭐⭐ | 强烈关注 |
| 60-79 | ⭐⭐ | 建议关注 |
| 50-59 | ⭐ | 可以观望 |
| < 50 | - | 不推荐 |

### 评分维度

| 维度 | 条件 | 权重 |
|-----|------|------|
| 涨幅 | 1% ~ 7% | 20% |
| 成交额 | > 5000万 | 15% |
| 换手率 | 2% ~ 25% | 15% |
| 价格位置 | 日内高位 | 20% |
| 市值 | 30亿 ~ 3000亿 | 15% |
| 技术形态 | 均线多头 | 15% |

---

## 🔧 常用代码片段

### 创建K线监控

```python
from src.signal.kline_signal_monitor import KLineSignalMonitor

monitor = KLineSignalMonitor()
monitor.add_stock("600519")
monitor.set_signal_callback(lambda s: print(s.signal_text))
monitor.start()
```

### 运行回测

```python
from src.backtest.engine import BacktestEngine
from src.strategy.templates.ma_cross import MACrossStrategy

engine = BacktestEngine(initial_capital=1000000, commission_rate=0.00025)
engine.set_strategy(MACrossStrategy(short_window=5, long_window=20))
engine.load_data("600519", "20240101", "20250101")
result = engine.run()
print(f"收益率: {result.total_return:.2%}")
```

### 智能选股

```python
from src.signal.market_scanner import create_default_scanner

scanner = create_default_scanner()
scanner.set_signal_callback(lambda s: print(f"{s.name}: {s.score}分"))
scanner.start()
```

---

## 📁 关键文件路径

| 文件 | 路径 | 说明 |
|-----|------|------|
| 主程序入口 | `run_gui.py` | 启动GUI |
| 配置文件 | `config/default.yaml` | 系统配置 |
| 自选股 | `watchlist.json` | 股票列表 |
| K线监控配置 | `kline_monitor.json` | 监控列表 |
| 用户指南 | `docs/user_guide/README.md` | 完整文档 |

---

## ⚠️ 注意事项

1. **数据来源**：使用 akshare 获取，需联网
2. **信号冷却**：同一信号24小时内只提醒一次
3. **不自动交易**：系统只提供信号，不执行买卖
4. **投资风险**：所有信号仅供参考

---

## 📞 快速帮助

- 📖 完整文档: `docs/user_guide/README.md`
- 🐛 问题反馈: GitHub Issues
- 📧 联系: support@quanttrader.com
