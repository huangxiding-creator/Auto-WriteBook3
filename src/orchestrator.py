#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Auto-WriteBook 主程序

专著初稿自动写作工具的入口和协调器
"""

import argparse
import asyncio
import logging
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from .config import Config
from .models import BookProject, Chapter, Outline
from .notebook_client import NotebookLMClient, parse_outline
from .notify import NotificationManager

console = Console()


class AutoWriteBook:
    """专著初稿自动写作主程序"""

    def __init__(self, config_path: Optional[str] = None):
        self.config = Config(config_path)
        self.notification = NotificationManager(self.config.notification)
        self.projects: List[BookProject] = []
        self.client: Optional[NotebookLMClient] = None
        self.templates = self.config.load_templates()

        # 设置日志
        self._setup_logging()

    def _setup_logging(self):
        """设置日志"""
        log_file = self.config.log_dir / f"auto_writebook_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def scan_projects(self):
        """扫描专著项目"""
        console.print(Panel("[bold blue]扫描专著项目[/bold blue]", expand=False))

        book_plan_dir = self.config.book_plan_dir
        if not book_plan_dir.exists():
            raise FileNotFoundError(f"资料目录不存在: {book_plan_dir}")

        for folder in book_plan_dir.iterdir():
            if folder.is_dir():
                files = []
                for ext in self.config.file.supported_extensions:
                    files.extend(folder.glob(f'*{ext}'))

                project = BookProject(
                    name=folder.name,
                    folder_path=folder,
                    files=files
                )
                self.projects.append(project)
                console.print(f"  [cyan]发现项目: {folder.name} ({len(files)} 个文件)[/cyan]")

        console.print(f"\n[green]共发现 {len(self.projects)} 个专著项目[/green]\n")
        return self.projects

    async def step1_login(self) -> bool:
        """Step 1: 登录认证"""
        console.print(Panel("[bold blue]Step 1: 登录认证[/bold blue]", expand=False))

        self.client = NotebookLMClient(
            auth_storage_path=self.config.notebooklm.auth_storage_path,
            request_timeout=self.config.notebooklm.request_timeout
        )

        success = await self.client.ensure_authenticated()

        if success:
            self.notification.notify_progress("Step 1", "登录成功", "认证信息已保存")
        else:
            self.notification.notify_error("登录失败")

        return success

    async def step2_create_notebooks(self):
        """Step 2: 创建笔记本（支持两种模式）"""
        console.print(Panel("[bold blue]Step 2: 创建笔记本[/bold blue]", expand=False))

        mode = self.config.generation_mode.mode
        console.print(f"  生成模式: {'自主选题' if mode == 'auto_topic' else '用户命题'}")

        async with self.client:
            for project in self.projects:
                # 如果是自主选题模式，先创建临时笔记本
                if mode == 'auto_topic':
                    # 使用临时名称先创建笔记本
                    temp_name = f"临时笔记本_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    notebook_id, is_new = await self.client.get_or_create_notebook(temp_name)
                    project.notebook_id = notebook_id
                    console.print(f"  [cyan]创建临时笔记本: {temp_name}[/cyan]")
                else:
                    # 用户命题模式：笔记本名=专著书名
                    notebook_id, is_new = await self.client.get_or_create_notebook(project.name)
                    project.notebook_id = notebook_id

                    if is_new:
                        console.print(f"  [green]已创建: {project.name}[/green]")
                    else:
                        console.print(f"  [yellow]已存在: {project.name}[/yellow]")

        self.notification.notify_progress("Step 2", "笔记本创建完成", f"共 {len(self.projects)} 个笔记本")

    async def step3_upload_sources(self):
        """Step 3: 双向同步原始资料"""
        console.print(Panel("[bold blue]Step 3: 双向同步原始资料[/bold blue]", expand=False))

        sync_enabled = self.config.sync.enabled
        delete_orphaned = self.config.sync.delete_orphaned

        async with self.client:
            for project in self.projects:
                console.print(f"\n[cyan]同步 {project.name} 的资料 ({len(project.files)} 个本地文件)...[/cyan]")

                if sync_enabled:
                    # 执行双向同步
                    added, deleted, skipped = await self.client.sync_sources(
                        notebook_id=project.notebook_id,
                        local_files=project.files,
                        delete_orphaned=delete_orphaned
                    )

                    console.print(f"  [green]同步完成: 新增 {added}, 删除 {deleted}, 跳过 {skipped}[/green]")
                else:
                    # 传统上传模式（只上传不删除）
                    existing_sources = await self.client.list_sources(project.notebook_id)
                    existing_names = {s.title for s in existing_sources}

                    uploaded_count = 0
                    for file_path in project.files:
                        if file_path.name in existing_names:
                            console.print(f"  [dim]跳过已存在: {file_path.name}[/dim]")
                            continue

                        source_id = await self.client.upload_file(project.notebook_id, file_path)
                        if source_id:
                            project.source_ids.append(source_id)
                            uploaded_count += 1
                            console.print(f"  [green]已上传: {file_path.name}[/green]")

                    console.print(f"  [green]{project.name}: 上传完成 ({uploaded_count} 个新文件)[/green]")

                project.sources_uploaded = True

                # 自主选题模式：上传后根据来源生成书名
                if self.config.generation_mode.mode == 'auto_topic':
                    auto_title = await self.client.generate_book_title(project.notebook_id)
                    if auto_title:
                        project.name = auto_title
                        console.print(f"  [green]AI确定书名: {auto_title}[/green]")

        self.notification.notify_progress("Step 3", "资料同步完成", f"共处理 {len(self.projects)} 个项目")

    async def step4_monitor_processing(self):
        """Step 4: 监控文件处理进度"""
        console.print(Panel("[bold blue]Step 4: 监控文件处理进度[/bold blue]", expand=False))

        interval = self.config.file.monitor_interval_minutes * 60

        async with self.client:
            while True:
                all_processed = True

                for project in self.projects:
                    if project.sources_processed:
                        continue

                    processed, total = await self.client.check_sources_processed(project.notebook_id)

                    if processed == total:
                        project.sources_processed = True
                        console.print(f"  [green]{project.name}: 所有文件已处理完成[/green]")
                    else:
                        all_processed = False
                        console.print(f"  [yellow]{project.name}: 处理中 ({processed}/{total})[/yellow]")

                if all_processed:
                    console.print("\n[green]所有笔记本的文件都已处理完成！[/green]")
                    break

                console.print(f"  [dim]等待 {self.config.file.monitor_interval_minutes} 分钟后再次检查...[/dim]")
                await asyncio.sleep(interval)

        self.notification.notify_progress("Step 4", "文件处理完成", "所有源文件都已处理")

    async def step5_configure_chat(self):
        """Step 5: 配置笔记本对话设置"""
        console.print(Panel("[bold blue]Step 5: 配置对话设置[/bold blue]", expand=False))

        role_prompt = self.config.chat.role_setting
        response_length = self.config.chat.response_length

        console.print(f"  角色设定: {role_prompt}")
        console.print(f"  回答长度: {response_length}")

        async with self.client:
            for project in self.projects:
                await self.client.configure_chat(
                    notebook_id=project.notebook_id,
                    role_prompt=role_prompt,
                    response_length=response_length
                )
                project.chat_configured = True
                console.print(f"  [green]已配置: {project.name}[/green]")

        self.notification.notify_progress("Step 5", "对话配置完成", f"角色: {role_prompt[:50]}...")

    async def step6_generate_outline(self):
        """Step 6: 生成专著目录框架

        注意：每次运行都会根据所有来源资料重新生成目录框架，不会跳过。
        """
        console.print(Panel("[bold blue]Step 6: 生成目录框架（每次运行重新生成）[/bold blue]", expand=False))

        wait_time = self.config.content.outline_wait_seconds
        signature = self.config.book_format.recommendation_signature

        async with self.client:
            for project in self.projects:
                console.print(f"\n[cyan]为 {project.name} 生成目录框架（基于所有来源资料）...[/cyan]")

                # 构建提示词
                prompt = self.templates.get('outline', '')
                prompt = prompt.replace('{书名}', project.name)
                prompt += f"\n\n推荐序的落款为：{signature}"

                try:
                    # 发送问题 - 每次运行都重新生成
                    answer = await self.client.ask(project.notebook_id, prompt)

                    console.print(f"  [green]目录框架已生成[/green]")

                    # 解析目录
                    chapters_data = parse_outline(answer, project.name)

                    chapters = [
                        Chapter(
                            level1_index=ch['level1_index'],
                            level1_title=ch['level1_title'],
                            level2_index=ch['level2_index'],
                            level2_title=ch['level2_title'],
                            target_words=ch['target_words'],
                        )
                        for ch in chapters_data
                    ]

                    project.outline = Outline(
                        title=project.name,
                        chapters=chapters,
                        generated=True,
                        raw_content=answer
                    )
                    project.chapters_total = len(chapters)

                    # 保存为笔记
                    note_title = f"专著目录框架 - {project.name}"
                    await self.client.create_note(
                        notebook_id=project.notebook_id,
                        title=note_title,
                        content=answer
                    )
                    console.print(f"  [green]已保存目录框架到笔记[/green]")

                    # 等待
                    console.print(f"  [dim]等待 {wait_time} 秒...[/dim]")
                    await asyncio.sleep(wait_time)

                except Exception as e:
                    console.print(f"  [red]生成失败: {e}[/red]")
                    self.logger.error(f"目录框架生成失败 {project.name}: {e}")

        self.notification.notify_progress("Step 6", "目录框架生成完成", f"共 {sum(1 for p in self.projects if p.outline and p.outline.generated)} 个项目")

    async def step7_deep_research(self):
        """Step 7: Deep Research 补全信息（增强版：遍历所有章节，导入研究报告为来源）

        功能增强：
        1. Deep Research完成后将研究报告导入为来源
        2. 遍历专著目录框架中每个章节标题，分析信息缺口
        3. 来源数量达到300时自动停止
        4. 移除上传失败的来源
        """
        console.print(Panel("[bold blue]Step 7: Deep Research 补全（增强版）[/bold blue]", expand=False))

        if not self.config.research.enabled:
            console.print("  [yellow]Deep Research 已禁用，跳过此步骤[/yellow]")
            return

        import_references = self.config.research.import_references
        max_sources = self.config.research.max_sources_total  # 默认300
        gap_keywords = self.config.research.gap_keywords
        source_import_wait_time = 60  # 等待NotebookLM处理导入的来源（秒）

        async with self.client:
            for project in self.projects:
                if not project.outline or not project.outline.generated:
                    console.print(f"  [yellow]{project.name}: 无目录框架，跳过[/yellow]")
                    continue

                # 检查当前来源数量
                current_count = await self.client.get_source_count(project.notebook_id)
                if current_count >= max_sources:
                    console.print(f"  [yellow]{project.name}: 来源已达上限 ({current_count}/{max_sources})，跳过[/yellow]")
                    project.deep_research_done = True
                    continue

                console.print(f"\n[cyan]═══════════════════════════════════════════════════════════[/cyan]")
                console.print(f"[cyan]对《{project.name}》执行 Deep Research（遍历所有章节）[/cyan]")
                console.print(f"[cyan]═══════════════════════════════════════════════════════════[/cyan]")
                console.print(f"  当前来源: {current_count}/{max_sources}")
                console.print(f"  章节数量: {len(project.outline.chapters)}")
                console.print(f"  导入引用来源: {'是' if import_references else '否（仅导入研究报告）'}")

                # 收集所有需要研究的章节问题
                chapter_queries = []
                chapters = project.outline.chapters

                # 遍历每个章节标题，生成研究问题
                console.print(f"\n  [dim]分析每个章节的信息缺口...[/dim]")
                for chapter in chapters:
                    chapter_full_title = f"第{chapter.level1_index}章 {chapter.level1_title} - {chapter.level2_index}.{chapter.level2_title}"

                    # 基于章节标题生成研究问题
                    query = f"针对专著《{project.name}》的{chapter_full_title}章节，请深入研究相关主题，收集专业数据、案例分析、行业趋势和权威观点，为撰写该章节提供充分的素材支撑。"

                    # 检查关键词是否在章节标题或上下文中
                    for keyword in gap_keywords:
                        if keyword in chapter.level2_title or keyword in chapter.level1_title:
                            query += f" 特别关注'{keyword}'相关的信息和数据。"
                            break

                    chapter_queries.append({
                        'chapter': chapter,
                        'query': query,
                        'title': chapter_full_title
                    })

                console.print(f"  [green]生成了 {len(chapter_queries)} 个章节研究问题[/green]")

                # 执行 Deep Research
                research_done = 0
                total_chapters_to_research = len(chapter_queries)

                for idx, item in enumerate(chapter_queries):
                    # 检查来源上限
                    current_count = await self.client.get_source_count(project.notebook_id)
                    if current_count >= max_sources:
                        console.print(f"\n  [yellow]⚠️ 来源已达上限 ({current_count}/{max_sources})，停止Deep Research[/yellow]")
                        break

                    chapter = item['chapter']
                    query = item['query']
                    chapter_title = item['title']

                    console.print(f"\n  [{idx+1}/{total_chapters_to_research}] 研究: {chapter_title}")
                    console.print(f"    [dim]当前来源: {current_count}/{max_sources}[/dim]")

                    try:
                        # 启动 Deep Research
                        result = await self.client.start_deep_research(
                            notebook_id=project.notebook_id,
                            query=query[:500]  # 扩展查询长度以包含更多上下文
                        )

                        if not result or not result.get("task_id"):
                            console.print(f"    [yellow]启动研究失败，跳过此章节[/yellow]")
                            continue

                        task_id = result["task_id"]
                        console.print(f"    [dim]研究任务已启动 (task_id: {task_id[:8]}...)[/dim]")

                        # 等待研究完成
                        poll_result = await self.client.poll_research(
                            notebook_id=project.notebook_id,
                            task_id=task_id,
                            timeout=300
                        )

                        if poll_result.get("status") == "completed":
                            sources = poll_result.get("sources", [])
                            summary = poll_result.get("summary", "")
                            report_content = poll_result.get("report", "") or summary

                            console.print(f"    [dim]研究发现: {len(sources)} 个引用来源[/dim]")

                            # 【需求1】将Deep Research研究报告导入为来源
                            if report_content and len(report_content.strip()) > 100:
                                console.print(f"    [cyan]导入研究报告到来源...[/cyan]")
                                source_id = await self.client.import_research_report_as_source(
                                    notebook_id=project.notebook_id,
                                    report_content=report_content,
                                    report_title=f"Deep Research - {chapter.level2_index}.{chapter.level2_title}"
                                )
                                if source_id:
                                    console.print(f"    [green]✓ 研究报告已导入为来源[/green]")
                                    current_count += 1

                                    # 等待NotebookLM处理导入的来源
                                    console.print(f"    [dim]等待NotebookLM处理来源 ({source_import_wait_time}秒)...[/dim]")
                                    await asyncio.sleep(source_import_wait_time)
                                else:
                                    console.print(f"    [yellow]研究报告导入失败[/yellow]")

                            # 将研究摘要作为笔记保存
                            if summary and summary.strip():
                                try:
                                    note_id = await self.client.import_research_summary_as_note(
                                        notebook_id=project.notebook_id,
                                        summary=summary,
                                        research_query=query
                                    )
                                    if note_id:
                                        console.print(f"    [green]✓ 研究摘要已保存为笔记[/green]")
                                except Exception as e:
                                    console.print(f"    [yellow]保存研究摘要失败: {e}[/yellow]")

                            # 【需求2】可选：导入引用的来源
                            if import_references and sources:
                                remaining = max_sources - current_count
                                if remaining > 0:
                                    sources_to_import = min(len(sources), remaining, 5)  # 每章节最多5个引用
                                    imported = await self.client.import_research_sources(
                                        notebook_id=project.notebook_id,
                                        task_id=task_id,
                                        sources=sources,
                                        max_sources=sources_to_import
                                    )
                                    added_count = len(imported)
                                    current_count += added_count
                                    if added_count > 0:
                                        console.print(f"    [green]✓ 导入了 {added_count} 个引用来源[/green]")

                            # 【需求1】移除失败的来源
                            removed_count = await self.client.remove_failed_sources(project.notebook_id)
                            if removed_count > 0:
                                console.print(f"    [yellow]移除了 {removed_count} 个失败的来源[/yellow]")
                                current_count -= removed_count

                            research_done += 1
                            console.print(f"    [green]✓ 章节研究完成 ({research_done}/{total_chapters_to_research})[/green]")

                            # 【需求3】检查是否达到来源上限
                            if current_count >= max_sources:
                                console.print(f"\n  [yellow]⚠️ 来源已达上限 ({current_count}/{max_sources})，停止研究[/yellow]")
                                break

                        elif poll_result.get("status") == "timeout":
                            console.print(f"    [yellow]研究超时，跳过此章节[/yellow]")
                        else:
                            console.print(f"    [dim]研究状态: {poll_result.get('status')}[/dim]")

                        # 章节间短暂延迟
                        await asyncio.sleep(5)

                    except Exception as e:
                        console.print(f"    [red]研究失败: {e}[/red]")
                        self.logger.error(f"Deep Research 失败 {project.name} - {chapter_title}: {e}")

                # 【需求1】最终清理：移除所有失败的来源
                console.print(f"\n  [cyan]清理失败的来源...[/cyan]")
                final_removed = await self.client.remove_failed_sources(project.notebook_id)
                if final_removed > 0:
                    console.print(f"  [yellow]共移除 {final_removed} 个失败的来源[/yellow]")

                # 更新最终来源计数
                final_count = await self.client.get_source_count(project.notebook_id)
                project.deep_research_done = True
                project.deep_research_sources_added = research_done
                project.final_source_count = final_count

                console.print(f"\n  [green]═══════════════════════════════════════════════════════════[/green]")
                console.print(f"  [green]✓ Deep Research 完成[/green]")
                console.print(f"  [green]  - 研究章节数: {research_done}/{total_chapters_to_research}[/green]")
                console.print(f"  [green]  - 最终来源数: {final_count}/{max_sources}[/green]")
                console.print(f"  [green]═══════════════════════════════════════════════════════════[/green]")

        self.notification.notify_progress("Step 7", "Deep Research 完成", f"信息缺口已补全，来源已导入")

    async def step8_write_chapters(self):
        """Step 8: 章节内容撰写（增强版：智能重试、会话健康检查）"""
        console.print(Panel("[bold blue]Step 8: 章节内容撰写[/bold blue]", expand=False))

        interval = self.config.content.chapter_interval_seconds
        output_dir = self.config.output_dir
        generation_timeout = self.config.content.chapter_generation_timeout
        max_retries = 5  # 增加最大重试次数
        base_retry_delay = 90  # 增加基础重试延迟（秒）
        clear_studio = self.config.parser.getboolean('章节撰写', '清空Studio', fallback=True)
        session_check_interval = 10  # 每10个章节检查一次会话健康

        async with self.client:
            for project in self.projects:
                if not project.outline or not project.outline.generated:
                    console.print(f"  [yellow]跳过 {project.name}: 无目录框架[/yellow]")
                    continue

                # 清空 Studio 中的所有成果文件（保留目录框架）
                if clear_studio:
                    console.print(f"\n[cyan]清空 {project.name} 的 Studio（保留目录框架）...[/cyan]")
                    deleted_count = await self.client.clear_studio(project.notebook_id, preserve_outline=True)
                    console.print(f"  [green]已清空 {deleted_count} 个成果文件[/green]")

                project_output = output_dir / project.name
                chapters_output = project_output / "chapters"
                chapters_output.mkdir(parents=True, exist_ok=True)

                console.print(f"\n[cyan]撰写 {project.name} 的章节内容 ({project.chapters_total} 节)...[/cyan]")

                chapters_completed = 0
                for i, chapter in enumerate(project.outline.chapters):
                    if chapter.generated:
                        chapters_completed += 1
                        continue

                    chapter_title = f"第{chapter.level1_index}章 {chapter.level1_title} - {chapter.level2_index}.{chapter.level2_title}"
                    safe_title = f"Ch{chapter.level1_index}_{chapter.level2_index}"
                    chapter_file = chapters_output / f"{safe_title}.md"

                    # 如果文件已存在，跳过
                    if chapter_file.exists():
                        content = chapter_file.read_text(encoding='utf-8')
                        if len(content) > 1000:  # 至少有1000字符
                            chapter.generated = True
                            chapter.content_file = str(chapter_file)
                            project.chapters_written += 1
                            console.print(f"  [{i+1}/{project.chapters_total}] [dim]跳过已存在: {chapter_title}[/dim]")
                            continue

                    # 定期检查会话健康
                    if chapters_completed > 0 and chapters_completed % session_check_interval == 0:
                        healthy, status = await self.client.check_session_health()
                        if not healthy:
                            console.print(f"  [yellow]会话健康检查: {status}[/yellow]")
                            await self.client.refresh_session()
                        else:
                            console.print(f"  [dim]会话健康检查: {status}[/dim]")

                    console.print(f"  [{i+1}/{project.chapters_total}] 生成: {chapter_title}")

                    # 构建章节生成提示词（缩短版本，避免过长）
                    prompt = f"""请撰写专著《{project.name}》的以下章节内容：

