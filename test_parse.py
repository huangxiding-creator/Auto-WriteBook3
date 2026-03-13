#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test script for parse_outline function."""

import sys
sys.path.insert(0, 'src')

from notebook_client import parse_outline

# Test outline with various formats
test_outline = """第1章 测试章节标题
  1.1 第一节标题 [目标字数: 3000字]
  - 1.2 第二节标题 [目标字数: 4000字]
  • 1.3 第三节标题 [目标字数: 5000字]

第2章 第二章标题
  2.1 第2章第1节 [目标字数: 3000字]
  2.2 第2章第2节
"""

result = parse_outline(test_outline, "测试专著")
print(f"Parsed {len(result)} chapters:")
for ch in result:
    print(f"  {ch['level1_index']}.{ch['level2_index']} {ch['level2_title']} - {ch['target_words']}字")
