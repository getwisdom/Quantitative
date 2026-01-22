# 数据库设计文档 (Database Design)

## 文档信息

| 属性 | 值 |
|------|------|
| 项目名称 | QuantTrader - 量化交易软件 |
| 文档版本 | v1.0.0 |
| 创建日期 | 2026-01-21 |
| 最后更新 | 2026-01-21 |

---

## 1. 数据库概述

### 1.1 设计目标

- **高效存储**: 支持大量历史行情数据的高效存储
- **快速查询**: 支持按时间范围快速查询K线数据
- **数据完整**: 保证数据的完整性和一致性
- **可扩展**: 支持未来功能扩展

### 1.2 数据库选型

| 环境 | 数据库 | 用途 |
|------|--------|------|
| 开发/个人 | SQLite | 本地轻量级存储 |
| 生产/团队 | PostgreSQL | 高性能关系型数据库 |
| 缓存 | Redis (可选) | 实时数据缓存 |

---

## 2. 数据表设计

### 2.1 ER图

```
┌─────────────────┐       ┌─────────────────┐
│    securities   │       │    exchanges    │
├─────────────────┤       ├─────────────────┤
│ PK symbol       │───────│ PK code         │
│    name         │       │    name         │
│ FK exchange     │       │    timezone     │
│    sec_type     │       │    open_time    │
│    list_date    │       │    close_time   │
│    status       │       │    created_at   │
│    created_at   │       └─────────────────┘
│    updated_at   │
└────────┬────────┘
         │
         │ 1:N
         ▼
┌─────────────────┐       ┌─────────────────┐
│   daily_bars    │       │  minute_bars    │
├─────────────────┤       ├─────────────────┤
│ PK id           │       │ PK id           │
│ FK symbol       │       │ FK symbol       │
│    date         │       │    datetime     │
│    open         │       │    interval     │
│    high         │       │    open         │
│    low          │       │    high         │
│    close        │       │    low          │
│    volume       │       │    close        │
│    turnover     │       │    volume       │
│    adj_factor   │       │    turnover     │
└─────────────────┘       └─────────────────┘

┌─────────────────┐       ┌─────────────────┐
│    strategies   │       │   backtests     │
├─────────────────┤       ├─────────────────┤
│ PK id           │       │ PK id           │
│    name         │       │ FK strategy_id  │
│    code         │       │    start_date   │
│    parameters   │       │    end_date     │
│    description  │       │    initial_cap  │
│    version      │       │    final_value  │
│    created_at   │       │    total_return │
│    updated_at   │       │    sharpe_ratio │
└────────┬────────┘       │    max_drawdown │
         │                │    win_rate     │
         │ 1:N            │    created_at   │
         ▼                └────────┬────────┘
┌─────────────────┐                │
│     orders      │                │ 1:N
├─────────────────┤                ▼
│ PK id           │       ┌─────────────────┐
│ FK strategy_id  │       │ backtest_trades │
│ FK backtest_id  │       ├─────────────────┤
│    symbol       │       │ PK id           │
│    direction    │       │ FK backtest_id  │
│    order_type   │       │    symbol       │
│    price        │       │    direction    │
│    volume       │       │    price        │
│    traded       │       │    volume       │
│    status       │       │    commission   │
│    created_at   │       │    pnl          │
│    updated_at   │       │    datetime     │
└─────────────────┘       └─────────────────┘
```

---

## 3. 表结构详细设计

### 3.1 交易所表 (exchanges)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| code | VARCHAR(10) | PRIMARY KEY | 交易所代码 |
| name | VARCHAR(50) | NOT NULL | 交易所名称 |
| country | VARCHAR(50) | | 所在国家 |
| timezone | VARCHAR(50) | NOT NULL | 时区 |
| open_time | TIME | | 开盘时间 |
| close_time | TIME | | 收盘时间 |
| created_at | TIMESTAMP | DEFAULT NOW() | 创建时间 |

```sql
CREATE TABLE exchanges (
    code VARCHAR(10) PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    country VARCHAR(50),
    timezone VARCHAR(50) NOT NULL DEFAULT 'Asia/Shanghai',
    open_time TIME,
    close_time TIME,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 初始数据
INSERT INTO exchanges (code, name, country, timezone, open_time, close_time) VALUES
('SH', '上海证券交易所', '中国', 'Asia/Shanghai', '09:30:00', '15:00:00'),
('SZ', '深圳证券交易所', '中国', 'Asia/Shanghai', '09:30:00', '15:00:00'),
('CFFEX', '中国金融期货交易所', '中国', 'Asia/Shanghai', '09:15:00', '15:15:00'),
('SHFE', '上海期货交易所', '中国', 'Asia/Shanghai', '09:00:00', '15:00:00');
```

