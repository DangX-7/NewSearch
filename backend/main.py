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

from backend.rag import ask, direction_intro, draft_email

import re
import sqlite3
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


class Source(BaseModel):
    name: str            # 导师姓名
    title: str = ""      # 职称（可能为空）
    direction: str = ""  # 研究方向（可能为空）
    email: str = ""      # 邮箱（可能为空）
    intro: str = ""      # 简介（全文，对比/详情用）
    url: str = ""        # 主页链接


class AskResponse(BaseModel):
    answer: str                 # AI 生成的答案
    sources: List[Source] = []  # 答案引用的来源


class RecommendRequest(BaseModel):
    direction: str = ""   # 感兴趣的方向
    goal: str = ""        # 读博 / 就业 / 竞赛


class DraftEmailRequest(BaseModel):
    name: str             # 导师姓名
    title: str = ""       # 职称
    direction: str = ""   # 研究方向
    goal: str = ""        # 考研 / 考博
    school: str = ""      # 学生学校
    major: str = ""       # 学生专业
    interest: str = ""    # 感兴趣方向
    background: str = ""  # 补充背景（成绩、科研经历等）


# ---- 接口 ----
@app.get("/")
def index():
    """首页：返回前端页面。"""
    return FileResponse("frontend/index.html")


@app.get("/logo.png")
def logo():
    """返回 logo 图标。"""
    return FileResponse("frontend/logo.png")


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest):
    """
    核心接口：接收 {question}，返回 {answer, sources}。
    answer 是 AI 生成的答案，sources 是答案引用的导师资料来源。
    """
    history = [{"role": h.role, "content": h.content} for h in req.history]
    answer, results = ask(req.question, history=history)
    sources = [
        Source(name=r[0], title=r[1] or "", direction=r[2] or "",
               email=r[3] or "", intro=r[4] or "", url=r[5])
        for r in results
    ]
    return AskResponse(answer=answer, sources=sources)


# 大方向归类表：把爬取的碎片关键词按特征词归并成几个大方向（按顺序匹配，先具体后宽泛）
BIG_DIRECTIONS = [
    ("密码学与信息安全", ["密码", "编码理论", "可证明安全", "物联网", "区块链", "后量子", "序列设计"]),
    ("计算数学与反问题", ["反问题", "数值代数", "声波", "电磁波", "弹性波", "电阻抗", "断层成像", "数值算法"]),
    ("数据科学与人工智能", ["机器学习", "深度学习", "数据挖掘", "模式识别", "AI", "人工智能", "大数据", "数据分析", "网络数据", "服务计算", "生物信息", "知识发现", "机器感知"]),
    ("控制与优化", ["控制", "最优", "优化", "预测", "节能", "多智能体", "同步", "一致性", "参数辨识", "博弈"]),
    ("微分方程与动力系统", ["微分方程", "偏微分方程", "动力系统", "泛函分析", "调和分析", "Banach", "均匀化", "分数阶", "奇异摄动", "Boltzmann", "椭圆", "随机分析"]),
    ("概率统计", ["统计", "面板数据", "试验设计", "生物统计", "水文"]),
    ("经济与交叉应用", ["经济", "农业农村", "民族地区", "可持续发展"]),
]


def _classify(kw):
    """把单个方向关键词归到某个大方向，匹配不到就归「其他」。"""
    for big, words in BIG_DIRECTIONS:
        if any(w in kw for w in words):
            return big
    return "其他"


@app.get("/directions")
def directions():
    """方向全景图：把导师按研究方向归类成几个大方向，附导师卡片信息供前端展开。"""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT name, title, research_direction, intro, email, url FROM teachers WHERE research_direction != ''"
    ).fetchall()
    conn.close()
    # 名字 → 导师信息字典（同一导师可能属于多个方向，这里只存一份）
    info = {
        r[0]: {
            "name": r[0],
            "title": r[1] or "",
            "direction": r[2] or "",
            "intro": r[3] or "",
            "email": r[4] or "",
            "url": r[5] or "",
        }
        for r in rows
    }
    groups = defaultdict(list)
    for r in rows:
        for kw in re.split(r"[、，,;；/]", r[2]):
            kw = kw.strip()
            if len(kw) >= 2:
                groups[_classify(kw)].append(r[0])
    # 大方向按导师人数从多到少排，人数相同时「其他」垫底
    result = sorted(
        ({"direction": k, "teachers": [info[n] for n in sorted(set(v))]} for k, v in groups.items()),
        key=lambda x: (-len(x["teachers"]), x["direction"] == "其他"),
    )
    return {"directions": result}


# 方向简介的内存缓存：同一个方向只让 DeepSeek 生成一次，避免重复花钱/变慢
_intro_cache = {}


@app.get("/direction_intro")
def direction_intro_endpoint(name: str):
    """返回某个研究方向的一句话简介（调用 DeepSeek 生成，带缓存）。"""
    if name not in _intro_cache:
        try:
            _intro_cache[name] = direction_intro(name)
        except Exception:
            _intro_cache[name] = ""
    return {"intro": _intro_cache[name]}


@app.post("/recommend")
def recommend(req: RecommendRequest):
    """画像推荐：按方向关键词 + 目标给导师打分排序。"""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT name, title, research_direction, intro FROM teachers"
    ).fetchall()
    conn.close()
    kws = [k.strip() for k in re.split(r"[、，,;；/]", req.direction or "") if len(k.strip()) >= 2]
    out = []
    for name, title, direction, intro in rows:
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
            out.append({"name": name, "title": title or "",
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