第{chapter.level1_index}章 {chapter.level1_title}
{chapter.level2_index}.{chapter.level2_title}

要求：
1. 充分利用笔记本中的所有来源资料
2. 目标字数: {chapter.target_words} 字
3. 内容要深入、专业、有数据支撑
4. 使用中文（简体）撰写
5. 正文内容中不要添加来源引用标注（如[1]、[来源:xxx]等），只写纯正文内容
6. 数据和观点直接融入正文，不需要单独标注出处

{self.templates.get('chapter', '')[:500]}"""

                    # 规范化的成果文件标题：使用目录框架中的节标题
                    artifact_title = f"{chapter.level2_index}.{chapter.level2_title}"

                    # 使用增强的重试方法
                    task_id, gen_status = await self.client.generate_report_with_retry(
                        notebook_id=project.notebook_id,
                        custom_prompt=prompt,
                        language="zh",
                        title=artifact_title,
                        max_retries=max_retries,
                        base_delay=base_retry_delay
                    )

                    if gen_status == "success" and task_id:
                        console.print(f"    [dim]报告生成中... (task_id: {task_id[:8]}...)[/dim]")

                        # 步骤2: 等待生成完成
                        success, status_msg = await self.client.wait_for_artifact(
                            notebook_id=project.notebook_id,
                            task_id=task_id,
                            timeout=float(generation_timeout)
                        )

                        if success:
                            console.print(f"    [dim]生成完成，正在下载...[/dim]")

                            # 步骤3: 下载内容
                            dl_success, dl_result = await self.client.download_report(
                                notebook_id=project.notebook_id,
                                output_path=chapter_file,
                                artifact_id=task_id
                            )

                            if dl_success:
                                chapter.generated = True
                                chapter.content_file = str(chapter_file)
                                project.chapters_written += 1
                                project.consecutive_failures = 0  # 重置连续失败计数
                                console.print(f"    [green]完成: {chapter_file.name}[/green]")

                                # 章节间延迟
                                await asyncio.sleep(interval)
                            else:
                                console.print(f"    [red]下载失败: {dl_result[:50]}[/red]")
                                project.consecutive_failures += 1
                        else:
                            console.print(f"    [red]等待完成失败: {status_msg[:50]}[/red]")
                            project.consecutive_failures += 1
                    else:
                        console.print(f"    [red]生成失败，已达到最大重试次数[/red]")
                        project.consecutive_failures += 1

                    chapters_completed += 1

                    # 如果连续失败次数过多，暂停并刷新会话
                    if project.consecutive_failures >= 3:
                        console.print(f"  [yellow]连续失败 {project.consecutive_failures} 次，暂停并刷新会话...[/yellow]")
                        await self.client.refresh_session()
                        await asyncio.sleep(120)  # 额外等待2分钟
                        project.consecutive_failures = 0

                console.print(f"  [green]{project.name}: 章节撰写完成 ({project.chapters_written}/{project.chapters_total})[/green]")

        # 步骤8.5: 验证并补全遗漏章节
        await self._verify_and_complete_chapters()

        self.notification.notify_progress("Step 8", "章节撰写完成", f"共完成 {sum(p.chapters_written for p in self.projects)} 节")

    async def _verify_and_complete_chapters(self):
        """验证并补全遗漏的章节（增强版）"""
        console.print(Panel("[bold blue]Step 8.5: 验证章节完整性[/bold blue]", expand=False))

        output_dir = self.config.output_dir
        generation_timeout = self.config.content.chapter_generation_timeout
        max_retries = 5  # 增加重试次数
        base_retry_delay = 90  # 增加延迟

        async with self.client:
            for project in self.projects:
                if not project.outline or not project.outline.generated:
                    continue

                project_output = output_dir / project.name
                chapters_output = project_output / "chapters"

                # 检查每个章节是否已下载
                missing_chapters = []
                for i, chapter in enumerate(project.outline.chapters):
                    safe_title = f"Ch{chapter.level1_index}_{chapter.level2_index}"
                    chapter_file = chapters_output / f"{safe_title}.md"

                    if not chapter_file.exists():
                        missing_chapters.append((i, chapter, chapter_file))
                    else:
                        content = chapter_file.read_text(encoding='utf-8')
                        if len(content) < 500:  # 内容太短，视为未完成
                            missing_chapters.append((i, chapter, chapter_file))
                            console.print(f"  [yellow]章节内容过短，需重新生成: {safe_title}[/yellow]")

                if missing_chapters:
                    console.print(f"\n[yellow]{project.name}: 发现 {len(missing_chapters)} 个遗漏章节，正在补全...[/yellow]")

                    for i, chapter, chapter_file in missing_chapters:
                        chapter_title = f"第{chapter.level1_index}章 {chapter.level1_title} - {chapter.level2_index}.{chapter.level2_title}"
                        console.print(f"  [cyan]补全: {chapter_title}[/cyan]")

                        # 构建提示词
                        prompt = f"""请撰写专著《{project.name}》的以下章节内容：