### 3.2 证券信息表 (securities)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| symbol | VARCHAR(20) | PRIMARY KEY | 证券代码 |
| name | VARCHAR(100) | NOT NULL | 证券名称 |
| exchange | VARCHAR(10) | FOREIGN KEY | 交易所代码 |
| sec_type | VARCHAR(20) | NOT NULL | 证券类型 |
| list_date | DATE | | 上市日期 |
| delist_date | DATE | | 退市日期 |
| status | VARCHAR(10) | DEFAULT 'ACTIVE' | 状态 |
| industry | VARCHAR(50) | | 行业分类 |
| created_at | TIMESTAMP | DEFAULT NOW() | 创建时间 |
| updated_at | TIMESTAMP | | 更新时间 |

```sql
CREATE TABLE securities (
    symbol VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    exchange VARCHAR(10) REFERENCES exchanges(code),
    sec_type VARCHAR(20) NOT NULL CHECK (sec_type IN ('STOCK', 'FUND', 'BOND', 'FUTURE', 'OPTION')),
    list_date DATE,
    delist_date DATE,
    status VARCHAR(10) DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'SUSPENDED', 'DELISTED')),
    industry VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE INDEX idx_securities_exchange ON securities(exchange);
CREATE INDEX idx_securities_sec_type ON securities(sec_type);
CREATE INDEX idx_securities_status ON securities(status);
```

### 3.3 日K线表 (daily_bars)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | PRIMARY KEY | 自增ID |
| symbol | VARCHAR(20) | FOREIGN KEY | 证券代码 |
| date | DATE | NOT NULL | 交易日期 |
| open | DECIMAL(18,4) | NOT NULL | 开盘价 |
| high | DECIMAL(18,4) | NOT NULL | 最高价 |
| low | DECIMAL(18,4) | NOT NULL | 最低价 |
| close | DECIMAL(18,4) | NOT NULL | 收盘价 |
| volume | BIGINT | | 成交量 |
| turnover | DECIMAL(20,4) | | 成交额 |
| adj_factor | DECIMAL(10,6) | DEFAULT 1.0 | 复权因子 |

```sql
CREATE TABLE daily_bars (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL REFERENCES securities(symbol),
    date DATE NOT NULL,
    open DECIMAL(18,4) NOT NULL,
    high DECIMAL(18,4) NOT NULL,
    low DECIMAL(18,4) NOT NULL,
    close DECIMAL(18,4) NOT NULL,
    volume BIGINT DEFAULT 0,
    turnover DECIMAL(20,4) DEFAULT 0,
    adj_factor DECIMAL(10,6) DEFAULT 1.0,
    UNIQUE(symbol, date)
);

-- 创建索引以优化查询性能
CREATE INDEX idx_daily_bars_symbol ON daily_bars(symbol);
CREATE INDEX idx_daily_bars_date ON daily_bars(date);
CREATE INDEX idx_daily_bars_symbol_date ON daily_bars(symbol, date);

-- 分区表（可选，适用于大数据量）
-- CREATE TABLE daily_bars_2024 PARTITION OF daily_bars
-- FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
```

### 3.4 分钟K线表 (minute_bars)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | PRIMARY KEY | 自增ID |
| symbol | VARCHAR(20) | FOREIGN KEY | 证券代码 |
| datetime | TIMESTAMP | NOT NULL | 时间戳 |
| interval | VARCHAR(10) | NOT NULL | K线周期 |
| open | DECIMAL(18,4) | NOT NULL | 开盘价 |
| high | DECIMAL(18,4) | NOT NULL | 最高价 |
| low | DECIMAL(18,4) | NOT NULL | 最低价 |
| close | DECIMAL(18,4) | NOT NULL | 收盘价 |
| volume | BIGINT | | 成交量 |
| turnover | DECIMAL(20,4) | | 成交额 |

