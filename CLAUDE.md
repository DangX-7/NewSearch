# CLAUDE.md — 开发协作说明

> 本文件是 Claude Code 在本项目中的工作规范，每次对话我都会先读它。

## 项目概况
- 项目：**AI 导师学术搜索**（Web 应用）
  - 用户用自然语言查询研究生导师的学术水平、职称、研究方向等信息
  - 基于 RAG：检索真实资料 + 大模型生成，答案标注来源、不编造
- 范围（MVP）：**中南民族大学 · 数学与统计学学院**（一个学院）
- 技术栈：Python + FastAPI（后端）、HTML/CSS/少量 JS（前端）、SQLite（数据）、Chroma（向量库）、DeepSeek API（大模型）、本地 BGE（embedding）
- 负责人：一名独立 Web 开发的大学生（会 C++/Python，初学者，中文交流）

## 环境备忘（本机）
- 项目位置：**D:\Projct\Main**（已从 C 盘迁出，C 盘空间紧张）
- 命令行 `python` 指向 Python 2.7，**必须用 `py` 启动器**（Python 3.8）
- 装库：`py -m pip install <包> -i https://pypi.org/simple`（默认清华源连不上）
- C 盘空间紧张：模型文件、数据、依赖等大文件一律放 **D 盘**
- 系统里有一个**旧的 `DEEPSEEK_API_KEY` 环境变量（已失效）**，会覆盖 `.env` 的值；代码里要用 `load_dotenv(override=True)` 让 `.env` 优先（建议用户去 Windows 环境变量里删掉那个旧的）
- `requirements.txt` 只能写 ASCII（写中文注释会导致 pip 用 GBK 读取报错 `UnicodeDecodeError`）
- `openai` 库被 pip 自动锁到 2.2.0（Python 3.8 太老，装不了最新版）
- Python 3.8 不支持 `list[X]`/`dict[X]` 这种类型注解写法，要用 `typing.List[X]`（否则报 `'type' object is not subscriptable`）
- 启动 uvicorn 用 `py -m uvicorn`（`uvicorn.exe` 不在 PATH）；Windows 下 curl 塞中文 JSON 会乱码，测试用 Python requests 发请求

## 开发流程（必须遵守）
1. **一步步来，不一口气完成**：每次只做一个小步骤，做完先展示结果、与用户确认，再进入下一步。
2. **先确认再动手**：技术选型、方案取舍、删除/覆盖文件、对外发布等，先问清楚再做。
3. **需求优先**：需求不明确时先和用户沟通，不擅自假设。
4. **涉及新技术先解释**：用到的技术（RAG、embedding、前后端等）要用大白话给用户讲明白。
5. **每次完成后更新日志**：见下方「开发日志与待办」。

## 目录结构
- `docs/`：项目文档（开发需求、技术栈、设计规范、开发计划）
- `crawler/`、`backend/`、`frontend/`、`data/`：后续开发时建立
- 其余按实际项目组织

## 开发日志与待办
- 我每完成一步，就更新本文件末尾的「开发日志」和「待办事项」。
- 待办用 `- [ ]`（未完成）/ `- [x]`（已完成）标记，保持最新。

## 语言
- 交流与文档统一用简体中文，代码注释可用中文。

## 安全
- API key 等密钥用环境变量/`.env` 管理，不写死在代码里、不提交到仓库。

---

## 开发日志

