"""
信号历史记录模块

提供信号持久化存储和查询功能:
- SQLite 数据库存储
- 信号查询和统计
- 胜率计算
- 复盘分析

Author: qiaoxinqiu
Date: 2026-01-22
"""

import sqlite3
import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from pathlib import Path
from enum import Enum
import threading

logger = logging.getLogger(__name__)


class SignalType(Enum):
    """信号类型"""
    BUY = "买入"
    SELL = "卖出"
    STRONG_BUY = "强烈买入"
    STRONG_SELL = "强烈卖出"
    HOLD = "持有"


class SignalStatus(Enum):
    """信号状态"""
    PENDING = "待验证"      # 信号刚产生
    CORRECT = "正确"        # 信号方向正确
    WRONG = "错误"          # 信号方向错误
    EXPIRED = "过期"        # 信号已过期未验证


@dataclass
class SignalRecord:
    """信号记录"""
    id: Optional[int] = None
    code: str = ""                          # 股票代码
    name: str = ""                          # 股票名称
    signal_type: str = ""                   # 信号类型
    signal_time: datetime = None            # 信号时间
    price: float = 0.0                      # 信号价格
    confidence: float = 0.0                 # 置信度
    reasons: str = ""                       # 推荐理由 (JSON)
    risks: str = ""                         # 风险提示 (JSON)
    source: str = ""                        # 信号来源
    
    # 验证相关
    status: str = SignalStatus.PENDING.value
    verify_time: Optional[datetime] = None  # 验证时间
    verify_price: float = 0.0               # 验证价格
    profit_pct: float = 0.0                 # 盈亏百分比
    
    # 元数据
    extra_data: str = ""                    # 额外数据 (JSON)
    created_at: datetime = None
    updated_at: datetime = None


