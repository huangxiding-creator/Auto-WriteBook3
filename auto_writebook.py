#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Auto-WriteBook 专著初稿自动写作工具

主入口脚本 - 简单调用方式
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.orchestrator import main

if __name__ == '__main__':
    main()
