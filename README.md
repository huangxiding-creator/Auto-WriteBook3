# Auto-WriteBook3

专著初稿自动写作工具 - 基于 Google NotebookLM 的智能写作系统

## 功能特性

1. **自动登录认证** - 通过浏览器登录 Google 账户，支持登录态持久化
2. **笔记本管理** - 根据 BookPlan 目录自动创建笔记本
3. **批量上传** - 将原始资料批量上传到对应笔记本
4. **处理监控** - 自动监控文件处理进度
5. **对话配置** - 自动配置笔记本的对话风格和角色
6. **目录生成** - 自动生成专著目录框架
7. **Deep Research** - 智能补全信息缺口（遍历所有章节，导入研究报告为来源）
8. **章节撰写** - 逐节生成专著内容（使用目录框架中的节标题）
9. **合并导出** - 合并生成最终 DOCX 成果
10. **进度通知** - 企业微信和邮件实时通知

## 项目结构

```
e:/Auto-WriteBook3/
├── src/
│   ├── orchestrator.py      # 主流程协调器
│   ├── notebook_client.py   # NotebookLM 客户端封装
│   ├── config.py            # 配置管理
│   ├── models.py            # 数据模型
│   ├── notify.py            # 通知管理
│   ├── validators.py        # 数据验证
│   └── utils/
│       └── content_provider.py
├── notebooklm-py/           # notebooklm-py 库
├── config.ini              # 配置文件
├── BookPlan/               # 原始资料目录
├── Downloads/              # 输出目录
└── logs/                   # 日志目录
```

## 工作流程

1. **Step 1**: 登录 NotebookLM
2. **Step 2**: 创建笔记本
3. **Step 3**: 上传原始资料
4. **Step 4**: 监控处理进度
5. **Step 5**: 配置对话设置
6. **Step 6**: 生成专著目录框架
7. **Step 7**: Deep Research 补全信息缺口（增强版）
8. **Step 8**: 逐节撰写章节内容
9. **Step 9**: 合并生成最终 DOCX 文件
10. **Step 10**: 发送完成通知

## Deep Research 增强功能

- 遍历专著目录框架中所有章节标题
- 分析每个章节的信息缺口
- 将研究报告导入为来源
- 来源数量达到300时自动停止
- 自动移除上传失败的来源

## 注意事项

1. **编码问题**：Windows 控制台使用 GBK 编码，程序会自动处理 UTF-8 输出
2. **Playwright**：首次登录需要安装 Playwright Chromium 浏览器
3. **认证过期**：Google 认证可能会过期，需要重新登录
4. **网络要求**：需要能够访问 Google NotebookLM

## 开发信息

- 基于 `notebooklm-py` 库开发
- 支持异步操作
- 模块化设计，易于扩展

## License

MIT License
