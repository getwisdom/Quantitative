"""
常量定义模块

定义系统中使用的枚举和常量
"""

from enum import Enum


class EventType(Enum):
    """事件类型"""
    
    # 行情事件
    TICK = "tick"                   # Tick数据
    BAR = "bar"                     # K线数据
    
    # 交易事件
    ORDER = "order"                 # 订单事件
    TRADE = "trade"                 # 成交事件
    POSITION = "position"           # 持仓更新
    ACCOUNT = "account"             # 账户更新
    
    # 系统事件
    LOG = "log"                     # 日志事件
    TIMER = "timer"                 # 定时器事件
    ERROR = "error"                 # 错误事件
    
    # 策略事件
    STRATEGY = "strategy"           # 策略事件
    SIGNAL = "signal"               # 信号事件
    CANCEL = "cancel"               # 撤单事件


class Direction(Enum):
    """交易方向"""
    
    LONG = "long"                   # 做多/买入
    SHORT = "short"                 # 做空/卖出


class OrderSide(Enum):
    """订单方向 (更通用的定义)"""
    
    BUY = "buy"                     # 买入
    SELL = "sell"                   # 卖出


class Offset(Enum):
    """开平方向（期货）"""
    
    OPEN = "open"                   # 开仓
    CLOSE = "close"                 # 平仓
    CLOSE_TODAY = "close_today"     # 平今
    CLOSE_YESTERDAY = "close_yesterday"  # 平昨


class OrderType(Enum):
    """订单类型"""
    
    LIMIT = "limit"                 # 限价单
    MARKET = "market"               # 市价单
    STOP = "stop"                   # 止损单
    STOP_LIMIT = "stop_limit"       # 止损限价单
    FAK = "fak"                     # FAK订单
    FOK = "fok"                     # FOK订单


class OrderStatus(Enum):
    """订单状态"""
    
    PENDING = "pending"             # 待提交
    SUBMITTED = "submitted"         # 已提交
    PARTIAL = "partial"             # 部分成交
    FILLED = "filled"               # 全部成交
    CANCELLED = "cancelled"         # 已撤销
    REJECTED = "rejected"           # 被拒绝
    EXPIRED = "expired"             # 已过期


class SecType(Enum):
    """证券类型"""
    
    STOCK = "stock"                 # 股票
    FUND = "fund"                   # 基金
    BOND = "bond"                   # 债券
    FUTURE = "future"               # 期货
    OPTION = "option"               # 期权
    INDEX = "index"                 # 指数
    ETF = "etf"                     # ETF
    FOREX = "forex"                 # 外汇
    CRYPTO = "crypto"               # 加密货币


class Exchange(Enum):
    """交易所"""
    
    # A股
    SH = "SH"                       # 上海证券交易所
    SZ = "SZ"                       # 深圳证券交易所
    BJ = "BJ"                       # 北京证券交易所
    
    # 期货
    CFFEX = "CFFEX"                 # 中国金融期货交易所
    SHFE = "SHFE"                   # 上海期货交易所
    DCE = "DCE"                     # 大连商品交易所
    CZCE = "CZCE"                   # 郑州商品交易所
    INE = "INE"                     # 上海国际能源交易中心
    GFEX = "GFEX"                   # 广州期货交易所
    
    # 其他
    HKEX = "HKEX"                   # 香港交易所
    LOCAL = "LOCAL"                 # 本地模拟


class Interval(Enum):
    """K线周期"""
    
    MINUTE = "1m"                   # 1分钟
    MINUTE_5 = "5m"                 # 5分钟
    MINUTE_15 = "15m"               # 15分钟
    MINUTE_30 = "30m"               # 30分钟
    HOUR = "1h"                     # 1小时
    HOUR_4 = "4h"                   # 4小时
    DAILY = "1d"                    # 日线
    WEEKLY = "1w"                   # 周线
    MONTHLY = "1M"                  # 月线


class LogLevel(Enum):
    """日志级别"""
    
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


# 常量
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"
TIME_FORMAT = "%H:%M:%S"

# 默认值
DEFAULT_CAPITAL = 1000000.0
DEFAULT_COMMISSION_RATE = 0.0003
DEFAULT_SLIPPAGE = 0.0001
