#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
配置管理模块

管理 Auto-WriteBook 的所有配置参数
"""

import configparser
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


@dataclass
class NotebookLMConfig:
    """NotebookLM 配置"""
    auth_storage_path: Path
    request_timeout: int = 120
    retry_count: int = 3
    retry_interval: int = 5


@dataclass
class NotebookChatConfig:
    """笔记本对话配置"""
    role_setting: str = "专注于全面、深度研究中国EPC工程总承包的分析师"
    response_length: str = "较长"  # 标准/较长/简短


@dataclass
class FileProcessingConfig:
    """文件处理配置"""
    supported_extensions: List[str] = field(default_factory=lambda: [".pdf", ".md", ".docx", ".txt", ".csv"])
    monitor_interval_minutes: int = 10
    max_file_size_mb: int = 50


@dataclass
class ContentGenerationConfig:
    """内容生成配置"""
    outline_wait_seconds: int = 120
    chapter_interval_seconds: int = 120
    merge_monitor_interval_minutes: int = 30
    min_chapter_words: int = 3000
    chapter_generation_timeout: int = 600


@dataclass
class DeepResearchConfig:
    """Deep Research 配置"""
    enabled: bool = True
    gap_keywords: List[str] = field(default_factory=lambda: [
        "信息不足", "资料缺失", "需要补充", "有待进一步", "缺乏数据"
    ])
    import_references: bool = False  # 是否导入引用的来源（默认不导入）
    max_sources_total: int = 300  # 来源文件总数限制


@dataclass
class SyncConfig:
    """同步配置"""
    enabled: bool = True  # 是否启用同步
    direction: str = "bidirectional"  # 同步方向: local_to_remote/remote_to_local/bidirectional
    delete_orphaned: bool = True  # 是否删除孤立的文件（远程有但本地没有的）


@dataclass
class GenerationModeConfig:
    """生成模式配置"""
    mode: str = "user_defined"  # user_defined/auto_topic


@dataclass
class NotificationConfig:
    """通知配置"""
    wechat_webhook: str = ""
    smtp_server: str = "smtp.qq.com"
    smtp_port: int = 465
    sender_email: str = ""
    email_password: str = ""
    recipient_email: str = ""


@dataclass
class BookFormatConfig:
    """专著格式配置"""
    recommendation_signature: str = "总包之声创始人 黄细丁"
    min_level1_count: int = 15
    min_level2_count: int = 5
    target_total_words: int = 150000  # 15万字


@dataclass
class IterationConfig:
    """迭代优化配置"""
    max_iterations: int = 50
    no_improvement_stop: int = 3


@dataclass
class McKinseyConfig:
    """麦肯锡级咨询报告配置"""
    enabled: bool = True  # 是否启用麦肯锡级模板
    data_validation_strict: bool = True  # 严格数据验证
    max_vague_ratio: float = 0.05  # 观点空洞率上限
    min_official_source_ratio: float = 0.70  # 官方来源最低占比
    max_stat_error: float = 0.03  # 统计误差上限
    min_cross_validation_sources: int = 3  # 交叉验证最低来源数


class Config:
    """配置管理类"""

    def __init__(self, config_path: str = None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config.ini')

        self.config_path = Path(config_path)
        self.parser = configparser.ConfigParser()

        if self.config_path.exists():
            self.parser.read(config_path, encoding='utf-8')
        else:
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        # 解析各模块配置
        self._parse_base_config()
        self._parse_notebooklm_config()
        self._parse_chat_config()
        self._parse_file_config()
        self._parse_content_config()
        self._parse_research_config()
        self._parse_sync_config()
        self._parse_generation_mode_config()
        self._parse_notification_config()
        self._parse_book_format_config()
        self._parse_iteration_config()
        self._parse_mckinsey_config()

    def _parse_base_config(self):
        """解析基础配置"""
        self.project_dir = Path(self._get('基础设置', '项目目录', 'e:/Auto-WriteBook'))
        self.book_plan_dir = Path(self._get('基础设置', '资料目录', 'e:/Auto-WriteBook/BookPlan'))
        self.output_dir = Path(self._get('基础设置', '输出目录', 'e:/Auto-WriteBook/Downloads'))
        self.log_dir = Path(self._get('基础设置', '日志目录', 'e:/Auto-WriteBook/logs'))
        self.template_file = Path(self._get('基础设置', '提示词模板', 'e:/Auto-WriteBook/提示词模板.ini'))

        # 确保目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)

    def _parse_notebooklm_config(self):
        """解析 NotebookLM 配置"""
        self.notebooklm = NotebookLMConfig(
            auth_storage_path=Path(self._get('NotebookLM', '认证存储路径', 'e:/Auto-WriteBook/.auth/storage_state.json')),
            request_timeout=self._getint('NotebookLM', '请求超时', 120),
            retry_count=self._getint('NotebookLM', '重试次数', 3),
            retry_interval=self._getint('NotebookLM', '重试间隔', 5),
        )
        self.notebooklm.auth_storage_path.parent.mkdir(parents=True, exist_ok=True)

    def _parse_chat_config(self):
        """解析对话配置"""
        response_length_map = {"标准": "DEFAULT", "较长": "LONGER", "简短": "SHORTER"}
        length_str = self._get('笔记本配置', '回答长度', '较长')

        self.chat = NotebookChatConfig(
            role_setting=self._get('笔记本配置', '对话角色设置', '专注于全面、深度研究中国EPC工程总承包的分析师'),
            response_length=response_length_map.get(length_str, "LONGER"),
        )

    def _parse_file_config(self):
        """解析文件处理配置"""
        extensions_str = self._get('文件处理', '支持扩展名', '.pdf,.md,.docx,.txt,.csv')

        self.file = FileProcessingConfig(
            supported_extensions=[x.strip() for x in extensions_str.split(',') if x.strip()],
            monitor_interval_minutes=self._getint('文件处理', '监控间隔', 10),
            max_file_size_mb=self._getint('文件处理', '最大文件大小', 50),
        )

    def _parse_content_config(self):
        """解析内容生成配置"""
        self.content = ContentGenerationConfig(
            outline_wait_seconds=self._getint('内容生成', '目录框架等待', 120),
            chapter_interval_seconds=self._getint('内容生成', '章节生成间隔', 120),
            merge_monitor_interval_minutes=self._getint('内容生成', '合并监控间隔', 30),
            min_chapter_words=self._getint('内容生成', '最小章节字数', 3000),
            chapter_generation_timeout=self._getint('内容生成', '章节生成超时', 600),
        )

    def _parse_research_config(self):
        """解析 Deep Research 配置"""
        keywords_str = self._get('DeepResearch', '缺口关键词', '信息不足,资料缺失,需要补充,有待进一步,缺乏数据')

        self.research = DeepResearchConfig(
            enabled=self._getboolean('DeepResearch', '启用', True),
            gap_keywords=[x.strip() for x in keywords_str.split(',') if x.strip()],
            import_references=self._getboolean('DeepResearch', '导入引用来源', False),
            max_sources_total=self._getint('DeepResearch', '来源总数限制', 300),
        )

    def _parse_sync_config(self):
        """解析同步配置"""
        self.sync = SyncConfig(
            enabled=self._getboolean('同步设置', '启用同步', True),
            direction=self._get('同步设置', '同步方向', 'bidirectional'),
            delete_orphaned=self._getboolean('同步设置', '删除孤立文件', True),
        )

    def _parse_generation_mode_config(self):
        """解析生成模式配置"""
        self.generation_mode = GenerationModeConfig(
            mode=self._get('生成模式', '模式', 'user_defined'),  # user_defined/auto_topic
        )

    def _parse_notification_config(self):
        """解析通知配置"""
        self.notification = NotificationConfig(
            wechat_webhook=self._get('通知设置', '企业微信Webhook', ''),
            smtp_server=self._get('通知设置', '邮箱服务器', 'smtp.qq.com'),
            smtp_port=self._getint('通知设置', '邮箱端口', 465),
            sender_email=self._get('通知设置', '发件邮箱', ''),
            email_password=self._get('通知设置', '邮箱授权码', ''),
            recipient_email=self._get('通知设置', '收件邮箱', ''),
        )

    def _parse_book_format_config(self):
        """解析专著格式配置"""
        self.book_format = BookFormatConfig(
            recommendation_signature=self._get('专著格式', '推荐序落款', '总包之声创始人 黄细丁'),
            min_level1_count=self._getint('专著格式', '一级目录最小数量', 15),
            min_level2_count=self._getint('专著格式', '二级目录最小数量', 5),
            target_total_words=self._getint('专著格式', '目标总字数', 15) * 10000,
        )

    def _parse_iteration_config(self):
        """解析迭代优化配置"""
        self.iteration = IterationConfig(
            max_iterations=self._getint('迭代优化', '最大迭代次数', 50),
            no_improvement_stop=self._getint('迭代优化', '无改进终止次数', 3),
        )

    def _parse_mckinsey_config(self):
        """解析麦肯锡级配置"""
        self.mckinsey = McKinseyConfig(
            enabled=self._getboolean('麦肯锡级设置', '启用', True),
            data_validation_strict=self._getboolean('麦肯锡级设置', '严格数据验证', True),
            max_vague_ratio=self._getfloat('麦肯锡级设置', '观点空洞率上限', 0.05),
            min_official_source_ratio=self._getfloat('麦肯锡级设置', '官方来源最低占比', 0.70),
            max_stat_error=self._getfloat('麦肯锡级设置', '统计误差上限', 0.03),
            min_cross_validation_sources=self._getint('麦肯锡级设置', '交叉验证最低来源数', 3),
        )

        # 设置麦肯锡级模板文件路径
        self.mckinsey_template_file = self.project_dir / "提示词模板_麦肯锡级.ini"

    def _get(self, section: str, key: str, default: str = "") -> str:
        return self.parser.get(section, key, fallback=default)

    def _getint(self, section: str, key: str, default: int = 0) -> int:
        return self.parser.getint(section, key, fallback=default)

    def _getboolean(self, section: str, key: str, default: bool = False) -> bool:
        return self.parser.getboolean(section, key, fallback=default)

    def _getfloat(self, section: str, key: str, default: float = 0.0) -> float:
        return self.parser.getfloat(section, key, fallback=default)

    def load_templates(self) -> dict:
        """加载提示词模板

        使用自定义解析来处理多行模板内容
        """
        templates = {'outline': '', 'chapter': ''}

        if not self.template_file.exists():
            return templates

        try:
            # 读取文件内容
            with open(self.template_file, 'r', encoding='utf-8') as f:
                content = f.read()

            # 手动解析多行值
            current_key = None
            current_value = []
            in_value = False

            for line in content.split('\n'):
                # 检测键值对开始
                if '=' in line and not in_value:
                    if current_key and current_value:
                        # 保存上一个值
                        value = '\n'.join(current_value).strip()
                        # 移除开头和结尾的引号
                        if value.startswith('"') and value.endswith('"'):
                            value = value[1:-1]
                        templates[current_key] = value

                    # 开始新的键值对
                    key, val = line.split('=', 1)
                    current_key = key.strip()
                    val = val.strip()
                    if val.startswith('"'):
                        in_value = True
                        current_value = [val[1:]]  # 移除开头的引号
                    else:
                        current_value = [val]
                elif in_value:
                    current_value.append(line)
                    # 检测值结束（行尾有引号）
                    if line.rstrip().endswith('"'):
                        in_value = False

            # 保存最后一个值
            if current_key and current_value:
                value = '\n'.join(current_value).strip()
                if value.endswith('"'):
                    value = value[:-1]
                templates[current_key] = value

            # 映射到标准键名
            result = {
                'outline': templates.get('生成专著目录框架的提示词', ''),
                'chapter': templates.get('章节内容撰写提示词', '')
            }

            return result

        except Exception as e:
            print(f"加载提示词模板失败: {e}")
            return templates
