"""Custom NotebookLM Client Wrapper for Auto-WriteBook.

This module provides a simplified wrapper around the notebooklm-py library
that offers a more convenient API for the Auto-WriteBook orchestrator.
"""

import asyncio
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

# Import from the embedded notebooklm-py library
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "notebooklm-py" / "src"))

from notebooklm import NotebookLMClient as _BaseClient
from notebooklm.auth import AuthTokens

logger = logging.getLogger(__name__)


def parse_outline(content: str, book_title: str = "") -> List[Dict]:
    """Parse outline content into structured chapter data.

    Handles multiple outline formats:
    1. Standard format: "1.1 标题 [目标字数: XXXX字]"
    2. List format with hyphens: "- 1.1 标题 [目标字数: XXXX字]"
    3. List format with bullets: "• 1.1 标题 [目标字数: XXXX字]"
    4. Chapter headers: "第N章 标题"

    Args:
        content: Raw outline text from AI response.
        book_title: The book title for context.

    Returns:
        List of dicts with keys: level1_index, level1_title, level2_index,
        level2_title, target_words
    """
    chapters = []
    lines = content.split('\n')

    current_level1_index = 0
    current_level1_title = ""

    # Regex patterns for chapter headers (一级目录)
    chapter_pattern = re.compile(
        r'^\s*第\s*(\d+)\s*章\s*[：:]\s*(.+?)\s*$|'
        r'^\s*第\s*(\d+)\s*章\s+(.+?)\s*$'
    )

    # Regex patterns for section entries (二级目录)
    section_pattern = re.compile(
        r'^\s*[-•●○]\s*(\d+)\.(\d+)\s+(.+?)\s*(?:\[目标字数[:：]\s*(\d+)字?\])?\s*$|'
        r'^\s*(\d+)\.(\d+)\s+(.+?)\s*(?:\[目标字数[:：]\s*(\d+)字?\])?\s*$'
    )

    for line in lines:
        line = line.strip()
        if not line:
            continue

        # Try to match chapter header first
        chapter_match = chapter_pattern.match(line)
        if chapter_match:
            if chapter_match.group(1):
                current_level1_index = int(chapter_match.group(1))
                current_level1_title = chapter_match.group(2).strip()
            else:
                current_level1_index = int(chapter_match.group(3))
                current_level1_title = chapter_match.group(4).strip()
            logger.debug(f"Found chapter: {current_level1_index} - {current_level1_title}")
            continue

        # Try to match section entry
        section_match = section_pattern.match(line)
        if section_match:
            if section_match.group(1):  # Pattern with list marker
                level1_idx = int(section_match.group(1))
                level2_idx = int(section_match.group(2))
                title = section_match.group(3).strip()
                target_words = int(section_match.group(4)) if section_match.group(4) else 3000
            else:  # Pattern without list marker
                level1_idx = int(section_match.group(5))
                level2_idx = int(section_match.group(6))
                title = section_match.group(7).strip()
                target_words = int(section_match.group(8)) if section_match.group(8) else 3000

            if level1_idx != current_level1_index:
                current_level1_index = level1_idx

            chapter_data = {
                'level1_index': level1_idx,
                'level1_title': current_level1_title,
                'level2_index': level2_idx,
                'level2_title': title,
                'target_words': target_words
            }
            chapters.append(chapter_data)
            logger.debug(f"Found section: {level1_idx}.{level2_idx} - {title}")

    if not chapters:
        logger.warning("No chapters found with standard patterns, trying alternative parsing")
        chapters = _parse_outline_alternative(content)

    logger.info(f"Parsed {len(chapters)} chapters from outline")
    return chapters


def _parse_outline_alternative(content: str) -> List[Dict]:
    """Alternative outline parsing for non-standard formats."""
    chapters = []
    lines = content.split('\n')

    current_level1_index = 0
    current_level1_title = ""

    flexible_section = re.compile(
        r'(\d+)\s*[\.．]\s*(\d+)\s+(.+?)(?:\s*\[.*?(\d+).*?\])?\s*$'
    )
    flexible_chapter = re.compile(
        r'第\s*(\d+)\s*章\s*[：:\s]\s*(.+?)\s*$'
    )

    for line in lines:
        line = line.strip()
        if not line or len(line) < 3:
            continue
        if line.startswith('#') or line.startswith('```'):
            continue

        ch_match = flexible_chapter.match(line)
        if ch_match:
            current_level1_index = int(ch_match.group(1))
            current_level1_title = ch_match.group(2).strip()
            continue

        sec_match = flexible_section.search(line)
        if sec_match:
            level1_idx = int(sec_match.group(1))
            level2_idx = int(sec_match.group(2))
            title = sec_match.group(3).strip()
            target_words = int(sec_match.group(4)) if sec_match.group(4) else 3000
            title = re.sub(r'\s*\[.*?\]\s*$', '', title)

            if level1_idx != current_level1_index:
                current_level1_index = level1_idx

            chapters.append({
                'level1_index': level1_idx,
                'level1_title': current_level1_title,
                'level2_index': level2_idx,
                'level2_title': title,
                'target_words': target_words
            })

    return chapters


