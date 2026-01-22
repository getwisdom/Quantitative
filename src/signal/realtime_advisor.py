"""
实时买卖推荐引擎 (Enhanced v2.0)

整合多源信号，为自选股生成实时买卖推荐

📊 策略体系 (16种策略，5大类别):

【趋势类】
- MA均线系统: 金叉/死叉、多空排列、价格突破
- MACD: 金叉/死叉、零轴穿越、顶底背离
- DMI趋向指标: +DI/-DI交叉、ADX趋势强度

【震荡类】
- KDJ: 金叉/死叉、超买超卖、J值极端
- RSI: 超买超卖、中轴穿越
- WR威廉指标: 超买超卖区回归
- CCI: 超买超卖、零轴穿越
- ROC变动率: 零轴穿越、极值判断
- MTM动量: 均线穿越、零轴穿越

【通道类】
- BOLL布林带: 上下轨突破、带宽收窄

【量价类】
- 成交量: 放量涨跌、缩量、量价背离
- OBV能量潮: 均线穿越、顶底背离

【形态类】
- K线形态: 锤子线、吞没形态、十字星、红三兵/三只乌鸦
- 支撑压力: 接近前高前低、突破新高新低

【综合类】
- 趋势强度: 多
- 动量分析: 多周期动量加速

功能特性:
- 16种技术指标信号融合
- 5大策略类别协同分析
- 置信度评估 (0-100分)
- 智能推荐理由生成
- 风险提示预警
- 共享数据中心集成

Author: qiaoxinqiu
Date: 2026-01-22
Version: 2.0
"""

import threading
import time
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Set, Tuple
from enum import Enum
from pathlib import Path
import logging

import numpy as np

logger = logging.getLogger(__name__)


class RecommendationType(Enum):
    """推荐类型"""
    STRONG_BUY = "强烈买入"
    BUY = "买入"
    HOLD = "持有观望"
    SELL = "卖出"
    STRONG_SELL = "强烈卖出"


class SignalSource(Enum):
    """信号来源"""
    # 趋势类指标
    MA = "均线"
    MACD = "MACD"
    DMI = "趋向指标"
    TRIX = "三重指数"
    
    # 震荡类指标
    KDJ = "KDJ"
    RSI = "RSI"
    WR = "威廉指标"
    CCI = "CCI"
    ROC = "变动率"
    MTM = "动量指标"
    
    # 通道类指标
    BOLL = "布林带"
    ENE = "轨道线"
    
    # 量价类指标
    VOLUME = "成交量"
    OBV = "能量潮"
    VR = "成交量比"
    
    # 形态类
    PRICE = "价格形态"
    PATTERN = "K线形态"
    SUPPORT = "支撑压力"
    
    # 综合类
    TREND = "趋势强度"
    MOMENTUM = "动量"


@dataclass
class SignalDetail:
    """单个信号详情"""
    source: SignalSource
    direction: int          # 1=买入, -1=卖出, 0=中性
    strength: int           # 1-3
    description: str
    value: float = 0.0      # 指标值


@dataclass
class TradeRecommendation:
    """交易推荐结果"""
    code: str
    name: str
    recommendation: RecommendationType
    confidence: float       # 置信度 0-100
    current_price: float
    change_pct: float
    signals: List[SignalDetail] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    update_time: datetime = field(default_factory=datetime.now)
    
    @property
    def is_buy(self) -> bool:
        return self.recommendation in [
            RecommendationType.STRONG_BUY,
            RecommendationType.BUY
        ]
    
    @property
    def is_sell(self) -> bool:
        return self.recommendation in [
            RecommendationType.STRONG_SELL,
            RecommendationType.SELL
        ]
    
    @property
    def icon(self) -> str:
        icons = {
            RecommendationType.STRONG_BUY: "🔴⬆️",
            RecommendationType.BUY: "🟡⬆️",
            RecommendationType.HOLD: "⚪➡️",
            RecommendationType.SELL: "🟡⬇️",
            RecommendationType.STRONG_SELL: "🟢⬇️",
        }
        return icons.get(self.recommendation, "⚪")


@dataclass
class AdvisorConfig:
    """推荐引擎配置"""
    # 趋势类指标权重
    weight_ma: float = 0.10
    weight_macd: float = 0.12
    weight_dmi: float = 0.08
    
    # 震荡类指标权重
    weight_kdj: float = 0.08
    weight_rsi: float = 0.08
    weight_wr: float = 0.05
    weight_cci: float = 0.05
    weight_roc: float = 0.04
    weight_mtm: float = 0.04
    
    # 通道类指标权重
    weight_boll: float = 0.06
    
    # 量价类指标权重
    weight_volume: float = 0.08
    weight_obv: float = 0.06
    
    # 形态类权重
    weight_pattern: float = 0.06
    weight_support: float = 0.05
    
    # 综合类权重
    weight_trend: float = 0.05
    weight_momentum: float = 0.05
    
    # 阈值设置
    strong_buy_threshold: float = 70
    buy_threshold: float = 55
    sell_threshold: float = 45
    strong_sell_threshold: float = 30
    
    # 刷新间隔（秒）
    refresh_interval: int = 60
    
    # 是否启用各策略类别
    enable_ma: bool = True
    enable_macd: bool = True
    enable_kdj: bool = True
    enable_rsi: bool = True
    enable_boll: bool = True
    enable_wr: bool = True
    enable_cci: bool = True
    enable_volume: bool = True
    enable_dmi: bool = True
    enable_obv: bool = True
    enable_roc: bool = True
    enable_mtm: bool = True
    enable_pattern: bool = True
    enable_support: bool = True
    enable_trend: bool = True
    enable_momentum: bool = True