第{chapter.level1_index}章 {chapter.level1_title}
{chapter.level2_index}.{chapter.level2_title}

要求：
1. 充分利用笔记本中的所有来源资料
2. 目标字数: {chapter.target_words} 字
3. 内容要深入、专业、有数据支撑
4. 使用中文（简体）撰写
5. 正文内容中不要添加来源引用标注（如[1]、[来源:xxx]等），只写纯正文内容
6. 数据和观点直接融入正文，不需要单独标注出处

{self.templates.get('chapter', '')[:500]}"""

                        # 规范化的成果文件标题
                        artifact_title = f"{chapter.level2_index}.{chapter.level2_title}"

                        # 使用增强的重试方法
                        task_id, gen_status = await self.client.generate_report_with_retry(
                            notebook_id=project.notebook_id,
                            custom_prompt=prompt,
                            language="zh",
                            title=artifact_title,
                            max_retries=max_retries,
                            base_delay=base_retry_delay
                        )

                        if gen_status == "success" and task_id:
                            success, status_msg = await self.client.wait_for_artifact(
                                notebook_id=project.notebook_id,
                                task_id=task_id,
                                timeout=float(generation_timeout)
                            )

                            if success:
                                dl_success, dl_result = await self.client.download_report(
                                    notebook_id=project.notebook_id,
                                    output_path=chapter_file,
                                    artifact_id=task_id
                                )

                                if dl_success:
                                    chapter.generated = True
                                    chapter.content_file = str(chapter_file)
                                    project.chapters_written += 1
                                    console.print(f"    [green]补全完成: {chapter_file.name}[/green]")
                                else:
                                    console.print(f"    [red]下载失败: {dl_result[:50]}[/red]")
                            else:
                                console.print(f"    [red]等待超时: {status_msg[:50]}[/red]")
                        else:
                            console.print(f"    [red]补全失败，已达到最大重试次数[/red]")

                    # 更新统计
                    project.chapters_written = sum(1 for ch in project.outline.chapters if ch.generated)
                else:
                    console.print(f"  [green]{project.name}: 所有章节已完整下载[/green]")

        # 最终统计
        total_written = sum(p.chapters_written for p in self.projects)
        total_chapters = sum(p.chapters_total for p in self.projects)
        console.print(f"\n[green]章节验证完成: {total_written}/{total_chapters}[/green]")

    async def step9_merge_export(self):
        """Step 9: 合并导出（按目录框架顺序合并所有章节）"""
        console.print(Panel("[bold blue]Step 9: 合并导出[/bold blue]", expand=False))

        output_dir = self.config.output_dir
        final_files = []

        for project in self.projects:
            if not project.outline or not project.outline.generated:
                console.print(f"  [yellow]跳过 {project.name}: 无目录框架[/yellow]")
                continue

            console.print(f"\n[cyan]合并 {project.name}...[/cyan]")

            project_output = output_dir / project.name
            chapters_output = project_output / "chapters"
            project_output.mkdir(parents=True, exist_ok=True)

            # 统计章节完成情况
            total_chapters = project.chapters_total
            completed_chapters = 0
            missing_chapters = []

            for chapter in project.outline.chapters:
                safe_title = f"Ch{chapter.level1_index}_{chapter.level2_index}"
                chapter_file = chapters_output / f"{safe_title}.md"
                if chapter_file.exists():
                    content = chapter_file.read_text(encoding='utf-8')
                    if len(content) >= 500:
                        completed_chapters += 1
                    else:
                        missing_chapters.append(safe_title)
                else:
                    missing_chapters.append(safe_title)

            console.print(f"  章节完成情况: {completed_chapters}/{total_chapters}")

            if missing_chapters:
                console.print(f"  [yellow]警告: 以下章节内容缺失或过短: {', '.join(missing_chapters[:5])}{'...' if len(missing_chapters) > 5 else ''}[/yellow]")

            try:
                # 创建 DOCX（按目录框架顺序合并）
                docx_path = self._create_docx(project, project_output)
                project.final_file = docx_path
                project.final_merged = True
                final_files.append(str(docx_path))

                # 获取文件大小
                file_size = docx_path.stat().st_size / 1024  # KB
                console.print(f"  [green]已导出: {docx_path.name} ({file_size:.1f} KB)[/green]")
                console.print(f"  [green]包含 {completed_chapters} 个章节内容[/green]")

            except Exception as e:
                console.print(f"  [red]导出失败: {e}[/red]")
                self.logger.error(f"导出失败 {project.name}: {e}")
                import traceback
                traceback.print_exc()

        # 发送完成通知
        completed_projects = [p.name for p in self.projects if p.final_merged]
        self.notification.notify_completion(completed_projects, str(output_dir), final_files)

    def _create_docx(self, project: BookProject, output_path: Path) -> Path:
        """创建 DOCX 文档（包含实际章节内容）"""
        from docx import Document
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        import re

        doc = Document()

        # 封面
        title = doc.add_heading(project.name, 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 副标题
        subtitle = doc.add_paragraph("专著初稿")
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitle_run = subtitle.runs[0]
        subtitle_run.font.size = Pt(16)

        # 生成日期
        date_para = doc.add_paragraph(f"生成日期: {datetime.now().strftime('%Y年%m月%d日')}")
        date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_page_break()

        # 目录（如果有原始目录内容）
        if project.outline and project.outline.raw_content:
            doc.add_heading("目录", 1)
            doc.add_paragraph(project.outline.raw_content)
            doc.add_page_break()

        # 正文 - 合并章节内容
        chapters_output = output_path / "chapters"

        if project.outline and project.outline.chapters:
            current_chapter = None

            for chapter in project.outline.chapters:
                # 一级标题变化时添加分页
                if current_chapter != chapter.level1_index:
                    if current_chapter is not None:
                        doc.add_page_break()
                    current_chapter = chapter.level1_index

                    # 添加一级标题
                    doc.add_heading(f"第{chapter.level1_index}章 {chapter.level1_title}", 1)

                # 添加二级标题
                doc.add_heading(f"{chapter.level2_index}.{chapter.level2_title}", 2)

                # 读取章节内容文件
                safe_title = f"Ch{chapter.level1_index}_{chapter.level2_index}"
                chapter_file = chapters_output / f"{safe_title}.md"

                if chapter_file.exists():
                    try:
                        content = chapter_file.read_text(encoding='utf-8')
                        # 将 Markdown 转换为 Word 段落
                        self._add_markdown_content(doc, content)
                    except Exception as e:
                        doc.add_paragraph(f"[内容读取失败: {e}]")
                else:
                    doc.add_paragraph(f"[章节内容待生成]")

        else:
            # 添加占位说明
            doc.add_heading("说明", 1)
            doc.add_paragraph(
                f"本文档为《{project.name}》的专著初稿自动生成框架。\n"
                f"包含 {project.chapters_total} 个章节，"
                f"已完成 {project.chapters_written} 个章节的内容生成。"
            )

        # 保存
        output_file = output_path / f"{project.name}_专著初稿.docx"
        doc.save(output_file)

        return output_file

    def _add_markdown_content(self, doc, content: str):
        """将 Markdown 内容添加到 Word 文档"""
        from docx.shared import Pt

        lines = content.split('\n')
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            if not line:
                i += 1
                continue

            # 标题处理
            if line.startswith('### '):
                doc.add_heading(line[4:], 3)
            elif line.startswith('## '):
                doc.add_heading(line[3:], 2)
            elif line.startswith('# '):
                doc.add_heading(line[2:], 1)
            # 列表处理
            elif line.startswith('- ') or line.startswith('* '):
                para = doc.add_paragraph(line[2:], style='List Bullet')
            elif re.match(r'^\d+\. ', line):
                para = doc.add_paragraph(re.sub(r'^\d+\. ', '', line), style='List Number')
            # 引用处理
            elif line.startswith('> '):
                para = doc.add_paragraph(line[2:])
                para.style = 'Quote'
            # 普通段落
            else:
                # 合并连续的文本行为一个段落
                para_lines = [line]
                while i + 1 < len(lines) and lines[i + 1].strip() and not lines[i + 1].strip().startswith(('#', '-', '*', '>', '1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.')):
                    i += 1
                    para_lines.append(lines[i].strip())

                para = doc.add_paragraph(' '.join(para_lines))

            i += 1

        return output_file

    async def run(self):
        """运行主流程"""
        console.print(Panel.fit(
            "[bold green]Auto-WriteBook 专著初稿自动写作工具[/bold green]\n"
            "[dim]Version 1.0.0[/dim]",
            title="欢迎",
            border_style="green"
        ))

        start_time = time.time()

        try:
            # 扫描项目
            self.scan_projects()

            if not self.projects:
                console.print("[yellow]未发现任何专著项目，退出[/yellow]")
                return False

            # Step 1: 登录
            if not await self.step1_login():
                raise Exception("登录失败")

            # Step 2: 创建笔记本
            await self.step2_create_notebooks()

            # Step 3: 上传资料
            await self.step3_upload_sources()

            # Step 4: 监控处理
            await self.step4_monitor_processing()

            # Step 5: 配置对话
            await self.step5_configure_chat()

            # Step 6: 生成目录框架
            await self.step6_generate_outline()

            # Step 7: Deep Research
            await self.step7_deep_research()

            # Step 8: 撰写章节
            await self.step8_write_chapters()

            # Step 9: 合并导出
            await self.step9_merge_export()

            elapsed = time.time() - start_time
            console.print(Panel.fit(
                f"[bold green]任务完成！[/bold green]\n"
                f"总耗时: {elapsed / 60:.1f} 分钟\n"
                f"输出目录: {self.config.output_dir}",
                title="完成",
                border_style="green"
            ))

            return True

        except Exception as e:
            console.print(f"\n[red]错误: {e}[/red]")
            traceback.print_exc()
            self.notification.notify_error(str(e), traceback.format_exc())
            return False


def main():
    """主入口"""
    parser = argparse.ArgumentParser(description='Auto-WriteBook 专著初稿自动写作工具')
    parser.add_argument('-c', '--config', default=None, help='配置文件路径')
    args = parser.parse_args()

    try:
        app = AutoWriteBook(args.config)
        success = asyncio.run(app.run())
        sys.exit(0 if success else 1)
    except FileNotFoundError as e:
        console.print(f"[red]错误: {e}[/red]")
        console.print("[yellow]请确保配置文件存在[/yellow]")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]用户中断[/yellow]")
        sys.exit(130)


if __name__ == '__main__':
    main()