```sql
CREATE TABLE minute_bars (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL REFERENCES securities(symbol),
    datetime TIMESTAMP NOT NULL,
    interval VARCHAR(10) NOT NULL CHECK (interval IN ('1m', '5m', '15m', '30m', '60m')),
    open DECIMAL(18,4) NOT NULL,
    high DECIMAL(18,4) NOT NULL,
    low DECIMAL(18,4) NOT NULL,
    close DECIMAL(18,4) NOT NULL,
    volume BIGINT DEFAULT 0,
    turnover DECIMAL(20,4) DEFAULT 0,
    UNIQUE(symbol, datetime, interval)
);

CREATE INDEX idx_minute_bars_symbol ON minute_bars(symbol);
CREATE INDEX idx_minute_bars_datetime ON minute_bars(datetime);
CREATE INDEX idx_minute_bars_interval ON minute_bars(interval);
CREATE INDEX idx_minute_bars_symbol_datetime ON minute_bars(symbol, datetime);
```

### 3.5 策略表 (strategies)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | PRIMARY KEY | 自增ID |
| name | VARCHAR(100) | UNIQUE, NOT NULL | 策略名称 |
| code | TEXT | | 策略代码 |
| parameters | JSONB | | 策略参数 |
| description | TEXT | | 策略描述 |
| version | VARCHAR(20) | | 版本号 |
| is_active | BOOLEAN | DEFAULT TRUE | 是否激活 |
| created_at | TIMESTAMP | DEFAULT NOW() | 创建时间 |
| updated_at | TIMESTAMP | | 更新时间 |

```sql
CREATE TABLE strategies (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    code TEXT,
    parameters JSONB DEFAULT '{}',
    description TEXT,
    version VARCHAR(20) DEFAULT '1.0.0',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE INDEX idx_strategies_name ON strategies(name);
CREATE INDEX idx_strategies_is_active ON strategies(is_active);
```

### 3.6 回测记录表 (backtests)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | PRIMARY KEY | 自增ID |
| strategy_id | BIGINT | FOREIGN KEY | 策略ID |
| start_date | DATE | NOT NULL | 开始日期 |
| end_date | DATE | NOT NULL | 结束日期 |
| symbols | JSONB | | 回测标的列表 |
| initial_capital | DECIMAL(20,4) | NOT NULL | 初始资金 |
| final_value | DECIMAL(20,4) | | 最终价值 |
| total_return | DECIMAL(10,6) | | 总收益率 |
| annual_return | DECIMAL(10,6) | | 年化收益率 |
| sharpe_ratio | DECIMAL(10,6) | | 夏普比率 |
| max_drawdown | DECIMAL(10,6) | | 最大回撤 |
| win_rate | DECIMAL(10,6) | | 胜率 |
| profit_factor | DECIMAL(10,6) | | 盈亏比 |
| trade_count | INTEGER | | 交易次数 |
| parameters | JSONB | | 回测参数 |
| created_at | TIMESTAMP | DEFAULT NOW() | 创建时间 |

```sql
CREATE TABLE backtests (
    id BIGSERIAL PRIMARY KEY,
    strategy_id BIGINT REFERENCES strategies(id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    symbols JSONB DEFAULT '[]',
    initial_capital DECIMAL(20,4) NOT NULL DEFAULT 1000000,
    final_value DECIMAL(20,4),
    total_return DECIMAL(10,6),
    annual_return DECIMAL(10,6),
    sharpe_ratio DECIMAL(10,6),
    max_drawdown DECIMAL(10,6),
    win_rate DECIMAL(10,6),
    profit_factor DECIMAL(10,6),
    trade_count INTEGER DEFAULT 0,
    parameters JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_backtests_strategy_id ON backtests(strategy_id);
CREATE INDEX idx_backtests_created_at ON backtests(created_at);
```

### 3.7 回测交易记录表 (backtest_trades)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | PRIMARY KEY | 自增ID |
| backtest_id | BIGINT | FOREIGN KEY | 回测ID |
| symbol | VARCHAR(20) | NOT NULL | 证券代码 |
| direction | VARCHAR(10) | NOT NULL | 交易方向 |
| price | DECIMAL(18,4) | NOT NULL | 成交价格 |
| volume | INTEGER | NOT NULL | 成交数量 |
| commission | DECIMAL(18,4) | | 手续费 |
| slippage | DECIMAL(18,4) | | 滑点 |
| pnl | DECIMAL(18,4) | | 盈亏 |
| datetime | TIMESTAMP | NOT NULL | 成交时间 |

