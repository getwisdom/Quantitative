# -*- coding: utf-8 -*-
"""
QuantTrader GUI 启动器

启动图形界面应用程序

使用方法:
    python run_gui.py

依赖:
    pip install PyQt6 requests

Author: QuantTrader Team
Date: 2026-01-21
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_dependencies():
    """检查依赖"""
    missing = []
    
    try:
        from PyQt6.QtCore import PYQT_VERSION_STR
        print(f"[OK] PyQt6 版本: {PYQT_VERSION_STR}")
    except ImportError:
        missing.append("PyQt6")
    except Exception as e:
        print(f"[!] PyQt6 加载异常: {e}")
        missing.append("PyQt6")
    
    try:
        import requests
        print(f"[OK] requests 版本: {requests.__version__}")
    except ImportError:
        missing.append("requests")
    
    if missing:
        print("\n[!] 缺少以下依赖:")
        for dep in missing:
            print(f"    - {dep}")
        print("\n请运行以下命令安装:")
        print(f"    pip install {' '.join(missing)}")
        return False
    
    return True


def main():
    """主函数"""
    print("=" * 50)
    print("       QuantTrader GUI 启动器")
    print("=" * 50)
    print()
    
    # 检查依赖
    print("[*] 检查依赖...")
    if not check_dependencies():
        input("\n按回车键退出...")
        sys.exit(1)
    
    print("\n[*] 启动图形界面...")
    print()
    
    try:
        from src.ui.main_window import run_app
        run_app()
    except Exception as e:
        print(f"\n[!] 启动失败: {e}")
        import traceback
        traceback.print_exc()
        input("\n按回车键退出...")
        sys.exit(1)


if __name__ == "__main__":
    main()
