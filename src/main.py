"""
QuantTrader 主程序入口

启动量化交易系统
"""

import sys
import os
import logging
from pathlib import Path

# 设置编码
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def setup_logging():
    """配置日志系统"""
    log_dir = project_root / "logs"
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(
                log_dir / "quanttrader.log",
                encoding='utf-8'
            )
        ]
    )
    
    # 降低部分库的日志级别
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('matplotlib').setLevel(logging.WARNING)


def check_dependencies():
    """检查依赖"""
    required = [
        'PyQt6',
        'numpy',
        'pandas',
        'pyqtgraph',
    ]
    
    missing = []
    for pkg in required:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    
    if missing:
        print(f"缺少依赖包: {', '.join(missing)}")
        print("请运行: pip install -r requirements.txt")
        return False
    
    return True


def main():
    """主函数"""
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║   📊 QuantTrader - 量化交易系统 v1.0                      ║
    ║                                                           ║
    ║   功能特性:                                               ║
    ║   • 📈 实时行情显示与K线图表                             ║
    ║   • 📊 历史回测分析与绩效报告                            ║
    ║   • 🤖 策略自动交易执行                                  ║
    ║   • ⚠️  风险控制与仓位管理                              ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """)
    
    # 检查依赖
    if not check_dependencies():
        sys.exit(1)
    
    # 设置日志
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("启动 QuantTrader...")
    
    try:
        # 导入并启动UI
        from src.ui.main_window import run_app
        run_app()
        
    except Exception as e:
        logger.exception(f"启动失败: {e}")
        print(f"\n❌ 启动失败: {e}")
        print("请检查日志文件获取详细信息")
        sys.exit(1)


if __name__ == "__main__":
    main()
