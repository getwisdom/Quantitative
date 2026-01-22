# 开发规范文档 (Coding Standards)

## 文档信息

| 属性 | 值 |
|------|------|
| 项目名称 | QuantTrader - 量化交易软件 |
| 文档版本 | v1.0.0 |
| 创建日期 | 2026-01-21 |
| 最后更新 | 2026-01-21 |

---

## 1. 代码风格规范

### 1.1 基本原则

本项目遵循 **PEP 8** Python代码风格指南，并结合项目特点制定以下补充规范。

### 1.2 缩进与空格

```python
# ✅ 正确：使用4个空格缩进
def calculate_profit(entry_price: float, exit_price: float) -> float:
    return (exit_price - entry_price) / entry_price

# ❌ 错误：使用Tab缩进
def calculate_profit(entry_price: float, exit_price: float) -> float:
	return (exit_price - entry_price) / entry_price
```

### 1.3 行长度限制

- 代码行最大长度：**88字符**（Black格式化工具默认）
- 文档字符串和注释：**79字符**

```python
# ✅ 正确：换行处理长表达式
result = (
    first_variable
    + second_variable
    - third_variable
    * fourth_variable
)

# ✅ 正确：函数参数换行
def create_order(
    symbol: str,
    direction: Direction,
    price: float,
    volume: int,
    order_type: OrderType = OrderType.LIMIT,
) -> Order:
    pass
```

### 1.4 空行规范

```python
# 模块级别：顶层函数和类定义之间空2行
class DataEngine:
    pass


class StrategyEngine:
    pass


# 类内部：方法之间空1行
class Strategy:
    def on_init(self):
        pass

    def on_start(self):
        pass

    def on_stop(self):
        pass
```

### 1.5 导入规范

```python
# 导入顺序：标准库 -> 第三方库 -> 本地模块
# 每组之间空一行

# 标准库
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional

# 第三方库
import numpy as np
import pandas as pd
from PyQt6.QtWidgets import QMainWindow

# 本地模块
from src.core.engine import EventEngine
from src.core.data import BarData, TickData
```

---

## 2. 命名规范

### 2.1 命名风格

| 类型 | 风格 | 示例 |
|------|------|------|
| 模块 | snake_case | `data_engine.py` |
| 类 | PascalCase | `DataEngine` |
| 函数/方法 | snake_case | `get_history_data()` |
| 变量 | snake_case | `current_price` |
| 常量 | UPPER_SNAKE_CASE | `MAX_RETRY_COUNT` |
| 私有成员 | _前缀 | `_internal_cache` |
| 类型变量 | PascalCase + T后缀 | `DataT` |

### 2.2 命名示例

```python
# 常量定义
MAX_RETRY_COUNT = 3
DEFAULT_TIMEOUT = 30.0
SUPPORTED_INTERVALS = ["1m", "5m", "15m", "30m", "1h", "1d"]

# 类定义
class StrategyEngine:
    """策略引擎类"""
    
    def __init__(self):
        # 私有属性
        self._strategies: Dict[str, Strategy] = {}
        self._active_strategy: Optional[Strategy] = None
    
    # 公有方法
    def load_strategy(self, path: str) -> bool:
        """加载策略"""
        pass
    
    # 私有方法
    def _validate_strategy(self, strategy: Strategy) -> bool:
        """验证策略"""
        pass

# 函数定义
def calculate_sharpe_ratio(
    returns: pd.Series,
    risk_free_rate: float = 0.02
) -> float:
    """
    计算夏普比率
    
    Args:
        returns: 收益率序列
        risk_free_rate: 无风险利率，默认2%
    
    Returns:
        夏普比率
    """
    excess_returns = returns - risk_free_rate / 252
    return excess_returns.mean() / excess_returns.std() * np.sqrt(252)
```

---

## 3. 文档规范

### 3.1 模块文档

每个模块文件开头需要包含模块说明：

```python
"""
策略引擎模块

该模块负责策略的加载、运行和生命周期管理。

主要类:
    - StrategyEngine: 策略引擎
    - StrategyLoader: 策略加载器

使用示例:
    >>> engine = StrategyEngine()
    >>> engine.load_strategy("path/to/strategy.py")
    >>> engine.start_strategy("my_strategy")

作者: 开发团队
创建日期: 2026-01-21
"""

from typing import Dict, List
```

### 3.2 类文档

使用Google风格的docstring：

```python
class BacktestEngine:
    """回测引擎
    
    基于事件驱动的高性能回测引擎，支持股票和期货的策略回测。
    
    Attributes:
        strategy: 当前加载的策略
        data: 回测使用的历史数据
        capital: 初始资金
        
    Example:
        >>> engine = BacktestEngine()
        >>> engine.set_strategy(my_strategy)
        >>> engine.set_data(history_data)
        >>> engine.set_capital(1000000)
        >>> result = engine.run()
    """
    
    def __init__(self):
        self.strategy: Optional[Strategy] = None
        self.data: Optional[pd.DataFrame] = None
        self.capital: float = 1000000.0
```

### 3.3 函数/方法文档

