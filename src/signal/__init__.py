# -*- coding: utf-8 -*-
"""
实时信号系统

提供实时行情监控和买卖信号生成功能。

模块:
- shared_data_hub: 共享数据中心，统一管理股票数据 ⭐NEW
- realtime_advisor: 实时买卖推荐引擎 ⭐NEW
- signal_engine: 信号引擎，生成买卖信号
- kline_signal_monitor: K线技术指标监控
- market_scanner: 全市场智能选股扫描
- data_feed: 实时数据源
- notifier: 多渠道通知
- market_monitor: 大盘指数监控
- stock_monitor: 个股实时监控
- sector_monitor: 板块轮动监控
- north_flow_monitor: 北向资金监控

Author: QuantTrader Team
Date: 2026-01-22
Version: 1.2.4
"""

from .signal_engine import SignalEngine, TradingSignal, SignalType, SignalStrength
from .signal_engine import SignalRule, PriceBreakoutRule, VolumeBreakoutRule, MACrossoverRule, RSIRule
from .kline_signal_monitor import KLineSignalMonitor, TechnicalSignal, TechnicalAnalyzer, SignalType as KLineSignalType
from .notifier import SignalNotifier, NotifyChannel, NotifyConfig
from .data_feed import RealtimeDataFeed, RealtimeQuote, DataSource
from .market_monitor import MarketMonitor, IndexQuote, MarketStatus, MarketTrend
from .stock_monitor import StockMonitor, StockQuote, StockAlert, AlertType
from .sector_monitor import SectorMonitor, SectorQuote, SectorType, SectorRotation
from .north_flow_monitor import NorthFlowMonitor, NorthFlowData, NorthFlowHistory, FlowTrend
from .shared_data_hub import SharedDataHub, SharedQuote, SubscriberType, get_shared_hub, get_shared_quote, get_shared_kline
from .realtime_advisor import RealtimeAdvisor, TradeRecommendation, RecommendationType, AdvisorConfig, get_advisor, analyze_stock

__all__ = [
    # 共享数据中心 ⭐NEW
    'SharedDataHub',
    'SharedQuote',
    'SubscriberType',
    'get_shared_hub',
    'get_shared_quote',
    'get_shared_kline',
    
    # 实时买卖推荐 ⭐NEW
    'RealtimeAdvisor',
    'TradeRecommendation',
    'RecommendationType',
    'AdvisorConfig',
    'get_advisor',
    'analyze_stock',
    
    # 信号引擎
    'SignalEngine',
    'TradingSignal', 
    'SignalType',
    'SignalStrength',
    
    # 信号规则
    'SignalRule',
    'PriceBreakoutRule',
    'VolumeBreakoutRule',
    'MACrossoverRule',
    'RSIRule',
    
    # K线技术信号监控
    'KLineSignalMonitor',
    'TechnicalSignal',
    'TechnicalAnalyzer',
    'KLineSignalType',
    
    # 通知系统
    'SignalNotifier',
    'NotifyChannel',
    'NotifyConfig',
    
    # 数据源
    'RealtimeDataFeed',
    'RealtimeQuote',
    'DataSource',
    
    # 大盘监控
    'MarketMonitor',
    'IndexQuote',
    'MarketStatus',
    'MarketTrend',
    
    # 个股监控
    'StockMonitor',
    'StockQuote',
    'StockAlert',
    'AlertType',
    
    # 板块监控
    'SectorMonitor',
    'SectorQuote',
    'SectorType',
    'SectorRotation',
    
    # 北向资金监控
    'NorthFlowMonitor',
    'NorthFlowData',
    'NorthFlowHistory',
    'FlowTrend',
]
