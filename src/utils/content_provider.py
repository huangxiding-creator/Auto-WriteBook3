"""内容处理工具模块

包含敏感词过滤、内容验证等功能
"""

import re
from typing import List, Set, Dict, Tuple, Optional


# 敏感词列表
SENSITIVE_WORDS = [
    "竞争对手", "情报", "专家访谈", "调研", "国务院",
    "预计字数", "待补充", "待验证", "TBD", "TODO", "FIXME",
    "注:", "我认为", "我们建议", "可能", "也许", "大概",
    "加强", "进一步", "持续", "优化",
]


def filter_sensitive_words(text: str) -> str:
    """过滤敏感词

    Args:
        text: 输入文本

    Returns:
        处理后的文本
    """
    if not text:
        return text

    # 替换敏感词
    for word in SENSITIVE_WORDS:
        # 使用更精确的模式匹配
        if word == "竞争对手":
            pattern = r'竞品|对.*?(?:分析|格局|态势)'
            text = re.sub(pattern, '[合规表述]', text)
        elif word == "情报":
            pattern = r'情报(?!工作|收集|获取|分析)'
            text = re.sub(pattern, '[合规表述]', text)
        elif word == "专家访谈":
            pattern = r'专家(?!访谈|交流|对话)'
            text = re.sub(pattern, '[合规表述]', text)
        elif word == "调研":
            pattern = r'调研(?!报告|研究|考察|调查)'
            text = re.sub(pattern, '[合规表述]', text)
        elif word == "国务院":
            pattern = r'(国务院|国家发改委|住建部|交通部|水利部|能源局|生态环境部|应急管理部|工业和信息化部|商务部|财政部|人力资源社会保障部|自然资源部|农业农村部|文化和旅游部|国家卫生健康委员会|教育部|科学技术部|公安部|民政部|司法部|最高法|最高检|最高人民法院|最高人民检察院)'
            text = re.sub(pattern, '[合规表述]', text)
        else:
            # 直接替换
            text = text.replace(word, '[合规表述]')

    return text


def remove_ai_phrases(text: str) -> str:
    """移除AI常见短语

    Args:
        text: 输入文本

    Returns:
        处理后的文本
    """
    if not text:
        return text

    # AI特征短语
    ai_patterns = [
        r'作为一位[^，。]+[，。]',
        r'深入探讨了[^，。]+[，。]',
        r'研究表明[^，。]+[，。]',
        r'以下是一些关键发现',
        r'本报告将[^，。]+[，。]',
        r'总结如下[^，。]*[，。]',
        r'综上所述[^，。]*[，。]',
        r'从以上分析[^，。]+[，。]',
        r'得出结论[^，。]*[，。]',
        r'基于上述[^，。]+[，。]',
        r'我们建议[^，。]+[，。]',
        r'建议[^，。]+推荐',
        r'值得指出的是',
        r'值得注意的是[^，。]*[，。]',
        r'需要强调[^，。]*[，。]',
        r'我们必须指出[^，。]*[，。]',
        r'需要说明的是',
    ]

    for pattern in ai_patterns:
        text = re.sub(pattern, '', text)

    return text


def validate_data_source(text: str) -> dict:
    """验证数据来源标注

    Args:
        text: 输入文本

    Returns:
        dict: {
            'valid': bool,
            'issues': List[str],
            'official_ratio': float
        }
    """
    issues = []
    sources = []
    official_count = 0

    # 检查来源标注
    source_patterns = [
        r'\[来源[：：]([^\]]+)\]',
        r'\[数据来源[：：]([^\]]+)\]',
        r'\[参考[：：]([^\]]+)\]',
        r'\[引自[：：]([^\]]+)\]',
        r'\[依据[：：]([^\]]+)\]',
        r'\[官方发布[：：]([^\]]+)\]',
        r'\[统计局[：：]([^\]]+)\]',
        r'\[行业协会[：：]([^\]]+)\]',
        r'\[政府报告[：：]([^\]]+)\]',
    ]

    for pattern in source_patterns:
        matches = re.findall(pattern, text)
        if matches:
            sources.extend(matches)

    total_sources = len(sources)

    if not sources:
        return {
            'valid': True,
            'issues': ['未找到数据来源标注'],
            'official_ratio': 0.0
        }

    # 计算官方来源占比
    official_keywords = [
        '官方', '统计局', '政府', '部委', 'ministry',
        'department', 'bureau', 'institute', '协会', '委员会',
        '中心', 'agency', 'authority', 'org', '集团', '公司', '企业'
    ]

    for source in sources:
        source_lower = str(source).lower()
        for keyword in official_keywords:
            if keyword in source_lower:
                official_count += 1
                break

    official_ratio = official_count / total_sources if total_sources > 0 else 0

    return {
        'valid': official_ratio >= 0.7,
        'issues': issues,
        'official_ratio': official_ratio
    }


def validate_vague_content(text: str) -> List[str]:
    """检查空洞内容

    Args:
        text: 输入文本

    Returns:
        问题列表
    """
    issues = []

    # 检查空洞表述
    vague_patterns = [
        r'需要进一步研究',
        r'有待进一步探讨',
        r'还需深入研究',
        r'值得进一步关注',
        r'应当引起重视',
        r'需要特别关注',
        r'建议加强',
        r'应该加强',
        r'需要加强',
        r'要持续优化',
        r'不断完善',
        r'持续改进',
        r'有待完善',
        r'待完善',
        r'需要补充',
        r'待补充',
        r'尚需补充',
        r'有待补充',
        r'数据待更新',
        r'待更新',
        r'需要验证',
        r'待验证',
        r'预计在',
        r'预计将于',
        r'计划在',
        r'计划于',
        r'未来将',
    ]

    for pattern in vague_patterns:
        match = re.search(pattern, text)
        if match:
            issues.append(f"发现空洞表述: '{match.group()}'")

    return issues


def enhance_content_quality(text: str) -> Tuple[str, List[str]]:
    """增强内容质量（应用所有验证）

    Args:
        text: 输入文本

    Returns:
        处理后的文本和问题列表
    """
    if not text:
        return text, []

    issues = []

    # 过滤敏感词
    text = filter_sensitive_words(text)

    # 移除AI短语
    text = remove_ai_phrases(text)

    # 验证数据来源
    source_validation = validate_data_source(text)
    if not source_validation['valid']:
        issues.append(f"数据来源验证问题: {source_validation['issues']}")

    # 检查空洞内容
    vague_issues = validate_vague_content(text)
    if vague_issues:
        issues.extend(vague_issues)

    return text, issues