```sql
CREATE TABLE backtest_trades (
    id BIGSERIAL PRIMARY KEY,
    backtest_id BIGINT REFERENCES backtests(id) ON DELETE CASCADE,
    symbol VARCHAR(20) NOT NULL,
    direction VARCHAR(10) NOT NULL CHECK (direction IN ('LONG', 'SHORT')),
    price DECIMAL(18,4) NOT NULL,
    volume INTEGER NOT NULL,
    commission DECIMAL(18,4) DEFAULT 0,
    slippage DECIMAL(18,4) DEFAULT 0,
    pnl DECIMAL(18,4),
    datetime TIMESTAMP NOT NULL
);

CREATE INDEX idx_backtest_trades_backtest_id ON backtest_trades(backtest_id);
CREATE INDEX idx_backtest_trades_symbol ON backtest_trades(symbol);
CREATE INDEX idx_backtest_trades_datetime ON backtest_trades(datetime);
```

### 3.8 订单表 (orders)

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT | PRIMARY KEY | 自增ID |
| order_id | VARCHAR(50) | UNIQUE, NOT NULL | 订单ID |
| strategy_id | BIGINT | FOREIGN KEY | 策略ID |
| symbol | VARCHAR(20) | NOT NULL | 证券代码 |
| exchange | VARCHAR(10) | NOT NULL | 交易所 |
| direction | VARCHAR(10) | NOT NULL | 方向 |
| order_type | VARCHAR(20) | NOT NULL | 订单类型 |
| price | DECIMAL(18,4) | | 委托价格 |
| volume | INTEGER | NOT NULL | 委托数量 |
| traded | INTEGER | DEFAULT 0 | 成交数量 |
| status | VARCHAR(20) | NOT NULL | 订单状态 |
| created_at | TIMESTAMP | DEFAULT NOW() | 创建时间 |
| updated_at | TIMESTAMP | | 更新时间 |

```sql
CREATE TABLE orders (
    id BIGSERIAL PRIMARY KEY,
    order_id VARCHAR(50) UNIQUE NOT NULL,
    strategy_id BIGINT REFERENCES strategies(id),
    symbol VARCHAR(20) NOT NULL,
    exchange VARCHAR(10) NOT NULL,
    direction VARCHAR(10) NOT NULL CHECK (direction IN ('LONG', 'SHORT')),
    order_type VARCHAR(20) NOT NULL CHECK (order_type IN ('LIMIT', 'MARKET', 'STOP', 'STOP_LIMIT')),
    price DECIMAL(18,4),
    volume INTEGER NOT NULL,
    traded INTEGER DEFAULT 0,
    status VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'SUBMITTED', 'PARTIAL', 'FILLED', 'CANCELLED', 'REJECTED')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);

CREATE INDEX idx_orders_order_id ON orders(order_id);
CREATE INDEX idx_orders_strategy_id ON orders(strategy_id);
CREATE INDEX idx_orders_symbol ON orders(symbol);
CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_orders_created_at ON orders(created_at);
```

### 3.9 系统配置表 (settings)

```sql
CREATE TABLE settings (
    key VARCHAR(100) PRIMARY KEY,
    value JSONB NOT NULL,
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 初始配置
INSERT INTO settings (key, value, description) VALUES
('data_sources', '{"default": "tushare", "available": ["tushare", "akshare"]}', '数据源配置'),
('backtest', '{"commission_rate": 0.0003, "slippage": 0.0001}', '回测默认配置'),
('ui', '{"theme": "dark", "language": "zh_CN"}', '界面配置');
```

---

## 4. SQLAlchemy ORM模型

