# -*- coding: utf-8 -*-
"""
RAG 演示脚本：提问 → 关键词检索 → DeepSeek 生成带来源的答案。

用法（两种）：
  1) 交互模式：cd 到项目根目录，执行  py backend/rag.py
     然后不停地输入问题，输入 quit 退出。
  2) 单次模式：py backend/rag.py "哪些老师研究偏微分方程？"
     适合测试，直接答一条就退出。
"""
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
from openai import OpenAI

# 兼容两种运行方式：
#   - 被 uvicorn 当作 backend.rag 模块导入时，用 backend.search
#   - 直接 py backend/rag.py 运行时，backend 不在搜索路径里，退回 search
try:
    from backend.search import search_teachers, college_of_names
except ImportError:
    from search import search_teachers, college_of_names

# 让 .env 优先于系统环境变量（之前踩过坑）
load_dotenv(override=True)

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL"),
)
MODEL = os.getenv("DEEPSEEK_MODEL")

# 系统提示词：既支持多轮对话（结合上下文），又严格约束"不编造、标注来源"
SYSTEM_PROMPT = (
    "你是「NewSearch」导师搜索助手，帮考研/考博学生查询导师信息。请遵循：\n"
    "1. 回答导师相关事实（职称、研究方向、学术水平等）时，只依据【检索到的导师资料】"
    "或【对话历史】里已经提过的信息，绝不编造、不凭常识补充。\n"
    "2. 本轮既没检索到资料、历史里也没有时，明确说「未找到相关信息」。\n"
    "3. 回答里禁止出现「（人名）」这种括号（比如「（马涛）」），也不要在小标题或每段结尾标注姓名；"
    "需要区分多位导师时直接在句子里写姓名（不带括号）。来源信息由页面下方的卡片/链接展示，正文不用再标。\n"
    "4. 能自然聊天，结合上下文理解「他/她/这个老师」等指代。\n"
    "5. 回答要精炼，只提炼最核心的信息：职称、主要研究方向、最有代表性的 1-2 项成果/项目、"
    "邮箱等关键项即可，不要大段复述资料原文，也不要逐条罗列所有论文、项目、职务。\n"
    "6. 用简体中文，尽量分点简短表述。"
)


def build_user_prompt(question, results, truncated=False):
    """把检索到的导师资料拼进提示词，作为"参考资料"喂给模型。
    命中多位导师（>=2）时用精简上下文，让模型只概括、不逐条罗列，
    具体信息交给前端卡片展示。"""
    compact = len(results) >= 2
    parts = []
    for i, (name, title, direction, email, intro, url, college) in enumerate(results, 1):
        if compact:
            parts.append(f"[{i}] {name}：{title or '未知'}，学院：{college or '未知'}，研究方向：{direction or '未知'}")
        else:
            parts.append(
                f"[资料{i}] 姓名：{name}；职称：{title or '未知'}；"
                f"学院：{college or '未知'}；研究方向：{direction or '未知'}；简介：{intro}"
            )
    context = "\n".join(parts)
    prompt = f"【用户问题】\n{question}\n\n【检索到的导师资料】\n{context}"
    if compact:
        prompt += (
            "\n\n（本次命中了多位导师，请用简短的一段话概括整体情况，可点名但不逐条罗列"
            "每位导师的详细资料——具体信息由卡片展示。注意：不要在名字上加括号。）"
        )
    else:
        prompt += "\n\n（请提炼核心信息，不要复述简介全文、不要逐条罗列。）"
    if truncated:
        prompt += (
            f"\n（注意：这里只列出了前 {len(results)} 位，符合条件的导师不止这些，"
            "请如实说明并建议用户选择学院或补充条件缩小范围。）"
        )
    return prompt


# 追问提示词：问题里出现这些词说明是在问上文导师的某个属性（成果/邮箱/方向…）
FOLLOWUP_HINTS = [
    "成果", "论文", "邮箱", "电话", "方向", "职称", "主页", "简介", "介绍", "项目",
    "经历", "获奖", "奖项", "年龄", "招生", "带博士", "带硕士",
    "他", "她", "其", "这位", "那位", "这个老师", "那个老师", "该老师",
]


def _context_teacher_names(history, question):
    """追问时从上文的回答里找「上一位被讨论的导师姓名」，避免把追问当成新搜索。
    只认「上一轮具体在聊 1~2 位导师」的回答；大名单（如有哪些教授）不算，继续往前找。"""
    if not any(h in question for h in FOLLOWUP_HINTS):
        return []
    for m in reversed(history or []):
        if m.get("role") != "assistant":
            continue
        content = m.get("content", "")
        mm = re.search(r"\[本条回答引用的导师资料\]\s*(.+)", content)
        if mm:
            names = [re.split(r"[（(]", part)[0].strip() for part in mm.group(1).split("；")]
            names = [n for n in names if n]
            if 1 <= len(names) <= 2:
                return names
    return []


