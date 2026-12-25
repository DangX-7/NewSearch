# -*- coding: utf-8 -*-
"""
FastAPI 后端：把 RAG 能力包装成网页接口（API）。

启动方式：cd 到项目根目录，执行
    py -m uvicorn backend.main:app --reload

启动后：
  - 接口文档（自动生成，能直接在网页上试）：http://127.0.0.1:8000/docs
  - 问问题接口：POST http://127.0.0.1:8000/ask
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List

from backend.rag import ask, draft_email, merge_email_draft

import re
import io
import json
import base64
import html
import sqlite3
import zipfile
from collections import defaultdict

DB_PATH = "data/teachers.db"

app = FastAPI(
    title="NewSearch",
    description="基于真实导师资料的 RAG 问答接口",
)

# 允许跨域（开发阶段全放开，方便前端从别处调用；上线前应收紧）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---- 数据模型：用 pydantic 定义"请求/响应长什么样"，FastAPI 据此自动生成文档 ----
class HistoryMessage(BaseModel):
    role: str      # "user" 或 "assistant"
    content: str   # 消息内容


class AskRequest(BaseModel):
    question: str  # 用户当前的问题
    history: List[HistoryMessage] = []  # 之前的对话历史（可选，用于多轮对话）
    college: str = ""  # 指定学院（空 = 全校范围检索）


class Source(BaseModel):
    name: str            # 导师姓名
    title: str = ""      # 职称（可能为空）
    direction: str = ""  # 研究方向（可能为空）
    email: str = ""      # 邮箱（可能为空）
    intro: str = ""      # 简介（全文，对比/详情用）
    url: str = ""        # 主页链接
    college: str = ""    # 所在学院


class AskResponse(BaseModel):
    answer: str                 # AI 生成的答案
    sources: List[Source] = []  # 答案引用的来源


class RecommendRequest(BaseModel):
    direction: str = ""   # 感兴趣的方向
    goal: str = ""        # 读博 / 就业 / 竞赛
    college: str = ""     # 限定学院（空 = 全部学院）


class DraftEmailRequest(BaseModel):
    name: str             # 导师姓名
    title: str = ""       # 职称
    direction: str = ""   # 研究方向
    goal: str = ""        # 考研 / 考博
    school: str = ""      # 学生学校
    major: str = ""       # 学生专业
    interest: str = ""    # 感兴趣方向
    background: str = ""  # 补充背景（成绩、科研经历等）


class MergeEmailRequest(BaseModel):
    name: str             # 导师姓名
    title: str = ""       # 职称
    direction: str = ""   # 研究方向
    email: str = ""       # 导师邮箱
    resume_b64: str = ""  # 个人简历（.docx 的 base64）
    template_b64: str = ""  # 套磁信模板（.docx 的 base64）


# ---- 接口 ----
@app.get("/")
def index():
    """首页：返回前端页面。"""
    return FileResponse("frontend/index.html")


@app.get("/logo.png")
def logo():
    """返回 logo 图标。"""
    return FileResponse("frontend/logo.png")


@app.get("/style.css")
def style_css():
    """返回前端样式表。"""
    return FileResponse("frontend/style.css", media_type="text/css")


@app.get("/app.js")
def app_js():
    """返回前端脚本。"""
    return FileResponse("frontend/app.js", media_type="application/javascript")


@app.get("/config.js")
def config_js():
    """返回前端配置（后端地址 API_BASE）。"""
    return FileResponse("frontend/config.js", media_type="application/javascript")


@app.get("/colleges")
def colleges():
    """返回学校/学院列表（读 data/colleges.json），供前端做选择器。"""
    try:
        with open("data/colleges.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"schools": []}


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest):
    """
    核心接口：接收 {question}，返回 {answer, sources}。
    answer 是 AI 生成的答案，sources 是答案引用的导师资料来源。
    """
    history = [{"role": h.role, "content": h.content} for h in req.history]
    answer, results = ask(req.question, history=history, college=req.college or None)
    sources = [
        Source(name=r[0], title=r[1] or "", direction=r[2] or "",
               email=r[3] or "", intro=r[4] or "", url=r[5],
               college=r[6] or "")
        for r in results
    ]
    return AskResponse(answer=answer, sources=sources)


def _row_to_teacher(r):
    """把数据库一行 → 前端要的导师字典。"""
    return {
        "name": r[0], "title": r[1] or "", "direction": r[2] or "",
        "intro": r[3] or "", "email": r[4] or "", "url": r[5] or "",
        "college": r[6] or "",
    }


@app.get("/directions")
def directions(college: str = ""):
    """按学院浏览导师：
    - college 为空：返回各学院分组（学院标签云用）
    - college 指定：直接返回该学院全部导师
    """
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT name, title, research_direction, intro, email, url, college FROM teachers"
    ).fetchall()
    conn.close()

    # 指定了学院 → 直接返回该学院全部导师（不再按研究方向分类）
    if college:
        rows = [r for r in rows if r[6] == college]
        teachers = [_row_to_teacher(r) for r in sorted(rows, key=lambda x: x[0])]
        return {"directions": [{"direction": college, "teachers": teachers}]}

    # 没指定学院 → 按学院分组（注意：不同学院可能有同名导师，不能按姓名去重，否则会串校）
    groups = defaultdict(list)
    for r in rows:
        if r[6]:
            groups[r[6]].append(r)
    result = sorted(
        ({"direction": k, "is_college": True,
          "teachers": [_row_to_teacher(r) for r in sorted(v, key=lambda x: x[0])]}
         for k, v in groups.items()),
        key=lambda x: -len(x["teachers"]),
    )
    return {"directions": result}


@app.post("/recommend")
def recommend(req: RecommendRequest):
    """画像推荐：按方向关键词 + 目标给导师打分排序。"""
    conn = sqlite3.connect(DB_PATH)
    sql = "SELECT name, title, research_direction, intro, college FROM teachers"
    params = []
    if req.college:
        sql += " WHERE college = ?"
        params.append(req.college)
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    kws = [k.strip() for k in re.split(r"[、，,;；/]", req.direction or "") if len(k.strip()) >= 2]
    out = []
    for name, title, direction, intro, college in rows:
        score = 0
        reasons = []
        for kw in kws:
            if kw in (direction or ""):
                score += 3
                reasons.append(f"研究方向含「{kw}」")
            elif kw in (intro or ""):
                score += 1
                reasons.append(f"简介涉及「{kw}」")
        if req.goal == "读博":
            if title == "教授":
                score += 3
                reasons.append("教授（适合读博）")
            elif title == "副教授":
                score += 2
                reasons.append("副教授")
        elif req.goal == "竞赛":
            # 简介里出现竞赛指导/获奖信号，说明有带学生打竞赛的经历
            if any(k in (intro or "") for k in ["MCM", "ICM", "挑战杯", "学科竞赛", "竞赛获奖"]):
                score += 3
                reasons.append("有学科竞赛指导/获奖经历")
        elif req.goal == "就业":
            # 简介里出现实践/企业等信号，偏应用、可能有实习/企业联系（数据较缺，属弱信号）
            if any(k in (intro or "") for k in ["实践", "企业", "产学研", "实习", "基地", "校企", "实训"]):
                score += 2
                reasons.append("偏应用、有实践/企业联系")
        if score > 0:
            out.append({"name": name, "title": title or "", "college": college or "",
                        "direction": direction or "", "score": score, "reasons": reasons})
    out.sort(key=lambda x: -x["score"])
    return {"recommendations": out[:10]}


@app.post("/draft_email")
def draft_email_endpoint(req: DraftEmailRequest):
    """生成套磁邮件草稿：基于导师真实方向 + 学生背景。"""
    try:
        draft = draft_email(req.name, req.title, req.direction,
                            req.goal, req.school, req.major,
                            req.interest, req.background)
    except Exception:
        draft = "生成失败，请稍后重试。"
    return {"draft": draft}


def _docx_text_from_b64(b64):
    """从 base64 的 .docx 里提取纯文本（docx 本质是 zip，读取 word/document.xml）。
    不是合法 docx 返回 None。"""
    try:
        data = base64.b64decode(b64 or "")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception:
        return None
    paras = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
    lines = []
    for p in paras:
        texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, re.S)
        line = html.unescape("".join(texts)).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


@app.post("/merge_email")
def merge_email_endpoint(req: MergeEmailRequest):
    """AI 合并「个人简历 + 套磁信模板」生成最终套磁信。"""
    resume = _docx_text_from_b64(req.resume_b64)
    if resume is None:
        return {"error": "个人简历读取失败：请上传 .docx 格式（旧版 .doc 请先用 Word 另存为 .docx）"}
    template = _docx_text_from_b64(req.template_b64)
    if template is None:
        return {"error": "套磁信模板读取失败：请上传 .docx 格式（旧版 .doc 请先用 Word 另存为 .docx）"}
    if not resume.strip() or not template.strip():
        return {"error": "Word 文件里没有读到文字内容，请检查文件"}
    try:
        draft = merge_email_draft(req.name, req.title, req.direction, req.email, resume, template)
    except Exception as e:
        return {"error": "生成失败：" + str(e)}
    return {"draft": draft}