### 2026-12-24
- 建立 CLAUDE.md（开发流程 + 日志机制）。
- 确定项目方向：AI 导师学术搜索（RAG 语义搜索）。
- 确定范围：中南民族大学数学与统计学学院；数据从官网爬取。
- 确定技术栈：FastAPI + SQLite + Chroma + DeepSeek API + 本地 BGE embedding。
- 建立 docs/ 标准文档（需求、技术栈、设计规范、开发计划）。
- 项目目录从 C 盘迁到 D 盘：`D:\Projct\Main`。
- 【阶段0 完成】建好 crawler/backend/frontend/data 目录；装齐依赖（fastapi、uvicorn、requests、beautifulsoup4、python-dotenv、openai）；配置 `.env`（含真实 key）+ `.gitignore` + `.env.example`；DeepSeek API key 验证通过。
- 【阶段1 完成】定位学院官网 `scuec.edu.cn/math` + 导师队伍栏目（28 人）；编写爬虫 `crawler/crawl.py`（列表页+个人主页两层抓取，含字段正则提取）；数据入库 SQLite `data/teachers.db`（表 `teachers`，url 唯一去重）；数据清洗规则（`clean_text`/`clean_direction`：去"主要从事"前缀、碎空格、"等/方面/研究"尾巴）+ 4 条人工修正方向。数据缺口：职称 3 人、邮箱 4 人页面未提供，诚实留空。
- 【阶段2 完成】关键词检索 + DeepSeek 生成（RAG 核心）跑通：`backend/search.py`（LIKE 关键词检索，去停用词/多关键词 OR）+ `backend/rag.py`（检索结果拼提示词 → DeepSeek 生成带来源答案，系统提示词约束"不编造、标注来源"）。实测：多关键词、资料缺失时诚实回答"未找到"。embedding 语义检索留到 MVP 跑通后再加。
- 【阶段3 完成】FastAPI 后端：`backend/main.py`（POST /ask 接口 + pydantic 数据模型 + CORS）；建 `backend/__init__.py` 成包；`rag.py` 兼容两种导入方式。启动 `py -m uvicorn backend.main:app --reload`，接口文档 `/docs`。已用 TestClient + 真起服务器（requests POST）双重验证。
- 【阶段4 完成】前端界面：`frontend/index.html`（单页：搜索框+答案+来源，白底浅蓝、简易 markdown 渲染）；`main.py` 首页 `/` 返回前端页面。前后端联调通过。完整链路 网页→FastAPI→RAG→SQLite 已跑通。
- 升级为多轮对话：`rag.py` ask() 支持 history 参数（拼接历史+检索上下文，无检索时也正常对话）；`main.py` /ask 接收 history；前端把对话历史（assistant 附「引用的导师资料」）发给后端，能理解"他/她/他们"指代追问。前端另加：深色/浅色主题切换、左侧历史栏（对话压缩成一条、点"新对话"才新建）、侧栏拖动伸缩、历史存 localStorage。
- 溯源内联（已移除）：原先答案里的「（导师名）」会自动变成可点击链接跳导师主页，用户反馈括号加链接显得乱，已去掉 `linkifyCitations`。同时改 `rag.py` 的 SYSTEM_PROMPT：AI 不再在正文里加「（导师名）」括号标注、也不在每个小节重复姓名，涉及多位导师时直接写姓名（不带括号）；并要求回答精炼、只提炼核心信息（职称/方向/代表性成果/邮箱等），不复述资料全文、不逐条罗列。
- 【阶段5 完成】检索优化：重写 `search.py` 为四层检索（名字命中→职称筛选→列出所有→关键词 LIKE）；修复「有哪些教授」「机器学习方向有哪些导师」「有多少导师」「人名埋长句」等 bug。新增浏览功能（简单版）：方向全景图 `/directions`、画像推荐 `/recommend`，前端侧栏「浏览」弹窗两页签。剩余语义限制（"人工智能"匹配不到"AI/机器学习"、"统计学"命中过宽）待 embedding 语义检索解决。
- 浏览功能优化：删掉相似导师；方向从 58 个碎片关键词整合为 7 个大方向（`main.py` 里 `BIG_DIRECTIONS` 特征词归类表，`_classify` 归并）；方向展开后先显示 DeepSeek 生成的简介（`rag.py` `direction_intro` + `/direction_intro` 接口带内存缓存），再显示导师卡片。
- 新增两功能（简单版）：① 套磁邮件——导师卡片「写套磁信」按钮，填学生背景后 `/draft_email`（`rag.py` `draft_email`）生成带占位符的邮件草稿 + 礼仪提示；② 收藏名单——卡片 ☆ 收藏、侧栏「我的候选」弹窗（预设状态：未处理/已发邮件/等回复/已回复），localStorage 存（`FAV_KEY`，暂不登录）。反馈按钮用户嫌影响体验，已移除。
- 画像推荐目标评分：去掉「偏好」字段；目标下拉加「竞赛」；`/recommend` 按目标加分——读博（教授/副教授）、竞赛（简介含 MCM/ICM/挑战杯/学科竞赛/竞赛获奖）、就业（简介含实践/企业/产学研等弱信号）。注意：数据库里没有「实习」字段，就业/实习只能靠弱信号近似。

---

## 待办事项
- [x] 确认 DeepSeek API key 可用（用户提供，填进 .env）
- [x] 阶段0：搭建环境、建立目录结构
- [x] 阶段1：定位学院官网、编写爬虫
- [x] 阶段2：关键词检索 + DeepSeek 生成（先不做 embedding）
- [x] 阶段3：FastAPI 后端接口
- [x] 阶段4：前端界面 + 联调
- [x] 阶段5：测试与优化