```python
def get_history_data(
    self,
    symbol: str,
    start: datetime,
    end: datetime,
    interval: str = "1d"
) -> pd.DataFrame:
    """获取历史K线数据
    
    从数据库或数据源获取指定证券的历史K线数据。
    
    Args:
        symbol: 证券代码，如 "000001.SZ"
        start: 开始日期
        end: 结束日期
        interval: K线周期，支持 "1m", "5m", "15m", "30m", "1h", "1d"
                 默认为 "1d"
    
    Returns:
        包含OHLCV数据的DataFrame，列包括:
        - open: 开盘价
        - high: 最高价
        - low: 最低价
        - close: 收盘价
        - volume: 成交量
    
    Raises:
        DataError: 数据获取失败时抛出
        ValueError: 参数不合法时抛出
        
    Example:
        >>> engine = DataEngine()
        >>> df = engine.get_history_data(
        ...     symbol="000001.SZ",
        ...     start=datetime(2024, 1, 1),
        ...     end=datetime(2024, 12, 31)
        ... )
    """
    pass
```

---

## 4. 类型注解规范

### 4.1 基本类型注解

```python
from typing import (
    Dict, 
    List, 
    Optional, 
    Tuple, 
    Union, 
    Callable,
    TypeVar,
    Generic
)

# 基本类型
def process_price(price: float) -> str:
    return f"{price:.2f}"

# 可选类型
def get_strategy(name: str) -> Optional[Strategy]:
    return self._strategies.get(name)

# 联合类型
def parse_interval(interval: Union[str, int]) -> int:
    if isinstance(interval, str):
        return int(interval.rstrip('m'))
    return interval

# 容器类型
def get_positions() -> Dict[str, Position]:
    return self._positions.copy()

# 回调函数类型
EventHandler = Callable[[Event], None]
```

### 4.2 泛型类型

```python
from typing import TypeVar, Generic

T = TypeVar('T')

class Cache(Generic[T]):
    """泛型缓存类"""
    
    def __init__(self):
        self._data: Dict[str, T] = {}
    
    def get(self, key: str) -> Optional[T]:
        return self._data.get(key)
    
    def set(self, key: str, value: T) -> None:
        self._data[key] = value
```

---

## 5. 异常处理规范

### 5.1 自定义异常

```python
# 异常层次结构
class QuantTraderError(Exception):
    """QuantTrader基础异常"""
    
    def __init__(self, message: str, code: int = 0):
        self.message = message
        self.code = code
        super().__init__(self.message)


class DataError(QuantTraderError):
    """数据相关异常"""
    pass


class StrategyError(QuantTraderError):
    """策略相关异常"""
    pass


class TradeError(QuantTraderError):
    """交易相关异常"""
    pass
```

### 5.2 异常处理模式

```python
# ✅ 正确：具体异常捕获
try:
    data = self.fetch_data(symbol)
except ConnectionError as e:
    self.logger.error(f"连接失败: {e}")
    raise DataError(f"无法获取 {symbol} 数据") from e
except TimeoutError as e:
    self.logger.warning(f"请求超时，重试中...")
    data = self.fetch_data_with_retry(symbol)

# ❌ 错误：捕获所有异常
try:
    data = self.fetch_data(symbol)
except Exception:
    pass
```

### 5.3 上下文管理器

```python
from contextlib import contextmanager

@contextmanager
def database_connection(config: Dict):
    """数据库连接上下文管理器"""
    conn = None
    try:
        conn = create_connection(config)
        yield conn
    except DatabaseError as e:
        logger.error(f"数据库错误: {e}")
        raise
    finally:
        if conn:
            conn.close()

# 使用
with database_connection(db_config) as conn:
    result = conn.execute(query)
```

---

## 6. 日志规范

### 6.1 日志级别

| 级别 | 用途 |
|------|------|
| DEBUG | 调试信息，开发环境使用 |
| INFO | 一般信息，程序正常运行状态 |
| WARNING | 警告信息，不影响程序运行但需注意 |
| ERROR | 错误信息，程序出现异常 |
| CRITICAL | 严重错误，程序可能无法继续运行 |

### 6.2 日志格式

```python
import logging

# 日志配置
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt=DATE_FORMAT
)

# 使用示例
class DataEngine:
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def connect(self, source: str):
        self.logger.info(f"正在连接数据源: {source}")
        try:
            # 连接逻辑
            self.logger.info(f"成功连接到 {source}")
        except Exception as e:
            self.logger.error(f"连接 {source} 失败: {e}")
            raise
```

### 6.3 日志最佳实践

```python
# ✅ 正确：使用延迟格式化
self.logger.debug("处理订单: %s, 价格: %.2f", order_id, price)

# ❌ 错误：提前格式化（即使不输出也会执行）
self.logger.debug(f"处理订单: {order_id}, 价格: {price:.2f}")

# ✅ 正确：记录异常堆栈
try:
    process_order(order)
except Exception:
    self.logger.exception("处理订单时发生异常")

# ✅ 正确：结构化日志内容
self.logger.info(
    "订单成交",
    extra={
        "order_id": order.id,
        "symbol": order.symbol,
        "price": order.price,
        "volume": order.volume
    }
)
```

