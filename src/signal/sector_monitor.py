# -*- coding: utf-8 -*-
"""
板块轮动监控模块

实时监控行业板块和概念板块的资金流向和涨跌情况。

功能特性:
- 行业板块实时涨跌
- 概念板块热度排行
- 主力资金流入/流出
- 板块轮动预警

数据来源: 东方财富

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class SectorType(Enum):
    """板块类型"""
    INDUSTRY = "行业板块"
    CONCEPT = "概念板块"
    REGION = "地域板块"


class FlowDirection(Enum):
    """资金流向"""
    INFLOW = "流入"
    OUTFLOW = "流出"
    NEUTRAL = "持平"


@dataclass
class SectorQuote:
    """板块行情数据"""
    code: str                      # 板块代码
    name: str                      # 板块名称
    sector_type: SectorType        # 板块类型
    price: float                   # 当前点位（指数）
    change_pct: float              # 涨跌幅(%)
    leader_stock: str = ""         # 领涨股
    leader_change: float = 0.0     # 领涨股涨跌幅
    up_count: int = 0              # 上涨家数
    down_count: int = 0            # 下跌家数
    main_inflow: float = 0.0       # 主力净流入（亿）
    turnover: float = 0.0          # 换手率(%)
    amount: float = 0.0            # 成交额（亿）
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def up_ratio(self) -> float:
        """上涨比例"""
        total = self.up_count + self.down_count
        if total == 0:
            return 0.0
        return self.up_count / total * 100
    
    @property
    def flow_direction(self) -> FlowDirection:
        """资金流向判断"""
        if self.main_inflow >= 1.0:
            return FlowDirection.INFLOW
        elif self.main_inflow <= -1.0:
            return FlowDirection.OUTFLOW
        else:
            return FlowDirection.NEUTRAL
    
    @property
    def heat_level(self) -> str:
        """热度等级"""
        if self.change_pct >= 3:
            return "🔥🔥🔥"
        elif self.change_pct >= 2:
            return "🔥🔥"
        elif self.change_pct >= 1:
            return "🔥"
        elif self.change_pct <= -3:
            return "❄️❄️❄️"
        elif self.change_pct <= -2:
            return "❄️❄️"
        elif self.change_pct <= -1:
            return "❄️"
        else:
            return ""
    
    @property
    def color_code(self) -> str:
        """ANSI颜色代码"""
        if self.change_pct > 0:
            return '\033[91m'  # 红色
        elif self.change_pct < 0:
            return '\033[92m'  # 绿色
        else:
            return '\033[0m'


@dataclass
class SectorRotation:
    """板块轮动信息"""
    timestamp: datetime
    hot_sectors: List[str]        # 当前热门板块
    cold_sectors: List[str]       # 当前冷门板块
    inflow_sectors: List[str]     # 资金流入板块
    outflow_sectors: List[str]    # 资金流出板块
    rotation_signal: str = ""     # 轮动信号


class SectorMonitor:
    """
    板块轮动监控器
    
    实时监控行业和概念板块的涨跌及资金流向。
    
    使用示例:
    ```python
    monitor = SectorMonitor()
    
    # 设置回调
    monitor.set_callback(lambda sectors: print(sectors))
    
    # 启动监控
    monitor.start()
    
    # 获取热门板块
    hot = monitor.get_hot_sectors(top=10)
    
    # 获取资金流入板块
    inflow = monitor.get_inflow_sectors()
    ```
    """
    
    # 东方财富板块接口
    INDUSTRY_URL = "http://push2.eastmoney.com/api/qt/clist/get"
    CONCEPT_URL = "http://push2.eastmoney.com/api/qt/clist/get"
    
    def __init__(self, refresh_interval: float = 5.0):
        """
        初始化板块监控器
        
        Args:
            refresh_interval: 刷新间隔（秒）
        """
        self._refresh_interval = refresh_interval
        self._session = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        
        # 板块行情缓存
        self._industry_sectors: Dict[str, SectorQuote] = {}
        self._concept_sectors: Dict[str, SectorQuote] = {}
        
        # 历史记录（用于轮动分析）
        self._history: List[Dict[str, SectorQuote]] = []
        self._max_history = 100
        
        # 回调函数
        self._callbacks: List[Callable[[Dict[str, SectorQuote], Dict[str, SectorQuote]], None]] = []
        self._rotation_callbacks: List[Callable[[SectorRotation], None]] = []
        
        self._init_session()
        logger.info("板块监控器初始化完成")
    
    def _init_session(self):
        """初始化HTTP会话"""
        try:
            import requests
            self._session = requests.Session()
            self._session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'http://quote.eastmoney.com/'
            })
        except ImportError:
            logger.error("requests库未安装")
    
    def set_callback(self, callback: Callable[[Dict[str, SectorQuote], Dict[str, SectorQuote]], None]):
        """设置板块行情回调"""
        self._callbacks.append(callback)
    
    def set_rotation_callback(self, callback: Callable[[SectorRotation], None]):
        """设置轮动信号回调"""
        self._rotation_callbacks.append(callback)
    
    def get_industry_sectors(self) -> Dict[str, SectorQuote]:
        """获取行业板块"""
        return self._industry_sectors.copy()
    
    def get_concept_sectors(self) -> Dict[str, SectorQuote]:
        """获取概念板块"""
        return self._concept_sectors.copy()
    
    def get_hot_sectors(self, sector_type: SectorType = None, top: int = 10) -> List[SectorQuote]:
        """
        获取热门板块（按涨幅排序）
        
        Args:
            sector_type: 板块类型（None为全部）
            top: 返回数量
        
        Returns:
            热门板块列表
        """
        sectors = []
        
        if sector_type is None or sector_type == SectorType.INDUSTRY:
            sectors.extend(self._industry_sectors.values())
        if sector_type is None or sector_type == SectorType.CONCEPT:
            sectors.extend(self._concept_sectors.values())
        
        return sorted(sectors, key=lambda s: s.change_pct, reverse=True)[:top]
    
    def get_cold_sectors(self, sector_type: SectorType = None, top: int = 10) -> List[SectorQuote]:
        """获取冷门板块（按跌幅排序）"""
        sectors = []
        
        if sector_type is None or sector_type == SectorType.INDUSTRY:
            sectors.extend(self._industry_sectors.values())
        if sector_type is None or sector_type == SectorType.CONCEPT:
            sectors.extend(self._concept_sectors.values())
        
        return sorted(sectors, key=lambda s: s.change_pct)[:top]
    
    def get_inflow_sectors(self, top: int = 10) -> List[SectorQuote]:
        """获取资金流入板块"""
        all_sectors = list(self._industry_sectors.values()) + list(self._concept_sectors.values())
        return sorted(all_sectors, key=lambda s: s.main_inflow, reverse=True)[:top]
    
    def get_outflow_sectors(self, top: int = 10) -> List[SectorQuote]:
        """获取资金流出板块"""
        all_sectors = list(self._industry_sectors.values()) + list(self._concept_sectors.values())
        return sorted(all_sectors, key=lambda s: s.main_inflow)[:top]
    
    def start(self):
        """启动监控"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("板块监控已启动")
    
    def stop(self):
        """停止监控"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("板块监控已停止")
    
    def _run_loop(self):
        """监控主循环"""
        while self._running:
            try:
                self._fetch_industry_sectors()
                self._fetch_concept_sectors()
                self._analyze_rotation()
                self._notify_callbacks()
            except Exception as e:
                logger.error(f"板块监控循环错误: {e}")
            
            time.sleep(self._refresh_interval)
    
    def _fetch_industry_sectors(self):
        """获取行业板块数据"""
        if not self._session:
            return
        
        try:
            params = {
                'pn': 1,
                'pz': 50,
                'po': 1,
                'np': 1,
                'ut': 'bd1d9ddb04089700cf9c27f6f7426281',
                'fltt': 2,
                'invt': 2,
                'fid': 'f3',
                'fs': 'm:90 t:2 f:!50',  # 行业板块
                'fields': 'f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,f18,f20,f21,f23,f24,f25,f26,f22,f33,f11,f62,f128,f136,f115,f152,f124,f107,f104,f105,f140,f141,f207,f208,f209,f222'
            }
            
            response = self._session.get(self.INDUSTRY_URL, params=params, timeout=10)
            data = response.json()
            
            if data.get('data') and data['data'].get('diff'):
                for item in data['data']['diff']:
                    try:
                        code = item.get('f12', '')
                        name = item.get('f14', '')
                        
                        sector = SectorQuote(
                            code=code,
                            name=name,
                            sector_type=SectorType.INDUSTRY,
                            price=float(item.get('f2', 0) or 0),
                            change_pct=float(item.get('f3', 0) or 0),
                            leader_stock=item.get('f140', ''),
                            leader_change=float(item.get('f136', 0) or 0),
                            up_count=int(item.get('f104', 0) or 0),
                            down_count=int(item.get('f105', 0) or 0),
                            main_inflow=float(item.get('f62', 0) or 0) / 100000000,  # 转为亿
                            turnover=float(item.get('f8', 0) or 0),
                            amount=float(item.get('f6', 0) or 0) / 100000000,
                            timestamp=datetime.now()
                        )
                        self._industry_sectors[code] = sector
                        
                    except Exception as e:
                        logger.debug(f"解析行业板块数据失败: {e}")
        
        except Exception as e:
            logger.error(f"获取行业板块失败: {e}")
    
    def _fetch_concept_sectors(self):
        """获取概念板块数据"""
        if not self._session:
            return
        
        try:
            params = {
                'pn': 1,
                'pz': 80,
                'po': 1,
                'np': 1,
                'ut': 'bd1d9ddb04089700cf9c27f6f7426281',
                'fltt': 2,
                'invt': 2,
                'fid': 'f3',
                'fs': 'm:90 t:3 f:!50',  # 概念板块
                'fields': 'f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,f18,f20,f21,f23,f24,f25,f26,f22,f33,f11,f62,f128,f136,f115,f152,f124,f107,f104,f105,f140,f141,f207,f208,f209,f222'
            }
            
            response = self._session.get(self.CONCEPT_URL, params=params, timeout=10)
            data = response.json()
            
            if data.get('data') and data['data'].get('diff'):
                for item in data['data']['diff']:
                    try:
                        code = item.get('f12', '')
                        name = item.get('f14', '')
                        
                        sector = SectorQuote(
                            code=code,
                            name=name,
                            sector_type=SectorType.CONCEPT,
                            price=float(item.get('f2', 0) or 0),
                            change_pct=float(item.get('f3', 0) or 0),
                            leader_stock=item.get('f140', ''),
                            leader_change=float(item.get('f136', 0) or 0),
                            up_count=int(item.get('f104', 0) or 0),
                            down_count=int(item.get('f105', 0) or 0),
                            main_inflow=float(item.get('f62', 0) or 0) / 100000000,
                            turnover=float(item.get('f8', 0) or 0),
                            amount=float(item.get('f6', 0) or 0) / 100000000,
                            timestamp=datetime.now()
                        )
                        self._concept_sectors[code] = sector
                        
                    except Exception as e:
                        logger.debug(f"解析概念板块数据失败: {e}")
        
        except Exception as e:
            logger.error(f"获取概念板块失败: {e}")
    
    def _analyze_rotation(self):
        """分析板块轮动"""
        all_sectors = {**self._industry_sectors, **self._concept_sectors}
        
        if not all_sectors:
            return
        
        # 记录历史
        self._history.append(all_sectors.copy())
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
        
        # 生成轮动信息
        hot = [s.name for s in self.get_hot_sectors(top=5)]
        cold = [s.name for s in self.get_cold_sectors(top=5)]
        inflow = [s.name for s in self.get_inflow_sectors(top=5)]
        outflow = [s.name for s in self.get_outflow_sectors(top=5)]
        
        rotation = SectorRotation(
            timestamp=datetime.now(),
            hot_sectors=hot,
            cold_sectors=cold,
            inflow_sectors=inflow,
            outflow_sectors=outflow
        )
        
        for callback in self._rotation_callbacks:
            try:
                callback(rotation)
            except Exception as e:
                logger.error(f"轮动回调失败: {e}")
    
    def _notify_callbacks(self):
        """通知回调"""
        for callback in self._callbacks:
            try:
                callback(self._industry_sectors, self._concept_sectors)
            except Exception as e:
                logger.error(f"板块行情回调失败: {e}")
    
    @property
    def is_running(self) -> bool:
        return self._running


def print_sector_table(sectors: List[SectorQuote], title: str = "板块行情"):
    """打印板块行情表格"""
    if not sectors:
        print("暂无数据")
        return
    
    print("\n" + "=" * 100)
    print(f"  📊 {title}")
    print("=" * 100)
    
    # 表头
    print(f"\n  {'板块名称':<12} {'涨跌幅':>8} {'领涨股':<10} {'领涨幅':>8} {'上涨':>6} {'下跌':>6} {'主力净流入':>12} {'热度':>8}")
    print("-" * 100)
    
    for sector in sectors:
        color = sector.color_code
        reset = '\033[0m'
        
        sign = "+" if sector.change_pct >= 0 else ""
        leader_sign = "+" if sector.leader_change >= 0 else ""
        
        inflow_str = f"{sector.main_inflow:+.2f}亿" if sector.main_inflow else "-"
        
        print(f"  {sector.name:<12} "
              f"{color}{sign}{sector.change_pct:>7.2f}%{reset} "
              f"{sector.leader_stock:<10} "
              f"{color}{leader_sign}{sector.leader_change:>7.2f}%{reset} "
              f"{sector.up_count:>6} {sector.down_count:>6} "
              f"{inflow_str:>12} "
              f"{sector.heat_level:>8}")
    
    print("-" * 100)


def print_sector_dashboard(industry_sectors: Dict[str, SectorQuote], 
                          concept_sectors: Dict[str, SectorQuote]):
    """打印板块监控面板"""
    # 清屏
    print("\033[2J\033[H", end="")
    
    print("=" * 100)
    print("                              📊 板块轮动实时监控")
    print(f"                          更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 100)
    
    # 行业板块TOP10
    industry_list = sorted(industry_sectors.values(), key=lambda s: s.change_pct, reverse=True)[:10]
    print_sector_table(industry_list, "🏭 行业板块 TOP10")
    
    # 概念板块TOP10
    concept_list = sorted(concept_sectors.values(), key=lambda s: s.change_pct, reverse=True)[:10]
    print_sector_table(concept_list, "💡 概念板块 TOP10")
    
    # 资金流入TOP5
    all_sectors = list(industry_sectors.values()) + list(concept_sectors.values())
    inflow_sectors = sorted(all_sectors, key=lambda s: s.main_inflow, reverse=True)[:5]
    
    print("\n" + "=" * 100)
    print("  💰 主力资金流入 TOP5")
    print("-" * 100)
    for s in inflow_sectors:
        color = '\033[91m' if s.main_inflow > 0 else '\033[92m'
        reset = '\033[0m'
        print(f"    {s.name:<15} {color}净流入: {s.main_inflow:+.2f}亿{reset}")
    
    # 资金流出TOP5
    outflow_sectors = sorted(all_sectors, key=lambda s: s.main_inflow)[:5]
    
    print("\n  💸 主力资金流出 TOP5")
    print("-" * 100)
    for s in outflow_sectors:
        color = '\033[91m' if s.main_inflow > 0 else '\033[92m'
        reset = '\033[0m'
        print(f"    {s.name:<15} {color}净流出: {s.main_inflow:+.2f}亿{reset}")
    
    print("\n" + "=" * 100)
    print("  按 Ctrl+C 退出监控")
    print("=" * 100)
