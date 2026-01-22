"""
持仓管理器

管理交易持仓的跟踪和计算
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from enum import Enum
import threading

from ..core.constants import Direction, Exchange


@dataclass
class Position:
    """
    持仓对象
    
    表示某个标的的持仓信息
    """
    symbol: str                             # 标的代码
    exchange: Exchange                      # 交易所
    
    # 多头持仓
    long_volume: float = 0.0                # 多头持仓量
    long_price: float = 0.0                 # 多头均价
    long_pnl: float = 0.0                   # 多头盈亏
    long_frozen: float = 0.0                # 多头冻结
    
    # 空头持仓（期货）
    short_volume: float = 0.0               # 空头持仓量
    short_price: float = 0.0                # 空头均价
    short_pnl: float = 0.0                  # 空头盈亏
    short_frozen: float = 0.0               # 空头冻结
    
    # 当前价格
    last_price: float = 0.0                 # 最新价格
    
    # 时间
    update_time: datetime = None            # 更新时间
    
    def __post_init__(self):
        if self.update_time is None:
            self.update_time = datetime.now()
    
    @property
    def net_volume(self) -> float:
        """净持仓量"""
        return self.long_volume - self.short_volume
    
    @property
    def long_value(self) -> float:
        """多头市值"""
        return self.long_volume * self.last_price
    
    @property
    def short_value(self) -> float:
        """空头市值"""
        return self.short_volume * self.last_price
    
    @property
    def total_pnl(self) -> float:
        """总盈亏"""
        long_pnl = (self.last_price - self.long_price) * self.long_volume if self.long_volume > 0 else 0
        short_pnl = (self.short_price - self.last_price) * self.short_volume if self.short_volume > 0 else 0
        return long_pnl + short_pnl
    
    @property
    def long_available(self) -> float:
        """多头可用"""
        return self.long_volume - self.long_frozen
    
    @property
    def short_available(self) -> float:
        """空头可用"""
        return self.short_volume - self.short_frozen
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "long_volume": self.long_volume,
            "long_price": self.long_price,
            "long_pnl": self.long_pnl,
            "short_volume": self.short_volume,
            "short_price": self.short_price,
            "short_pnl": self.short_pnl,
            "net_volume": self.net_volume,
            "total_pnl": self.total_pnl,
            "last_price": self.last_price,
        }


class PositionManager:
    """
    持仓管理器
    
    负责：
    - 跟踪所有持仓
    - 计算持仓盈亏
    - 更新持仓状态
    """
    
    def __init__(self):
        self._positions: Dict[str, Position] = {}   # symbol -> Position
        self._lock = threading.Lock()
    
    def _get_key(self, symbol: str, exchange: Exchange) -> str:
        """生成持仓键"""
        return f"{symbol}.{exchange.value}"
    
    def get_position(self, symbol: str, exchange: Exchange) -> Optional[Position]:
        """
        获取持仓
        
        Args:
            symbol: 标的代码
            exchange: 交易所
        
        Returns:
            Position: 持仓对象，不存在则返回None
        """
        key = self._get_key(symbol, exchange)
        return self._positions.get(key)
    
    def get_or_create_position(self, symbol: str, exchange: Exchange) -> Position:
        """
        获取或创建持仓
        
        Args:
            symbol: 标的代码
            exchange: 交易所
        
        Returns:
            Position: 持仓对象
        """
        key = self._get_key(symbol, exchange)
        
        with self._lock:
            if key not in self._positions:
                self._positions[key] = Position(symbol=symbol, exchange=exchange)
            return self._positions[key]
    
    def update_position(
        self,
        symbol: str,
        exchange: Exchange,
        direction: Direction,
        volume: float,
        price: float,
        is_open: bool = True,
    ):
        """
        更新持仓
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            direction: 交易方向
            volume: 成交量
            price: 成交价
            is_open: 是否开仓
        """
        position = self.get_or_create_position(symbol, exchange)
        
        with self._lock:
            if direction == Direction.LONG:
                if is_open:
                    # 多头开仓
                    total_cost = position.long_price * position.long_volume + price * volume
                    position.long_volume += volume
                    if position.long_volume > 0:
                        position.long_price = total_cost / position.long_volume
                else:
                    # 多头平仓
                    position.long_volume -= volume
                    if position.long_volume <= 0:
                        position.long_volume = 0
                        position.long_price = 0
            else:
                if is_open:
                    # 空头开仓
                    total_cost = position.short_price * position.short_volume + price * volume
                    position.short_volume += volume
                    if position.short_volume > 0:
                        position.short_price = total_cost / position.short_volume
                else:
                    # 空头平仓
                    position.short_volume -= volume
                    if position.short_volume <= 0:
                        position.short_volume = 0
                        position.short_price = 0
            
            position.update_time = datetime.now()
    
    def update_price(self, symbol: str, exchange: Exchange, price: float):
        """
        更新最新价格
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            price: 最新价格
        """
        position = self.get_position(symbol, exchange)
        if position:
            position.last_price = price
            position.update_time = datetime.now()
    
    def freeze_position(
        self,
        symbol: str,
        exchange: Exchange,
        direction: Direction,
        volume: float,
    ) -> bool:
        """
        冻结持仓
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            direction: 方向
            volume: 冻结量
        
        Returns:
            bool: 是否成功
        """
        position = self.get_position(symbol, exchange)
        if not position:
            return False
        
        with self._lock:
            if direction == Direction.LONG:
                if position.long_available >= volume:
                    position.long_frozen += volume
                    return True
            else:
                if position.short_available >= volume:
                    position.short_frozen += volume
                    return True
        
        return False
    
    def unfreeze_position(
        self,
        symbol: str,
        exchange: Exchange,
        direction: Direction,
        volume: float,
    ):
        """
        解冻持仓
        
        Args:
            symbol: 标的代码
            exchange: 交易所
            direction: 方向
            volume: 解冻量
        """
        position = self.get_position(symbol, exchange)
        if not position:
            return
        
        with self._lock:
            if direction == Direction.LONG:
                position.long_frozen = max(0, position.long_frozen - volume)
            else:
                position.short_frozen = max(0, position.short_frozen - volume)
    
    def get_all_positions(self) -> List[Position]:
        """获取所有持仓"""
        return list(self._positions.values())
    
    def get_positions_with_volume(self) -> List[Position]:
        """获取有持仓的品种"""
        return [p for p in self._positions.values() 
                if p.long_volume > 0 or p.short_volume > 0]
    
    def clear(self):
        """清空所有持仓"""
        self._positions.clear()
    
    def get_total_pnl(self) -> float:
        """获取总盈亏"""
        return sum(p.total_pnl for p in self._positions.values())
    
    def get_total_long_value(self) -> float:
        """获取多头总市值"""
        return sum(p.long_value for p in self._positions.values())
    
    def get_total_short_value(self) -> float:
        """获取空头总市值"""
        return sum(p.short_value for p in self._positions.values())
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        positions = self.get_positions_with_volume()
        
        return {
            "total_positions": len(positions),
            "long_positions": len([p for p in positions if p.long_volume > 0]),
            "short_positions": len([p for p in positions if p.short_volume > 0]),
            "total_long_value": self.get_total_long_value(),
            "total_short_value": self.get_total_short_value(),
            "total_pnl": self.get_total_pnl(),
        }
