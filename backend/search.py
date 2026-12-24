# -*- coding: utf-8 -*-
"""
关键词检索：在 SQLite 里用 LIKE 模糊匹配，找出与问题相关的导师。

检索顺序（从精确到模糊）：
  1. 名字直接命中（"付海燕是哪个学院" → 付海燕）
  2. 职称筛选（"有哪些教授" → title=教授）
  3. 列出所有（"都有哪些导师 / 有多少位导师"）
  4. 关键词 LIKE 模糊匹配

局限：关键词只能字面匹配，搜「机器学习」找不到写「深度学习」的导师
—— 这是后续用 embedding + Chroma 升级"语义检索"的原因。
"""
import re
import sqlite3

DB_PATH = "data/teachers.db"
FIELDS = "name, title, research_direction, email, intro, url, college"

# 问句里常见的"废话词"，检索前先去掉
STOPWORDS = [
    "哪些", "哪位", "谁", "有没有", "请问", "什么", "研究", "方向",
    "老师", "导师", "教授", "副教授", "讲师",
    "的", "吗", "呢", "呀", "啊", "有", "做", "想", "找", "查", "一下",
    "谢谢", "你好", "推荐", "介绍", "帮我",
    # 口语化的提问词（「给我所有搞机器学习相关的老师信息」→ 只留「机器学习」）
    "给我", "所有", "全部", "相关", "有关", "信息", "资料", "情况",
    "了解", "想知道", "搞", "从事", "关于", "领域", "方面", "列出", "都", "请", "我想",
]

# 「属性词」：单独出现时不该拿去全文匹配（否则「成果有哪些」会捞出所有简介带「成果」的人）
ATTRIBUTE_WORDS = {"成果", "论文", "项目", "邮箱", "电话", "职称", "简介", "代表作", "发表", "主页"}

# 触发"列出所有"的问法
LIST_ALL_WORDS = ["都有哪些", "有哪些", "多少", "一共", "名单", "所有", "全部", "列出", "都有谁"]
# 职称词（"副教授"必须排在"教授"前，因为是它的子串）
TITLE_WORDS = ["副教授", "研究员", "教授", "讲师"]
# 问句里的"泛词"，判断是否"列出所有"时要再剥掉
GENERIC_WORDS = ["方向", "这个", "那个", "学院", "院里", "位老师", "位导师", "位"]


def clean_query(question):
    """去掉标点和废话词，得到干净的关键词串。长词先删（「所有」要先于「有」）。"""
    q = re.sub(r"[？?，,。！!、；;：:\s]", "", question)
    for w in sorted(STOPWORDS, key=len, reverse=True):
        q = q.replace(w, "")
    return q.strip()


def _query(db_path, sql, params):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    return rows


def _college_clause(college):
    """学院过滤：返回 (WHERE 片段, 参数)。college 为空表示不限学院。"""
    if college:
        return "college = ?", [college]
    return "", []


def _all_names(db_path, college=None):
    where, p = _college_clause(college)
    sql = "SELECT name FROM teachers" + (" WHERE " + where if where else "")
    return [r[0] for r in _query(db_path, sql, p)]


def _all_teachers(limit, db_path, college=None):
    where, p = _college_clause(college)
    sql = f"SELECT {FIELDS} FROM teachers" + (" WHERE " + where if where else "") + " ORDER BY name LIMIT ?"
    return _query(db_path, sql, p + [limit])


def _by_title(title, limit, db_path, college=None):
    where, p = _college_clause(college)
    sql = f"SELECT {FIELDS} FROM teachers WHERE title = ?" + (" AND " + where if where else "") + " ORDER BY name LIMIT ?"
    return _query(db_path, sql, [title] + p + [limit])


def _by_names(names, limit, db_path, college=None):
    ph = ",".join("?" * len(names))
    where, p = _college_clause(college)
    sql = f"SELECT {FIELDS} FROM teachers WHERE name IN ({ph})" + (" AND " + where if where else "") + " ORDER BY name LIMIT ?"
    return _query(db_path, sql, names + p + [limit])


