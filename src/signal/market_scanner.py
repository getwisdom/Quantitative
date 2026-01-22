# -*- coding: utf-8 -*-
"""
全市场扫描引擎

扫描A股所有股票，根据策略规则筛选适合交易的标的。

功能:
1. 获取全市场股票列表
2. 批量获取实时行情
3. 多策略筛选
4. 生成交易信号

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
import logging
import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, date
from enum import Enum
from typing import Dict, List, Optional, Callable, Tuple, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

logger = logging.getLogger(__name__)


class SignalType(Enum):
    """信号类型"""
    BUY = "买入"
    STRONG_BUY = "强烈买入"
    SELL = "卖出"
    STRONG_SELL = "强烈卖出"
    WATCH = "关注"


class SignalStrength(Enum):
    """信号强度"""
    WEAK = 1
    MEDIUM = 2
    STRONG = 3
    VERY_STRONG = 4


@dataclass
class StockInfo:
    """股票基本信息"""
    code: str               # 股票代码 (如 000001)
    name: str               # 股票名称
    market: str = ""        # 市场 (SH/SZ)
    industry: str = ""      # 所属行业
    
    @property
    def symbol(self) -> str:
        """获取完整代码 (如 000001.SZ)"""
        if self.market:
            return f"{self.code}.{self.market}"
        return self.code


@dataclass
class StockQuote:
    """股票实时行情"""
    code: str
    name: str
    price: float            # 现价
    open: float             # 开盘价
    high: float             # 最高价
    low: float              # 最低价
    pre_close: float        # 昨收
    volume: float           # 成交量（手）
    amount: float           # 成交额（元）
    change: float = 0.0     # 涨跌额
    change_pct: float = 0.0 # 涨跌幅
    turnover: float = 0.0   # 换手率
    pe_ratio: float = 0.0   # 市盈率
    pb_ratio: float = 0.0   # 市净率
    market_cap: float = 0.0 # 总市值（亿）
    timestamp: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if self.pre_close > 0:
            self.change = self.price - self.pre_close
            self.change_pct = (self.change / self.pre_close) * 100


@dataclass
class TradingSignal:
    """交易信号"""
    symbol: str
    name: str
    signal_type: SignalType
    strength: SignalStrength
    price: float
    reason: str
    strategy: str
    score: float = 0.0          # 综合评分 (0-100)
    target_price: float = 0.0   # 目标价
    stop_loss: float = 0.0      # 止损价
    indicators: Dict[str, float] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def is_buy_signal(self) -> bool:
        return self.signal_type in [SignalType.BUY, SignalType.STRONG_BUY]
    
    @property
    def is_sell_signal(self) -> bool:
        return self.signal_type in [SignalType.SELL, SignalType.STRONG_SELL]
    
    @property
    def signal_icon(self) -> str:
        icons = {
            SignalType.BUY: "🔵",
            SignalType.STRONG_BUY: "🟢",
            SignalType.SELL: "🟡",
            SignalType.STRONG_SELL: "🔴",
            SignalType.WATCH: "👀",
        }
        return icons.get(self.signal_type, "📌")
    
    def to_message(self) -> str:
        lines = [
            f"{self.signal_icon} {self.signal_type.value}信号 - {self.name}({self.symbol})",
            f"💰 现价: {self.price:.2f}",
            f"📊 评分: {self.score:.0f}/100",
            f"📝 原因: {self.reason}",
        ]
        if self.target_price > 0:
            lines.append(f"🎯 目标: {self.target_price:.2f}")
        if self.stop_loss > 0:
            lines.append(f"⛔ 止损: {self.stop_loss:.2f}")
        lines.append(f"⏰ 时间: {self.timestamp.strftime('%H:%M:%S')}")
        return "\n".join(lines)


class FilterRule(ABC):
    """筛选规则基类"""
    
    name: str = "基础规则"
    weight: float = 1.0  # 权重
    
    @abstractmethod
    def check(self, quote: StockQuote) -> Tuple[bool, float, str]:
        """
        检查是否满足条件
        
        Returns:
            (是否通过, 得分0-100, 原因描述)
        """
        pass


class PriceChangeFilter(FilterRule):
    """涨跌幅筛选"""
    
    name = "涨幅筛选"
    
    def __init__(self, min_change: float = 1.0, max_change: float = 7.0):
        """
        Args:
            min_change: 最小涨幅(%)
            max_change: 最大涨幅(%)，排除涨停板
        """
        self.min_change = min_change
        self.max_change = max_change
    
    def check(self, quote: StockQuote) -> Tuple[bool, float, str]:
        pct = quote.change_pct
        
        if pct < self.min_change or pct > self.max_change:
            return False, 0, ""
        
        # 根据涨幅计算得分
        if pct >= 5:
            score = 90
            reason = f"强势上涨 {pct:.2f}%"
        elif pct >= 3:
            score = 70
            reason = f"稳健上涨 {pct:.2f}%"
        else:
            score = 50
            reason = f"温和上涨 {pct:.2f}%"
        
        return True, score, reason


class VolumeFilter(FilterRule):
    """成交量筛选"""
    
    name = "量能筛选"
    
    def __init__(self, min_amount: float = 5000):
        """
        Args:
            min_amount: 最小成交额（万元）
        """
        self.min_amount = min_amount * 10000  # 转为元
    
    def check(self, quote: StockQuote) -> Tuple[bool, float, str]:
        if quote.amount < self.min_amount:
            return False, 0, "成交额不足"
        
        # 成交额越大得分越高
        amount_wan = quote.amount / 10000
        if amount_wan >= 100000:  # 10亿
            score = 95
            reason = f"巨量成交 {amount_wan/10000:.1f}亿"
        elif amount_wan >= 50000:  # 5亿
            score = 80
            reason = f"大量成交 {amount_wan/10000:.1f}亿"
        elif amount_wan >= 10000:  # 1亿
            score = 60
            reason = f"活跃成交 {amount_wan/10000:.1f}亿"
        else:
            score = 40
            reason = f"成交额 {amount_wan:.0f}万"
        
        return True, score, reason


class TurnoverFilter(FilterRule):
    """换手率筛选"""
    
    name = "换手率筛选"
    
    def __init__(self, min_turnover: float = 3.0, max_turnover: float = 20.0):
        """
        Args:
            min_turnover: 最小换手率(%)
            max_turnover: 最大换手率(%)，过高可能有风险
        """
        self.min_turnover = min_turnover
        self.max_turnover = max_turnover
    
    def check(self, quote: StockQuote) -> Tuple[bool, float, str]:
        if quote.turnover <= 0:
            return True, 50, "换手率未知"
        
        if quote.turnover < self.min_turnover:
            return False, 0, "换手不足"
        
        if quote.turnover > self.max_turnover:
            return False, 0, "换手过高风险"
        
        # 适中的换手率得分高
        if 5 <= quote.turnover <= 10:
            score = 80
            reason = f"活跃换手 {quote.turnover:.1f}%"
        elif quote.turnover > 10:
            score = 60
            reason = f"高换手 {quote.turnover:.1f}%"
        else:
            score = 50
            reason = f"换手率 {quote.turnover:.1f}%"
        
        return True, score, reason


class PricePositionFilter(FilterRule):
    """价格位置筛选（日内强势）"""
    
    name = "价格位置"
    
    def check(self, quote: StockQuote) -> Tuple[bool, float, str]:
        if quote.high <= quote.low:
            return True, 50, "价格平稳"
        
        # 计算价格在日内区间的位置 (0-100%)
        position = (quote.price - quote.low) / (quote.high - quote.low) * 100
        
        if position >= 80:
            score = 90
            reason = f"价格强势，处于日内高位 {position:.0f}%"
        elif position >= 50:
            score = 60
            reason = f"价格中位 {position:.0f}%"
        else:
            return False, 0, "价格偏弱"
        
        return True, score, reason


class MarketCapFilter(FilterRule):
    """市值筛选"""
    
    name = "市值筛选"
    
    def __init__(self, min_cap: float = 50, max_cap: float = 2000):
        """
        Args:
            min_cap: 最小市值（亿）
            max_cap: 最大市值（亿）
        """
        self.min_cap = min_cap
        self.max_cap = max_cap
    
    def check(self, quote: StockQuote) -> Tuple[bool, float, str]:
        if quote.market_cap <= 0:
            return True, 50, "市值未知"
        
        if quote.market_cap < self.min_cap or quote.market_cap > self.max_cap:
            return False, 0, f"市值不在范围 {self.min_cap}-{self.max_cap}亿"
        
        # 中小市值得分更高（弹性更大）
        if 100 <= quote.market_cap <= 500:
            score = 80
            reason = f"中盘股 {quote.market_cap:.0f}亿"
        elif quote.market_cap < 100:
            score = 70
            reason = f"小盘股 {quote.market_cap:.0f}亿"
        else:
            score = 50
            reason = f"大盘股 {quote.market_cap:.0f}亿"
        
        return True, score, reason


class MarketScanner:
    """
    全市场扫描引擎
    
    使用示例:
    ```python
    scanner = MarketScanner()
    
    # 添加筛选规则
    scanner.add_filter(PriceChangeFilter(min_change=2, max_change=7))
    scanner.add_filter(VolumeFilter(min_amount=10000))
    scanner.add_filter(TurnoverFilter(min_turnover=3))
    
    # 设置信号回调
    scanner.set_signal_callback(lambda signal: print(signal.to_message()))
    
    # 启动扫描
    scanner.start()
    ```
    """
    
    # 东方财富备选API服务器列表（多个节点轮询）
    API_SERVERS = [
        "http://push2.eastmoney.com",
        "http://push2ex.eastmoney.com",
        "http://80.push2.eastmoney.com",
        "http://82.push2.eastmoney.com",
        "http://83.push2.eastmoney.com",
        "http://84.push2.eastmoney.com",
        "http://85.push2.eastmoney.com",
        "http://86.push2.eastmoney.com",
    ]
    
    # 新浪备选API（作为东方财富的后备）
    SINA_API = "http://hq.sinajs.cn/list="
    
    # 历史数据存储目录
    HISTORY_DIR = "data/scanner_history"
    
    def __init__(self, scan_interval: float = 30.0, max_workers: int = 10, save_history: bool = True):
        """
        Args:
            scan_interval: 扫描间隔（秒）
            max_workers: 并发线程数
        """
        self._scan_interval = scan_interval
        self._max_workers = max_workers
        
        # API服务器状态
        self._current_server_idx = 0
        self._server_failures: Dict[str, int] = {}  # 记录每个服务器失败次数
        
        # 股票列表缓存
        self._stock_list: List[StockInfo] = []
        self._last_list_update: Optional[datetime] = None
        
        # 行情缓存
        self._quotes: Dict[str, StockQuote] = {}
        
        # 筛选规则
        self._filters: List[FilterRule] = []
        
        # 信号回调
        self._signal_callbacks: List[Callable[[TradingSignal], None]] = []
        
        # 已触发的信号（防重复）
        self._triggered_signals: Dict[str, datetime] = {}
        self._signal_cooldown = timedelta(minutes=30)
        
        # 扫描结果
        self._scan_results: List[TradingSignal] = []
        self._last_scan_time: Optional[datetime] = None
        
        # 运行状态
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 历史记录配置
        self._save_history = save_history
        self._history_dir = Path(self.HISTORY_DIR)
        if self._save_history:
            self._ensure_history_dir()
        
        logger.info("全市场扫描引擎初始化完成")
    
    def _ensure_history_dir(self) -> None:
        """确保历史数据目录存在"""
        self._history_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建子目录
        (self._history_dir / "signals").mkdir(exist_ok=True)  # 信号记录
        (self._history_dir / "daily").mkdir(exist_ok=True)    # 每日汇总
        (self._history_dir / "analysis").mkdir(exist_ok=True) # 分析报告
    
    def _get_next_server(self) -> str:
        """获取下一个可用的API服务器"""
        # 优先使用失败次数少的服务器
        servers = sorted(
            self.API_SERVERS,
            key=lambda s: self._server_failures.get(s, 0)
        )
        return servers[0]
    
    def _mark_server_failed(self, server: str) -> None:
        """标记服务器失败"""
        count = self._server_failures.get(server, 0)
        self._server_failures[server] = count + 1
        logger.warning(f"服务器 {server} 失败次数: {count + 1}")
    
    def _mark_server_success(self, server: str) -> None:
        """标记服务器成功，重置失败计数"""
        if server in self._server_failures:
            self._server_failures[server] = 0
    
    def _request_with_fallback(self, endpoint: str, params: dict, timeout: int = 20) -> Optional[dict]:
        """
        带有服务器故障转移的请求
        
        尝试多个服务器，直到成功或全部失败
        """
        tried_servers = set()
        last_error = None
        
        for _ in range(len(self.API_SERVERS)):
            server = self._get_next_server()
            
            if server in tried_servers:
                continue
            tried_servers.add(server)
            
            url = f"{server}{endpoint}"
            
            try:
                time.sleep(0.3)  # 请求前节流
                resp = requests.get(url, params=params, timeout=timeout)
                resp.raise_for_status()
                data = resp.json()
                
                # 检查返回数据是否有效
                if data.get('data') is not None:
                    self._mark_server_success(server)
                    return data
                else:
                    logger.warning(f"服务器 {server} 返回空数据")
                    self._mark_server_failed(server)
                    
            except requests.exceptions.Timeout:
                logger.warning(f"服务器 {server} 请求超时")
                self._mark_server_failed(server)
                last_error = "请求超时"
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"服务器 {server} 连接失败: {e}")
                self._mark_server_failed(server)
                last_error = str(e)
            except Exception as e:
                logger.warning(f"服务器 {server} 请求异常: {e}")
                self._mark_server_failed(server)
                last_error = str(e)
            
            time.sleep(0.5)  # 切换服务器前等待
        
        logger.error(f"所有API服务器均不可用，最后错误: {last_error}")
        return None
    
    def _get_quotes_from_sina(self, codes: List[str]) -> Dict[str, StockQuote]:
        """
        新浪财经备选接口获取行情
        
        仅在东方财富完全不可用时使用
        """
        parsed_quotes = {}
        
        if not codes:
            return parsed_quotes
        
        def safe_float(val, default=0.0):
            try:
                return float(val) if val else default
            except:
                return default
        
        # 新浪接口每次最多请求100只
        batch_size = 100
        for i in range(0, len(codes), batch_size):
            batch = codes[i:i+batch_size]
            
            # 转换代码格式: 000001 -> sz000001, 600001 -> sh600001
            sina_codes = []
            for code in batch:
                if code.startswith('6') or code.startswith('9'):
                    sina_codes.append(f"sh{code}")
                else:
                    sina_codes.append(f"sz{code}")
            
            try:
                url = f"{self.SINA_API}{','.join(sina_codes)}"
                headers = {'Referer': 'http://finance.sina.com.cn'}
                
                time.sleep(0.3)
                resp = requests.get(url, headers=headers, timeout=15)
                resp.encoding = 'gbk'
                
                # 解析新浪格式的响应
                # var hq_str_sz000001="平安银行,17.35,17.23,...";
                for line in resp.text.strip().split('\n'):
                    if not line or '=' not in line:
                        continue
                    
                    try:
                        # 提取代码
                        var_part, data_part = line.split('=', 1)
                        code_with_market = var_part.split('_')[-1]
                        code = code_with_market[2:]  # 去掉 sh/sz 前缀
                        
                        # 提取数据
                        data_str = data_part.strip('";\n')
                        if not data_str:
                            continue
                        
                        fields = data_str.split(',')
                        if len(fields) < 32:
                            continue
                        
                        name = fields[0]
                        if 'ST' in name or '退' in name:
                            continue
                        
                        price = safe_float(fields[3])
                        if price <= 0:
                            continue
                        
                        pre_close = safe_float(fields[2])
                        
                        quote = StockQuote(
                            code=code,
                            name=name,
                            price=price,
                            open=safe_float(fields[1]),
                            high=safe_float(fields[4]),
                            low=safe_float(fields[5]),
                            pre_close=pre_close,
                            volume=safe_float(fields[8]) / 100,  # 转为手
                            amount=safe_float(fields[9]),
                        )
                        parsed_quotes[code] = quote
                        
                    except Exception:
                        continue
                        
            except Exception as e:
                logger.warning(f"新浪接口批次 {i//batch_size + 1} 失败: {e}")
                continue
            
            time.sleep(0.2)
        
        if parsed_quotes:
            logger.info(f"新浪备选接口获取到 {len(parsed_quotes)} 只股票行情")
        
        return parsed_quotes
    
    def _get_stock_list_from_sina(self) -> List[StockInfo]:
        """
        从新浪获取股票列表（备选方案）
        """
        stocks = []
        
        try:
            # 新浪股票列表接口
            url = "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
            
            # 沪市A股
            params = {
                'page': 1,
                'num': 5000,
                'sort': 'symbol',
                'asc': 1,
                'node': 'sh_a',
                'symbol': '',
                '_s_r_a': 'page'
            }
            
            time.sleep(0.3)
            resp = requests.get(url, params=params, timeout=20)
            data = resp.json()
            
            for item in data:
                code = item.get('symbol', '')[2:]  # 去掉 sh 前缀
                name = item.get('name', '')
                if code and name and 'ST' not in name and '退' not in name:
                    stocks.append(StockInfo(code=code, name=name, market='SH'))
            
            # 深市A股
            time.sleep(0.5)
            params['node'] = 'sz_a'
            resp = requests.get(url, params=params, timeout=20)
            data = resp.json()
            
            for item in data:
                code = item.get('symbol', '')[2:]  # 去掉 sz 前缀
                name = item.get('name', '')
                if code and name and 'ST' not in name and '退' not in name:
                    stocks.append(StockInfo(code=code, name=name, market='SZ'))
            
            logger.info(f"新浪备选接口获取到 {len(stocks)} 只股票")
            
        except Exception as e:
            logger.error(f"新浪股票列表获取失败: {e}")
        
        return stocks
    
    def add_filter(self, rule: FilterRule) -> None:
        """添加筛选规则"""
        self._filters.append(rule)
        logger.info(f"添加筛选规则: {rule.name}")
    
    def remove_filter(self, name: str) -> None:
        """移除筛选规则"""
        self._filters = [f for f in self._filters if f.name != name]
    
    def set_signal_callback(self, callback: Callable[[TradingSignal], None]) -> None:
        """设置信号回调"""
        self._signal_callbacks.append(callback)
    
    def get_stock_list(self, force_refresh: bool = False) -> List[StockInfo]:
        """获取A股全市场股票列表（带备选服务器）"""
        # 每天只更新一次列表
        if not force_refresh and self._stock_list and self._last_list_update:
            if datetime.now().date() == self._last_list_update.date():
                return self._stock_list
        
        logger.info("正在获取全市场股票列表...")
        stocks = []
        
        endpoint = "/api/qt/clist/get"
        
        # 沪市主板
        params_sh = {
            'pn': 1, 'pz': 5000, 'po': 1, 'np': 1,
            'fltt': 2, 'invt': 2, 'fid': 'f3',
            'fs': 'm:1 t:2,m:1 t:23',  # 沪市
            'fields': 'f12,f14,f100'   # 代码,名称,行业
        }
        
        data = self._request_with_fallback(endpoint, params_sh)
        if data and data.get('data') and data['data'].get('diff'):
            for item in data['data']['diff']:
                stocks.append(StockInfo(
                    code=item.get('f12', ''),
                    name=item.get('f14', ''),
                    market='SH',
                    industry=item.get('f100', '')
                ))
            logger.info(f"获取沪市 {len(stocks)} 只股票")
        
        time.sleep(0.5)  # 请求间隔
        
        # 深市主板+创业板
        params_sz = params_sh.copy()
        params_sz['fs'] = 'm:0 t:6,m:0 t:80'  # 深市
        
        data = self._request_with_fallback(endpoint, params_sz)
        sz_count = 0
        if data and data.get('data') and data['data'].get('diff'):
            for item in data['data']['diff']:
                stocks.append(StockInfo(
                    code=item.get('f12', ''),
                    name=item.get('f14', ''),
                    market='SZ',
                    industry=item.get('f100', '')
                ))
                sz_count += 1
            logger.info(f"获取深市 {sz_count} 只股票")
        
        # 过滤ST和退市股
        stocks = [s for s in stocks if s.name 
                 and 'ST' not in s.name 
                 and '退' not in s.name
                 and s.code]
        
        if stocks:
            self._stock_list = stocks
            self._last_list_update = datetime.now()
            logger.info(f"股票列表更新完成，共 {len(stocks)} 只股票")
        else:
            # 尝试新浪备选接口
            logger.warning("东方财富服务器不可用，尝试新浪备选接口...")
            stocks = self._get_stock_list_from_sina()
            if stocks:
                self._stock_list = stocks
                self._last_list_update = datetime.now()
            else:
                logger.error("所有数据源均不可用")
        
        return self._stock_list
    
    def get_realtime_quotes(self, codes: List[str] = None) -> List[Dict[str, Any]]:
        """
        批量获取实时行情（带备选服务器）
        
        Args:
            codes: 股票代码列表，None表示获取全部 (当前版本忽略此参数)
            
        Returns:
            行情数据列表 (原始格式用于调试)
        """
        all_quotes = []
        parsed_quotes = {}
        
        # 辅助函数: 安全转换浮点数
        def safe_float(val, default=0.0):
            if val is None or val == '-' or val == '':
                return default
            try:
                return float(val)
            except (ValueError, TypeError):
                return default
        
        endpoint = "/api/qt/clist/get"
        
        # 分页获取全市场股票行情
        page = 1
        max_pages = 10  # 安全限制，防止无限循环
        
        while page <= max_pages:
            params = {
                'pn': page, 
                'pz': 1000,     # 每页1000只
                'po': 1, 
                'np': 1,
                'fltt': 2, 
                'invt': 2, 
                'fid': 'f3',
                'fs': 'm:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23',  # 沪深主板+创业板
                'fields': 'f2,f3,f4,f5,f6,f8,f9,f12,f14,f15,f16,f17,f18,f20,f23'
                # f2现价 f3涨跌幅 f4涨跌额 f5成交量 f6成交额 f8换手率
                # f9市盈率 f12代码 f14名称 f15最高 f16最低 f17开盘 f18昨收 
                # f20总市值 f23市净率
            }
            
            data = self._request_with_fallback(endpoint, params)
            
            if not data or not data.get('data') or not data['data'].get('diff'):
                if page == 1:
                    logger.error("获取实时行情失败，所有服务器均不可用")
                break
                
            items = data['data']['diff']
            all_quotes.extend(items)
            
            # 解析为 StockQuote 对象
            for item in items:
                code = item.get('f12', '')
                if not code:
                    continue
                
                name = item.get('f14', '')
                # 跳过ST和退市
                if 'ST' in name or '退' in name:
                    continue
                
                try:
                    quote = StockQuote(
                        code=code,
                        name=name,
                        price=safe_float(item.get('f2')),
                        open=safe_float(item.get('f17')),
                        high=safe_float(item.get('f15')),
                        low=safe_float(item.get('f16')),
                        pre_close=safe_float(item.get('f18')),
                        volume=safe_float(item.get('f5')),
                        amount=safe_float(item.get('f6')),
                        change_pct=safe_float(item.get('f3')),
                        turnover=safe_float(item.get('f8')),
                        pe_ratio=safe_float(item.get('f9')),
                        pb_ratio=safe_float(item.get('f23')),
                        market_cap=safe_float(item.get('f20')) / 100000000,  # 转为亿
                    )
                    parsed_quotes[code] = quote
                except Exception:
                    continue
            
            # 检查是否还有更多页
            total = data.get('data', {}).get('total', 0)
            if page * 1000 >= total:
                break
                
            page += 1
            time.sleep(0.2)  # 分页间隔
        
        if parsed_quotes:
            logger.info(f"获取到 {len(parsed_quotes)} 只股票行情")
        else:
            # 尝试新浪备选接口
            logger.warning("东方财富服务器不可用，尝试新浪备选接口...")
            if self._stock_list:
                codes = [s.code for s in self._stock_list[:500]]  # 限制数量
                parsed_quotes = self._get_quotes_from_sina(codes)
        
        self._quotes = parsed_quotes
        return all_quotes  # 返回原始数据用于调试
    
    def scan(self) -> List[TradingSignal]:
        """执行一次全市场扫描"""
        signals = []
        
        logger.info("开始全市场扫描...")
        start_time = time.time()
        
        # 获取行情 (会更新 self._quotes)
        self.get_realtime_quotes()
        
        if not self._quotes:
            logger.warning("未获取到行情数据")
            return signals
        
        logger.info(f"扫描 {len(self._quotes)} 只股票...")
        
        # 筛选
        for code, quote in self._quotes.items():
            # 跳过价格为0的
            if quote.price <= 0:
                continue
            
            # 检查所有规则
            total_score = 0
            total_weight = 0
            passed = True
            reasons = []
            
            for rule in self._filters:
                ok, score, reason = rule.check(quote)
                if not ok:
                    passed = False
                    break
                
                total_score += score * rule.weight
                total_weight += rule.weight
                if reason:
                    reasons.append(reason)
            
            if not passed or total_weight == 0:
                continue
            
            # 计算综合评分
            final_score = total_score / total_weight
            
            if final_score < 50:
                continue
            
            # 确定信号类型
            if final_score >= 80:
                signal_type = SignalType.STRONG_BUY
                strength = SignalStrength.VERY_STRONG
            elif final_score >= 60:
                signal_type = SignalType.BUY
                strength = SignalStrength.STRONG
            else:
                signal_type = SignalType.WATCH
                strength = SignalStrength.MEDIUM
            
            # 检查冷却期
            signal_key = f"{code}_{signal_type.value}"
            if signal_key in self._triggered_signals:
                last_time = self._triggered_signals[signal_key]
                if datetime.now() - last_time < self._signal_cooldown:
                    continue
            
            # 创建信号
            signal = TradingSignal(
                symbol=code,
                name=quote.name,
                signal_type=signal_type,
                strength=strength,
                price=quote.price,
                reason=" | ".join(reasons[:3]),  # 最多3个原因
                strategy="全市场扫描",
                score=final_score,
                target_price=quote.price * 1.05,  # 目标5%
                stop_loss=quote.price * 0.97,     # 止损3%
                indicators={
                    'change_pct': quote.change_pct,
                    'turnover': quote.turnover,
                    'amount': quote.amount,
                    'market_cap': quote.market_cap,
                }
            )
            
            signals.append(signal)
            self._triggered_signals[signal_key] = datetime.now()
        
        # 按评分排序
        signals.sort(key=lambda s: s.score, reverse=True)
        
        # 只保留前20个
        signals = signals[:20]
        
        self._scan_results = signals
        self._last_scan_time = datetime.now()
        
        elapsed = time.time() - start_time
        logger.info(f"扫描完成，耗时 {elapsed:.1f}秒，发现 {len(signals)} 个信号")
        
        # 保存历史记录
        if self._save_history and signals:
            self._save_signals_to_history(signals)
        
        # 触发回调
        for signal in signals:
            for callback in self._signal_callbacks:
                try:
                    callback(signal)
                except Exception as e:
                    logger.error(f"信号回调失败: {e}")
        
        return signals
    
    # ==================== 历史数据管理 ====================
    
    def _signal_to_dict(self, signal: TradingSignal) -> dict:
        """将信号转换为可序列化的字典"""
        return {
            'symbol': signal.symbol,
            'name': signal.name,
            'signal_type': signal.signal_type.value,
            'strength': signal.strength.value,
            'price': signal.price,
            'reason': signal.reason,
            'strategy': signal.strategy,
            'score': signal.score,
            'target_price': signal.target_price,
            'stop_loss': signal.stop_loss,
            'indicators': signal.indicators,
            'timestamp': signal.timestamp.isoformat(),
        }
    
    def _dict_to_signal(self, d: dict) -> TradingSignal:
        """从字典恢复信号对象"""
        # 解析信号类型
        signal_type = SignalType.BUY
        for st in SignalType:
            if st.value == d.get('signal_type'):
                signal_type = st
                break
        
        # 解析信号强度
        strength = SignalStrength.MEDIUM
        for ss in SignalStrength:
            if ss.value == d.get('strength'):
                strength = ss
                break
        
        return TradingSignal(
            symbol=d['symbol'],
            name=d['name'],
            signal_type=signal_type,
            strength=strength,
            price=d['price'],
            reason=d['reason'],
            strategy=d.get('strategy', '全市场扫描'),
            score=d.get('score', 0),
            target_price=d.get('target_price', 0),
            stop_loss=d.get('stop_loss', 0),
            indicators=d.get('indicators', {}),
            timestamp=datetime.fromisoformat(d['timestamp']) if d.get('timestamp') else datetime.now(),
        )
    
    def _save_signals_to_history(self, signals: List[TradingSignal]) -> None:
        """保存信号到历史记录"""
        if not signals:
            return
        
        try:
            now = datetime.now()
            date_str = now.strftime('%Y-%m-%d')
            time_str = now.strftime('%H%M%S')
            
            # 1. 保存到信号目录（每次扫描一个文件）
            signal_file = self._history_dir / "signals" / f"{date_str}_{time_str}.json"
            signal_data = {
                'scan_time': now.isoformat(),
                'signal_count': len(signals),
                'signals': [self._signal_to_dict(s) for s in signals]
            }
            
            with open(signal_file, 'w', encoding='utf-8') as f:
                json.dump(signal_data, f, ensure_ascii=False, indent=2)
            
            # 2. 追加到每日汇总文件
            daily_file = self._history_dir / "daily" / f"{date_str}.json"
            
            if daily_file.exists():
                with open(daily_file, 'r', encoding='utf-8') as f:
                    daily_data = json.load(f)
            else:
                daily_data = {
                    'date': date_str,
                    'total_scans': 0,
                    'total_signals': 0,
                    'unique_stocks': [],
                    'scans': []
                }
            
            # 更新每日统计
            daily_data['total_scans'] += 1
            daily_data['total_signals'] += len(signals)
            
            # 记录唯一股票
            for s in signals:
                if s.symbol not in daily_data['unique_stocks']:
                    daily_data['unique_stocks'].append(s.symbol)
            
            # 添加本次扫描摘要
            scan_summary = {
                'time': now.strftime('%H:%M:%S'),
                'count': len(signals),
                'top_signals': [
                    {'symbol': s.symbol, 'name': s.name, 'score': s.score, 'price': s.price}
                    for s in signals[:5]
                ]
            }
            daily_data['scans'].append(scan_summary)
            
            with open(daily_file, 'w', encoding='utf-8') as f:
                json.dump(daily_data, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"历史记录已保存: {signal_file.name}")
            
        except Exception as e:
            logger.error(f"保存历史记录失败: {e}")
    
    def get_history_dates(self) -> List[str]:
        """获取有历史记录的日期列表"""
        dates = []
        daily_dir = self._history_dir / "daily"
        
        if daily_dir.exists():
            for f in sorted(daily_dir.glob("*.json"), reverse=True):
                dates.append(f.stem)  # 2026-01-22
        
        return dates
    
    def get_daily_summary(self, date_str: str = None) -> Optional[dict]:
        """
        获取某一天的扫描汇总
        
        Args:
            date_str: 日期字符串，如 "2026-01-22"，None表示今天
        """
        if date_str is None:
            date_str = datetime.now().strftime('%Y-%m-%d')
        
        daily_file = self._history_dir / "daily" / f"{date_str}.json"
        
        if not daily_file.exists():
            return None
        
        try:
            with open(daily_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"读取每日汇总失败: {e}")
            return None
    
    def get_signals_by_date(self, date_str: str = None) -> List[TradingSignal]:
        """
        获取某一天的所有信号
        
        Args:
            date_str: 日期字符串，如 "2026-01-22"，None表示今天
        """
        if date_str is None:
            date_str = datetime.now().strftime('%Y-%m-%d')
        
        signals = []
        signal_dir = self._history_dir / "signals"
        
        if not signal_dir.exists():
            return signals
        
        # 查找该日期的所有信号文件
        for f in sorted(signal_dir.glob(f"{date_str}_*.json")):
            try:
                with open(f, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    for s_dict in data.get('signals', []):
                        signals.append(self._dict_to_signal(s_dict))
            except Exception as e:
                logger.error(f"读取信号文件失败 {f}: {e}")
        
        return signals
    
    def get_stock_signal_history(self, symbol: str, days: int = 30) -> List[TradingSignal]:
        """
        获取某只股票的历史信号
        
        Args:
            symbol: 股票代码
            days: 查询最近多少天
        """
        signals = []
        signal_dir = self._history_dir / "signals"
        
        if not signal_dir.exists():
            return signals
        
        # 计算日期范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        for f in sorted(signal_dir.glob("*.json"), reverse=True):
            try:
                # 从文件名解析日期
                file_date_str = f.stem.split('_')[0]
                file_date = datetime.strptime(file_date_str, '%Y-%m-%d')
                
                if file_date < start_date:
                    break  # 已经超出范围
                
                with open(f, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    for s_dict in data.get('signals', []):
                        if s_dict.get('symbol') == symbol:
                            signals.append(self._dict_to_signal(s_dict))
                            
            except Exception as e:
                continue
        
        return signals
    
    def get_top_stocks(self, days: int = 7, top_n: int = 20) -> List[dict]:
        """
        获取最近N天出现次数最多的股票
        
        Args:
            days: 统计最近多少天
            top_n: 返回前多少名
            
        Returns:
            [{'symbol': '000001', 'name': '平安银行', 'count': 5, 'avg_score': 75.5}, ...]
        """
        stock_stats = {}  # {symbol: {'name': ..., 'count': 0, 'scores': []}}
        signal_dir = self._history_dir / "signals"
        
        if not signal_dir.exists():
            return []
        
        # 计算日期范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        for f in sorted(signal_dir.glob("*.json"), reverse=True):
            try:
                file_date_str = f.stem.split('_')[0]
                file_date = datetime.strptime(file_date_str, '%Y-%m-%d')
                
                if file_date < start_date:
                    break
                
                with open(f, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    for s_dict in data.get('signals', []):
                        symbol = s_dict.get('symbol')
                        if symbol:
                            if symbol not in stock_stats:
                                stock_stats[symbol] = {
                                    'name': s_dict.get('name', ''),
                                    'count': 0,
                                    'scores': [],
                                    'last_price': s_dict.get('price', 0),
                                    'last_time': s_dict.get('timestamp', ''),
                                }
                            stock_stats[symbol]['count'] += 1
                            stock_stats[symbol]['scores'].append(s_dict.get('score', 0))
                            
            except Exception:
                continue
        
        # 计算平均分并排序
        result = []
        for symbol, stats in stock_stats.items():
            avg_score = sum(stats['scores']) / len(stats['scores']) if stats['scores'] else 0
            result.append({
                'symbol': symbol,
                'name': stats['name'],
                'count': stats['count'],
                'avg_score': round(avg_score, 1),
                'last_price': stats['last_price'],
                'last_time': stats['last_time'],
            })
        
        # 按出现次数排序
        result.sort(key=lambda x: (x['count'], x['avg_score']), reverse=True)
        
        return result[:top_n]
    
    def generate_daily_report(self, date_str: str = None) -> str:
        """
        生成每日分析报告
        
        Args:
            date_str: 日期字符串，None表示今天
        """
        if date_str is None:
            date_str = datetime.now().strftime('%Y-%m-%d')
        
        summary = self.get_daily_summary(date_str)
        if not summary:
            return f"没有 {date_str} 的扫描记录"
        
        signals = self.get_signals_by_date(date_str)
        
        # 统计信号类型分布
        type_counts = {}
        for s in signals:
            t = s.signal_type.value
            type_counts[t] = type_counts.get(t, 0) + 1
        
        # 统计股票出现频率
        stock_counts = {}
        for s in signals:
            stock_counts[s.symbol] = stock_counts.get(s.symbol, 0) + 1
        
        # 找出高频股票
        hot_stocks = sorted(stock_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        # 生成报告
        report_lines = [
            f"📊 智能选股日报 - {date_str}",
            "=" * 40,
            f"📈 扫描次数: {summary['total_scans']}",
            f"📋 总信号数: {summary['total_signals']}",
            f"🎯 涉及股票: {len(summary['unique_stocks'])} 只",
            "",
            "📌 信号类型分布:",
        ]
        
        for t, c in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
            report_lines.append(f"   • {t}: {c} 次")
        
        report_lines.append("")
        report_lines.append("🔥 热门股票 (出现频率最高):")
        
        for i, (symbol, count) in enumerate(hot_stocks, 1):
            # 找到该股票的最新信号获取名称
            name = symbol
            for s in signals:
                if s.symbol == symbol:
                    name = s.name
                    break
            report_lines.append(f"   {i}. {name}({symbol}): {count} 次")
        
        report_lines.append("")
        report_lines.append("⏰ 扫描时间分布:")
        
        for scan in summary['scans'][-5:]:  # 最后5次扫描
            report_lines.append(f"   • {scan['time']}: {scan['count']} 个信号")
        
        report = "\n".join(report_lines)
        
        # 保存报告
        try:
            report_file = self._history_dir / "analysis" / f"report_{date_str}.txt"
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(report)
        except Exception as e:
            logger.error(f"保存报告失败: {e}")
        
        return report
    
    def clean_old_history(self, keep_days: int = 90) -> int:
        """
        清理旧的历史数据
        
        Args:
            keep_days: 保留最近多少天的数据
            
        Returns:
            删除的文件数量
        """
        deleted = 0
        cutoff_date = datetime.now() - timedelta(days=keep_days)
        
        for subdir in ['signals', 'daily', 'analysis']:
            dir_path = self._history_dir / subdir
            if not dir_path.exists():
                continue
            
            for f in dir_path.glob("*"):
                try:
                    # 从文件名解析日期
                    date_str = f.stem.split('_')[0].replace('report_', '')
                    file_date = datetime.strptime(date_str, '%Y-%m-%d')
                    
                    if file_date < cutoff_date:
                        f.unlink()
                        deleted += 1
                except Exception:
                    continue
        
        if deleted > 0:
            logger.info(f"已清理 {deleted} 个过期历史文件")
        
        return deleted
    
    def start(self) -> None:
        """启动扫描"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._scan_loop, daemon=True)
        self._thread.start()
        logger.info("全市场扫描引擎已启动")
    
    def stop(self) -> None:
        """停止扫描"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None
        logger.info("全市场扫描引擎已停止")
    
    def _scan_loop(self) -> None:
        """扫描循环"""
        while self._running:
            try:
                # 检查是否在交易时间
                now = datetime.now()
                weekday = now.weekday()
                hour = now.hour
                minute = now.minute
                
                # 交易时间: 周一至周五 9:30-11:30, 13:00-15:00
                is_trading_time = (
                    weekday < 5 and
                    ((hour == 9 and minute >= 30) or 
                     (hour == 10) or 
                     (hour == 11 and minute <= 30) or
                     (hour >= 13 and hour < 15))
                )
                
                if is_trading_time:
                    self.scan()
                else:
                    logger.debug("非交易时间，跳过扫描")
                
            except Exception as e:
                logger.error(f"扫描出错: {e}")
            
            # 等待下次扫描
            for _ in range(int(self._scan_interval)):
                if not self._running:
                    break
                time.sleep(1)
    
    def get_results(self) -> List[TradingSignal]:
        """获取最近的扫描结果"""
        return self._scan_results.copy()
    
    @property
    def is_running(self) -> bool:
        return self._running
    
    @property
    def stock_count(self) -> int:
        return len(self._stock_list)
    
    @property
    def last_scan_time(self) -> Optional[datetime]:
        return self._last_scan_time


def create_default_scanner() -> MarketScanner:
    """创建默认配置的扫描器"""
    scanner = MarketScanner(scan_interval=60)  # 每分钟扫描一次
    
    # 添加默认筛选规则
    scanner.add_filter(PriceChangeFilter(min_change=1.0, max_change=7.0))
    scanner.add_filter(VolumeFilter(min_amount=5000))
    scanner.add_filter(TurnoverFilter(min_turnover=2.0, max_turnover=25.0))
    scanner.add_filter(PricePositionFilter())
    scanner.add_filter(MarketCapFilter(min_cap=30, max_cap=3000))
    
    return scanner


# ==================== 测试代码 ====================
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s'
    )
    
    # 创建扫描器
    scanner = create_default_scanner()
    
    # 设置回调
    def on_signal(signal: TradingSignal):
        print("\n" + "="*50)
        print(signal.to_message())
        print("="*50)
    
    scanner.set_signal_callback(on_signal)
    
    # 执行单次扫描测试
    print("开始全市场扫描...")
    results = scanner.scan()
    
    print(f"\n共发现 {len(results)} 个交易信号：")
    for i, sig in enumerate(results, 1):
        print(f"{i}. {sig.signal_icon} {sig.name}({sig.symbol}) "
              f"| {sig.price:.2f} | 评分:{sig.score:.0f} | {sig.reason}")
