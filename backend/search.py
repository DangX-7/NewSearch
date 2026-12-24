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
FIELDS = "name, title, research_direction, email, intro, url"

# 问句里常见的"废话词"，检索前先去掉
STOPWORDS = [
    "哪些", "哪位", "谁", "有没有", "请问", "什么", "研究", "方向",
    "老师", "导师", "教授", "副教授", "讲师",
    "的", "吗", "呢", "呀", "啊", "有", "做", "想", "找", "查", "一下",
    "谢谢", "你好", "推荐", "介绍", "帮我",
]

# 触发"列出所有"的问法
LIST_ALL_WORDS = ["都有哪些", "有哪些", "多少", "一共", "名单", "所有", "全部", "列出", "都有谁"]
# 职称词（"副教授"必须排在"教授"前，因为是它的子串）
TITLE_WORDS = ["副教授", "研究员", "教授", "讲师"]
# 问句里的"泛词"，判断是否"列出所有"时要再剥掉
GENERIC_WORDS = ["方向", "这个", "那个", "学院", "院里", "位老师", "位导师", "位"]


def clean_query(question):
    """去掉标点和废话词，得到干净的关键词串。"""
    q = re.sub(r"[？?，,。！!、；;：:\s]", "", question)
    for w in STOPWORDS:
        q = q.replace(w, "")
    return q.strip()


def _query(db_path, sql, params):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    return rows


def _all_names(db_path):
    return [r[0] for r in _query(db_path, "SELECT name FROM teachers", [])]


def _all_teachers(limit, db_path):
    return _query(db_path, f"SELECT {FIELDS} FROM teachers ORDER BY name LIMIT ?", [limit])


def _by_title(title, limit, db_path):
    return _query(
        db_path,
        f"SELECT {FIELDS} FROM teachers WHERE title = ? ORDER BY name LIMIT ?",
        [title, limit],
    )


def _by_names(names, limit, db_path):
    ph = ",".join("?" * len(names))
    return _query(
        db_path,
        f"SELECT {FIELDS} FROM teachers WHERE name IN ({ph}) ORDER BY name LIMIT ?",
        names + [limit],
    )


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


def search_teachers(question, limit=5, db_path=DB_PATH):
    """检索与问题相关的导师，返回 [(姓名,职称,方向,邮箱,简介,链接), ...]。"""
    # 1. 名字直接命中
    name_hit = [n for n in _all_names(db_path) if n in question]
    if name_hit:
        return _by_names(name_hit, limit, db_path)

    # 2. 职称筛选（"有哪些教授"这类，去掉职称词后没剩具体主题）
    for t in TITLE_WORDS:
        if t in question:
            rest = clean_query(question.replace(t, ""))
            for w in GENERIC_WORDS:
                rest = rest.replace(w, "")
            if len(rest) < 2:
                return _by_title(t, limit, db_path)

    # 3. 列出所有
    if is_list_all(question):
        return _all_teachers(limit, db_path)

    # 4. 关键词 LIKE 模糊匹配
    q = clean_query(question)
    keywords = [k for k in re.split(r"[和与及、,，]", q) if len(k) >= 2]
    if not keywords:
        return []

    clauses = []
    params = []
    for k in keywords:
        like = "%" + k + "%"
        clauses.append("(name LIKE ? OR title LIKE ? OR research_direction LIKE ? OR intro LIKE ?)")
        params.extend([like, like, like, like])
    sql = f"SELECT {FIELDS} FROM teachers WHERE " + " OR ".join(clauses) + " LIMIT ?"
    params.append(limit)
    return _query(db_path, sql, params)