def _college_aliases(name):
    """学院名的别名：全名、去括号部分的简称、括号里的名称。"""
    aliases = {name}
    m = re.search(r"[（(](.*?)[)）]", name)
    if m:
        aliases.add(name[:m.start()].strip())
        aliases.add(m.group(1).strip())
    return {a for a in aliases if len(a) >= 2}


def detect_college(question, db_path=DB_PATH):
    """从问题里识别提到的学院名，如「计算机学院有哪些导师」。返回 (学院全名, 命中的别名)。"""
    rows = _query(db_path, "SELECT DISTINCT college FROM teachers WHERE college != ''", [])
    for (name,) in rows:
        for alias in sorted(_college_aliases(name), key=len, reverse=True):
            if alias in question:
                return name, alias
    return None, ""


def college_of_names(names, db_path=DB_PATH):
    """给一组导师姓名，若他们全都属于同一个学院则返回该学院名，否则返回 None。"""
    cols = set()
    for n in names or []:
        for (c,) in _query(db_path, "SELECT DISTINCT college FROM teachers WHERE name = ?", [n]):
            if c:
                cols.add(c)
    if len(cols) == 1:
        return cols.pop()
    return None


def is_list_all(question):
    """判断是否"列出所有导师"：有具体职称/主题时不算。"""
    if any(t in question for t in TITLE_WORDS):
        return False
    if not any(w in question for w in LIST_ALL_WORDS):
        return False
    rest = question
    for w in LIST_ALL_WORDS:
        rest = rest.replace(w, "")
    rest = clean_query(rest)
    for w in GENERIC_WORDS:
        rest = rest.replace(w, "")
    return len(rest) < 2


def search_teachers(question, limit=5, college=None, db_path=DB_PATH, context_names=None):
    """检索与问题相关的导师，返回 [(姓名,职称,方向,邮箱,简介,链接,学院), ...]。
    college 传入时只在该学院内检索；没传时自动从问题里识别学院名。
    context_names: 追问时上文提到的导师姓名（如「成果有哪些」沿用上一位老师）。"""
    # 问题里提到了某个学院（如「计算机学院有哪些导师」）→ 自动限定到该学院
    if not college:
        detected, alias = detect_college(question, db_path)
        if detected:
            college = detected
            question = question.replace(alias, "")   # 去掉学院名，避免干扰后面的关键词

    # 1. 名字直接命中
    name_hit = [n for n in _all_names(db_path, college) if n in question]
    if name_hit:
        return _by_names(name_hit, limit, db_path, college)

    # 1.5 追问（如「成果有哪些」「他的邮箱」）：沿用上文被讨论的导师，不在全库乱搜
    if context_names:
        all_names = set(_all_names(db_path, college))
        hit = [n for n in context_names if n in all_names]
        if hit:
            return _by_names(hit, limit, db_path, college)

    # 2. 职称筛选（"有哪些教授"这类，去掉职称词后没剩具体主题）
    for t in TITLE_WORDS:
        if t in question:
            rest = clean_query(question.replace(t, ""))
            for w in GENERIC_WORDS:
                rest = rest.replace(w, "")
            if len(rest) < 2:
                return _by_title(t, limit, db_path, college)

    # 3. 列出所有
    if is_list_all(question):
        return _all_teachers(limit, db_path, college)

    # 4. 关键词 LIKE 模糊匹配
    q = clean_query(question)
    keywords = [k for k in re.split(r"[和与及、,，]", q) if len(k) >= 2 and k not in ATTRIBUTE_WORDS]
    if not keywords:
        return []

    clauses = []
    params = []
    for k in keywords:
        like = "%" + k + "%"
        clauses.append("(name LIKE ? OR title LIKE ? OR research_direction LIKE ? OR intro LIKE ?)")
        params.extend([like, like, like, like])
    where, p = _college_clause(college)
    sql = f"SELECT {FIELDS} FROM teachers WHERE " + " OR ".join(clauses) + (" AND " + where if where else "") + " LIMIT ?"
    return _query(db_path, sql, params + p + [limit])
