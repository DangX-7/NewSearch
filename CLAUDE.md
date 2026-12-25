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
- 全校数据 + 学院选择：`teachers` 表加 `school`/`college`；新建 `data/colleges.json`（23 个学院 + teacher_urls）；通用爬虫 `crawler/crawl_all.py`（自动翻页、卡片页 `crawl_cards`、`clean_name` 清洗日期/括号/描述）；`crawler/crawl_new.py` 按学院名补爬并合并。已入库 **975 位、23 个学院全覆盖**。前端输入框上方加「学校→学院」下拉（跟随输入框移动），`/ask` 传 `college` 过滤；`search.py` 自动识别问题里的学院名（`detect_college`）；`Source` 加 `college`，卡片显示学院；`/directions?college=` 支持按学院分组（数学学院仍 7 大方向，其他学院整院一组）；`/recommend` 加 `college` 过滤、结果含学院；`rag.py` 结果达到上限时提示模型"还有更多，建议缩小范围"；重建数据库时用 `data/teachers.json` 恢复了数学学院被重爬覆盖的清洗字段。
- 补齐最后 3 个学院：`crawl_text_list`（纯文字名单解析，国安/机器人：`教授：张三 李四` 格式，支持字间空格、括号注释）；音乐舞蹈学院走教师详情链接（`link_regex`）。文字名单一张页多位老师，`url` 加 `#姓名` 保证唯一入库。国安 34、机器人 40、音乐舞蹈 47 人。
- 去掉研究方向分类（用户觉得太乱）：删掉 `main.py` 的 `BIG_DIRECTIONS`/`_classify` 和 `/direction_intro` 接口；`/directions` 只按学院分组（指定学院直接返回该院全部导师）；前端「方向」页签选学院后直接展示导师卡片，不再显示方向标签云/方向简介（后来学院标签云也去掉了，只剩学院下拉 + 导师卡片）。
- 数据清洗：`clean_name` 增加去掉姓名末尾的职称残留（"刘超副"→"刘超"，生医 15 人）；删掉 3 条非人名脏条目（院长信箱/书记信箱）；重建数据库后 972 条。
- 研究方向大清洗：`clean_direction` + `DIR_STOP_WORDS`（截掉混进来的个人简介/代表性成果/科研项目/经历/兼职/近年毕业去向等正文，去掉序号小标题、「主要/包括」尾巴）；`extract_direction` 支持「研究领域」并跳过「研究领域及方向」标题、去掉过宽的「教育」截断词；用 intro 重算所有非数学学院方向（数学保留原人工清洗数据）；教育学院原先 5 条是专业名（假记录），新建 `crawler/crawl_jyxy.py` 从 8 个学科页解析真导师名单 → 36 人，重建数据库 1003 条。体检：0 异常姓名、0 方向>80 字、0 方向含可疑词、0 url 重复。二次清洗：方向去掉开头「(主要/长期)从事」「包括：」和结尾「…的研究 / 等研究 / 研究工作 / 方面」，防止「谌先敢」那种「…近年毕业硕士研究生去向…」混进来（新增截断词：近年毕业/去向/毕业/研究内容）。
- 修复追问乱推：`rag.py` `_context_teacher_names`（从历史里「[本条回答引用的导师资料]」提取上一位导师，仅当问题含成果/邮箱/方向/他/她等追问词时生效；**只认 1~2 位导师的回答，大名单回答跳过继续往前找**）→ `search_teachers(context_names=...)` 名字命中后优先用上文导师；`search.py` 新增 `ATTRIBUTE_WORDS`（成果/论文/项目/邮箱/电话/职称/简介等单独出现时不走关键词 LIKE，避免捞出全库无关老师）。
- 不跨学院 + 信息卡片：`search.py` 新增 `college_of_names`，`rag.ask` 在未指定学院时若上文回答的导师同属一个学院则沿用该学院（同一对话锁定学院）；前端 `assistantDOM` 改为**所有来源（包括单个导师）都渲染成信息卡片**（原单导师只显示一行来源链接）。
- 同名导师串校 bug 修复：`/directions` 原先把导师信息存进「姓名 → 信息」字典，全校有 75+ 个同名（如生医/音乐都有「周慧」），导致生医页面显示成音乐 周慧的数据。改为按行构造字典（`_row_to_teacher`），不再按姓名去重。
- 长方向压缩：新增 `crawler/compress_directions.py`（DeepSeek 把 >40 字的方向压成 ≤25 字短语，结果存 `data/direction_override.json` 可复用；截断时在最后一个「、」处切避免半截词）；`clean_name` 增加去掉「博士/硕士」尾缀（李正义博士→李正义 等 3 人）；`DIR_STOP_WORDS` 加「主要教授」等。重建数据库 1003 条：0 方向>40 字、0 含「从事」、0 名字带职称尾缀。
- 口语化提问检索：`search.py` STOPWORDS 增加「给我/所有/相关/信息/搞/从事/关于/领域」等口语词，`clean_query` 改为长词优先删除（「给我所有搞机器学习相关的老师信息」→ 关键词「机器学习」）；`rag.ask` 在限定学院时给模型的提示追加「只能回答该学院导师，历史里其他学院忽略」（修用户截图：选了数学学院却答出计算机学院老师、且无卡片）。
- 前端美化：新增 `upgradeSelect()` 把原生 `<select>` 升级为自定义下拉（.cselect 按钮 + 浮层菜单、选中打勾、hover 高亮、滚动条、底部 scope-bar 菜单向上弹出），已应用到学校/学院选择器、方向页学院下拉、推荐/套磁信目标下拉；`<head>` 加 `<link rel="icon" href="/logo.png">` 让浏览器标签页显示 logo。自定义下拉按钮与菜单等宽（`fitWidth()` 按最长选项文字算宽度），修复菜单 `hidden` 类没切换导致选项不显示。
- 写套磁信入口调整：卡片里去掉了「写套磁信」按钮（卡片底部只剩 ☆ 与 对比，右对齐）；左侧栏新增「写套磁信」按钮，弹窗里新增「选择学院 → 选择导师」两个下拉（`/directions?college=` 取该院导师），未选导师时点生成提示「请先选择学院和导师」。
- 套磁信模板重做：参考网上常见范文（主题「【考研自荐】姓名-本科院校-专业-初试分数」、称呼按职称、自我介绍→学术关联→能力举证→规划+问名额→附简历→落款，约 300 字）；`rag.draft_email` 提示词硬约束「不得编造任何学校/机构/论文/奖项（未填信息用 [ ] 占位，目标院校写 [目标院校]）」（之前生成出「南开大学」这种幻觉）；弹窗下方礼仪提示同步更新；弹窗表单下拉样式选择器加 `.cselect > .cselect-btn` 提高优先级（防被 .email-form button 黑色样式覆盖）。
- 写套磁信改版（用户反馈 AI 生成把填的信息丢了）：去掉 AI 起草表单（学校/专业/兴趣/背景 + 生成草稿），改成「选学院→选导师→显示导师邮箱（带复制按钮）」，并上传两份 Word（个人简历 / 套磁信模板，仅校验 .doc/.docx 并显示文件名，发邮件时自作为附件）；前端不再调 `/draft_email`（后端接口保留）。
- AI 合并简历+模板：`rag.merge_email_draft()`（按模板结构，用简历真实信息填占位符、融入成绩/竞赛亮点、结合导师方向，不编造）；`main.py` 新增 `POST /merge_email`（接收两个 .docx 的 base64：`_docx_text_from_b64` 用 zipfile 解析 word/document.xml 提文本，无需 python-docx；.doc 返回提示另存 .docx）；前端弹窗加「AI 生成套磁信（合并简历与模板）」按钮 + 结果区 + 复制按钮（仅 .docx，换导师/学院清空结果）。
- 侧栏「最近」历史增强：每条对话 hover 显示 ✎重命名 / ↑置顶(↓取消) / ×删除；重命名是原地输入框（Enter/失焦保存、Esc 取消），标题做 HTML 转义；置顶对话排最前并带「置顶」小标签（存 localStorage 的 `pinned` 字段）。
- 套磁信生成失败的 debug：email 模块重写时漏了 `emailTarget` 声明/赋值导致点击「AI 生成套磁信」空白，已补回 `let emailTarget = null;` 和 `emailTarget = t;`；`rag.merge_email_draft` 提示词改为更自然（temperature 0.7）。
- 前端拆分：`frontend/index.html` 拆为 `index.html`（HTML 结构）+ `style.css`（原 `<style>` 内容）+ `app.js`（原 `<script>` 内容），`main.py` 新增 `/style.css`、`/app.js` 两个 FileResponse 接口；功能不变，GitHub 语言统计可显示 HTML/CSS/JavaScript/Python 四种。
- 准备线上部署（GitHub Pages 前端 + Render 后端）：前端资源引用改成相对路径（适配 Pages 的 `/NewSearch/` 子路径）；新增 `frontend/config.js`（`window.API_BASE`，本地留空走同源，线上填 Render 后端地址），`app.js` 里 6 处 `fetch` 前统一加 `API_BASE`；`main.py` 加 `/config.js` 路由；`rag.py` 给 `DEEPSEEK_BASE_URL`/`DEEPSEEK_MODEL` 加默认值（云端只需配 `DEEPSEEK_API_KEY`）；新增 `render.yaml`（Render Blueprint：构建时装依赖 + `save_db.py` 建库，启动 uvicorn）；新增 `.github/workflows/pages.yml`（push 时把 `frontend/` 发布到 GitHub Pages）。待用户在 Render 部署后把后端地址填进 `config.js`。

---

## 待办事项
- [x] 确认 DeepSeek API key 可用（用户提供，填进 .env）
- [x] 阶段0：搭建环境、建立目录结构
- [x] 阶段1：定位学院官网、编写爬虫
- [x] 阶段2：关键词检索 + DeepSeek 生成（先不做 embedding）
- [x] 阶段3：FastAPI 后端接口
- [x] 阶段4：前端界面 + 联调
- [x] 阶段5：测试与优化