class RealtimeAdvisor:
    """
    实时买卖推荐引擎
    
    整合多源技术指标信号，为自选股生成综合买卖建议
    
    ⚡ 已集成共享数据中心 (SharedDataHub)，与其他监控模块共享数据
    
    使用方法:
        advisor = RealtimeAdvisor()
        advisor.add_stock("000001")
        advisor.start()
        
        # 获取推荐
        recommendations = advisor.get_recommendations()
    """
    
    CONFIG_FILE = Path("config/advisor_config.json")
    
    def __init__(self, config: AdvisorConfig = None, use_shared_hub: bool = True):
        """
        初始化推荐引擎
        
        Args:
            config: 推荐配置
            use_shared_hub: 是否使用共享数据中心 (默认True)
        """
        self.config = config or AdvisorConfig()
        
        # 共享数据中心
        self._use_shared_hub = use_shared_hub
        self._shared_hub = None
        
        # 自选股列表 (当不使用共享中心时使用)
        self._watchlist: Set[str] = set()
        
        # 推荐结果缓存
        self._recommendations: Dict[str, TradeRecommendation] = {}
        
        # 回调函数
        self._callbacks: List[Callable[[TradeRecommendation], None]] = []
        
        # 线程控制
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        # 初始化共享数据中心
        if use_shared_hub:
            self._init_shared_hub()
        else:
            self._load_watchlist()
        
        logger.info("实时推荐引擎初始化完成 (共享数据: %s)", use_shared_hub)
    
    def _init_shared_hub(self):
        """初始化共享数据中心连接"""
        try:
            from .shared_data_hub import get_shared_hub, SubscriberType
            self._shared_hub = get_shared_hub()
            
            # 订阅数据更新
            self._shared_hub.subscribe(
                subscriber_id="realtime_advisor",
                subscriber_type=SubscriberType.ADVISOR,
                on_quote_update=self._on_shared_quote_update,
                on_watchlist_change=self._on_watchlist_change
            )
            
            logger.info("已连接到共享数据中心")
        except Exception as e:
            logger.warning(f"共享数据中心连接失败，使用独立模式: {e}")
            self._use_shared_hub = False
            self._load_watchlist()
    
    def _on_shared_quote_update(self, quotes):
        """共享行情更新回调"""
        # 行情更新时触发分析（可选，避免频繁计算）
        pass
    
    def _on_watchlist_change(self, watchlist):
        """自选股变更回调"""
        logger.info(f"自选股列表已更新: {len(watchlist)}只")
    
    def _load_watchlist(self):
        """加载自选股列表 (独立模式)"""
        paths = [
            Path("watchlist.json"),
            Path("config/watchlist.json"),
            Path(__file__).parent.parent.parent / "watchlist.json",  # 项目根目录
        ]
        
        for path in paths:
            try:
                if path.exists():
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        stocks = data.get('stocks', [])
                        for stock in stocks:
                            if isinstance(stock, dict):
                                self._watchlist.add(stock.get('code', ''))
                            else:
                                self._watchlist.add(stock)
                    if self._watchlist:
                        logger.info(f"加载自选股: {len(self._watchlist)}只 (从 {path})")
                        return
            except Exception as e:
                logger.debug(f"尝试从 {path} 加载自选股失败: {e}")
        
        logger.warning("未找到自选股配置文件")
    
    def add_stock(self, code: str):
        """添加股票到监控列表"""
        self._watchlist.add(code)
        logger.info(f"添加监控股票: {code}")
    
    def remove_stock(self, code: str):
        """从监控列表移除股票"""
        self._watchlist.discard(code)
        with self._lock:
            self._recommendations.pop(code, None)
        logger.info(f"移除监控股票: {code}")
    
    def get_watchlist(self) -> List[str]:
        """获取监控列表"""
        # 优先从共享数据中心获取
        if self._use_shared_hub and self._shared_hub:
            return self._shared_hub.get_watchlist()
        return list(self._watchlist)
    
    def register_callback(self, callback: Callable[[TradeRecommendation], None]):
        """注册推荐回调"""
        self._callbacks.append(callback)
    
    def start(self):
        """启动推荐引擎"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("实时推荐引擎已启动")
    
    def stop(self):
        """停止推荐引擎"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("实时推荐引擎已停止")
    
    def _run_loop(self):
        """主运行循环"""
        while self._running:
            try:
                self._update_all_recommendations()
            except Exception as e:
                logger.error(f"更新推荐出错: {e}")
            
            time.sleep(self.config.refresh_interval)
    
    def _update_all_recommendations(self):
        """更新所有股票的推荐"""
        # 获取自选股列表 - 使用 get_watchlist 方法确保获取正确的列表
        watchlist = self.get_watchlist()
        
        if not watchlist:
            logger.debug("自选股列表为空，跳过更新")
            return
        
        logger.debug(f"开始更新 {len(watchlist)} 只股票的推荐")
        
        for code in watchlist:
            try:
                recommendation = self.analyze_stock(code)
                if recommendation:
                    with self._lock:
                        old_rec = self._recommendations.get(code)
                        self._recommendations[code] = recommendation
                    
                    # 检查是否有重要变化，触发回调
                    if self._should_notify(old_rec, recommendation):
                        for callback in self._callbacks:
                            try:
                                callback(recommendation)
                            except Exception as e:
                                logger.error(f"回调执行失败: {e}")
                                
            except Exception as e:
                logger.error(f"分析股票 {code} 失败: {e}")
        
        logger.debug(f"推荐更新完成，共 {len(self._recommendations)} 条")
    
    def _should_notify(
        self,
        old: Optional[TradeRecommendation],
        new: TradeRecommendation
    ) -> bool:
        """判断是否需要发送通知"""
        if old is None:
            # 首次分析，只通知买入/卖出信号
            return new.recommendation in [
                RecommendationType.STRONG_BUY,
                RecommendationType.STRONG_SELL
            ]
        
        # 推荐类型变化
        if old.recommendation != new.recommendation:
            return True
        
        # 置信度大幅变化
        if abs(old.confidence - new.confidence) > 15:
            return True
        
        return False
    
    def analyze_stock(self, code: str) -> Optional[TradeRecommendation]:
        """
        分析单只股票，生成买卖推荐
        
        Args:
            code: 股票代码
            
        Returns:
            TradeRecommendation 或 None
        """
        try:
            # 获取K线数据
            df = self._get_kline_data(code)
            if df is None or len(df) < 60:
                return None
            
            # 获取股票名称和当前价格
            name = self._get_stock_name(code)
            current_price = float(df['close'].iloc[-1])
            prev_close = float(df['close'].iloc[-2])
            change_pct = (current_price - prev_close) / prev_close * 100
            
            # 计算各指标信号
            signals = []
            
            if self.config.enable_ma:
                signals.extend(self._analyze_ma(df))
            
            if self.config.enable_macd:
                signals.extend(self._analyze_macd(df))
            
            if self.config.enable_kdj:
                signals.extend(self._analyze_kdj(df))
            
            if self.config.enable_rsi:
                signals.extend(self._analyze_rsi(df))
            
            if self.config.enable_boll:
                signals.extend(self._analyze_boll(df))
            
            if self.config.enable_wr:
                signals.extend(self._analyze_wr(df))
            
            if self.config.enable_cci:
                signals.extend(self._analyze_cci(df))
            
            # === 新增策略 ===
            if self.config.enable_volume:
                signals.extend(self._analyze_volume(df))
            
            if self.config.enable_dmi:
                signals.extend(self._analyze_dmi(df))
            
            if self.config.enable_obv:
                signals.extend(self._analyze_obv(df))
            
            if self.config.enable_roc:
                signals.extend(self._analyze_roc(df))
            
            if self.config.enable_mtm:
                signals.extend(self._analyze_mtm(df))
            
            if self.config.enable_pattern:
                signals.extend(self._analyze_pattern(df))
            
            if self.config.enable_support:
                signals.extend(self._analyze_support_resistance(df))
            
            if self.config.enable_trend:
                signals.extend(self._analyze_trend_strength(df))
            
            if self.config.enable_momentum:
                signals.extend(self._analyze_momentum(df))
            
            # 计算综合得分
            score, reasons, risks = self._calculate_score(signals, df)
            
            # 确定推荐类型
            recommendation = self._determine_recommendation(score)
            
            return TradeRecommendation(
                code=code,
                name=name,
                recommendation=recommendation,
                confidence=score,
                current_price=current_price,
                change_pct=change_pct,
                signals=signals,
                reasons=reasons,
                risks=risks,
                update_time=datetime.now(),
            )
            
        except Exception as e:
            logger.error(f"分析股票 {code} 出错: {e}")
            return None
    
    def _get_kline_data(self, code: str):
        """
        获取K线数据
        
        统一通过 DataManager 获取，避免分散请求
        """
        try:
            from ..core.data_manager import get_data_manager
            
            dm = get_data_manager()
            df = dm.get_kline(code, period="daily", days=120)
            
            if df is not None and len(df) > 0:
                return df.tail(120)
            
            return None
            
        except Exception as e:
            logger.error(f"获取K线数据失败 {code}: {e}")
            return None
    
    def _get_stock_name(self, code: str) -> str:
        """
        获取股票名称
        
        统一通过 DataManager 获取
        """
        try:
            from ..core.data_manager import get_data_manager
            return get_data_manager().get_stock_name(code)
        except Exception as e:
            logger.debug(f"获取股票名称失败 {code}: {e}")
        return code
    
    def _analyze_ma(self, df) -> List[SignalDetail]:
        """分析均线信号"""
        signals = []
        close = df['close'].values
        
        # 计算均线
        ma5 = self._sma(close, 5)
        ma10 = self._sma(close, 10)
        ma20 = self._sma(close, 20)
        ma60 = self._sma(close, 60)
        
        # MA5/MA10 金叉/死叉
        if len(close) >= 10:
            if ma5[-1] > ma10[-1] and ma5[-2] <= ma10[-2]:
                signals.append(SignalDetail(
                    source=SignalSource.MA,
                    direction=1,
                    strength=2,
                    description="MA5上穿MA10金叉",
                    value=ma5[-1]
                ))
            elif ma5[-1] < ma10[-1] and ma5[-2] >= ma10[-2]:
                signals.append(SignalDetail(
                    source=SignalSource.MA,
                    direction=-1,
                    strength=2,
                    description="MA5下穿MA10死叉",
                    value=ma5[-1]
                ))
        
        # 多头/空头排列
        if len(close) >= 60:
            if ma5[-1] > ma10[-1] > ma20[-1] > ma60[-1]:
                signals.append(SignalDetail(
                    source=SignalSource.MA,
                    direction=1,
                    strength=3,
                    description="均线多头排列",
                    value=0
                ))
            elif ma5[-1] < ma10[-1] < ma20[-1] < ma60[-1]:
                signals.append(SignalDetail(
                    source=SignalSource.MA,
                    direction=-1,
                    strength=3,
                    description="均线空头排列",
                    value=0
                ))
        
        # 价格与均线关系
        if close[-1] > ma20[-1] and close[-2] <= ma20[-2]:
            signals.append(SignalDetail(
                source=SignalSource.MA,
                direction=1,
                strength=1,
                description="价格站上MA20",
                value=ma20[-1]
            ))
        elif close[-1] < ma20[-1] and close[-2] >= ma20[-2]:
            signals.append(SignalDetail(
                source=SignalSource.MA,
                direction=-1,
                strength=1,
                description="价格跌破MA20",
                value=ma20[-1]
            ))
        
        return signals
    
    def _analyze_macd(self, df) -> List[SignalDetail]:
        """分析MACD信号"""
        signals = []
        close = df['close'].values
        
        # 计算MACD
        dif, dea, macd = self._calc_macd(close)
        
        if len(dif) < 2:
            return signals
        
        # 金叉/死叉
        if dif[-1] > dea[-1] and dif[-2] <= dea[-2]:
            strength = 3 if dif[-1] < 0 else 2  # 零轴下金叉更强
            signals.append(SignalDetail(
                source=SignalSource.MACD,
                direction=1,
                strength=strength,
                description="MACD金叉",
                value=dif[-1]
            ))
        elif dif[-1] < dea[-1] and dif[-2] >= dea[-2]:
            strength = 3 if dif[-1] > 0 else 2  # 零轴上死叉更强
            signals.append(SignalDetail(
                source=SignalSource.MACD,
                direction=-1,
                strength=strength,
                description="MACD死叉",
                value=dif[-1]
            ))
        
        # 零轴穿越
        if dif[-1] > 0 and dif[-2] <= 0:
            signals.append(SignalDetail(
                source=SignalSource.MACD,
                direction=1,
                strength=2,
                description="MACD上穿零轴",
                value=dif[-1]
            ))
        elif dif[-1] < 0 and dif[-2] >= 0:
            signals.append(SignalDetail(
                source=SignalSource.MACD,
                direction=-1,
                strength=2,
                description="MACD下穿零轴",
                value=dif[-1]
            ))
        
        # 背离检测 (简化版)
        if len(close) >= 20:
            # 检查最近是否有底背离
            if close[-1] < close[-10] and dif[-1] > dif[-10]:
                signals.append(SignalDetail(
                    source=SignalSource.MACD,
                    direction=1,
                    strength=3,
                    description="MACD底背离",
                    value=0
                ))
            # 顶背离
            elif close[-1] > close[-10] and dif[-1] < dif[-10]:
                signals.append(SignalDetail(
                    source=SignalSource.MACD,
                    direction=-1,
                    strength=3,
                    description="MACD顶背离",
                    value=0
                ))
        
        return signals
    
    def _analyze_kdj(self, df) -> List[SignalDetail]:
        """分析KDJ信号"""
        signals = []
        
        k, d, j = self._calc_kdj(df)
        
        if len(k) < 2:
            return signals
        
        # 金叉/死叉
        if k[-1] > d[-1] and k[-2] <= d[-2]:
            strength = 3 if k[-1] < 20 else 2  # 低位金叉更强
            signals.append(SignalDetail(
                source=SignalSource.KDJ,
                direction=1,
                strength=strength,
                description="KDJ金叉",
                value=k[-1]
            ))
        elif k[-1] < d[-1] and k[-2] >= d[-2]:
            strength = 3 if k[-1] > 80 else 2  # 高位死叉更强
            signals.append(SignalDetail(
                source=SignalSource.KDJ,
                direction=-1,
                strength=strength,
                description="KDJ死叉",
                value=k[-1]
            ))
        
        # 超买超卖
        if k[-1] < 20 and d[-1] < 20:
            signals.append(SignalDetail(
                source=SignalSource.KDJ,
                direction=1,
                strength=2,
                description="KDJ超卖区",
                value=k[-1]
            ))
        elif k[-1] > 80 and d[-1] > 80:
            signals.append(SignalDetail(
                source=SignalSource.KDJ,
                direction=-1,
                strength=2,
                description="KDJ超买区",
                value=k[-1]
            ))
        
        # J值极端
        if j[-1] < 0:
            signals.append(SignalDetail(
                source=SignalSource.KDJ,
                direction=1,
                strength=3,
                description="J值极度超卖",
                value=j[-1]
            ))
        elif j[-1] > 100:
            signals.append(SignalDetail(
                source=SignalSource.KDJ,
                direction=-1,
                strength=3,
                description="J值极度超买",
                value=j[-1]
            ))
        
        return signals
    
    def _analyze_rsi(self, df) -> List[SignalDetail]:
        """分析RSI信号"""
        signals = []
        close = df['close'].values
        
        rsi = self._calc_rsi(close, 14)
        
        if len(rsi) < 2:
            return signals
        
        rsi_val = rsi[-1]
        
        # 超买超卖
        if rsi_val < 30:
            strength = 3 if rsi_val < 20 else 2
            signals.append(SignalDetail(
                source=SignalSource.RSI,
                direction=1,
                strength=strength,
                description=f"RSI超卖({rsi_val:.1f})",
                value=rsi_val
            ))
        elif rsi_val > 70:
            strength = 3 if rsi_val > 80 else 2
            signals.append(SignalDetail(
                source=SignalSource.RSI,
                direction=-1,
                strength=strength,
                description=f"RSI超买({rsi_val:.1f})",
                value=rsi_val
            ))
        
        # RSI穿越50
        if rsi[-1] > 50 and rsi[-2] <= 50:
            signals.append(SignalDetail(
                source=SignalSource.RSI,
                direction=1,
                strength=1,
                description="RSI上穿50",
                value=rsi_val
            ))
        elif rsi[-1] < 50 and rsi[-2] >= 50:
            signals.append(SignalDetail(
                source=SignalSource.RSI,
                direction=-1,
                strength=1,
                description="RSI下穿50",
                value=rsi_val
            ))
        
        return signals
    
    def _analyze_boll(self, df) -> List[SignalDetail]:
        """分析布林带信号"""
        signals = []
        close = df['close'].values
        
        upper, middle, lower = self._calc_boll(close)
        
        if len(upper) < 2:
            return signals
        
        price = close[-1]
        
        # 突破上轨
        if price > upper[-1]:
            signals.append(SignalDetail(
                source=SignalSource.BOLL,
                direction=-1,
                strength=2,
                description="突破布林上轨",
                value=upper[-1]
            ))
        # 跌破下轨
        elif price < lower[-1]:
            signals.append(SignalDetail(
                source=SignalSource.BOLL,
                direction=1,
                strength=2,
                description="跌破布林下轨",
                value=lower[-1]
            ))
        
        # 布林带收窄（波动率降低，可能有大动作）
        bandwidth = (upper[-1] - lower[-1]) / middle[-1]
        if bandwidth < 0.1:
            signals.append(SignalDetail(
                source=SignalSource.BOLL,
                direction=0,
                strength=1,
                description="布林带收窄",
                value=bandwidth
            ))
        
        return signals
    
    def _analyze_wr(self, df) -> List[SignalDetail]:
        """分析威廉指标信号"""
        signals = []
        
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        wr = self._calc_wr(high, low, close, 14)
        
        if len(wr) < 2:
            return signals
        
        wr_val = wr[-1]
        
        # 超买超卖
        if wr_val < -80:
            signals.append(SignalDetail(
                source=SignalSource.WR,
                direction=1,
                strength=2,
                description=f"WR超卖({wr_val:.1f})",
                value=wr_val
            ))
        elif wr_val > -20:
            signals.append(SignalDetail(
                source=SignalSource.WR,
                direction=-1,
                strength=2,
                description=f"WR超买({wr_val:.1f})",
                value=wr_val
            ))
        
        # 从超卖区回升
        if wr[-2] < -80 and wr[-1] >= -80:
            signals.append(SignalDetail(
                source=SignalSource.WR,
                direction=1,
                strength=3,
                description="WR从超卖区回升",
                value=wr_val
            ))
        # 从超买区回落
        elif wr[-2] > -20 and wr[-1] <= -20:
            signals.append(SignalDetail(
                source=SignalSource.WR,
                direction=-1,
                strength=3,
                description="WR从超买区回落",
                value=wr_val
            ))
        
        return signals
    
    def _analyze_cci(self, df) -> List[SignalDetail]:
        """分析CCI信号"""
        signals = []
        
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        cci = self._calc_cci(high, low, close, 20)
        
        if len(cci) < 2:
            return signals
        
        cci_val = cci[-1]
        
        # 超买超卖
        if cci_val < -100:
            strength = 3 if cci_val < -200 else 2
            signals.append(SignalDetail(
                source=SignalSource.CCI,
                direction=1,
                strength=strength,
                description=f"CCI超卖({cci_val:.1f})",
                value=cci_val
            ))
        elif cci_val > 100:
            strength = 3 if cci_val > 200 else 2
            signals.append(SignalDetail(
                source=SignalSource.CCI,
                direction=-1,
                strength=strength,
                description=f"CCI超买({cci_val:.1f})",
                value=cci_val
            ))
        
        # 穿越0轴
        if cci[-1] > 0 and cci[-2] <= 0:
            signals.append(SignalDetail(
                source=SignalSource.CCI,
                direction=1,
                strength=1,
                description="CCI上穿0轴",
                value=cci_val
            ))
        elif cci[-1] < 0 and cci[-2] >= 0:
            signals.append(SignalDetail(
                source=SignalSource.CCI,
                direction=-1,
                strength=1,
                description="CCI下穿0轴",
                value=cci_val
            ))
        
        return signals
    
    def _analyze_volume(self, df) -> List[SignalDetail]:
        """分析成交量信号"""
        signals = []
        
        volume = df['volume'].values
        close = df['close'].values
        
        if len(volume) < 20:
            return signals
        
        # 计算成交量均值
        vol_ma5 = self._sma(volume, 5)
        vol_ma20 = self._sma(volume, 20)
        
        # 成交量放大
        vol_ratio = volume[-1] / vol_ma20[-1] if vol_ma20[-1] > 0 else 1
        
        if vol_ratio > 2.0:
            # 放量上涨
            if close[-1] > close[-2]:
                signals.append(SignalDetail(
                    source=SignalSource.VOLUME,
                    direction=1,
                    strength=2,
                    description=f"放量上涨({vol_ratio:.1f}倍)",
                    value=vol_ratio
                ))
            # 放量下跌
            else:
                signals.append(SignalDetail(
                    source=SignalSource.VOLUME,
                    direction=-1,
                    strength=2,
                    description=f"放量下跌({vol_ratio:.1f}倍)",
                    value=vol_ratio
                ))
        
        # 缩量
        elif vol_ratio < 0.5:
            signals.append(SignalDetail(
                source=SignalSource.VOLUME,
                direction=0,
                strength=1,
                description=f"缩量({vol_ratio:.2f}倍)",
                value=vol_ratio
            ))
        
        # 量价背离
        if len(close) >= 5:
            price_up = close[-1] > close[-5]
            vol_down = vol_ma5[-1] < vol_ma5[-5]
            
            if price_up and vol_down:
                signals.append(SignalDetail(
                    source=SignalSource.VOLUME,
                    direction=-1,
                    strength=2,
                    description="量价背离(价涨量缩)",
                    value=0
                ))
            elif not price_up and not vol_down:
                signals.append(SignalDetail(
                    source=SignalSource.VOLUME,
                    direction=1,
                    strength=2,
                    description="量价背离(价跌量增)",
                    value=0
                ))
        
        return signals
    
    def _analyze_dmi(self, df) -> List[SignalDetail]:
        """分析DMI趋向指标信号"""
        signals = []
        
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        if len(close) < 20:
            return signals
        
        pdi, mdi, adx = self._calc_dmi(high, low, close, 14)
        
        if len(adx) < 2:
            return signals
        
        # PDI上穿MDI
        if pdi[-1] > mdi[-1] and pdi[-2] <= mdi[-2]:
            signals.append(SignalDetail(
                source=SignalSource.DMI,
                direction=1,
                strength=2,
                description="DMI金叉(+DI上穿-DI)",
                value=adx[-1]
            ))
        # PDI下穿MDI
        elif pdi[-1] < mdi[-1] and pdi[-2] >= mdi[-2]:
            signals.append(SignalDetail(
                source=SignalSource.DMI,
                direction=-1,
                strength=2,
                description="DMI死叉(+DI下穿-DI)",
                value=adx[-1]
            ))
        
        # ADX趋势强度
        if adx[-1] > 30:
            if pdi[-1] > mdi[-1]:
                signals.append(SignalDetail(
                    source=SignalSource.DMI,
                    direction=1,
                    strength=3,
                    description=f"强上升趋势(ADX={adx[-1]:.0f})",
                    value=adx[-1]
                ))
            else:
                signals.append(SignalDetail(
                    source=SignalSource.DMI,
                    direction=-1,
                    strength=3,
                    description=f"强下降趋势(ADX={adx[-1]:.0f})",
                    value=adx[-1]
                ))
        elif adx[-1] < 20:
            signals.append(SignalDetail(
                source=SignalSource.DMI,
                direction=0,
                strength=1,
                description=f"趋势不明(ADX={adx[-1]:.0f})",
                value=adx[-1]
            ))
        
        return signals
    
    def _analyze_obv(self, df) -> List[SignalDetail]:
        """分析OBV能量潮信号"""
        signals = []
        
        close = df['close'].values
        volume = df['volume'].values
        
        if len(close) < 30:
            return signals
        
        obv = self._calc_obv(close, volume)
        obv_ma = self._sma(obv, 20)
        
        if len(obv_ma) < 2 or np.isnan(obv_ma[-1]):
            return signals
        
        # OBV上穿均线
        if obv[-1] > obv_ma[-1] and obv[-2] <= obv_ma[-2]:
            signals.append(SignalDetail(
                source=SignalSource.OBV,
                direction=1,
                strength=2,
                description="OBV上穿20日均线",
                value=obv[-1]
            ))
        elif obv[-1] < obv_ma[-1] and obv[-2] >= obv_ma[-2]:
            signals.append(SignalDetail(
                source=SignalSource.OBV,
                direction=-1,
                strength=2,
                description="OBV下穿20日均线",
                value=obv[-1]
            ))
        
        # OBV背离
        if len(close) >= 10:
            price_up = close[-1] > close[-10]
            obv_up = obv[-1] > obv[-10]
            
            if price_up and not obv_up:
                signals.append(SignalDetail(
                    source=SignalSource.OBV,
                    direction=-1,
                    strength=3,
                    description="OBV顶背离",
                    value=0
                ))
            elif not price_up and obv_up:
                signals.append(SignalDetail(
                    source=SignalSource.OBV,
                    direction=1,
                    strength=3,
                    description="OBV底背离",
                    value=0
                ))
        
        return signals
    
    def _analyze_roc(self, df) -> List[SignalDetail]:
        """分析ROC变动率指标"""
        signals = []
        
        close = df['close'].values
        
        if len(close) < 15:
            return signals
        
        roc = self._calc_roc(close, 12)
        roc_ma = self._sma(roc, 6)
        
        if len(roc) < 2 or np.isnan(roc[-1]):
            return signals
        
        roc_val = roc[-1]
        
        # ROC穿越0轴
        if roc[-1] > 0 and roc[-2] <= 0:
            signals.append(SignalDetail(
                source=SignalSource.ROC,
                direction=1,
                strength=2,
                description="ROC上穿0轴",
                value=roc_val
            ))
        elif roc[-1] < 0 and roc[-2] >= 0:
            signals.append(SignalDetail(
                source=SignalSource.ROC,
                direction=-1,
                strength=2,
                description="ROC下穿0轴",
                value=roc_val
            ))
        
        # ROC极值
        if roc_val > 15:
            signals.append(SignalDetail(
                source=SignalSource.ROC,
                direction=-1,
                strength=2,
                description=f"ROC过热({roc_val:.1f})",
                value=roc_val
            ))
        elif roc_val < -15:
            signals.append(SignalDetail(
                source=SignalSource.ROC,
                direction=1,
                strength=2,
                description=f"ROC超卖({roc_val:.1f})",
                value=roc_val
            ))
        
        return signals
    
    def _analyze_mtm(self, df) -> List[SignalDetail]:
        """分析MTM动量指标"""
        signals = []
        
        close = df['close'].values
        
        if len(close) < 15:
            return signals
        
        mtm = self._calc_mtm(close, 10)
        mtm_ma = self._sma(mtm, 10)
        
        if len(mtm_ma) < 2 or np.isnan(mtm_ma[-1]):
            return signals
        
        # MTM上穿均线
        if mtm[-1] > mtm_ma[-1] and mtm[-2] <= mtm_ma[-2]:
            signals.append(SignalDetail(
                source=SignalSource.MTM,
                direction=1,
                strength=2,
                description="MTM上穿均线",
                value=mtm[-1]
            ))
        elif mtm[-1] < mtm_ma[-1] and mtm[-2] >= mtm_ma[-2]:
            signals.append(SignalDetail(
                source=SignalSource.MTM,
                direction=-1,
                strength=2,
                description="MTM下穿均线",
                value=mtm[-1]
            ))
        
        # MTM穿越0轴
        if mtm[-1] > 0 and mtm[-2] <= 0:
            signals.append(SignalDetail(
                source=SignalSource.MTM,
                direction=1,
                strength=1,
                description="MTM上穿0轴",
                value=mtm[-1]
            ))
        elif mtm[-1] < 0 and mtm[-2] >= 0:
            signals.append(SignalDetail(
                source=SignalSource.MTM,
                direction=-1,
                strength=1,
                description="MTM下穿0轴",
                value=mtm[-1]
            ))
        
        return signals
    
    def _analyze_pattern(self, df) -> List[SignalDetail]:
        """分析K线形态信号"""
        signals = []
        
        open_prices = df['open'].values
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        if len(close) < 5:
            return signals
        
        # 获取最近几根K线
        o1, h1, l1, c1 = open_prices[-1], high[-1], low[-1], close[-1]
        o2, h2, l2, c2 = open_prices[-2], high[-2], low[-2], close[-2]
        o3, h3, l3, c3 = open_prices[-3], high[-3], low[-3], close[-3]
        
        body1 = abs(c1 - o1)
        body2 = abs(c2 - o2)
        range1 = h1 - l1
        range2 = h2 - l2
        
        # ===== 锤子线/倒锤子 =====
        lower_shadow = o1 - l1 if c1 > o1 else c1 - l1
        upper_shadow = h1 - c1 if c1 > o1 else h1 - o1
        
        if body1 > 0 and range1 > 0:
            # 锤子线 (下影线长)
            if lower_shadow > 2 * body1 and upper_shadow < body1:
                signals.append(SignalDetail(
                    source=SignalSource.PATTERN,
                    direction=1,
                    strength=2,
                    description="锤子线(看涨反转)",
                    value=0
                ))
            # 上吊线 (上影线长)
            elif upper_shadow > 2 * body1 and lower_shadow < body1:
                signals.append(SignalDetail(
                    source=SignalSource.PATTERN,
                    direction=-1,
                    strength=2,
                    description="上吊线(看跌反转)",
                    value=0
                ))
        
        # ===== 吞没形态 =====
        if c1 > o1 and c2 < o2:  # 今阳昨阴
            if c1 > o2 and o1 < c2:  # 阳线吞没阴线
                signals.append(SignalDetail(
                    source=SignalSource.PATTERN,
                    direction=1,
                    strength=3,
                    description="看涨吞没形态",
                    value=0
                ))
        elif c1 < o1 and c2 > o2:  # 今阴昨阳
            if c1 < o2 and o1 > c2:  # 阴线吞没阳线
                signals.append(SignalDetail(
                    source=SignalSource.PATTERN,
                    direction=-1,
                    strength=3,
                    description="看跌吞没形态",
                    value=0
                ))
        
        # ===== 十字星 =====
        if body1 < range1 * 0.1 and range1 > 0:
            signals.append(SignalDetail(
                source=SignalSource.PATTERN,
                direction=0,
                strength=2,
                description="十字星(变盘信号)",
                value=0
            ))
        
        # ===== 三只乌鸦 / 红三兵 =====
        if len(close) >= 3:
            if c1 < o1 and c2 < o2 and c3 < o3:  # 连续三阴
                if c1 < c2 < c3:  # 阶梯下跌
                    signals.append(SignalDetail(
                        source=SignalSource.PATTERN,
                        direction=-1,
                        strength=3,
                        description="三只乌鸦(看跌)",
                        value=0
                    ))
            elif c1 > o1 and c2 > o2 and c3 > o3:  # 连续三阳
                if c1 > c2 > c3:  # 阶梯上涨
                    signals.append(SignalDetail(
                        source=SignalSource.PATTERN,
                        direction=1,
                        strength=3,
                        description="红三兵(看涨)",
                        value=0
                    ))
        
        return signals
    
    def _analyze_support_resistance(self, df) -> List[SignalDetail]:
        """分析支撑压力位"""
        signals = []
        
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        if len(close) < 60:
            return signals
        
        # 计算关键价位
        current_price = close[-1]
        
        # 近期高低点
        high_20 = np.max(high[-20:])
        low_20 = np.min(low[-20:])
        high_60 = np.max(high[-60:])
        low_60 = np.min(low[-60:])
        
        # 距离压力位/支撑位的百分比
        resistance_dist = (high_20 - current_price) / current_price * 100
        support_dist = (current_price - low_20) / current_price * 100
        
        # 接近前期高点（压力）
        if resistance_dist < 2:
            signals.append(SignalDetail(
                source=SignalSource.SUPPORT,
                direction=-1,
                strength=2,
                description=f"接近20日高点压力位({high_20:.2f})",
                value=high_20
            ))
        
        # 接近前期低点（支撑）
        if support_dist < 2:
            signals.append(SignalDetail(
                source=SignalSource.SUPPORT,
                direction=1,
                strength=2,
                description=f"接近20日低点支撑位({low_20:.2f})",
                value=low_20
            ))
        
        # 突破60日新高
        if current_price >= high_60:
            signals.append(SignalDetail(
                source=SignalSource.SUPPORT,
                direction=1,
                strength=3,
                description="突破60日新高",
                value=high_60
            ))
        
        # 跌破60日新低
        if current_price <= low_60:
            signals.append(SignalDetail(
                source=SignalSource.SUPPORT,
                direction=-1,
                strength=3,
                description="跌破60日新低",
                value=low_60
            ))
        
        return signals
    
    def _analyze_trend_strength(self, df) -> List[SignalDetail]:
        """分析综合趋势强度"""
        signals = []
        
        close = df['close'].values
        
        if len(close) < 60:
            return signals
        
        # 计算均线
        ma5 = self._sma(close, 5)
        ma10 = self._sma(close, 10)
        ma20 = self._sma(close, 20)
        ma60 = self._sma(close, 60)
        
        # 趋势评分
        trend_score = 0
        
        # 价格位置
        if close[-1] > ma5[-1]:
            trend_score += 1
        if close[-1] > ma10[-1]:
            trend_score += 1
        if close[-1] > ma20[-1]:
            trend_score += 1
        if close[-1] > ma60[-1]:
            trend_score += 1
        
        # 均线方向
        if ma5[-1] > ma5[-3]:
            trend_score += 1
        if ma20[-1] > ma20[-5]:
            trend_score += 1
        
        # 趋势判断
        if trend_score >= 5:
            signals.append(SignalDetail(
                source=SignalSource.TREND,
                direction=1,
                strength=3,
                description=f"强上升趋势(评分:{trend_score}/6)",
                value=trend_score
            ))
        elif trend_score >= 4:
            signals.append(SignalDetail(
                source=SignalSource.TREND,
                direction=1,
                strength=2,
                description=f"上升趋势(评分:{trend_score}/6)",
                value=trend_score
            ))
        elif trend_score <= 1:
            signals.append(SignalDetail(
                source=SignalSource.TREND,
                direction=-1,
                strength=3,
                description=f"强下降趋势(评分:{trend_score}/6)",
                value=trend_score
            ))
        elif trend_score <= 2:
            signals.append(SignalDetail(
                source=SignalSource.TREND,
                direction=-1,
                strength=2,
                description=f"下降趋势(评分:{trend_score}/6)",
                value=trend_score
            ))
        
        return signals
    
    def _analyze_momentum(self, df) -> List[SignalDetail]:
        """分析综合动量"""
        signals = []
        
        close = df['close'].values
        
        if len(close) < 30:
            return signals
        
        # 计算多周期动量
        mom_5 = (close[-1] - close[-5]) / close[-5] * 100
        mom_10 = (close[-1] - close[-10]) / close[-10] * 100
        mom_20 = (close[-1] - close[-20]) / close[-20] * 100
        
        # 综合动量评分
        momentum_score = 0
        if mom_5 > 0:
            momentum_score += 1
        if mom_10 > 0:
            momentum_score += 1
        if mom_20 > 0:
            momentum_score += 1
        
        # 动量加速
        if mom_5 > mom_10 > 0:
            signals.append(SignalDetail(
                source=SignalSource.MOMENTUM,
                direction=1,
                strength=2,
                description="动量加速上涨",
                value=mom_5
            ))
        elif mom_5 < mom_10 < 0:
            signals.append(SignalDetail(
                source=SignalSource.MOMENTUM,
                direction=-1,
                strength=2,
                description="动量加速下跌",
                value=mom_5
            ))
        
        # 动量强度
        if abs(mom_5) > 10:
            direction = 1 if mom_5 > 0 else -1
            signals.append(SignalDetail(
                source=SignalSource.MOMENTUM,
                direction=direction,
                strength=3,
                description=f"5日动量强劲({mom_5:+.1f}%)",
                value=mom_5
            ))
        
        return signals
    
    def _calculate_score(
        self,
        signals: List[SignalDetail],
        df
    ) -> Tuple[float, List[str], List[str]]:
        """
        计算综合得分
        
        Returns:
            (score, reasons, risks)
        """
        if not signals:
            return 50.0, [], []
        
        # 权重映射
        weight_map = {
            # 趋势类
            SignalSource.MA: self.config.weight_ma,
            SignalSource.MACD: self.config.weight_macd,
            SignalSource.DMI: self.config.weight_dmi,
            SignalSource.TRIX: self.config.weight_ma,  # 复用MA权重
            
            # 震荡类
            SignalSource.KDJ: self.config.weight_kdj,
            SignalSource.RSI: self.config.weight_rsi,
            SignalSource.WR: self.config.weight_wr,
            SignalSource.CCI: self.config.weight_cci,
            SignalSource.ROC: self.config.weight_roc,
            SignalSource.MTM: self.config.weight_mtm,
            
            # 通道类
            SignalSource.BOLL: self.config.weight_boll,
            SignalSource.ENE: self.config.weight_boll,
            
            # 量价类
            SignalSource.VOLUME: self.config.weight_volume,
            SignalSource.OBV: self.config.weight_obv,
            SignalSource.VR: self.config.weight_volume,
            
            # 形态类
            SignalSource.PRICE: self.config.weight_pattern,
            SignalSource.PATTERN: self.config.weight_pattern,
            SignalSource.SUPPORT: self.config.weight_support,
            
            # 综合类
            SignalSource.TREND: self.config.weight_trend,
            SignalSource.MOMENTUM: self.config.weight_momentum,
        }
        
        # 计算加权得分
        weighted_sum = 0.0
        total_weight = 0.0
        
        reasons = []
        risks = []
        
        for signal in signals:
            weight = weight_map.get(signal.source, 0.1)
            
            # 方向 * 强度 * 权重
            # 转换为0-100分数
            # direction: 1=买入(加分), -1=卖出(减分), 0=中性
            contribution = signal.direction * signal.strength * weight * 10
            weighted_sum += contribution
            total_weight += weight
            
            # 收集买入理由
            if signal.direction > 0:
                reasons.append(f"{signal.source.value}: {signal.description}")
            # 收集卖出风险
            elif signal.direction < 0:
                risks.append(f"{signal.source.value}: {signal.description}")
        
        # 归一化到0-100
        if total_weight > 0:
            raw_score = weighted_sum / total_weight
        else:
            raw_score = 0
        
        # 将 raw_score (-30 ~ +30) 映射到 (0 ~ 100)
        score = 50 + raw_score * 1.67
        score = max(0, min(100, score))
        
        return score, reasons, risks
    
    def _determine_recommendation(self, score: float) -> RecommendationType:
        """根据得分确定推荐类型"""
        if score >= self.config.strong_buy_threshold:
            return RecommendationType.STRONG_BUY
        elif score >= self.config.buy_threshold:
            return RecommendationType.BUY
        elif score <= self.config.strong_sell_threshold:
            return RecommendationType.STRONG_SELL
        elif score <= self.config.sell_threshold:
            return RecommendationType.SELL
        else:
            return RecommendationType.HOLD
    
    def get_recommendations(self) -> Dict[str, TradeRecommendation]:
        """获取所有推荐结果"""
        with self._lock:
            return self._recommendations.copy()
    
    def get_recommendation(self, code: str) -> Optional[TradeRecommendation]:
        """获取单只股票的推荐"""
        with self._lock:
            return self._recommendations.get(code)
    
    def get_buy_recommendations(self) -> List[TradeRecommendation]:
        """获取买入推荐列表"""
        with self._lock:
            return [
                r for r in self._recommendations.values()
                if r.is_buy
            ]
    
    def get_sell_recommendations(self) -> List[TradeRecommendation]:
        """获取卖出推荐列表"""
        with self._lock:
            return [
                r for r in self._recommendations.values()
                if r.is_sell
            ]
    
    # ============ 技术指标计算函数 ============
    
    @staticmethod
    def _sma(data: np.ndarray, period: int) -> np.ndarray:
        """简单移动平均"""
        if len(data) < period:
            return np.array([])
        
        result = np.convolve(data, np.ones(period)/period, mode='valid')
        # 前面补nan使长度一致
        padding = np.full(period - 1, np.nan)
        return np.concatenate([padding, result])
    
    @staticmethod
    def _ema(data: np.ndarray, period: int) -> np.ndarray:
        """指数移动平均"""
        if len(data) < period:
            return np.array([])
        
        alpha = 2 / (period + 1)
        result = np.zeros(len(data))
        result[0] = data[0]
        
        for i in range(1, len(data)):
            result[i] = alpha * data[i] + (1 - alpha) * result[i-1]
        
        return result
    
    def _calc_macd(
        self,
        close: np.ndarray,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """计算MACD"""
        ema_fast = self._ema(close, fast)
        ema_slow = self._ema(close, slow)
        
        dif = ema_fast - ema_slow
        dea = self._ema(dif, signal)
        macd = (dif - dea) * 2
        
        return dif, dea, macd
    
    def _calc_kdj(
        self,
        df,
        n: int = 9,
        m1: int = 3,
        m2: int = 3
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """计算KDJ"""
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        n_len = len(close)
        k = np.zeros(n_len)
        d = np.zeros(n_len)
        
        for i in range(n - 1, n_len):
            hn = np.max(high[i - n + 1:i + 1])
            ln = np.min(low[i - n + 1:i + 1])
            
            if hn == ln:
                rsv = 50
            else:
                rsv = (close[i] - ln) / (hn - ln) * 100
            
            if i == n - 1:
                k[i] = rsv
                d[i] = rsv
            else:
                k[i] = (m1 - 1) / m1 * k[i - 1] + rsv / m1
                d[i] = (m2 - 1) / m2 * d[i - 1] + k[i] / m2
        
        j = 3 * k - 2 * d
        
        return k, d, j
    
    @staticmethod
    def _calc_rsi(close: np.ndarray, period: int = 14) -> np.ndarray:
        """计算RSI"""
        n = len(close)
        if n < period + 1:
            return np.array([])
        
        deltas = np.diff(close)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        avg_gain = np.zeros(n - 1)
        avg_loss = np.zeros(n - 1)
        
        avg_gain[period - 1] = np.mean(gains[:period])
        avg_loss[period - 1] = np.mean(losses[:period])
        
        for i in range(period, n - 1):
            avg_gain[i] = (avg_gain[i - 1] * (period - 1) + gains[i]) / period
            avg_loss[i] = (avg_loss[i - 1] * (period - 1) + losses[i]) / period
        
        rs = np.where(avg_loss != 0, avg_gain / avg_loss, 0)
        rsi = 100 - 100 / (1 + rs)
        
        # 补齐长度
        result = np.full(n, np.nan)
        result[1:] = rsi
        
        return result
    
    def _calc_boll(
        self,
        close: np.ndarray,
        period: int = 20,
        std_dev: float = 2.0
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """计算布林带"""
        middle = self._sma(close, period)
        
        std = np.zeros(len(close))
        for i in range(period - 1, len(close)):
            std[i] = np.std(close[i - period + 1:i + 1], ddof=1)
        
        upper = middle + std_dev * std
        lower = middle - std_dev * std
        
        return upper, middle, lower
    
    @staticmethod
    def _calc_wr(
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
        period: int = 14
    ) -> np.ndarray:
        """计算威廉指标"""
        n = len(close)
        wr = np.full(n, np.nan)
        
        for i in range(period - 1, n):
            hh = np.max(high[i - period + 1:i + 1])
            ll = np.min(low[i - period + 1:i + 1])
            
            if hh != ll:
                wr[i] = (hh - close[i]) / (hh - ll) * (-100)
            else:
                wr[i] = -50
        
        return wr
    
    @staticmethod
    def _calc_cci(
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
        period: int = 20
    ) -> np.ndarray:
        """计算CCI"""
        n = len(close)
        tp = (high + low + close) / 3
        
        cci = np.full(n, np.nan)
        
        for i in range(period - 1, n):
            recent_tp = tp[i - period + 1:i + 1]
            ma = np.mean(recent_tp)
            md = np.mean(np.abs(recent_tp - ma))
            
            if md != 0:
                cci[i] = (tp[i] - ma) / (0.015 * md)
            else:
                cci[i] = 0
        
        return cci
    
    def _calc_dmi(
        self,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
        period: int = 14
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """计算DMI趋向指标 (+DI, -DI, ADX)"""
        n = len(close)
        
        # 真实波幅TR
        tr = np.zeros(n)
        dm_plus = np.zeros(n)
        dm_minus = np.zeros(n)
        
        for i in range(1, n):
            h_l = high[i] - low[i]
            h_pc = abs(high[i] - close[i-1])
            l_pc = abs(low[i] - close[i-1])
            tr[i] = max(h_l, h_pc, l_pc)
            
            up_move = high[i] - high[i-1]
            down_move = low[i-1] - low[i]
            
            if up_move > down_move and up_move > 0:
                dm_plus[i] = up_move
            else:
                dm_plus[i] = 0
            
            if down_move > up_move and down_move > 0:
                dm_minus[i] = down_move
            else:
                dm_minus[i] = 0
        
        # 平滑
        atr = self._ema(tr, period)
        sm_dm_plus = self._ema(dm_plus, period)
        sm_dm_minus = self._ema(dm_minus, period)
        
        # +DI, -DI
        pdi = np.where(atr != 0, sm_dm_plus / atr * 100, 0)
        mdi = np.where(atr != 0, sm_dm_minus / atr * 100, 0)
        
        # DX, ADX
        dx = np.where((pdi + mdi) != 0, abs(pdi - mdi) / (pdi + mdi) * 100, 0)
        adx = self._ema(dx, period)
        
        return pdi, mdi, adx
    
    @staticmethod
    def _calc_obv(close: np.ndarray, volume: np.ndarray) -> np.ndarray:
        """计算OBV能量潮"""
        n = len(close)
        obv = np.zeros(n)
        obv[0] = volume[0]
        
        for i in range(1, n):
            if close[i] > close[i-1]:
                obv[i] = obv[i-1] + volume[i]
            elif close[i] < close[i-1]:
                obv[i] = obv[i-1] - volume[i]
            else:
                obv[i] = obv[i-1]
        
        return obv
    
    @staticmethod
    def _calc_roc(close: np.ndarray, period: int = 12) -> np.ndarray:
        """计算ROC变动率"""
        n = len(close)
        roc = np.full(n, np.nan)
        
        for i in range(period, n):
            if close[i - period] != 0:
                roc[i] = (close[i] - close[i - period]) / close[i - period] * 100
        
        return roc
    
    @staticmethod
    def _calc_mtm(close: np.ndarray, period: int = 10) -> np.ndarray:
        """计算MTM动量指标"""
        n = len(close)
        mtm = np.full(n, np.nan)
        
        for i in range(period, n):
            mtm[i] = close[i] - close[i - period]
        
        return mtm


# ============ 单例和便捷函数 ============

_advisor_instance: Optional[RealtimeAdvisor] = None


def get_advisor() -> RealtimeAdvisor:
    """获取全局推荐引擎实例"""
    global _advisor_instance
    if _advisor_instance is None:
        _advisor_instance = RealtimeAdvisor()
    return _advisor_instance


def analyze_stock(code: str) -> Optional[TradeRecommendation]:
    """分析单只股票（便捷函数）"""
    return get_advisor().analyze_stock(code)


def get_watchlist_recommendations() -> Dict[str, TradeRecommendation]:
    """获取自选股推荐"""
    advisor = get_advisor()
    
    results = {}
    for code in advisor.get_watchlist():
        rec = advisor.analyze_stock(code)
        if rec:
            results[code] = rec
    
    return results

