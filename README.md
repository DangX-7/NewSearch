# NewSearch

基于 RAG 的「导师学术搜索」Web 应用：用自然语言查询研究生导师的职称、研究方向、联系方式等信息。答案基于官网真实资料生成、标注来源、不编造。

数据来源：中南民族大学官网公开师资信息 —— **23 个学院、1003 位教师**。

## 功能

- 💬 **自然语言问答**：支持多轮对话，能理解「他 / 她 / 这个老师」等指代与追问
- 🏫 **学校 / 学院选择**：按学院限定检索，同一对话内不跨学院
- 🃏 **信息卡片**：所有检索到的导师都以结构化卡片展示（职称、学院、研究方向、主页、收藏、对比）
- 🧭 **浏览**：
  - 方向：按学院查看该院全部导师（按职称排序）
  - 画像推荐：按「感兴趣方向 + 目标（读博 / 就业 / 竞赛）」推荐导师
- ✉️ **写套磁信**：选学院 → 选导师 → 显示导师邮箱（可复制）；上传「个人简历 + 套磁信模板」两份 Word（.docx），AI 合并生成最终套磁信
- ⭐ **我的候选**：收藏导师并标记状态（未处理 / 已发邮件 / 等回复 / 已回复），本地存储
- 🕘 **对话历史**：自动保存、可重命名、可置顶、可删除
- 🎨 黑白双主题（浅色 / 深色可切换）

## 技术栈

- 后端：Python + FastAPI
- 检索：SQLite + 关键词检索（四层检索：名字命中 → 上文导师 → 职称筛选 → 列出所有 → 关键词）+ 学院自动识别
- 生成：DeepSeek API（`deepseek-chat`，OpenAI 兼容接口）
- 前端：原生 HTML / CSS / JS（单页，黑白双主题，自定义下拉框）

## 快速开始

1. 安装依赖

   ```bash
   py -m pip install -r requirements.txt
   ```

2. 配置密钥：复制 `.env.example` 为 `.env`，填入你的 DeepSeek API Key

   ```bash
   cp .env.example .env   # Windows 手动复制重命名即可
   ```

3. 准备数据：把 `data/teachers_all.json` 导入 SQLite

   ```bash
   py crawler/save_db.py
   ```

4. 启动后端

   ```bash
   py -m uvicorn backend.main:app --reload
   ```

5. 打开浏览器访问 <http://127.0.0.1:8000>

## 在线部署（GitHub Pages + Render）

GitHub Pages 只能托管静态网页，Python 后端需要另放到云平台（这里用免费的 Render）：

1. **后端（Render）**：Render 控制台 → New + → Blueprint → 选择本仓库 → 按 `render.yaml` 提示填入 `DEEPSEEK_API_KEY` → Apply，部署完成后得到一个 `https://xxx.onrender.com` 地址（免费版 15 分钟无访问会休眠，首次访问要等约 1 分钟唤醒）。
2. **前端（GitHub Pages）**：仓库 Settings → Pages → Source 选 **GitHub Actions**；之后推送到 `master` 会由 `.github/workflows/pages.yml` 自动把 `frontend/` 发布到 GitHub Pages。
3. **连接前后端**：把 `frontend/config.js` 里的 `window.API_BASE` 改成 Render 的后端地址（本地开发留空即可），再推送一次。

## 目录结构

```
NewSearch/
├── backend/           # FastAPI 后端
│   ├── main.py        # 接口（/ask、/colleges、/directions、/recommend、/merge_email 等）
│   ├── search.py      # 关键词检索（四层检索 + 学院识别 + 追问上下文）
│   └── rag.py         # DeepSeek 生成 + 系统提示词 + 套磁信合并
├── frontend/          # 前端（index.html 页面结构 + style.css 样式 + app.js 脚本）
├── crawler/           # 爬虫与数据处理
│   ├── crawl.py       # 数学与统计学学院专用爬虫
│   ├── crawl_all.py   # 通用爬虫（多学院、自动翻页、卡片页、文字名单）
│   ├── crawl_new.py   # 按学院名补爬并合并
│   ├── crawl_jyxy.py  # 教育学院专用（导师名单）
│   ├── compress_directions.py  # 用 DeepSeek 压缩过长的研究方向
│   └── save_db.py     # JSON → SQLite 入库
├── data/
│   ├── teachers_all.json   # 全校教师数据（1003 条）
│   ├── colleges.json       # 学院列表 + 官网 + 导师栏目配置
│   ├── direction_override.json  # 长方向压缩结果
│   └── teachers.db         # SQLite 数据库（.gitignore 排除，需自己生成）
├── docs/              # 需求、技术栈、设计规范文档
└── CLAUDE.md          # 项目开发协作说明
```

## 主要接口

| 接口 | 说明 |
|---|---|
| `POST /ask` | 问答：`{question, history, college}` → `{answer, sources}` |
| `GET /colleges` | 学校 / 学院列表 |
| `GET /directions?college=` | 某学院全部导师（或全部学院分组） |
| `POST /recommend` | 画像推荐：`{direction, goal, college}` |
| `POST /merge_email` | AI 合并简历 + 模板生成套磁信（两个 .docx 的 base64） |

## 说明

- 本项目为学习 / 演示项目，导师数据来自高校官网公开信息
- `.env` 含 API 密钥，已通过 `.gitignore` 排除，请勿提交
- 检索目前为关键词匹配，存在语义限制（如「人工智能」匹配不到「AI / 机器学习」），后续可接入 embedding 语义检索
- 「国家安全学院 / 机器人学院」官网只有文字名单，无研究方向、邮箱；个别学院页面未提供邮箱的导师也会留空
