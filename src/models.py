#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
专著项目模型

定义专著项目的数据结构
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import List, Optional


class BookGenerationMode(Enum):
    """专著生成模式"""
    USER_DEFINED = "user_defined"  # 用户命题模式：笔记本名=专著书名
    AUTO_TOPIC = "auto_topic"      # 自主选题模式：NotebookLM根据来源自动确定书名


class SyncDirection(Enum):
    """同步方向"""
    LOCAL_TO_REMOTE = "local_to_remote"  # 本地到远程
    REMOTE_TO_LOCAL = "remote_to_local"  # 远程到本地
    BIDIRECTIONAL = "bidirectional"       # 双向同步


@dataclass
class Chapter:
    """章节"""
    level1_index: int  # 一级目录序号
    level1_title: str  # 一级目录标题
    level2_index: int  # 二级目录序号
    level2_title: str  # 二级目录标题
    target_words: int  # 目标字数
    content: str = ""  # 章节内容
    generated: bool = False  # 是否已生成
    artifact_id: Optional[str] = None  # Artifact ID
    content_file: Optional[str] = None  # 内容文件路径


@dataclass
class Outline:
    """专著目录框架"""
    title: str  # 专著标题
    chapters: List[Chapter] = field(default_factory=list)
    generated: bool = False
    raw_content: str = ""  # 原始生成的目录内容


@dataclass
class SourceFile:
    """源文件信息"""
    id: Optional[str] = None  # NotebookLM 源文件 ID
    title: str = ""  # 文件名
    local_path: Optional[Path] = None  # 本地路径
    exists_remote: bool = False  # 是否存在于远程
    exists_local: bool = False  # 是否存在于本地


@dataclass
class BookProject:
    """专著项目"""
    name: str  # 专著名称
    folder_path: Path  # 资料文件夹路径
    files: List[Path] = field(default_factory=list)  # 资料文件列表

    # 生成模式
    generation_mode: BookGenerationMode = BookGenerationMode.USER_DEFINED

    # NotebookLM 相关
    notebook_id: Optional[str] = None  # 笔记本 ID
    source_ids: List[str] = field(default_factory=list)  # 源文件 ID 列表

    # 状态
    sources_uploaded: bool = False
    sources_processed: bool = False
    chat_configured: bool = False

    # 目录框架
    outline: Optional[Outline] = None

    # Deep Research
    deep_research_done: bool = False
    deep_research_sources_added: int = 0  # Deep Research 添加的来源数量

    # 章节进度
    chapters_total: int = 0
    chapters_written: int = 0

    # 最终状态
    final_merged: bool = False
    final_file: Optional[Path] = None

    # 同步状态
    last_sync_time: Optional[str] = None  # 上次同步时间
    sync_status: str = "pending"  # pending/synced/error

    # 会话健康状态
    session_healthy: bool = True
    last_successful_operation: Optional[str] = None  # 上次成功操作的时间戳
    consecutive_failures: int = 0  # 连续失败次数

    @property
    def progress_percent(self) -> float:
        """计算完成进度百分比"""
        if self.chapters_total == 0:
            return 0.0
        return (self.chapters_written / self.chapters_total) * 100

    def get_pending_chapters(self) -> List[Chapter]:
        """获取未完成的章节"""
        if not self.outline:
            return []
        return [ch for ch in self.outline.chapters if not ch.generated]


@dataclass
class Progress:
    """整体进度"""
    total_projects: int = 0
    completed_projects: int = 0
    current_step: str = ""
    current_project: str = ""

    @property
    def percent(self) -> float:
        if self.total_projects == 0:
            return 0.0
        return (self.completed_projects / self.total_projects) * 100
