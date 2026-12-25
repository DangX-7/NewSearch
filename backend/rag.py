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
    # 云端部署时可以不配这两个变量，用默认值（DeepSeek 官方地址和默认模型）
    base_url=os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com",
)
MODEL = os.getenv("DEEPSEEK_MODEL") or "deepseek-chat"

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
    """基于导师真实方向 + 学生背景，按常见套磁信结构生成邮件草稿（带占位符）。"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是考研/考博套磁邮件写作助手。请按以下常见套磁信结构，用简体中文写一封简洁、真诚的邮件草稿。\n"
                    "【主题】格式：【考研自荐】[你的姓名]-[本科院校]-[报考专业]-[初试分数]\n"
                    "【称呼】尊敬的{导师姓氏}{职称}：\n"
                    "【正文】3-4 段，总字数 300 字左右：\n"
                    "  1) 自我介绍：姓名、本科学校与专业、届别、报考意向、初试成绩占位符；\n"
                    "  2) 学术关联（重点）：结合导师给出的真实研究方向，说明自己的兴趣方向与契合点；"
                    "可表达「拜读过您该方向的研究」，但不得编造具体论文题目或成果；\n"
                    "  3) 能力举证：成绩排名、竞赛、科研经历等——学生已提供的要写进去，没提供的用占位符（如 [成绩排名/竞赛经历]）；\n"
                    "  4) 研究生阶段初步规划，并礼貌询问今年是否有招生名额、附上简历与成绩单；\n"
                    "【落款】此致 敬礼 + 学生 [你的姓名] + [你的邮箱] + [日期]\n"
                    "硬性要求：\n"
                    "- 不得编造任何学校、机构、论文、奖项名称；除导师姓名/职称/研究方向外，不知道的信息一律用 [ ] 占位符（目标院校写 [目标院校]）；\n"
                    "- 称呼按导师职称：教授/副教授用「X 教授/副教授」，其他用「X 老师」；\n"
                    "- 不要夸张空泛的套话（如「久仰大名」「非常崇拜」）。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"导师：{name}（{title or '职称未知'}），研究方向：{direction or '未知'}\n"
                    f"学生目标：{goal or '考研'}；本科学校：{school or '未填'}；专业：{major or '未填'}；"
                    f"感兴趣方向：{interest or '未填'}；补充背景：{background or '无'}"
                ),
            },
        ],
        temperature=0.4,
    )
    return resp.choices[0].message.content.strip()


def merge_email_draft(name, title, direction, email, resume_text, template_text):
    """用 DeepSeek 参考「套磁信模板」的写法 + 「个人简历」里的真实信息，生成一封自然完整的套磁信。"""
    resume_text = (resume_text or "")[:6000]
    template_text = (template_text or "")[:6000]
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是考研/考博套磁信写作助手。用户给了两份材料：\n"
                    "1) 个人简历：学生的真实信息（姓名、学校、专业、成绩、竞赛、科研、联系方式等）\n"
                    "2) 套磁信模板：学生以往用的套磁信样例，可参考它的结构和语气\n"
                    "请参考模板的结构和语气，重新为学生撰写一封完整、自然、真诚的套磁信，不要机械照抄模板：\n"
                    "- 结构完整：第一行【主题】……，空一行后：称呼 → 自我介绍（姓名、本科院校专业、报考意向）→ "
                    "为什么对这位导师感兴趣（结合导师真实研究方向）→ 自身优势（从简历里挑 1-3 条最亮眼的成绩/竞赛/科研/技能）→ "
                    "研究生阶段的初步规划 → 礼貌询问招生名额并说明已附简历 → 落款（姓名、邮箱、日期）；\n"
                    "- 正文 300-450 字，语气真诚、自然、不空洞，不夸张（不要「久仰大名」「非常崇拜」这类套话）；\n"
                    "- 只能使用简历和导师信息里真实存在的内容，不得编造简历没有的学校、成绩、论文、奖项；"
                    "简历里没有但需要的信息写 [请补充]，没提报考院校就写 [目标院校]；\n"
                    "- 称呼按导师职称：教授/副教授用「X 教授 / X 副教授」，其他用「X 老师」；\n"
                    "- 只输出邮件内容，不要解释、不要 Markdown 代码块。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"【导师信息】姓名：{name}；职称：{title or '未知'}；研究方向：{direction or '未知'}；"
                    f"邮箱：{email or '未知'}\n\n"
                    f"【个人简历】\n{resume_text}\n\n"
                    f"【套磁信模板】\n{template_text}"
                ),
            },
        ],
        temperature=0.7,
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