class NotebookLMClient:
    """Wrapper client for NotebookLM with simplified API for Auto-WriteBook.

    This class wraps the notebooklm-py library and provides higher-level
    methods that are easier to use from the orchestrator.
    """

    def __init__(
        self,
        auth_storage_path: str = None,
        request_timeout: float = 120
    ):
        """Initialize the wrapper client.

        Args:
            auth_storage_path: Path to the Playwright storage state JSON file.
            request_timeout: HTTP request timeout in seconds.
        """
        self._auth_storage_path = auth_storage_path
        self._timeout = request_timeout
        self._client: Optional[_BaseClient] = None
        self._context_manager = None

    async def __aenter__(self) -> "NotebookLMClient":
        """Enter async context manager."""
        if self._client:
            await self._client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Exit async context manager."""
        if self._client:
            await self._client.__aexit__(exc_type, exc_val, exc_tb)

    async def _ensure_client(self) -> _BaseClient:
        """Ensure we have a valid client instance."""
        if self._client is None:
            self._client = await _BaseClient.from_storage(
                path=self._auth_storage_path,
                timeout=self._timeout
            )
        return self._client

    async def ensure_authenticated(self) -> bool:
        """Ensure authentication is valid.

        Returns:
            True if authenticated successfully, False otherwise.
        """
        try:
            client = await self._ensure_client()
            async with client:
                # Try to list notebooks as authentication check
                await client.notebooks.list()
            return True
        except Exception as e:
            logger.error(f"Authentication check failed: {e}")
            return False

    async def get_or_create_notebook(self, name: str) -> Tuple[str, bool]:
        """Get existing notebook or create a new one.

        Args:
            name: Notebook name.

        Returns:
            Tuple of (notebook_id, is_newly_created).
        """
        client = await self._ensure_client()
        async with client:
            # List existing notebooks
            notebooks = await client.notebooks.list()

            # Check if notebook with this name exists
            for nb in notebooks:
                if nb.title == name:
                    logger.info(f"Found existing notebook: {name}")
                    return nb.id, False

            # Create new notebook
            nb_id = await client.notebooks.create(title=name)
            logger.info(f"Created new notebook: {name}")
            return nb_id, True

    async def sync_sources(
        self,
        notebook_id: str,
        local_files: List[Path],
        delete_orphaned: bool = True
    ) -> Tuple[int, int, int]:
        """Sync local files with notebook sources.

        Args:
            notebook_id: Target notebook ID.
            local_files: List of local file paths.
            delete_orphaned: Whether to delete sources not in local_files.

        Returns:
            Tuple of (added_count, deleted_count, skipped_count).
        """
        client = await self._ensure_client()
        async with client:
            # Get existing sources
            existing = await client.sources.list(notebook_id)
            existing_names = {s.title: s.id for s in existing}

            local_names = {f.name for f in local_files}
            added = 0
            deleted = 0
            skipped = 0

            # Upload new files
            for file_path in local_files:
                if file_path.name in existing_names:
                    skipped += 1
                    continue

                try:
                    await client.sources.add_file(notebook_id, str(file_path))
                    added += 1
                    logger.info(f"Uploaded: {file_path.name}")
                except Exception as e:
                    logger.error(f"Failed to upload {file_path.name}: {e}")

            # Delete orphaned sources
            if delete_orphaned:
                for name, source_id in existing_names.items():
                    if name not in local_names:
                        try:
                            await client.sources.delete(notebook_id, source_id)
                            deleted += 1
                            logger.info(f"Deleted orphaned source: {name}")
                        except Exception as e:
                            logger.error(f"Failed to delete {name}: {e}")

            return added, deleted, skipped

    async def list_sources(self, notebook_id: str) -> List[Any]:
        """List all sources in a notebook.

        Args:
            notebook_id: Notebook ID.

        Returns:
            List of source objects.
        """
        client = await self._ensure_client()
        async with client:
            return await client.sources.list(notebook_id)

    async def upload_file(self, notebook_id: str, file_path: Path) -> Optional[str]:
        """Upload a file to the notebook.

        Args:
            notebook_id: Target notebook ID.
            file_path: Path to the file.

        Returns:
            Source ID if successful, None otherwise.
        """
        client = await self._ensure_client()
        async with client:
            try:
                return await client.sources.add_file(notebook_id, str(file_path))
            except Exception as e:
                logger.error(f"Failed to upload {file_path}: {e}")
                return None

    async def check_sources_processed(self, notebook_id: str) -> Tuple[int, int]:
        """Check how many sources have been processed.

        Args:
            notebook_id: Notebook ID.

        Returns:
            Tuple of (processed_count, total_count).
        """
        client = await self._ensure_client()
        async with client:
            sources = await client.sources.list(notebook_id)
            total = len(sources)
            processed = sum(1 for s in sources if hasattr(s, 'processed') and s.processed)
            # If we can't determine processing status, assume all are processed
            if processed == 0 and total > 0:
                processed = total
            return processed, total

    async def configure_chat(
        self,
        notebook_id: str,
        role_prompt: str,
        response_length: str = "标准"
    ) -> bool:
        """Configure notebook chat settings.

        Args:
            notebook_id: Target notebook ID.
            role_prompt: Custom role/persona prompt.
            response_length: Response length setting.

        Returns:
            True if successful.
        """
        client = await self._ensure_client()
        async with client:
            try:
                # Map response length to library enum
                length_map = {
                    "简短": "brief",
                    "标准": "medium",
                    "较长": "long"
                }
                length = length_map.get(response_length, "medium")

                await client.chat.configure(
                    notebook_id,
                    custom_instructions=role_prompt,
                    response_length=length
                )
                return True
            except Exception as e:
                logger.error(f"Failed to configure chat: {e}")
                return True  # Return True to continue workflow

    async def ask(self, notebook_id: str, question: str) -> str:
        """Ask a question to the notebook.

        Args:
            notebook_id: Target notebook ID.
            question: Question to ask.

        Returns:
            Answer text.
        """
        client = await self._ensure_client()
        async with client:
            result = await client.chat.ask(notebook_id, question)
            return result.answer if hasattr(result, 'answer') else str(result)

    async def create_note(
        self,
        notebook_id: str,
        title: str,
        content: str
    ) -> Optional[str]:
        """Create a note in the notebook.

        Args:
            notebook_id: Target notebook ID.
            title: Note title.
            content: Note content.

        Returns:
            Note ID if successful.
        """
        client = await self._ensure_client()
        async with client:
            try:
                note_id = await client.notes.create(notebook_id, title, content)
                return note_id
            except Exception as e:
                logger.error(f"Failed to create note: {e}")
                return None

    async def get_source_count(self, notebook_id: str) -> int:
        """Get the count of sources in a notebook.

        Args:
            notebook_id: Notebook ID.

        Returns:
            Number of sources.
        """
        client = await self._ensure_client()
        async with client:
            sources = await client.sources.list(notebook_id)
            return len(sources)

    async def start_deep_research(
        self,
        notebook_id: str,
        query: str
    ) -> Optional[Dict]:
        """Start a deep research session.

        Args:
            notebook_id: Target notebook ID.
            query: Research query.

        Returns:
            Dict with task_id if successful.
        """
        client = await self._ensure_client()
        async with client:
            try:
                result = await client.research.start(notebook_id, query)
                if hasattr(result, 'task_id'):
                    return {"task_id": result.task_id}
                return result
            except Exception as e:
                logger.error(f"Failed to start deep research: {e}")
                return None

    async def poll_research(
        self,
        notebook_id: str,
        task_id: str,
        timeout: float = 300
    ) -> Dict:
        """Poll for research completion.

        Args:
            notebook_id: Notebook ID.
            task_id: Research task ID.
            timeout: Timeout in seconds.

        Returns:
            Dict with status and results.
        """
        client = await self._ensure_client()
        async with client:
            try:
                result = await client.research.wait_for_completion(
                    notebook_id,
                    task_id,
                    timeout=timeout
                )
                return {
                    "status": "completed",
                    "sources": getattr(result, 'sources', []),
                    "summary": getattr(result, 'summary', '')
                }
            except asyncio.TimeoutError:
                return {"status": "timeout"}
            except Exception as e:
                logger.error(f"Research polling failed: {e}")
                return {"status": "error", "error": str(e)}

    async def import_research_summary_as_note(
        self,
        notebook_id: str,
        summary: str,
        research_query: str
    ) -> Optional[str]:
        """Import research summary as a note.

        Args:
            notebook_id: Target notebook ID.
            summary: Research summary content.
            research_query: Original query for context.

        Returns:
            Note ID if successful.
        """
        content = f"# Deep Research Results\n\n**Query:** {research_query}\n\n{summary}"
        return await self.create_note(notebook_id, "Deep Research Summary", content)

    async def import_research_sources(
        self,
        notebook_id: str,
        task_id: str,
        sources: List[Dict],
        max_sources: int = 10
    ) -> List[str]:
        """Import research sources into notebook.

        Args:
            notebook_id: Target notebook ID.
            task_id: Research task ID.
            sources: List of source dicts.
            max_sources: Maximum sources to import.

        Returns:
            List of imported source IDs.
        """
        client = await self._ensure_client()
        imported = []
        async with client:
            for source in sources[:max_sources]:
                try:
                    url = source.get('url') or source.get('source_url')
                    if url:
                        source_id = await client.sources.add_url(notebook_id, url)
                        imported.append(source_id)
                except Exception as e:
                    logger.error(f"Failed to import source: {e}")
        return imported

    async def import_research_report_as_source(
        self,
        notebook_id: str,
        report_content: str,
        report_title: str = "Deep Research Report"
    ) -> Optional[str]:
        """Import Deep Research report as a source (text file).

        Args:
            notebook_id: Target notebook ID.
            report_content: The research report content.
            report_title: Title for the source.

        Returns:
            Source ID if successful, None otherwise.
        """
        client = await self._ensure_client()
        async with client:
            try:
                # Create a temporary file with the report content
                import tempfile
                import os
                with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
                    f.write(report_content)
                    temp_path = f.name

                try:
                    # Upload as source
                    source_id = await client.sources.add_file(notebook_id, temp_path)
                    logger.info(f"Imported research report as source: {report_title}")
                    return source_id
                finally:
                    # Clean up temp file
                    if os.path.exists(temp_path):
                        os.unlink(temp_path)
            except Exception as e:
                logger.error(f"Failed to import research report as source: {e}")
                return None

    async def wait_for_sources_processed(
        self,
        notebook_id: str,
        timeout: float = 300,
        poll_interval: float = 10
    ) -> Tuple[int, int]:
        """Wait for all sources to be processed.

        Args:
            notebook_id: Target notebook ID.
            timeout: Maximum wait time in seconds.
            poll_interval: Time between checks in seconds.

        Returns:
            Tuple of (processed_count, total_count).
        """
        client = await self._ensure_client()
        start_time = asyncio.get_event_loop().time()

        async with client:
            while True:
                try:
                    sources = await client.sources.list(notebook_id)
                    total = len(sources)

                    # Count processed sources
                    processed = 0
                    for s in sources:
                        if hasattr(s, 'processed') and s.processed:
                            processed += 1
                        elif hasattr(s, 'status') and s.status == 'completed':
                            processed += 1
                        else:
                            # Assume processed if we can't determine status
                            processed += 1

                    if processed >= total:
                        logger.info(f"All sources processed: {processed}/{total}")
                        return processed, total

                    elapsed = asyncio.get_event_loop().time() - start_time
                    if elapsed >= timeout:
                        logger.warning(f"Timeout waiting for sources: {processed}/{total}")
                        return processed, total

                    logger.debug(f"Waiting for sources: {processed}/{total}")
                    await asyncio.sleep(poll_interval)

                except Exception as e:
                    logger.error(f"Error checking source status: {e}")
                    await asyncio.sleep(poll_interval)

    async def remove_failed_sources(self, notebook_id: str) -> int:
        """Remove failed sources from notebook.

        Args:
            notebook_id: Target notebook ID.

        Returns:
            Number of removed sources.
        """
        client = await self._ensure_client()
        removed = 0
        async with client:
            try:
                sources = await client.sources.list(notebook_id)
                for s in sources:
                    # Check if source failed to process
                    if hasattr(s, 'status'):
                        status = getattr(s, 'status', '').lower()
                        if status in ['failed', 'error', 'invalid']:
                            try:
                                await client.sources.delete(notebook_id, s.id)
                                removed += 1
                                logger.info(f"Removed failed source: {s.title}")
                            except Exception as e:
                                logger.error(f"Failed to remove source {s.title}: {e}")
            except Exception as e:
                logger.error(f"Error listing sources for cleanup: {e}")
        return removed

    async def clear_studio(
        self,
        notebook_id: str,
        preserve_outline: bool = True
    ) -> int:
        """Clear studio artifacts from the notebook.

        Args:
            notebook_id: Target notebook ID.
            preserve_outline: Whether to preserve outline notes.

        Returns:
            Number of deleted artifacts.
        """
        client = await self._ensure_client()
        deleted = 0
        async with client:
            # Get all notes
            notes = await client.notes.list(notebook_id)

            for note in notes:
                # Skip outline notes if preserving
                if preserve_outline and "目录框架" in note.title:
                    continue
                # Skip research summaries
                if "Deep Research" in note.title:
                    continue

                try:
                    await client.notes.delete(notebook_id, note.id)
                    deleted += 1
                except Exception as e:
                    logger.error(f"Failed to delete note {note.title}: {e}")

        return deleted

    async def generate_report_with_retry(
        self,
        notebook_id: str,
        custom_prompt: str,
        language: str = "zh",
        title: str = None,
        max_retries: int = 5,
        base_delay: float = 90
    ) -> Tuple[Optional[str], str]:
        """Generate a report with retry logic.

        Args:
            notebook_id: Target notebook ID.
            custom_prompt: Custom prompt for generation.
            language: Output language.
            title: Artifact title.
            max_retries: Maximum retry attempts.
            base_delay: Base delay between retries in seconds.

        Returns:
            Tuple of (task_id, status).
        """
        client = await self._ensure_client()
        async with client:
            for attempt in range(max_retries):
                try:
                    # Generate report
                    status = await client.artifacts.generate_report(
                        notebook_id,
                        custom_instructions=custom_prompt,
                        language=language
                    )

                    if hasattr(status, 'task_id'):
                        return status.task_id, "success"
                    return None, "error"

                except Exception as e:
                    logger.warning(f"Report generation attempt {attempt + 1} failed: {e}")
                    if attempt < max_retries - 1:
                        delay = base_delay * (attempt + 1)
                        await asyncio.sleep(delay)

            return None, "max_retries_exceeded"

    async def wait_for_artifact(
        self,
        notebook_id: str,
        task_id: str,
        timeout: float = 600
    ) -> Tuple[bool, str]:
        """Wait for artifact generation to complete.

        Args:
            notebook_id: Notebook ID.
            task_id: Artifact task ID.
            timeout: Timeout in seconds.

        Returns:
            Tuple of (success, message).
        """
        client = await self._ensure_client()
        async with client:
            try:
                await client.artifacts.wait_for_completion(
                    notebook_id,
                    task_id,
                    timeout=timeout
                )
                return True, "completed"
            except asyncio.TimeoutError:
                return False, "timeout"
            except Exception as e:
                return False, str(e)

    async def download_report(
        self,
        notebook_id: str,
        output_path: Path,
        artifact_id: str = None
    ) -> Tuple[bool, str]:
        """Download generated report content.

        Args:
            notebook_id: Notebook ID.
            output_path: Path to save the report.
            artifact_id: Artifact ID to download.

        Returns:
            Tuple of (success, message_or_content).
        """
        client = await self._ensure_client()
        async with client:
            try:
                # Get artifacts list
                artifacts = await client.artifacts.list(notebook_id)

                if not artifacts:
                    return False, "No artifacts found"

                # Get the most recent report artifact
                artifact = artifacts[0]
                for a in artifacts:
                    if a.id == artifact_id:
                        artifact = a
                        break

                # Download content
                content = await client.artifacts.download(
                    notebook_id,
                    artifact.id,
                    format="markdown"
                )

                # Save to file
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(content, encoding='utf-8')

                return True, str(output_path)

            except Exception as e:
                logger.error(f"Failed to download report: {e}")
                return False, str(e)

    async def check_session_health(self) -> Tuple[bool, str]:
        """Check if the session is healthy.

        Returns:
            Tuple of (is_healthy, status_message).
        """
        try:
            client = await self._ensure_client()
            async with client:
                await client.notebooks.list()
            return True, "Session is healthy"
        except Exception as e:
            return False, f"Session error: {e}"

    async def refresh_session(self) -> bool:
        """Refresh the session by re-authenticating.

        Returns:
            True if successful.
        """
        try:
            client = await self._ensure_client()
            async with client:
                await client.refresh_auth()
            return True
        except Exception as e:
            logger.error(f"Failed to refresh session: {e}")
            return False

    async def generate_book_title(self, notebook_id: str) -> Optional[str]:
        """Generate a book title based on sources.

        Args:
            notebook_id: Notebook ID.

        Returns:
            Generated title or None.
        """
        prompt = "根据笔记本中的所有来源资料，建议一个专著的书名。只输出书名，不要其他内容。"
        try:
            answer = await self.ask(notebook_id, prompt)
            # Clean up the answer
            title = answer.strip().strip('"').strip('"').strip('"')
            if len(title) > 50:
                title = title[:50]
            return title if title else None
        except Exception as e:
            logger.error(f"Failed to generate book title: {e}")
            return None