```python
# src/core/data/models.py

from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import (
    Column, String, Integer, BigInteger, Date, DateTime,
    Numeric, Boolean, Text, ForeignKey, Index, JSON
)
from sqlalchemy.orm import relationship, DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """SQLAlchemy基类"""
    pass


class Exchange(Base):
    """交易所"""
    __tablename__ = "exchanges"
    
    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    country: Mapped[Optional[str]] = mapped_column(String(50))
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Shanghai")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    
    # 关系
    securities: Mapped[List["Security"]] = relationship(back_populates="exchange_ref")


class Security(Base):
    """证券信息"""
    __tablename__ = "securities"
    
    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    exchange: Mapped[str] = mapped_column(String(10), ForeignKey("exchanges.code"))
    sec_type: Mapped[str] = mapped_column(String(20), nullable=False)
    list_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="ACTIVE")
    industry: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # 关系
    exchange_ref: Mapped["Exchange"] = relationship(back_populates="securities")
    daily_bars: Mapped[List["DailyBar"]] = relationship(back_populates="security")


class DailyBar(Base):
    """日K线"""
    __tablename__ = "daily_bars"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), ForeignKey("securities.symbol"))
    date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, default=0)
    turnover: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=0)
    adj_factor: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=1.0)
    
    # 关系
    security: Mapped["Security"] = relationship(back_populates="daily_bars")
    
    __table_args__ = (
        Index("idx_daily_bars_symbol_date", "symbol", "date", unique=True),
    )


class Strategy(Base):
    """策略"""
    __tablename__ = "strategies"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[Optional[str]] = mapped_column(Text)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    description: Mapped[Optional[str]] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # 关系
    backtests: Mapped[List["Backtest"]] = relationship(back_populates="strategy")


class Backtest(Base):
    """回测记录"""
    __tablename__ = "backtests"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    strategy_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("strategies.id"))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=1000000)
    final_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 4))
    total_return: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 6))
    sharpe_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 6))
    max_drawdown: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 6))
    win_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 6))
    trade_count: Mapped[int] = mapped_column(Integer, default=0)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    
    # 关系
    strategy: Mapped["Strategy"] = relationship(back_populates="backtests")
    trades: Mapped[List["BacktestTrade"]] = relationship(back_populates="backtest")


class BacktestTrade(Base):
    """回测交易记录"""
    __tablename__ = "backtest_trades"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    backtest_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("backtests.id"))
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    volume: Mapped[int] = mapped_column(Integer, nullable=False)
    commission: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4))
    datetime: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    
    # 关系
    backtest: Mapped["Backtest"] = relationship(back_populates="trades")
```

---

## 5. 数据迁移

使用Alembic进行数据库版本管理：

```python
# alembic/versions/001_initial.py

"""Initial migration

Revision ID: 001
Create Date: 2026-01-21
"""

from alembic import op
import sqlalchemy as sa


def upgrade():
    # 创建交易所表
    op.create_table(
        'exchanges',
        sa.Column('code', sa.String(10), primary_key=True),
        sa.Column('name', sa.String(50), nullable=False),
        sa.Column('country', sa.String(50)),
        sa.Column('timezone', sa.String(50), default='Asia/Shanghai'),
        sa.Column('created_at', sa.DateTime, server_default=sa.func.now())
    )
    
    # 创建证券表
    op.create_table(
        'securities',
        sa.Column('symbol', sa.String(20), primary_key=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('exchange', sa.String(10), sa.ForeignKey('exchanges.code')),
        sa.Column('sec_type', sa.String(20), nullable=False),
        sa.Column('list_date', sa.Date),
        sa.Column('status', sa.String(10), default='ACTIVE'),
        sa.Column('industry', sa.String(50)),
        sa.Column('created_at', sa.DateTime, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime)
    )
    
    # ... 其他表


def downgrade():
    op.drop_table('securities')
    op.drop_table('exchanges')
    # ... 其他表
```

---

## 6. 查询优化建议

### 6.1 常用查询索引

```sql
-- 按日期范围查询K线
CREATE INDEX idx_daily_bars_date_range ON daily_bars(symbol, date);

-- 按策略查询回测
CREATE INDEX idx_backtests_strategy_date ON backtests(strategy_id, created_at DESC);

-- 按状态查询订单
CREATE INDEX idx_orders_status_time ON orders(status, created_at DESC);
```

### 6.2 查询示例

```python
# 获取指定日期范围的日K线
def get_daily_bars(symbol: str, start: date, end: date) -> List[DailyBar]:
    return session.query(DailyBar).filter(
        DailyBar.symbol == symbol,
        DailyBar.date >= start,
        DailyBar.date <= end
    ).order_by(DailyBar.date).all()

# 获取策略最近的回测记录
def get_recent_backtests(strategy_id: int, limit: int = 10) -> List[Backtest]:
    return session.query(Backtest).filter(
        Backtest.strategy_id == strategy_id
    ).order_by(Backtest.created_at.desc()).limit(limit).all()
```

---

## 7. 修订历史

| 版本 | 日期 | 修改内容 | 作者 |
|------|------|----------|------|
| v1.0.0 | 2026-01-21 | 初始版本 | 开发团队 |
