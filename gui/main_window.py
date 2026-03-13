# -*- coding: utf-8 -*-
"""
专著初稿自动写作神器（总包圈专用） - 主窗口

科技感GUI界面
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import asyncio
import threading
import sys
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.config import Config


class TechTheme:
    """科技感主题配色"""

    # 主色调 - 赛博朋克风格
    BG_DARK = "#0a0e17"          # 深黑背景
    BG_MEDIUM = "#151c2c"        # 中等背景
    BG_LIGHT = "#1e2738"         # 浅背景
    ACCENT_CYAN = "#00d4ff"      # 青色强调
    ACCENT_PURPLE = "#8b5cf6"    # 紫色强调
    ACCENT_GREEN = "#00ff88"     # 绿色成功
    ACCENT_ORANGE = "#ff9500"    # 橙色警告
    ACCENT_RED = "#ff3366"       # 红色错误
    TEXT_PRIMARY = "#ffffff"     # 主文本白色
    TEXT_SECONDARY = "#8b9cb8"   # 次要文本灰色
    BORDER_COLOR = "#2a3548"     # 边框颜色

    # 字体
    FONT_FAMILY = "Microsoft YaHei UI"
    FONT_TITLE = (FONT_FAMILY, 16, "bold")
    FONT_SUBTITLE = (FONT_FAMILY, 12, "bold")
    FONT_NORMAL = (FONT_FAMILY, 10)
    FONT_SMALL = (FONT_FAMILY, 9)


class AutoWriteBookGUI:
    """专著初稿自动写作神器 GUI"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("专著初稿自动写作神器（总包圈专用） v1.2.0")
        self.root.geometry("1100x750")
        self.root.configure(bg=TechTheme.BG_DARK)
        self.root.resizable(True, True)

        # 设置窗口图标（如果存在）
        self._set_icon()

        # 加载配置
        self.config = Config()
        self.config_vars = {}

        # 运行状态
        self.is_running = False
        self.process_thread = None

        # 应用主题
        self._apply_theme()

        # 创建界面
        self._create_widgets()

        # 居中窗口
        self._center_window()

    def _set_icon(self):
        """设置窗口图标"""
        try:
            icon_path = project_root / "gui" / "icon.ico"
            if icon_path.exists():
                self.root.iconbitmap(str(icon_path))
        except Exception:
            pass

    def _apply_theme(self):
        """应用主题样式"""
        style = ttk.Style()
        style.theme_use('clam')

        # 配置ttk样式
        style.configure("TNotebook", background=TechTheme.BG_DARK, borderwidth=0)
        style.configure("TNotebook.Tab",
                       background=TechTheme.BG_MEDIUM,
                       foreground=TechTheme.TEXT_SECONDARY,
                       padding=[20, 10],
                       font=TechTheme.FONT_NORMAL)
        style.map("TNotebook.Tab",
                 background=[("selected", TechTheme.BG_LIGHT)],
                 foreground=[("selected", TechTheme.ACCENT_CYAN)])

        style.configure("TFrame", background=TechTheme.BG_DARK)
        style.configure("TLabelframe", background=TechTheme.BG_DARK,
                       foreground=TechTheme.ACCENT_CYAN)
        style.configure("TLabelframe.Label",
                       background=TechTheme.BG_DARK,
                       foreground=TechTheme.ACCENT_CYAN,
                       font=TechTheme.FONT_SUBTITLE)

        style.configure("TLabel",
                       background=TechTheme.BG_DARK,
                       foreground=TechTheme.TEXT_PRIMARY,
                       font=TechTheme.FONT_NORMAL)

        style.configure("TEntry",
                       fieldbackground=TechTheme.BG_LIGHT,
                       foreground=TechTheme.TEXT_PRIMARY,
                       insertcolor=TechTheme.ACCENT_CYAN)

        style.configure("TCombobox",
                       fieldbackground=TechTheme.BG_LIGHT,
                       foreground=TechTheme.TEXT_PRIMARY,
                       background=TechTheme.BG_MEDIUM)

        style.configure("TCheckbutton",
                       background=TechTheme.BG_DARK,
                       foreground=TechTheme.TEXT_PRIMARY,
                       font=TechTheme.FONT_NORMAL)

        style.configure("TButton",
                       background=TechTheme.BG_MEDIUM,
                       foreground=TechTheme.TEXT_PRIMARY,
                       font=TechTheme.FONT_NORMAL,
                       padding=[15, 8])

        style.map("TButton",
                 background=[("active", TechTheme.BG_LIGHT)],
                 foreground=[("active", TechTheme.ACCENT_CYAN)])

        # 自定义按钮样式
        style.configure("Accent.TButton",
                       background=TechTheme.ACCENT_CYAN,
                       foreground=TechTheme.BG_DARK,
                       font=(TechTheme.FONT_FAMILY, 11, "bold"))

        style.configure("Success.TButton",
                       background=TechTheme.ACCENT_GREEN,
                       foreground=TechTheme.BG_DARK,
                       font=(TechTheme.FONT_FAMILY, 11, "bold"))

        style.configure("Danger.TButton",
                       background=TechTheme.ACCENT_RED,
                       foreground=TechTheme.TEXT_PRIMARY,
                       font=(TechTheme.FONT_FAMILY, 11, "bold"))

    def _center_window(self):
        """窗口居中"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')

    def _create_widgets(self):
        """创建界面组件"""
        # 主容器
        main_container = ttk.Frame(self.root, padding="10")
        main_container.pack(fill=tk.BOTH, expand=True)

        # 标题栏
        self._create_header(main_container)

        # 内容区域（笔记本+控制面板）
        content_frame = ttk.Frame(main_container)
        content_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # 左侧配置区域
        self._create_config_panel(content_frame)

        # 右侧控制区域
        self._create_control_panel(content_frame)

        # 底部状态栏
        self._create_status_bar(main_container)

    def _create_header(self, parent):
        """创建标题栏"""
        header_frame = tk.Frame(parent, bg=TechTheme.BG_MEDIUM, height=60)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        header_frame.pack_propagate(False)

        # 标题
        title_label = tk.Label(
            header_frame,
            text="📚 专著初稿自动写作神器",
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.ACCENT_CYAN,
            font=(TechTheme.FONT_FAMILY, 18, "bold")
        )
        title_label.pack(side=tk.LEFT, padx=20, pady=15)

        # 副标题
        subtitle_label = tk.Label(
            header_frame,
            text="（总包圈专用）",
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.ACCENT_PURPLE,
            font=(TechTheme.FONT_FAMILY, 12)
        )
        subtitle_label.pack(side=tk.LEFT, pady=15)

        # 版本信息
        version_label = tk.Label(
            header_frame,
            text="v1.2.0 | Powered by NotebookLM",
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.TEXT_SECONDARY,
            font=TechTheme.FONT_SMALL
        )
        version_label.pack(side=tk.RIGHT, padx=20)

    def _create_config_panel(self, parent):
        """创建配置面板"""
        # 左侧框架
        left_frame = ttk.Frame(parent)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # 创建笔记本
        notebook = ttk.Notebook(left_frame)
        notebook.pack(fill=tk.BOTH, expand=True)

        # 基础设置标签页
        basic_tab = ttk.Frame(notebook, padding="10")
        notebook.add(basic_tab, text="📁 基础设置")
        self._create_basic_tab(basic_tab)

        # 内容生成标签页
        content_tab = ttk.Frame(notebook, padding="10")
        notebook.add(content_tab, text="✍️ 内容生成")
        self._create_content_tab(content_tab)

        # 同步与研究标签页
        sync_tab = ttk.Frame(notebook, padding="10")
        notebook.add(sync_tab, text="🔄 同步&研究")
        self._create_sync_tab(sync_tab)

        # 通知设置标签页
        notify_tab = ttk.Frame(notebook, padding="10")
        notebook.add(notify_tab, text="📧 通知设置")
        self._create_notify_tab(notify_tab)

    def _create_basic_tab(self, parent):
        """基础设置标签页"""
        # 项目目录
        dir_frame = ttk.LabelFrame(parent, text="目录设置", padding="10")
        dir_frame.pack(fill=tk.X, pady=5)

        self._create_path_entry(dir_frame, "项目目录", "project_dir",
                               self.config.project_dir, row=0)
        self._create_path_entry(dir_frame, "资料目录", "book_plan_dir",
                               self.config.book_plan_dir, row=1)
        self._create_path_entry(dir_frame, "输出目录", "output_dir",
                               self.config.output_dir, row=2)
        self._create_path_entry(dir_frame, "日志目录", "log_dir",
                               self.config.log_dir, row=3)

        # NotebookLM设置
        nl_frame = ttk.LabelFrame(parent, text="NotebookLM 设置", padding="10")
        nl_frame.pack(fill=tk.X, pady=5)

        self._create_entry(nl_frame, "请求超时(秒)", "notebooklm.request_timeout",
                          self.config.notebooklm.request_timeout, row=0, width=10)
        self._create_entry(nl_frame, "重试次数", "notebooklm.retry_count",
                          self.config.notebooklm.retry_count, row=1, width=10)
        self._create_entry(nl_frame, "重试间隔(秒)", "notebooklm.retry_interval",
                          self.config.notebooklm.retry_interval, row=2, width=10)

        # 生成模式
        mode_frame = ttk.LabelFrame(parent, text="生成模式", padding="10")
        mode_frame.pack(fill=tk.X, pady=5)

        self._create_combobox(mode_frame, "专著生成模式", "generation_mode.mode",
                             ["user_defined", "auto_topic"],
                             self.config.generation_mode.mode, row=0)

    def _create_content_tab(self, parent):
        """内容生成标签页"""
        # 时间设置
        time_frame = ttk.LabelFrame(parent, text="时间设置 (秒)", padding="10")
        time_frame.pack(fill=tk.X, pady=5)

        self._create_entry(time_frame, "目录框架等待", "content.outline_wait_seconds",
                          self.config.content.outline_wait_seconds, row=0, width=10)
        self._create_entry(time_frame, "章节生成间隔", "content.chapter_interval_seconds",
                          self.config.content.chapter_interval_seconds, row=1, width=10)
        self._create_entry(time_frame, "章节生成超时", "content.chapter_generation_timeout",
                          self.config.content.chapter_generation_timeout, row=2, width=10)

        # 字数设置
        words_frame = ttk.LabelFrame(parent, text="字数设置", padding="10")
        words_frame.pack(fill=tk.X, pady=5)

        self._create_entry(words_frame, "最小章节字数", "content.min_chapter_words",
                          self.config.content.min_chapter_words, row=0, width=10)

        # 专著格式
        format_frame = ttk.LabelFrame(parent, text="专著格式", padding="10")
        format_frame.pack(fill=tk.X, pady=5)

        self._create_entry(format_frame, "一级目录最小数量", "book_format.min_level1_count",
                          self.config.book_format.min_level1_count, row=0, width=10)
        self._create_entry(format_frame, "二级目录最小数量", "book_format.min_level2_count",
                          self.config.book_format.min_level2_count, row=1, width=10)
        self._create_entry(format_frame, "目标总字数(万)", "book_format.target_words_wan",
                          self.config.book_format.target_total_words // 10000, row=2, width=10)

        # 章节撰写设置
        chapter_frame = ttk.LabelFrame(parent, text="章节撰写", padding="10")
        chapter_frame.pack(fill=tk.X, pady=5)

        self._create_checkbox(chapter_frame, "撰写前清空Studio", "chapter.clear_studio", True, row=0)

    def _create_sync_tab(self, parent):
        """同步与研究标签页"""
        # 同步设置
        sync_frame = ttk.LabelFrame(parent, text="双向同步设置", padding="10")
        sync_frame.pack(fill=tk.X, pady=5)

        self._create_checkbox(sync_frame, "启用同步", "sync.enabled",
                             self.config.sync.enabled, row=0)
        self._create_checkbox(sync_frame, "删除孤立文件", "sync.delete_orphaned",
                             self.config.sync.delete_orphaned, row=1)
        self._create_combobox(sync_frame, "同步方向", "sync.direction",
                             ["bidirectional", "local_to_remote", "remote_to_local"],
                             self.config.sync.direction, row=2)

        # Deep Research设置
        research_frame = ttk.LabelFrame(parent, text="Deep Research 设置", padding="10")
        research_frame.pack(fill=tk.X, pady=5)

        self._create_checkbox(research_frame, "启用Deep Research", "research.enabled",
                             self.config.research.enabled, row=0)
        self._create_checkbox(research_frame, "导入引用来源", "research.import_references",
                             self.config.research.import_references, row=1)
        self._create_entry(research_frame, "来源总数限制", "research.max_sources_total",
                          self.config.research.max_sources_total, row=2, width=10)

        # 文件处理设置
        file_frame = ttk.LabelFrame(parent, text="文件处理", padding="10")
        file_frame.pack(fill=tk.X, pady=5)

        self._create_entry(file_frame, "监控间隔(分钟)", "file.monitor_interval_minutes",
                          self.config.file.monitor_interval_minutes, row=0, width=10)
        self._create_entry(file_frame, "最大文件大小(MB)", "file.max_file_size_mb",
                          self.config.file.max_file_size_mb, row=1, width=10)

    def _create_notify_tab(self, parent):
        """通知设置标签页"""
        # 企业微信
        wechat_frame = ttk.LabelFrame(parent, text="企业微信通知", padding="10")
        wechat_frame.pack(fill=tk.X, pady=5)

        self._create_entry(wechat_frame, "Webhook URL", "notification.wechat_webhook",
                          self.config.notification.wechat_webhook, row=0, width=60)

        # QQ邮箱
        email_frame = ttk.LabelFrame(parent, text="QQ邮箱通知", padding="10")
        email_frame.pack(fill=tk.X, pady=5)

        self._create_entry(email_frame, "SMTP服务器", "notification.smtp_server",
                          self.config.notification.smtp_server, row=0, width=30)
        self._create_entry(email_frame, "SMTP端口", "notification.smtp_port",
                          self.config.notification.smtp_port, row=1, width=10)
        self._create_entry(email_frame, "发件邮箱", "notification.sender_email",
                          self.config.notification.sender_email, row=2, width=30)
        self._create_entry(email_frame, "邮箱授权码", "notification.email_password",
                          self.config.notification.email_password, row=3, width=30, show="*")
        self._create_entry(email_frame, "收件邮箱", "notification.recipient_email",
                          self.config.notification.recipient_email, row=4, width=30)

    def _create_control_panel(self, parent):
        """创建控制面板"""
        # 右侧框架
        right_frame = ttk.Frame(parent)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(5, 0))

        # 控制按钮区域
        control_frame = ttk.LabelFrame(right_frame, text="运行控制", padding="10")
        control_frame.pack(fill=tk.X, pady=5)

        # 运行按钮
        self.run_btn = tk.Button(
            control_frame,
            text="▶ 开始运行",
            font=(TechTheme.FONT_FAMILY, 12, "bold"),
            bg=TechTheme.ACCENT_GREEN,
            fg=TechTheme.BG_DARK,
            activebackground=TechTheme.ACCENT_CYAN,
            width=15,
            height=2,
            command=self._on_run
        )
        self.run_btn.pack(pady=5)

        # 停止按钮
        self.stop_btn = tk.Button(
            control_frame,
            text="⏹ 停止运行",
            font=(TechTheme.FONT_FAMILY, 12, "bold"),
            bg=TechTheme.ACCENT_RED,
            fg=TechTheme.TEXT_PRIMARY,
            activebackground=TechTheme.ACCENT_ORANGE,
            width=15,
            height=2,
            command=self._on_stop,
            state=tk.DISABLED
        )
        self.stop_btn.pack(pady=5)

        # 保存配置按钮
        save_btn = tk.Button(
            control_frame,
            text="💾 保存配置",
            font=(TechTheme.FONT_FAMILY, 11),
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.ACCENT_CYAN,
            activebackground=TechTheme.BG_LIGHT,
            width=15,
            command=self._on_save_config
        )
        save_btn.pack(pady=5)

        # 打开输出目录按钮
        open_btn = tk.Button(
            control_frame,
            text="📂 打开输出目录",
            font=(TechTheme.FONT_FAMILY, 11),
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.ACCENT_CYAN,
            activebackground=TechTheme.BG_LIGHT,
            width=15,
            command=self._on_open_output
        )
        open_btn.pack(pady=5)

        # 进度显示区域
        progress_frame = ttk.LabelFrame(right_frame, text="运行进度", padding="10")
        progress_frame.pack(fill=tk.X, pady=5)

        # 当前步骤
        self.step_label = tk.Label(
            progress_frame,
            text="等待开始...",
            bg=TechTheme.BG_DARK,
            fg=TechTheme.TEXT_SECONDARY,
            font=TechTheme.FONT_NORMAL,
            anchor="w"
        )
        self.step_label.pack(fill=tk.X)

        # 进度条
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            length=200,
            mode='determinate'
        )
        self.progress_bar.pack(fill=tk.X, pady=5)

        # 进度百分比
        self.progress_label = tk.Label(
            progress_frame,
            text="0%",
            bg=TechTheme.BG_DARK,
            fg=TechTheme.ACCENT_CYAN,
            font=(TechTheme.FONT_FAMILY, 14, "bold")
        )
        self.progress_label.pack()

        # 统计信息
        stats_frame = ttk.LabelFrame(right_frame, text="统计信息", padding="10")
        stats_frame.pack(fill=tk.X, pady=5)

        self.stats_text = tk.Label(
            stats_frame,
            text="项目: 0\n章节: 0/0\n耗时: 0:00:00",
            bg=TechTheme.BG_DARK,
            fg=TechTheme.TEXT_SECONDARY,
            font=TechTheme.FONT_SMALL,
            justify=tk.LEFT,
            anchor="w"
        )
        self.stats_text.pack(fill=tk.X)

        # 日志显示区域
        log_frame = ttk.LabelFrame(right_frame, text="运行日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            width=40,
            height=15,
            bg=TechTheme.BG_LIGHT,
            fg=TechTheme.TEXT_PRIMARY,
            insertbackground=TechTheme.ACCENT_CYAN,
            font=("Consolas", 9),
            state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def _create_status_bar(self, parent):
        """创建状态栏"""
        status_frame = tk.Frame(parent, bg=TechTheme.BG_MEDIUM, height=25)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        status_frame.pack_propagate(False)

        self.status_label = tk.Label(
            status_frame,
            text="就绪 | 配置已加载",
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.TEXT_SECONDARY,
            font=TechTheme.FONT_SMALL,
            anchor="w"
        )
        self.status_label.pack(side=tk.LEFT, padx=10, pady=3)

        # 时间显示
        self.time_label = tk.Label(
            status_frame,
            text=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            bg=TechTheme.BG_MEDIUM,
            fg=TechTheme.TEXT_SECONDARY,
            font=TechTheme.FONT_SMALL
        )
        self.time_label.pack(side=tk.RIGHT, padx=10, pady=3)

        # 更新时间
        self._update_time()

    def _update_time(self):
        """更新时间显示"""
        self.time_label.config(text=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        self.root.after(1000, self._update_time)

    def _create_entry(self, parent, label, var_name, value, row=0, width=20, show=None):
        """创建输入框"""
        label_widget = tk.Label(
            parent,
            text=label,
            bg=TechTheme.BG_DARK,
            fg=TechTheme.TEXT_PRIMARY,
            font=TechTheme.FONT_NORMAL
        )
        label_widget.grid(row=row, column=0, sticky="w", padx=5, pady=3)

        var = tk.StringVar(value=str(value))
        self.config_vars[var_name] = var

        entry = tk.Entry(
            parent,
            textvariable=var,
            width=width,
            bg=TechTheme.BG_LIGHT,
            fg=TechTheme.TEXT_PRIMARY,
            insertbackground=TechTheme.ACCENT_CYAN,
            font=TechTheme.FONT_NORMAL,
            show=show
        )
        entry.grid(row=row, column=1, sticky="w", padx=5, pady=3)

    def _create_path_entry(self, parent, label, var_name, value, row=0):
        """创建路径输入框"""
        label_widget = tk.Label(
            parent,
            text=label,
            bg=TechTheme.BG_DARK,
            fg=TechTheme.TEXT_PRIMARY,
            font=TechTheme.FONT_NORMAL
        )
        label_widget.grid(row=row, column=0, sticky="w", padx=5, pady=3)

        var = tk.StringVar(value=str(value))
        self.config_vars[var_name] = var

        entry = tk.Entry(
            parent,
            textvariable=var,
            width=50,
            bg=TechTheme.BG_LIGHT,
            fg=TechTheme.TEXT_PRIMARY,
            insertbackground=TechTheme.ACCENT_CYAN,
            font=TechTheme.FONT_NORMAL
        )
        entry.grid(row=row, column=1, sticky="ew", padx=5, pady=3)

        parent.columnconfigure(1, weight=1)

    def _create_combobox(self, parent, label, var_name, options, value, row=0):
        """创建下拉框"""
        label_widget = tk.Label(
            parent,
            text=label,
            bg=TechTheme.BG_DARK,
            fg=TechTheme.TEXT_PRIMARY,
            font=TechTheme.FONT_NORMAL
        )
        label_widget.grid(row=row, column=0, sticky="w", padx=5, pady=3)

        var = tk.StringVar(value=str(value))
        self.config_vars[var_name] = var

        combo = ttk.Combobox(
            parent,
            textvariable=var,
            values=options,
            width=20,
            state="readonly"
        )
        combo.grid(row=row, column=1, sticky="w", padx=5, pady=3)

    def _create_checkbox(self, parent, label, var_name, value, row=0):
        """创建复选框"""
        var = tk.BooleanVar(value=value)
        self.config_vars[var_name] = var

        cb = tk.Checkbutton(
            parent,
            text=label,
            variable=var,
            bg=TechTheme.BG_DARK,
            fg=TechTheme.TEXT_PRIMARY,
            selectcolor=TechTheme.BG_LIGHT,
            activebackground=TechTheme.BG_DARK,
            activeforeground=TechTheme.ACCENT_CYAN,
            font=TechTheme.FONT_NORMAL
        )
        cb.grid(row=row, column=0, columnspan=2, sticky="w", padx=5, pady=3)

    def _log(self, message, level="INFO"):
        """添加日志"""
        self.log_text.config(state=tk.NORMAL)

        timestamp = datetime.now().strftime("%H:%M:%S")

        colors = {
            "INFO": TechTheme.TEXT_SECONDARY,
            "SUCCESS": TechTheme.ACCENT_GREEN,
            "WARNING": TechTheme.ACCENT_ORANGE,
            "ERROR": TechTheme.ACCENT_RED
        }

        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _update_status(self, message):
        """更新状态栏"""
        self.status_label.config(text=message)

    def _update_progress(self, step, current, total, percent):
        """更新进度"""
        self.step_label.config(text=f"当前: {step}")
        self.progress_var.set(percent)
        self.progress_label.config(text=f"{percent:.1f}%")
        self.stats_text.config(text=f"项目: {len(self.config.book_plan_dir.iterdir()) if self.config.book_plan_dir.exists() else 0}\n章节: {current}/{total}\n进度: {percent:.1f}%")

    def _on_run(self):
        """开始运行"""
        if self.is_running:
            return

        self.is_running = True
        self.run_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)

        self._log("正在启动专著写作流程...", "INFO")
        self._update_status("运行中...")

        # 在后台线程运行
        self.process_thread = threading.Thread(target=self._run_process, daemon=True)
        self.process_thread.start()

    def _run_process(self):
        """运行主流程（后台线程）"""
        try:
            from src.orchestrator import AutoWriteBook

            # 创建事件循环
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            # 创建主程序实例
            orchestrator = AutoWriteBook()

            # 运行
            loop.run_until_complete(orchestrator.run_all_steps())

            self.root.after(0, lambda: self._on_complete(True, "专著写作完成！"))

        except Exception as e:
            self.root.after(0, lambda: self._on_complete(False, str(e)))

    def _on_complete(self, success, message):
        """运行完成回调"""
        self.is_running = False
        self.run_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

        if success:
            self._log(message, "SUCCESS")
            self._update_status("完成")
            self.progress_var.set(100)
            self.progress_label.config(text="100%")
            messagebox.showinfo("完成", message)
        else:
            self._log(f"错误: {message}", "ERROR")
            self._update_status(f"错误: {message}")

    def _on_stop(self):
        """停止运行"""
        if not self.is_running:
            return

        self.is_running = False
        self.run_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

        self._log("用户停止运行", "WARNING")
        self._update_status("已停止")

    def _on_save_config(self):
        """保存配置"""
        try:
            # 更新配置值
            parser = self.config.parser

            for var_name, var in self.config_vars.items():
                parts = var_name.split(".")
                if len(parts) == 2:
                    section, key = parts[0], parts[1]
                    # 映射变量名到配置键
                    key_mapping = {
                        "project_dir": "项目目录",
                        "book_plan_dir": "资料目录",
                        "output_dir": "输出目录",
                        "log_dir": "日志目录",
                        "request_timeout": "请求超时",
                        "retry_count": "重试次数",
                        "retry_interval": "重试间隔",
                        "mode": "模式",
                        "outline_wait_seconds": "目录框架等待",
                        "chapter_interval_seconds": "章节生成间隔",
                        "chapter_generation_timeout": "章节生成超时",
                        "min_chapter_words": "最小章节字数",
                        "min_level1_count": "一级目录最小数量",
                        "min_level2_count": "二级目录最小数量",
                        "target_words_wan": "目标总字数",
                        "enabled": "启用" if var_name.startswith("sync") else "启用",
                        "delete_orphaned": "删除孤立文件",
                        "direction": "同步方向",
                        "import_references": "导入引用来源",
                        "max_sources_total": "来源总数限制",
                        "monitor_interval_minutes": "监控间隔",
                        "max_file_size_mb": "最大文件大小",
                        "wechat_webhook": "企业微信Webhook",
                        "smtp_server": "邮箱服务器",
                        "smtp_port": "邮箱端口",
                        "sender_email": "发件邮箱",
                        "email_password": "邮箱授权码",
                        "recipient_email": "收件邮箱",
                    }

                    config_key = key_mapping.get(key, key)

                    # 处理布尔值
                    if isinstance(var, tk.BooleanVar):
                        value = "true" if var.get() else "false"
                    else:
                        value = var.get()

                    # 确定section名称
                    section_mapping = {
                        "project": "基础设置",
                        "book_plan": "基础设置",
                        "output": "基础设置",
                        "log": "基础设置",
                        "notebooklm": "NotebookLM",
                        "generation_mode": "生成模式",
                        "content": "内容生成",
                        "book_format": "专著格式",
                        "chapter": "章节撰写",
                        "sync": "同步设置",
                        "research": "DeepResearch",
                        "file": "文件处理",
                        "notification": "通知设置",
                    }

                    config_section = section_mapping.get(section, section)

                    try:
                        parser.set(config_section, config_key, value)
                    except Exception:
                        pass  # 忽略不存在的section/key

            # 保存到文件
            with open(self.config.config_path, 'w', encoding='utf-8') as f:
                parser.write(f)

            self._log("配置已保存", "SUCCESS")
            messagebox.showinfo("成功", "配置已保存！")

        except Exception as e:
            self._log(f"保存配置失败: {e}", "ERROR")
            messagebox.showerror("错误", f"保存配置失败: {e}")

    def _on_open_output(self):
        """打开输出目录"""
        import subprocess
        output_dir = self.config.output_dir
        if output_dir.exists():
            subprocess.run(['explorer', str(output_dir)])
        else:
            messagebox.showwarning("提示", "输出目录不存在")

    def run(self):
        """运行GUI"""
        self._log("GUI 已启动，等待用户操作...", "INFO")
        self.root.mainloop()


def launch_gui():
    """启动GUI应用"""
    app = AutoWriteBookGUI()
    app.run()


if __name__ == "__main__":
    launch_gui()