def _last_answer_names(history):
    """取最近一条带导师资料的回答里列出的全部姓名（大名单也算）。"""
    for m in reversed(history or []):
        if m.get("role") != "assistant":
            continue
        mm = re.search(r"\[本条回答引用的导师资料\]\s*(.+)", m.get("content", ""))
        if mm:
            names = [re.split(r"[（(]", part)[0].strip() for part in mm.group(1).split("；")]
            names = [n for n in names if n]
            if names:
                return names
    return []


def ask(question, history=None, limit=30, college=None):
    """
    核心函数：检索 + 生成，返回 (答案, 来源列表)。
    history: 之前的对话历史，格式 [{"role":"user"/"assistant", "content":"..."}, ...]，
             让模型记住上下文，理解"他研究什么方向"这类追问。
    college: 指定学院时，只在该学院内检索。
    """
    context_names = _context_teacher_names(history, question)
    # 同一对话不跨学院：没指定学院时，沿用上文导师所在的学院
    if not college:
        prev_names = _last_answer_names(history)
        if prev_names:
            college = college_of_names(prev_names)
    results = search_teachers(question, limit=limit, college=college, context_names=context_names)
    truncated = len(results) >= limit   # 达到上限说明还有更多，提示模型不要当成全部

    # 组装消息：system + 历史对话 + 当前问题（附本次检索资料）
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for m in (history or []):
        role = m.get("role")
        content = m.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    if results:
        user_content = build_user_prompt(question, results, truncated=truncated)
    else:
        # 没检索到资料也照常对话（比如"你好"、"他研究什么方向"），交给模型结合历史回答
        user_content = question
    if college:
        # 限定学院时明确告诉模型：不要引用历史里其他学院的导师
        user_content += (f"\n\n（注意：当前限定在「{college}」范围内回答，只能提及该学院的导师；"
                         f"历史对话里其他学院的导师信息请忽略，不要提及。）")
    messages.append({"role": "user", "content": user_content})

    resp = client.chat.completions.create(model=MODEL, messages=messages)
    answer = resp.choices[0].message.content
    return answer, results


def direction_intro(name):
    """生成某个研究方向的简要介绍（一两句），供「方向」页签展开时展示。"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是学术方向介绍助手。用一到两句简洁的简体中文介绍给定的研究方向，"
                    "说明它研究什么、有什么应用价值，不要展开、不要用列表，总字数控制在 50 字以内。"
                ),
            },
            {"role": "user", "content": name},
        ],
    )
    return resp.choices[0].message.content.strip()


def draft_email(name, title, direction, goal, school, major, interest, background):
    """基于导师真实方向 + 学生背景，生成一封套磁邮件草稿（带占位符）。"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是考研/考博套磁邮件写作助手。根据导师的真实研究方向和学生的背景，"
                    "写一封简洁、礼貌、真诚的中文套磁邮件。要求：\n"
                    "1. 学生姓名、学校、联系方式等用占位符，如 [你的姓名]、[你的学校]、[你的邮箱]。\n"
                    "2. 结合导师的具体研究方向表达兴趣，不要空泛套话。\n"
                    "3. 正文 200 字左右，结构完整（称呼、自我介绍、动机、提问、落款）。\n"
                    "4. 不要编造导师的研究成果或学生没提供的信息。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"导师：{name}（{title or '职称未知'}），研究方向：{direction or '未知'}\n"
                    f"学生目标：{goal or '未填'}；学校：{school or '未填'}；专业：{major or '未填'}；"
                    f"感兴趣方向：{interest or '未填'}；补充背景：{background or '无'}"
                ),
            },
        ],
    )
    return resp.choices[0].message.content.strip()


def print_result(question, answer, results):
    """统一打印格式：答案 + 来源链接。"""
    print("\n" + "=" * 60)
    print("问：", question)
    print("=" * 60)
    print("【回答】")
    print(answer)
    if results:
        print("\n【来源】")
        for name, title, direction, email, intro, url, college in results:
            print(f"  - {name}（{title or '职称未知'}｜{direction or '方向未知'}）")
            print(f"    {url}")


def main():
    # 命令行带了问题 → 单次模式；否则 → 交互模式
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        answer, results = ask(question)
        print_result(question, answer, results)
        return

    print("=== NewSearch（关键词检索 + DeepSeek）===")
    print('输入问题，例如：哪些老师研究偏微分方程？  输入 quit 退出\n')
    while True:
        q = input("你的问题：").strip()
        if q.lower() in ("quit", "exit", "q", "退出"):
            print("再见！")
            break
        if not q:
            continue
        answer, results = ask(q)
        print_result(q, answer, results)
        print()


if __name__ == "__main__":
    main()
