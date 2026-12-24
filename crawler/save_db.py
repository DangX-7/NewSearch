# -*- coding: utf-8 -*-
"""
把爬虫抓到的 data/teachers.json 导入 SQLite 数据库 data/teachers.db。

运行：cd 到项目根目录，执行  py crawler/save_db.py
（sqlite3 是 Python 自带的，不用额外安装）
"""
import json
import sqlite3
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DB_PATH = "data/teachers.db"      # SQLite 数据库文件（不存在会自动创建）
JSON_PATH = "data/teachers.json"  # 爬虫产出的 JSON


def main():
    # 1. 读 JSON 数据
    with open(JSON_PATH, encoding="utf-8") as f:
        teachers = json.load(f)
    print(f"从 JSON 读到 {len(teachers)} 条数据")

    # 2. 连接数据库（connect 一个文件，等于"打开"这个数据库）
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()  # cursor = 游标，负责执行 SQL 命令

    # 3. 建表（IF NOT EXISTS：表已存在就不重建，避免报错）
    cur.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            name               TEXT NOT NULL,
            title              TEXT,
            research_direction TEXT,
            email              TEXT,
            intro              TEXT,
            url                TEXT UNIQUE,
            source             TEXT,
            crawled_at         TEXT
        )
    """)

    # 4. 逐条插入。
    #    INSERT OR REPLACE：因为 url 是 UNIQUE，同一个人重复插入时"覆盖更新"，
    #    而不是再添一条，所以重跑这个脚本不会产生重复数据。
    #    问号 ? 是占位符，值从后面元组传进来 —— 这叫"参数化查询"，能防 SQL 注入、也免去拼字符串。
    for t in teachers:
        cur.execute(
            """
            INSERT OR REPLACE INTO teachers
                (name, title, research_direction, email, intro, url, source, crawled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                t["name"], t["title"], t["research_direction"], t["email"],
                t["intro"], t["url"], t["source"], t["crawled_at"],
            ),
        )

    conn.commit()  # 提交事务（把上面的改动真正写入文件）

    # 5. 验证：数一数有几条
    cur.execute("SELECT COUNT(*) FROM teachers")
    count = cur.fetchone()[0]
    print(f"数据库里现有 {count} 条导师记录\n")

    # 6. 抽查几条，确认存得对
    cur.execute("SELECT id, name, title, email FROM teachers ORDER BY id LIMIT 3")
    print("抽查前 3 条：")
    for row in cur.fetchall():
        print("  ", row)

    conn.close()
    print("\n✅ 数据库保存完成：", DB_PATH)


if __name__ == "__main__":
    main()
