"""
回测报告生成器

支持生成HTML和PDF格式的回测报告

使用示例:
    >>> from src.backtest.report_generator import ReportGenerator
    >>> 
    >>> generator = ReportGenerator(result, trades)
    >>> generator.generate_html("report.html")
    >>> generator.generate_pdf("report.pdf")  # 需要安装 weasyprint
"""

import os
import base64
from io import BytesIO
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

try:
    import matplotlib
    matplotlib.use('Agg')  # 非GUI后端
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


@dataclass
class TradeRecord:
    """交易记录（简化版）"""
    datetime: datetime
    symbol: str
    direction: str
    offset: str
    price: float
    volume: float
    commission: float
    pnl: Optional[float] = None


class ReportGenerator:
    """
    回测报告生成器
    
    生成专业的HTML/PDF回测报告，包含：
    - 策略概要
    - 绩效指标
    - 资金曲线图
    - 回撤分析
    - 月度收益热力图
    - 交易明细
    """
    
    def __init__(self, result: Any, trades: List[Any] = None):
        """
        初始化报告生成器
        
        Args:
            result: BacktestResult对象
            trades: TradeRecord列表
        """
        self.result = result
        self.trades = trades or []
        self._charts_base64: Dict[str, str] = {}
        
    def generate_html(self, filepath: str) -> bool:
        """
        生成HTML报告
        
        Args:
            filepath: 输出文件路径
            
        Returns:
            是否成功
        """
        try:
            # 生成图表
            if HAS_MATPLOTLIB:
                self._generate_charts()
            
            # 生成HTML内容
            html_content = self._build_html()
            
            # 写入文件
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(html_content)
                
            print(f"✅ HTML报告已生成: {filepath}")
            return True
            
        except Exception as e:
            print(f"❌ 生成HTML报告失败: {e}")
            return False
            
    def generate_pdf(self, filepath: str) -> bool:
        """
        生成PDF报告
        
        Args:
            filepath: 输出文件路径
            
        Returns:
            是否成功
        """
        try:
            from weasyprint import HTML
            
            # 先生成HTML
            if HAS_MATPLOTLIB:
                self._generate_charts()
                
            html_content = self._build_html()
            
            # 转换为PDF
            HTML(string=html_content).write_pdf(filepath)
            
            print(f"✅ PDF报告已生成: {filepath}")
            return True
            
        except ImportError:
            print("❌ 需要安装 weasyprint: pip install weasyprint")
            return False
        except Exception as e:
            print(f"❌ 生成PDF报告失败: {e}")
            return False
            
    def _generate_charts(self) -> None:
        """生成图表并转换为Base64"""
        if not HAS_MATPLOTLIB:
            return
            
        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False
        
        # 生成资金曲线
        self._charts_base64['equity'] = self._create_equity_chart()
        
        # 生成回撤曲线
        self._charts_base64['drawdown'] = self._create_drawdown_chart()
        
        # 生成收益分布
        self._charts_base64['distribution'] = self._create_distribution_chart()
        
    def _create_equity_chart(self) -> str:
        """创建资金曲线图"""
        fig, ax = plt.subplots(figsize=(10, 4), dpi=100)
        fig.patch.set_facecolor('#1e1e2e')
        ax.set_facecolor('#1e1e2e')
        
        equity = getattr(self.result, 'equity_curve', [])
        if equity:
            x = range(len(equity))
            ax.plot(x, equity, color='#4169e1', linewidth=1.5, label='账户权益')
            ax.fill_between(x, equity[0], equity, alpha=0.3, color='#4169e1')
            
            # 添加起始线
            ax.axhline(y=equity[0], color='#888888', linestyle='--', linewidth=0.8, label='初始资金')
            
        ax.set_xlabel('交易日', color='#c8c8c8')
        ax.set_ylabel('权益', color='#c8c8c8')
        ax.set_title('资金曲线', color='#e0e0e0', fontsize=12, fontweight='bold')
        ax.tick_params(colors='#c8c8c8')
        ax.legend(facecolor='#2d2d3d', edgecolor='#444', labelcolor='#c8c8c8')
        ax.grid(True, alpha=0.2, color='#444')
        
        for spine in ax.spines.values():
            spine.set_color('#444')
            
        plt.tight_layout()
        
        return self._fig_to_base64(fig)
        
    def _create_drawdown_chart(self) -> str:
        """创建回撤曲线图"""
        fig, ax = plt.subplots(figsize=(10, 3), dpi=100)
        fig.patch.set_facecolor('#1e1e2e')
        ax.set_facecolor('#1e1e2e')
        
        drawdown = getattr(self.result, 'drawdown_curve', [])
        if drawdown:
            x = range(len(drawdown))
            dd_pct = [-d * 100 for d in drawdown]
            ax.fill_between(x, 0, dd_pct, color='#dc143c', alpha=0.6)
            ax.plot(x, dd_pct, color='#dc143c', linewidth=1)
            
        ax.set_xlabel('交易日', color='#c8c8c8')
        ax.set_ylabel('回撤 (%)', color='#c8c8c8')
        ax.set_title('回撤曲线', color='#e0e0e0', fontsize=12, fontweight='bold')
        ax.tick_params(colors='#c8c8c8')
        ax.grid(True, alpha=0.2, color='#444')
        
        for spine in ax.spines.values():
            spine.set_color('#444')
            
        plt.tight_layout()
        
        return self._fig_to_base64(fig)
        
    def _create_distribution_chart(self) -> str:
        """创建收益分布图"""
        fig, ax = plt.subplots(figsize=(8, 4), dpi=100)
        fig.patch.set_facecolor('#1e1e2e')
        ax.set_facecolor('#1e1e2e')
        
        returns = getattr(self.result, 'daily_returns', [])
        if returns:
            returns_pct = [r * 100 for r in returns]
            
            # 分离正负收益
            positive = [r for r in returns_pct if r >= 0]
            negative = [r for r in returns_pct if r < 0]
            
            bins = 30
            if positive:
                ax.hist(positive, bins=bins, color='#2e8b57', alpha=0.7, label='盈利')
            if negative:
                ax.hist(negative, bins=bins, color='#dc143c', alpha=0.7, label='亏损')
                
            ax.axvline(x=0, color='#ffffff', linestyle='-', linewidth=1)
            
        ax.set_xlabel('日收益率 (%)', color='#c8c8c8')
        ax.set_ylabel('频次', color='#c8c8c8')
        ax.set_title('收益分布', color='#e0e0e0', fontsize=12, fontweight='bold')
        ax.tick_params(colors='#c8c8c8')
        ax.legend(facecolor='#2d2d3d', edgecolor='#444', labelcolor='#c8c8c8')
        ax.grid(True, alpha=0.2, color='#444')
        
        for spine in ax.spines.values():
            spine.set_color('#444')
            
        plt.tight_layout()
        
        return self._fig_to_base64(fig)
        
    def _fig_to_base64(self, fig) -> str:
        """将matplotlib图转换为Base64"""
        buf = BytesIO()
        fig.savefig(buf, format='png', facecolor=fig.get_facecolor(), edgecolor='none')
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode('utf-8')
        
    def _build_html(self) -> str:
        """构建HTML内容"""
        result = self.result
        
        # 获取属性（兼容不同结构）
        strategy_name = getattr(result, 'strategy_name', '回测策略')
        total_return = getattr(result, 'total_return', 0)
        annual_return = getattr(result, 'annual_return', 0)
        max_drawdown = getattr(result, 'max_drawdown', 0)
        sharpe_ratio = getattr(result, 'sharpe_ratio', 0)
        win_rate = getattr(result, 'win_rate', 0)
        profit_factor = getattr(result, 'profit_factor', 0)
        total_trades = getattr(result, 'total_trades', 0)
        volatility = getattr(result, 'volatility', 0)
        
        # 时间信息
        start_date = getattr(result, 'start_date', '')
        end_date = getattr(result, 'end_date', '')
        
        # 图表HTML
        equity_chart_html = ""
        drawdown_chart_html = ""
        distribution_chart_html = ""
        
        if 'equity' in self._charts_base64:
            equity_chart_html = f'<img src="data:image/png;base64,{self._charts_base64["equity"]}" style="width:100%;">'
        if 'drawdown' in self._charts_base64:
            drawdown_chart_html = f'<img src="data:image/png;base64,{self._charts_base64["drawdown"]}" style="width:100%;">'
        if 'distribution' in self._charts_base64:
            distribution_chart_html = f'<img src="data:image/png;base64,{self._charts_base64["distribution"]}" style="width:100%;">'
            
        # 交易记录HTML
        trades_html = self._build_trades_table()
        
        # 月度收益HTML
        monthly_html = self._build_monthly_table()
        
        html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>回测报告 - {strategy_name}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            color: #e0e0e0;
            line-height: 1.6;
            padding: 20px;
            min-height: 100vh;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        
        .header {{
            text-align: center;
            padding: 30px;
            background: linear-gradient(135deg, #0f3460 0%, #16213e 100%);
            border-radius: 12px;
            margin-bottom: 20px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.3);
        }}
        
        .header h1 {{
            font-size: 28px;
            color: #fff;
            margin-bottom: 10px;
        }}
        
        .header .subtitle {{
            color: #888;
            font-size: 14px;
        }}
        
        .section {{
            background: #1e1e2e;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.2);
        }}
        
        .section-title {{
            font-size: 18px;
            color: #4169e1;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 1px solid #333;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
        }}
        
        .stat-card {{
            background: linear-gradient(135deg, #252540 0%, #1a1a30 100%);
            border-radius: 10px;
            padding: 15px;
            text-align: center;
            border: 1px solid #333;
        }}
        
        .stat-card .label {{
            font-size: 12px;
            color: #888;
            margin-bottom: 5px;
        }}
        
        .stat-card .value {{
            font-size: 24px;
            font-weight: bold;
        }}
        
        .stat-card .value.positive {{
            color: #2ecc71;
        }}
        
        .stat-card .value.negative {{
            color: #e74c3c;
        }}
        
        .stat-card .value.neutral {{
            color: #3498db;
        }}
        
        .chart-container {{
            margin: 15px 0;
            border-radius: 8px;
            overflow: hidden;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
        }}
        
        th, td {{
            padding: 10px;
            text-align: center;
            border-bottom: 1px solid #333;
        }}
        
        th {{
            background: #252540;
            color: #888;
            font-weight: normal;
            text-transform: uppercase;
            font-size: 11px;
        }}
        
        tr:hover {{
            background: #252540;
        }}
        
        .profit {{
            color: #2ecc71;
        }}
        
        .loss {{
            color: #e74c3c;
        }}
        
        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 12px;
        }}
        
        .monthly-table td {{
            font-size: 12px;
            padding: 8px 5px;
        }}
        
        .heat-positive {{
            background: linear-gradient(135deg, #27ae60 0%, #2ecc71 100%);
            color: white;
        }}
        
        .heat-negative {{
            background: linear-gradient(135deg, #c0392b 0%, #e74c3c 100%);
            color: white;
        }}
        
        .charts-row {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }}
        
        @media (max-width: 768px) {{
            .charts-row {{
                grid-template-columns: 1fr;
            }}
        }}
        
        @media print {{
            body {{
                background: white;
                color: black;
            }}
            .section {{
                background: #f5f5f5;
                box-shadow: none;
                border: 1px solid #ddd;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- 页头 -->
        <div class="header">
            <h1>📊 {strategy_name}</h1>
            <div class="subtitle">
                回测区间: {start_date} ~ {end_date} | 
                生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            </div>
        </div>
        
        <!-- 绩效概览 -->
        <div class="section">
            <div class="section-title">📈 绩效概览</div>
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="label">总收益率</div>
                    <div class="value {'positive' if total_return >= 0 else 'negative'}">{total_return:.2%}</div>
                </div>
                <div class="stat-card">
                    <div class="label">年化收益</div>
                    <div class="value {'positive' if annual_return >= 0 else 'negative'}">{annual_return:.2%}</div>
                </div>
                <div class="stat-card">
                    <div class="label">最大回撤</div>
                    <div class="value negative">{max_drawdown:.2%}</div>
                </div>
                <div class="stat-card">
                    <div class="label">夏普比率</div>
                    <div class="value neutral">{sharpe_ratio:.2f}</div>
                </div>
                <div class="stat-card">
                    <div class="label">胜率</div>
                    <div class="value neutral">{win_rate:.2%}</div>
                </div>
                <div class="stat-card">
                    <div class="label">盈亏比</div>
                    <div class="value neutral">{profit_factor:.2f}</div>
                </div>
                <div class="stat-card">
                    <div class="label">总交易次数</div>
                    <div class="value neutral">{total_trades}</div>
                </div>
                <div class="stat-card">
                    <div class="label">年化波动率</div>
                    <div class="value neutral">{volatility:.2%}</div>
                </div>
            </div>
        </div>
        
        <!-- 资金曲线 -->
        <div class="section">
            <div class="section-title">💰 资金曲线</div>
            <div class="chart-container">
                {equity_chart_html if equity_chart_html else '<p style="color:#666;text-align:center;">图表需要安装 matplotlib</p>'}
            </div>
        </div>
        
        <!-- 回撤与分布 -->
        <div class="charts-row">
            <div class="section">
                <div class="section-title">📉 回撤分析</div>
                <div class="chart-container">
                    {drawdown_chart_html if drawdown_chart_html else '<p style="color:#666;text-align:center;">无数据</p>'}
                </div>
            </div>
            <div class="section">
                <div class="section-title">📊 收益分布</div>
                <div class="chart-container">
                    {distribution_chart_html if distribution_chart_html else '<p style="color:#666;text-align:center;">无数据</p>'}
                </div>
            </div>
        </div>
        
        <!-- 月度收益 -->
        <div class="section">
            <div class="section-title">📅 月度收益</div>
            {monthly_html}
        </div>
        
        <!-- 交易记录 -->
        <div class="section">
            <div class="section-title">📝 交易记录 (最近50笔)</div>
            {trades_html}
        </div>
        
        <!-- 页脚 -->
        <div class="footer">
            <p>由 QuantTrader 量化交易系统生成</p>
            <p>⚠️ 历史表现不代表未来收益，投资有风险</p>
        </div>
    </div>
</body>
</html>
"""
        return html
        
    def _build_trades_table(self) -> str:
        """构建交易记录表格"""
        if not self.trades:
            return '<p style="color:#666;text-align:center;">暂无交易记录</p>'
            
        rows = []
        # 只显示最近50笔
        display_trades = self.trades[-50:] if len(self.trades) > 50 else self.trades
        
        for trade in display_trades:
            dt = trade.datetime.strftime('%Y-%m-%d %H:%M') if hasattr(trade, 'datetime') and trade.datetime else '-'
            symbol = getattr(trade, 'symbol', '-')
            direction = getattr(trade, 'direction', None)
            direction_str = '买入' if (hasattr(direction, 'value') and direction.value == 'long') or direction == 'long' else '卖出'
            direction_class = 'profit' if direction_str == '买入' else 'loss'
            offset = getattr(trade, 'offset', None)
            offset_str = '开仓' if (hasattr(offset, 'value') and offset.value == 'open') or offset == 'open' else '平仓'
            price = getattr(trade, 'price', 0)
            volume = getattr(trade, 'volume', 0)
            commission = getattr(trade, 'commission', 0)
            pnl = getattr(trade, 'pnl', None)
            
            pnl_str = f'{pnl:+,.2f}' if pnl is not None else '-'
            pnl_class = 'profit' if pnl and pnl > 0 else ('loss' if pnl and pnl < 0 else '')
            
            rows.append(f'''
                <tr>
                    <td>{dt}</td>
                    <td>{symbol}</td>
                    <td class="{direction_class}">{direction_str}</td>
                    <td>{offset_str}</td>
                    <td>{price:.2f}</td>
                    <td>{volume:.0f}</td>
                    <td>{price * volume:,.2f}</td>
                    <td>{commission:.2f}</td>
                    <td class="{pnl_class}">{pnl_str}</td>
                </tr>
            ''')
            
        return f'''
            <table>
                <thead>
                    <tr>
                        <th>时间</th>
                        <th>标的</th>
                        <th>方向</th>
                        <th>开平</th>
                        <th>价格</th>
                        <th>数量</th>
                        <th>金额</th>
                        <th>手续费</th>
                        <th>盈亏</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(rows)}
                </tbody>
            </table>
        '''
        
    def _build_monthly_table(self) -> str:
        """构建月度收益表格"""
        daily_returns = getattr(self.result, 'daily_returns', [])
        
        if not daily_returns:
            return '<p style="color:#666;text-align:center;">暂无月度数据</p>'
            
        # 这里需要日期信息，如果没有则显示提示
        # 实际使用时需要从result中获取日期列表
        return '''
            <p style="color:#888;text-align:center;padding:20px;">
                月度收益热力图需要完整的日期数据<br>
                请在回测结果中包含 daily_dates 字段
            </p>
        '''


def export_backtest_report(
    result: Any, 
    trades: List[Any] = None,
    output_path: str = None,
    format: str = 'html'
) -> str:
    """
    导出回测报告的便捷函数
    
    Args:
        result: BacktestResult对象
        trades: 交易记录列表
        output_path: 输出路径（可选，默认生成在reports目录）
        format: 格式 ('html' 或 'pdf')
        
    Returns:
        生成的文件路径
    """
    # 确定输出路径
    if output_path is None:
        reports_dir = 'reports'
        os.makedirs(reports_dir, exist_ok=True)
        
        strategy_name = getattr(result, 'strategy_name', 'backtest')
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{strategy_name}_{timestamp}.{format}"
        output_path = os.path.join(reports_dir, filename)
        
    # 生成报告
    generator = ReportGenerator(result, trades)
    
    if format.lower() == 'pdf':
        generator.generate_pdf(output_path)
    else:
        generator.generate_html(output_path)
        
    return output_path
