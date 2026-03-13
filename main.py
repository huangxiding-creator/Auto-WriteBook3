#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Auto-WriteBook - 专著初稿自动写作神器

使用方式:
1. 脚本模式（默认）: python main.py
2. GUI 模式: python main.py --gui
3. 查看帮助: python main.py --help
"""

import argparse
import asyncio
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def run_script_mode():
    """脚本模式运行"""
    print("=" * 60)
    print("专著初稿自动写作神器（总包圈专用）")
    print("版本: v1.3.0")
    print("模式: 脚本模式")
    print("=" * 60)
    print()

    from src.orchestrator import AutoWriteBook

    orchestrator = AutoWriteBook()

    # 创建事件循环并运行
    loop = asyncio.get_event_loop()
    try:
        success = loop.run_until_complete(orchestrator.run())
        if success:
            print("\n[OK] 专著写作流程完成！")
        else:
            print("\n[ERROR] 专著写作流程失败")
    except KeyboardInterrupt:
        print("\n[WARN] 用户中断执行")
    except Exception as e:
        print(f"\n[ERROR] 执行出错: {e}")
        raise


def run_gui_mode():
    """GUI 模式运行"""
    from gui.main_window import launch_gui
    launch_gui()


def main():
    """主入口"""
    parser = argparse.ArgumentParser(
        description="专著初稿自动写作神器（总包圈专用）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py              # 以脚本模式运行
  python main.py --gui        # 以 GUI 模式运行
  python main.py --version    # 显示版本信息
        """
    )

    parser.add_argument(
        '--gui', '-g',
        action='store_true',
        help='以 GUI 模式运行'
    )

    parser.add_argument(
        '--version', '-v',
        action='version',
        version='专著初稿自动写作神器 v1.3.0'
    )

    args = parser.parse_args()

    if args.gui:
        run_gui_mode()
    else:
        run_script_mode()


if __name__ == "__main__":
    main()