class SignalHistoryDB:
    """
    信号历史数据库
    
    使用 SQLite 存储信号记录
    """
    
    DB_FILE = "data/signal_history.db"
    
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = Path(db_path or self.DB_FILE)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self._local = threading.local()
        self._init_db()
        
        logger.info(f"信号历史数据库初始化: {self.db_path}")
    
    @property
    def _conn(self) -> sqlite3.Connection:
        """获取线程本地连接"""
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(
                str(self.db_path),
                check_same_thread=False
            )
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn
    
    def _init_db(self):
        """初始化数据库表"""
        cursor = self._conn.cursor()
        
        # 信号记录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL,
                name TEXT,
                signal_type TEXT NOT NULL,
                signal_time TIMESTAMP NOT NULL,
                price REAL,
                confidence REAL,
                reasons TEXT,
                risks TEXT,
                source TEXT,
                status TEXT DEFAULT 'PENDING',
                verify_time TIMESTAMP,
                verify_price REAL,
                profit_pct REAL,
                extra_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 创建索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_signals_code 
            ON signals(code)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_signals_time 
            ON signals(signal_time)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_signals_type 
            ON signals(signal_type)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_signals_status 
            ON signals(status)
        """)
        
        # 统计表 (每日汇总)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE NOT NULL UNIQUE,
                total_signals INTEGER DEFAULT 0,
                buy_signals INTEGER DEFAULT 0,
                sell_signals INTEGER DEFAULT 0,
                correct_signals INTEGER DEFAULT 0,
                wrong_signals INTEGER DEFAULT 0,
                win_rate REAL DEFAULT 0,
                avg_profit REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        self._conn.commit()
    
    def add_signal(self, signal: SignalRecord) -> int:
        """添加信号记录"""
        cursor = self._conn.cursor()
        
        now = datetime.now()
        signal.created_at = now
        signal.updated_at = now
        
        cursor.execute("""
            INSERT INTO signals (
                code, name, signal_type, signal_time, price,
                confidence, reasons, risks, source, status,
                extra_data, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            signal.code,
            signal.name,
            signal.signal_type,
            signal.signal_time.isoformat() if signal.signal_time else now.isoformat(),
            signal.price,
            signal.confidence,
            signal.reasons,
            signal.risks,
            signal.source,
            signal.status,
            signal.extra_data,
            now.isoformat(),
            now.isoformat()
        ))
        
        self._conn.commit()
        signal_id = cursor.lastrowid
        
        logger.debug(f"添加信号: {signal.code} {signal.signal_type} @ {signal.price}")
        
        return signal_id
    
    def update_signal_status(
        self,
        signal_id: int,
        status: SignalStatus,
        verify_price: float = 0.0,
        profit_pct: float = 0.0
    ):
        """更新信号状态"""
        cursor = self._conn.cursor()
        
        now = datetime.now()
        
        cursor.execute("""
            UPDATE signals SET
                status = ?,
                verify_time = ?,
                verify_price = ?,
                profit_pct = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            status.value,
            now.isoformat(),
            verify_price,
            profit_pct,
            now.isoformat(),
            signal_id
        ))
        
        self._conn.commit()
    
    def get_signals(
        self,
        code: Optional[str] = None,
        signal_type: Optional[str] = None,
        status: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[SignalRecord]:
        """查询信号记录"""
        cursor = self._conn.cursor()
        
        query = "SELECT * FROM signals WHERE 1=1"
        params = []
        
        if code:
            query += " AND code = ?"
            params.append(code)
        
        if signal_type:
            query += " AND signal_type = ?"
            params.append(signal_type)
        
        if status:
            query += " AND status = ?"
            params.append(status)
        
        if start_time:
            query += " AND signal_time >= ?"
            params.append(start_time.isoformat())
        
        if end_time:
            query += " AND signal_time <= ?"
            params.append(end_time.isoformat())
        
        query += " ORDER BY signal_time DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        signals = []
        for row in rows:
            signal = SignalRecord(
                id=row['id'],
                code=row['code'],
                name=row['name'] or '',
                signal_type=row['signal_type'],
                signal_time=datetime.fromisoformat(row['signal_time']) if row['signal_time'] else None,
                price=row['price'] or 0.0,
                confidence=row['confidence'] or 0.0,
                reasons=row['reasons'] or '',
                risks=row['risks'] or '',
                source=row['source'] or '',
                status=row['status'] or SignalStatus.PENDING.value,
                verify_time=datetime.fromisoformat(row['verify_time']) if row['verify_time'] else None,
                verify_price=row['verify_price'] or 0.0,
                profit_pct=row['profit_pct'] or 0.0,
                extra_data=row['extra_data'] or '',
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None,
                updated_at=datetime.fromisoformat(row['updated_at']) if row['updated_at'] else None,
            )
            signals.append(signal)
        
        return signals
    
    def get_signal_by_id(self, signal_id: int) -> Optional[SignalRecord]:
        """根据ID获取信号"""
        signals = self.get_signals(limit=1)
        cursor = self._conn.cursor()
        cursor.execute("SELECT * FROM signals WHERE id = ?", (signal_id,))
        row = cursor.fetchone()
        
        if not row:
            return None
        
        return SignalRecord(
            id=row['id'],
            code=row['code'],
            name=row['name'] or '',
            signal_type=row['signal_type'],
            signal_time=datetime.fromisoformat(row['signal_time']) if row['signal_time'] else None,
            price=row['price'] or 0.0,
            confidence=row['confidence'] or 0.0,
            reasons=row['reasons'] or '',
            risks=row['risks'] or '',
            source=row['source'] or '',
            status=row['status'] or SignalStatus.PENDING.value,
            verify_time=datetime.fromisoformat(row['verify_time']) if row['verify_time'] else None,
            verify_price=row['verify_price'] or 0.0,
            profit_pct=row['profit_pct'] or 0.0,
            extra_data=row['extra_data'] or '',
        )
    
    def get_statistics(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        code: Optional[str] = None
    ) -> Dict[str, Any]:
        """获取信号统计"""
        cursor = self._conn.cursor()
        
        query = "SELECT * FROM signals WHERE 1=1"
        params = []
        
        if code:
            query += " AND code = ?"
            params.append(code)
        
        if start_time:
            query += " AND signal_time >= ?"
            params.append(start_time.isoformat())
        
        if end_time:
            query += " AND signal_time <= ?"
            params.append(end_time.isoformat())
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        # 统计计算
        total = len(rows)
        buy_count = sum(1 for r in rows if r['signal_type'] in ['买入', '强烈买入', 'BUY', 'STRONG_BUY'])
        sell_count = sum(1 for r in rows if r['signal_type'] in ['卖出', '强烈卖出', 'SELL', 'STRONG_SELL'])
        
        correct_count = sum(1 for r in rows if r['status'] == SignalStatus.CORRECT.value)
        wrong_count = sum(1 for r in rows if r['status'] == SignalStatus.WRONG.value)
        pending_count = sum(1 for r in rows if r['status'] == SignalStatus.PENDING.value)
        
        verified_count = correct_count + wrong_count
        win_rate = (correct_count / verified_count * 100) if verified_count > 0 else 0
        
        # 平均收益
        profits = [r['profit_pct'] for r in rows if r['profit_pct'] is not None and r['profit_pct'] != 0]
        avg_profit = sum(profits) / len(profits) if profits else 0
        
        # 最大盈亏
        max_profit = max(profits) if profits else 0
        max_loss = min(profits) if profits else 0
        
        return {
            'total_signals': total,
            'buy_signals': buy_count,
            'sell_signals': sell_count,
            'correct_signals': correct_count,
            'wrong_signals': wrong_count,
            'pending_signals': pending_count,
            'verified_signals': verified_count,
            'win_rate': round(win_rate, 2),
            'avg_profit': round(avg_profit, 2),
            'max_profit': round(max_profit, 2),
            'max_loss': round(max_loss, 2),
            'profit_factor': abs(max_profit / max_loss) if max_loss != 0 else 0,
        }
    
    def get_daily_performance(
        self,
        days: int = 30
    ) -> List[Dict[str, Any]]:
        """获取每日表现"""
        cursor = self._conn.cursor()
        
        start_date = datetime.now() - timedelta(days=days)
        
        cursor.execute("""
            SELECT 
                DATE(signal_time) as date,
                COUNT(*) as total,
                SUM(CASE WHEN signal_type IN ('买入', '强烈买入', 'BUY', 'STRONG_BUY') THEN 1 ELSE 0 END) as buy_count,
                SUM(CASE WHEN signal_type IN ('卖出', '强烈卖出', 'SELL', 'STRONG_SELL') THEN 1 ELSE 0 END) as sell_count,
                SUM(CASE WHEN status = 'CORRECT' OR status = '正确' THEN 1 ELSE 0 END) as correct,
                SUM(CASE WHEN status = 'WRONG' OR status = '错误' THEN 1 ELSE 0 END) as wrong,
                AVG(profit_pct) as avg_profit
            FROM signals
            WHERE signal_time >= ?
            GROUP BY DATE(signal_time)
            ORDER BY date DESC
        """, (start_date.isoformat(),))
        
        rows = cursor.fetchall()
        
        result = []
        for row in rows:
            verified = (row['correct'] or 0) + (row['wrong'] or 0)
            win_rate = (row['correct'] / verified * 100) if verified > 0 else 0
            
            result.append({
                'date': row['date'],
                'total': row['total'],
                'buy_count': row['buy_count'] or 0,
                'sell_count': row['sell_count'] or 0,
                'correct': row['correct'] or 0,
                'wrong': row['wrong'] or 0,
                'win_rate': round(win_rate, 2),
                'avg_profit': round(row['avg_profit'] or 0, 2),
            })
        
        return result
    
    def get_stock_performance(
        self,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """获取个股信号表现"""
        cursor = self._conn.cursor()
        
        cursor.execute("""
            SELECT 
                code,
                name,
                COUNT(*) as total,
                SUM(CASE WHEN status = 'CORRECT' OR status = '正确' THEN 1 ELSE 0 END) as correct,
                SUM(CASE WHEN status = 'WRONG' OR status = '错误' THEN 1 ELSE 0 END) as wrong,
                AVG(profit_pct) as avg_profit,
                MAX(profit_pct) as max_profit,
                MIN(profit_pct) as min_profit
            FROM signals
            GROUP BY code
            ORDER BY total DESC
            LIMIT ?
        """, (limit,))
        
        rows = cursor.fetchall()
        
        result = []
        for row in rows:
            verified = (row['correct'] or 0) + (row['wrong'] or 0)
            win_rate = (row['correct'] / verified * 100) if verified > 0 else 0
            
            result.append({
                'code': row['code'],
                'name': row['name'] or row['code'],
                'total': row['total'],
                'correct': row['correct'] or 0,
                'wrong': row['wrong'] or 0,
                'win_rate': round(win_rate, 2),
                'avg_profit': round(row['avg_profit'] or 0, 2),
                'max_profit': round(row['max_profit'] or 0, 2),
                'min_profit': round(row['min_profit'] or 0, 2),
            })
        
        return result
    
    def verify_pending_signals(
        self,
        verify_days: int = 5
    ) -> int:
        """
        验证待处理信号
        
        检查信号发出后 N 天的价格变化，判断信号是否正确
        
        Returns:
            验证的信号数量
        """
        try:
            from ..core.network import get_realtime_quotes_cached
        except ImportError:
            logger.warning("无法导入 network 模块，跳过信号验证")
            return 0
        
        cursor = self._conn.cursor()
        
        # 获取待验证的信号
        cutoff_time = datetime.now() - timedelta(days=verify_days)
        
        cursor.execute("""
            SELECT * FROM signals 
            WHERE status = 'PENDING' OR status = '待验证'
            AND signal_time <= ?
        """, (cutoff_time.isoformat(),))
        
        rows = cursor.fetchall()
        verified_count = 0
        
        for row in rows:
            try:
                code = row['code']
                signal_type = row['signal_type']
                signal_price = row['price']
                
                # 使用带缓存的接口获取当前价格
                df = get_realtime_quotes_cached()
                if df is None or df.empty:
                    logger.warning("无法获取实时行情数据")
                    continue
                    
                stock_row = df[df['代码'] == code]
                
                if len(stock_row) == 0:
                    continue
                
                current_price = float(stock_row['最新价'].iloc[0])
                profit_pct = (current_price - signal_price) / signal_price * 100
                
                # 判断信号是否正确
                is_buy = signal_type in ['买入', '强烈买入', 'BUY', 'STRONG_BUY']
                is_correct = (is_buy and profit_pct > 0) or (not is_buy and profit_pct < 0)
                
                status = SignalStatus.CORRECT if is_correct else SignalStatus.WRONG
                
                self.update_signal_status(
                    signal_id=row['id'],
                    status=status,
                    verify_price=current_price,
                    profit_pct=profit_pct
                )
                
                verified_count += 1
                
            except Exception as e:
                logger.error(f"验证信号 {row['id']} 失败: {e}")
        
        logger.info(f"验证了 {verified_count} 个信号")
        return verified_count
    
    def delete_old_signals(self, days: int = 90) -> int:
        """删除旧信号"""
        cursor = self._conn.cursor()
        
        cutoff_time = datetime.now() - timedelta(days=days)
        
        cursor.execute("""
            DELETE FROM signals WHERE signal_time < ?
        """, (cutoff_time.isoformat(),))
        
        deleted = cursor.rowcount
        self._conn.commit()
        
        logger.info(f"删除了 {deleted} 条旧信号记录")
        return deleted
    
    def export_to_csv(self, filepath: str, **query_kwargs) -> int:
        """导出信号到 CSV"""
        import csv
        
        signals = self.get_signals(**query_kwargs, limit=10000)
        
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            # 写入表头
            writer.writerow([
                'ID', '代码', '名称', '信号类型', '信号时间', '价格',
                '置信度', '状态', '验证价格', '盈亏%', '推荐理由'
            ])
            
            # 写入数据
            for s in signals:
                writer.writerow([
                    s.id, s.code, s.name, s.signal_type,
                    s.signal_time.strftime('%Y-%m-%d %H:%M:%S') if s.signal_time else '',
                    s.price, s.confidence, s.status,
                    s.verify_price, s.profit_pct, s.reasons
                ])
        
        logger.info(f"导出 {len(signals)} 条信号到 {filepath}")
        return len(signals)
    
    def close(self):
        """关闭数据库连接"""
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()
            self._local.conn = None


# ============ 全局实例 ============

_signal_db: Optional[SignalHistoryDB] = None


def get_signal_db() -> SignalHistoryDB:
    """获取全局信号数据库实例"""
    global _signal_db
    if _signal_db is None:
        _signal_db = SignalHistoryDB()
    return _signal_db


def record_signal(
    code: str,
    name: str,
    signal_type: str,
    price: float,
    confidence: float = 0.0,
    reasons: List[str] = None,
    risks: List[str] = None,
    source: str = "RealtimeAdvisor"
) -> int:
    """
    记录信号 (便捷函数)
    
    Returns:
        信号ID
    """
    db = get_signal_db()
    
    signal = SignalRecord(
        code=code,
        name=name,
        signal_type=signal_type,
        signal_time=datetime.now(),
        price=price,
        confidence=confidence,
        reasons=json.dumps(reasons or [], ensure_ascii=False),
        risks=json.dumps(risks or [], ensure_ascii=False),
        source=source,
    )
    
    return db.add_signal(signal)