---

## 7. 测试规范

### 7.1 测试文件组织

```
tests/
├── __init__.py
├── conftest.py                 # pytest fixtures
├── unit/                       # 单元测试
│   ├── __init__.py
│   ├── test_event_engine.py
│   ├── test_data_engine.py
│   └── test_strategy.py
├── integration/                # 集成测试
│   ├── __init__.py
│   └── test_backtest.py
└── fixtures/                   # 测试数据
    ├── sample_data.csv
    └── config.yaml
```

### 7.2 测试命名规范

```python
# 测试文件：test_<module_name>.py
# 测试类：Test<ClassName>
# 测试方法：test_<method_name>_<scenario>

class TestEventEngine:
    """EventEngine测试类"""
    
    def test_start_creates_thread(self):
        """测试start方法创建新线程"""
        pass
    
    def test_put_event_adds_to_queue(self):
        """测试put方法将事件加入队列"""
        pass
    
    def test_register_handler_with_invalid_type_raises_error(self):
        """测试注册无效类型的处理器抛出异常"""
        pass
```

### 7.3 测试示例

```python
import pytest
from datetime import datetime
from src.core.engine import EventEngine, Event, EventType


class TestEventEngine:
    """EventEngine测试"""
    
    @pytest.fixture
    def engine(self):
        """创建事件引擎fixture"""
        engine = EventEngine()
        yield engine
        engine.stop()
    
    def test_start_and_stop(self, engine):
        """测试启动和停止"""
        engine.start()
        assert engine.is_running
        
        engine.stop()
        assert not engine.is_running
    
    def test_register_and_unregister_handler(self, engine):
        """测试注册和注销处理器"""
        handler = lambda e: None
        
        engine.register(EventType.TICK, handler)
        assert handler in engine._handlers[EventType.TICK]
        
        engine.unregister(EventType.TICK, handler)
        assert handler not in engine._handlers[EventType.TICK]
    
    def test_put_event_triggers_handler(self, engine):
        """测试发送事件触发处理器"""
        received = []
        handler = lambda e: received.append(e)
        
        engine.register(EventType.TICK, handler)
        engine.start()
        
        event = Event(EventType.TICK, {"price": 10.5})
        engine.put(event)
        
        # 等待事件处理
        import time
        time.sleep(0.1)
        
        assert len(received) == 1
        assert received[0].data["price"] == 10.5
    
    @pytest.mark.parametrize("event_type", [
        EventType.TICK,
        EventType.BAR,
        EventType.ORDER,
    ])
    def test_support_multiple_event_types(self, engine, event_type):
        """测试支持多种事件类型"""
        handler = lambda e: None
        engine.register(event_type, handler)
        assert event_type in engine._handlers
```

---

## 8. Git提交规范

### 8.1 Commit Message格式

遵循 **Conventional Commits** 规范：

```
<type>(<scope>): <subject>

<body>

<footer>
```

### 8.2 Type类型

| Type | 说明 |
|------|------|
| feat | 新功能 |
| fix | Bug修复 |
| docs | 文档更新 |
| style | 代码格式（不影响功能） |
| refactor | 重构 |
| test | 测试相关 |
| chore | 构建/工具相关 |
| perf | 性能优化 |

### 8.3 示例

```bash
# 新功能
feat(strategy): 添加均线交叉策略模板

# Bug修复
fix(backtest): 修复回测时资金计算错误

# 文档
docs(readme): 更新安装说明

# 重构
refactor(engine): 优化事件处理逻辑
```

---

## 9. 代码审查清单

### 9.1 通用检查项

- [ ] 代码符合PEP 8规范
- [ ] 有充分的类型注解
- [ ] 包含必要的文档字符串
- [ ] 异常处理得当
- [ ] 没有硬编码的配置值
- [ ] 没有敏感信息泄露

### 9.2 性能检查项

- [ ] 没有不必要的循环
- [ ] 适当使用缓存
- [ ] 大数据量使用生成器
- [ ] 数据库查询优化

### 9.3 安全检查项

- [ ] 输入数据已验证
- [ ] 敏感信息已加密
- [ ] 没有SQL注入风险
- [ ] API密钥安全存储

---

## 10. 工具配置

### 10.1 Black配置

```toml
# pyproject.toml
[tool.black]
line-length = 88
target-version = ['py310']
include = '\.pyi?$'
exclude = '''
/(
    \.git
  | \.venv
  | build
  | dist
)/
'''
```

### 10.2 isort配置

```toml
# pyproject.toml
[tool.isort]
profile = "black"
line_length = 88
known_first_party = ["src"]
```

### 10.3 mypy配置

```toml
# pyproject.toml
[tool.mypy]
python_version = "3.10"
warn_return_any = true
warn_unused_ignores = true
disallow_untyped_defs = true
```

### 10.4 pytest配置

```toml
# pyproject.toml
[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
addopts = "-v --cov=src --cov-report=html"
```

---

## 11. 修订历史

| 版本 | 日期 | 修改内容 | 作者 |
|------|------|----------|------|
| v1.0.0 | 2026-01-21 | 初始版本 | 开发团队 |
