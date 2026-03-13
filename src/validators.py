#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
内容验证与过滤工具

提供麦肯锡级内容质量验证功能
"""

import re
from typing import List, Tuple, Optional


class ContentValidator:
    """内容验证器 - 麦肯锡级质量标准"""

    # 敏感词列表
    SENSITIVE_WORDS = [
        "竞争对手", "情报", "专家访谈", "调研", "国务院",
        "预计字数", "待补充", "待验证", "TBD", "TODO",
        "进一步研究", "有待进一步", "需要补充",
        "暂无数据", "数据缺失", "信息不足",
        "我们建议", "我认为", "我们觉得",
        "可能", "也许", "大概", "应该", "建议",
        "加强", "进一步", "持续优化", "持续推进",
        "不断完善", "不断提高", "进一步增强"
    ]

    # AI味词汇
    AI_STYLE_WORDS = [
        "综上所述", "总而言之", "综上所述可知",
        "众所周知", "不难看出", "显而易见",
        "毫无疑问", "不可否认", "值得注意的是",
        "换句话说", "换言之", "从这个角度来看",
        "可以看出", "这表明", "由此可见", "由此可得",
        "因此", "首先", "其次", "最后", "总之",
        "综上", "归纳起来"
    ]

    # 必须包含数据来源的关键词
    SOURCE_INDICATORS = [
        "来源", "数据来源", "引自", "根据", "统计",
        "报告", "研究", "分析", "官方发布"
    ]

    @classmethod
    def filter_sensitive_words(cls, text: str) -> Tuple[bool, str, List[str]]:
        """过滤敏感词

        Args:
            text: 原始文本

        Returns:
            (是否发现敏感词, 过滤后文本, 发现的敏感词列表)
        """
        found_words = []
        cleaned_text = text

        for word in cls.SENSITIVE_WORDS:
            pattern = re.compile(re.escape(word), re.IGNORECASE)
            if pattern.search(cleaned_text):
                found_words.append(word)

        return len(found_words) > 0, cleaned_text, found_words

    @classmethod
    def filter_ai_style(cls, text: str) -> Tuple[bool, str, List[str]]:
        """过滤AI风格词汇

        Args:
            text: 原始文本

        Returns:
            (是否发现AI词汇, 过滤后文本, 发现的AI词汇列表)
        """
        found_words = []
        cleaned_text = text

        for word in cls.AI_STYLE_WORDS:
            patterns = [
                re.compile(f"^{word}", re.IGNORECASE),
                re.compile(f"{word}[，。；]", re.IGNORECASE),
                re.compile(f"。*{word}.*", re.IGNORECASE)
            ]
            for pattern in patterns:
                if pattern.search(cleaned_text):
                    if word not in found_words:
                        found_words.append(word)

        return len(found_words) > 0, cleaned_text, found_words

    @classmethod
    def check_data_source_quality(cls, text: str,
                                   min_official_ratio: float = 0.70,
                                   max_stat_error: float = 0.03,
                                   min_sources: int = 3) -> dict:
        """检查数据来源质量

        Args:
            text: 文本内容
            min_official_ratio: 官方来源最低占比
            max_stat_error: 统计误差上限
            min_sources: 交叉验证最低来源数

        Returns:
            {
                'valid': True/False,
                'issues': [问题列表],
                'stats': {
                    'official_sources': int,
                    'total_sources': int,
                    'official_ratio': float,
                    'has_stat_error': bool
                }
            }
        """
        result = {
            'valid': True,
            'issues': [],
            'stats': {
                'official_sources': 0,
                'total_sources': 0,
                'official_ratio': 0.0,
                'has_stat_error': False
            }
        }

        # 提取数据来源
        source_pattern = re.compile(
            r'\[来源[：:：]([^\]]+)\]|'
            r'\[数据来源[：:：]([^\]]+)\]|'
            r'\[引自[：:：]([^\]]+)\]|'
            r'\[根据[：:：]([^\]]+)\]|'
            r'\[统计[：:：]([^\]]+)\]|'
            r'来源[：：]([^\]]+)'
        )
        sources = source_pattern.findall(text)
        total_sources = len(sources)

        if total_sources == 0:
            return result

        # 分类来源
        official_keywords = ['官方', '统计局', '政府', '部委', '局', '公司', '协会', '委员会', '中心', '机构']
        official_sources = 0
        for source in sources:
            for keyword in official_keywords:
                if keyword in str(source):
                    official_sources += 1
                    break

        result['stats']['total_sources'] = total_sources
        result['stats']['official_sources'] = official_sources
        result['stats']['official_ratio'] = official_sources / total_sources if total_sources > 0 else 0

        # 检查官方来源占比
        if result['stats']['official_ratio'] < min_official_ratio:
            official_ratio_pct = f"{result['stats']['official_ratio']:.1%}"
            min_ratio_pct = f"{min_official_ratio:.0%}"
            result['issues'].append(f"官方来源占比不足: {official_ratio_pct} < {min_ratio_pct}")

        # 检查交叉验证
        if total_sources < min_sources:
            result['issues'].append(f"交叉验证来源不足: 需要{min_sources}个来源，当前仅有{total_sources}个")

        result['valid'] = len(result['issues']) == 0

        return result

    @classmethod
    def check_vague_content_ratio(cls, text: str,
                                   max_ratio: float = 0.05) -> Tuple[bool, float, List[str]]:
        """检查空洞观点比例

        Args:
            text: 文本内容
            max_ratio: 空洞观点允许上限

        Returns:
            (是否通过, 空洞比例, 空洞观点列表)
        """
        vague_patterns = [
            r'需要.*?研究',
            r'有待.*?进一步',
            r'建议.*?加强',
            r'可能.*?存在',
            r'应该.*?考虑',
            r'可以.*?通过',
            r'将.*?进行',
            r'能够.*?实现',
        ]

        vague_matches = []
        for pattern in vague_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            vague_matches.extend(matches)

        vague_count = len(vague_matches)

        # 计算总段落数
        paragraphs = re.split(r'\n\s+', text)
        total_paragraphs = len(paragraphs)

        if total_paragraphs == 0:
            return True, 0.0, []

        vague_ratio = vague_count / total_paragraphs if total_paragraphs > 0 else 0

        return vague_ratio <= max_ratio, vague_ratio, vague_matches

    @classmethod
    def validate_content_structure(cls, text: str,
                                   min_words: int = 3000) -> dict:
        """验证内容结构

        Args:
            text: 文本内容
            min_words: 最小字数

        Returns:
            {
                'valid': True/False,
                'word_count': int,
                'has_structure': bool,
                'issues': [问题列表]
            }
        """
        result = {
            'valid': True,
            'word_count': len(text),
            'has_structure': False,
            'issues': []
        }

        # 检查字数
        if result['word_count'] < min_words:
            result['issues'].append(f"内容过短: {result['word_count']} < {min_words}")
            result['valid'] = False
            return result

        # 检查结构
        structure_indicators = [
            '# ',  # 标题
            '## ',  # 二级标题
            '### ',  # 三级标题
            '|',  # 表格
            '-',  # 列表项
            '**',  # 加粗
        ]

        for indicator in structure_indicators:
            if indicator in text:
                result['has_structure'] = True
                break

        if not result['has_structure']:
            result['issues'].append("内容缺少结构化格式")

        return result

    @classmethod
    def check_table_quality(cls, text: str) -> Tuple[bool, int, List[str]]:
        """检查表格质量

        Args:
            text: 文本内容

        Returns:
            (是否有表格, 表格数量, 表格问题列表)
        """
        table_pattern = re.compile(r'\|.*?\|.*?\|', re.DOTALL)
        tables = table_pattern.findall(text)

        issues = []
        for i, table in enumerate(tables):
            # 检查表格是否有表头
            if '|' not in table:
                issues.append(f"表格缺少表头: {i+1}")
            # 检查表格是否有足够行
            rows = table.split('|')
            if len(rows) < 3:
                issues.append(f"表格行数不足: {i+1}")

        return len(tables) > 0, len(tables), issues

    @classmethod
    def full_validation(cls, text: str,
                        min_words: int = 3000,
                        min_official_ratio: float = 0.70,
                        max_stat_error: float = 0.03,
                        min_sources: int = 3,
                        max_vague_ratio: float = 0.05) -> dict:
        """执行完整验证

        Args:
            text: 文本内容
            min_words: 最小字数
            min_official_ratio: 官方来源最低占比
            max_stat_error: 统计误差上限
            min_sources: 交叉验证最低来源数
            max_vague_ratio: 空洞观点允许上限

        Returns:
            {
                'valid': True/False,
                'score': float,
                'issues': [所有问题],
                'details': {
                    'word_count': int,
                    'has_sensitive_words': bool,
                    'has_ai_style': bool,
                    'data_quality': dict,
                    'structure': dict,
                    'tables': dict,
                    'vague_ratio': float
                }
            }
        """
        result = {
            'valid': True,
            'score': 100.0,
            'issues': [],
            'details': {
                'word_count': 0,
                'has_sensitive_words': False,
                'has_ai_style': False,
                'data_quality': {},
                'structure': {},
                'tables': {},
                'vague_ratio': 0.0
            }
        }
        issues = []

        # 1. 检查敏感词
        has_sensitive, _, sensitive_words = cls.filter_sensitive_words(text)
        if has_sensitive:
            issues.append(f"包含敏感词: {', '.join(sensitive_words)}")
            result['details']['has_sensitive_words'] = True

        # 2. 检查AI风格
        has_ai_style, _, ai_words = cls.filter_ai_style(text)
        if has_ai_style:
            issues.append(f"包含AI风格词汇: {', '.join(ai_words)}")
            result['details']['has_ai_style'] = True

        # 3. 检查数据质量
        data_result = cls.check_data_source_quality(
            text, min_official_ratio, max_stat_error, min_sources
        )
        result['details']['data_quality'] = data_result['stats']
        if not data_result['valid']:
            issues.extend(data_result['issues'])

        # 4. 检查内容结构
        structure_result = cls.validate_content_structure(text, min_words)
        result['details']['structure'] = structure_result
        if not structure_result['valid']:
            issues.extend(structure_result['issues'])

        # 5. 检查表格
        has_tables, table_count, table_issues = cls.check_table_quality(text)
        result['details']['tables'] = {
            'count': table_count,
            'issues': table_issues
        }
        if has_tables and table_issues:
            issues.extend(table_issues)

        # 6. 检查空洞观点
        vague_passed, vague_ratio, vague_list = cls.check_vague_content_ratio(text, max_vague_ratio)
        result['details']['vague_ratio'] = vague_ratio
        if not vague_passed:
            vague_pct = f"{vague_ratio:.1%}"
            issues.append(f"空洞观点比例过高: {vague_pct}")

        # 计算总分
        if issues:
            result['valid'] = False
            result['score'] = max(0, 100 - len(issues) * 10)
            result['issues'] = issues
        else:
            result['valid'] = True
            result['score'] = 100.0
            result['details']['word_count'] = len(text)

        return result


def validate_chapter_title(title: str) -> Tuple[bool, List[str]]:
    """验证章节标题是否符合麦肯锡标准

    Args:
        title: 章节标题

    Returns:
        (是否有效, 问题列表)
    """
    # 检查是否是洞察性标题
    insight_indicators = [
        "逻辑", "机制", "路径", "模式", "策略",
        "效应", "影响", "因素", "约束",
        "核心", "关键", "实质", "根本"
    ]

    # 检查是否包含描述性词汇（应该避免）
    descriptive_words = [
        "分析", "研究", "探讨", "介绍", "说明",
        "概述", "总结", "回顾"
    ]

    issues = []

    # 检查是否太短
    if len(title) < 10:
        issues.append("标题过短，缺乏洞察性")

    # 检查是否是描述性标题
    for word in descriptive_words:
        if word in title:
            issues.append(f"标题过于描述性，建议使用洞察性表达: '{word}'")

    # 检查是否包含洞察性词汇
    has_insight = any(word in title for word in insight_indicators)
    if not has_insight:
        issues.append("标题缺少洞察性关键词")

    return len(issues) == 0, issues
