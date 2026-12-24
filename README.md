# NewSearch

基于 RAG 的「导师学术搜索」Web 应用：用自然语言查询研究生导师的职称、研究方向、学术成果等信息。答案基于真实资料生成、标注来源、不编造。

数据来源：中南民族大学 · 数学与统计学学院官网（28 位导师）。

## 功能

- 💬 **自然语言问答**：支持多轮对话，能理解「他 / 她 / 这个老师」等指代
- 🃏 **结构化卡片**：多导师结果按职称排序、可展开、可对比
- 🧭 **浏览**：方向全景图（7 大方向 + AI 简介）、画像推荐（读博 / 就业 / 竞赛）
- ✉️ **套磁邮件**：基于导师真实方向 + 学生背景生成邮件草稿（带占位符）
- ⭐ **收藏 / 候选名单**：本地存储，可标记「已发邮件 / 等回复」等状态

## 技术栈

- 后端：Python + FastAPI
- 检索：SQLite + 关键词检索（四层检索：名字命中 → 职称筛选 → 列出所有 → 关键词）
- 生成：DeepSeek API（`deepseek-chat`，OpenAI 兼容接口）
- 前端：原生 HTML / CSS / JS（单页，黑白双主题）

## 快速开始

1. 安装依赖

   ```bash
   py -m pip install -r requirements.txt
   ```

2. 配置密钥：复制 `.env.example` 为 `.env`，填入你的 DeepSeek API Key

   ```bash
   cp .env.example .env   # Windows 手动复制重命名即可
   ```

3. 准备数据：把 `data/teachers.json` 导入 SQLite

   ```bash
   py crawler/save_db.py
   ```

4. 启动后端

   ```bash
   py -m uvicorn backend.main:app --reload
   ```

5. 打开浏览器访问 <http://127.0.0.1:8000>

## 目录结构

```
NewSearch/
├── backend/           # FastAPI 后端（检索、RAG、生成）
│   ├── main.py        # 接口（/ask、/directions、/recommend、/draft_email 等）
│   ├── search.py      # 关键词检索（四层检索）
│   └── rag.py         # DeepSeek 生成 + 系统提示词
├── frontend/          # 前端（单页 index.html）
├── crawler/           # 爬虫（官网数据抓取 + 入库）
├── data/              # teachers.json（数据源，已入库的 .db 不提交）
├── docs/              # 需求、技术栈、设计规范文档
└── CLAUDE.md          # 项目开发协作说明
```

## 说明

- 本项目为学习 / 演示项目，导师数据来自学院官网公开信息
- `.env` 含 API 密钥，已通过 `.gitignore` 排除，请勿提交
- 检索目前为关键词匹配，存在语义限制（如「人工智能」匹配不到「AI / 机器学习」），后续可接入 embedding 语义检索
