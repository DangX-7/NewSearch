# -*- coding: utf-8 -*-
"""
教育学院专用爬虫：8 个学科页面的正文里有「导师（按姓氏笔画升序排列）：张三、李四…」，
解析出导师姓名，合并进 data/teachers_all.json（先移除旧的错误记录）。

运行：py crawler/crawl_jyxy.py
"""
import re
import sys
import json
import time
import requests
from bs4 import BeautifulSoup

sys.path.insert(0, "crawler")
from crawl_all import clean_name, _split_names, clean_text

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import urllib3
urllib3.disable_warnings()

HEADERS = {"User-Agent": "Mozilla/5.0"}
BASE = "http://www.scuec.edu.cn/jyxy/info/1070/"
PAGE_IDS = [1931, 1932, 1933, 1934, 1935, 1936, 1937, 1938]   # 8 个学科页面
COLLEGE = "教育学院"
SCHOOL = "中南民族大学"


def parse_page(pid):
    url = f"{BASE}{pid}.htm"
    try:
        r = requests.get(url, headers=HEADERS, timeout=20, verify=False)
        r.encoding = r.apparent_encoding
        soup = BeautifulSoup(r.text, "html.parser")
        for s in soup(["script", "style"]):
            s.decompose()
        text = soup.get_text(" ", strip=True)
    except Exception:
        return []
    m = re.search(r"导师[（(][^）)]*[)）]\s*[:：]?\s*(.*?)首页", text)
    if not m:
        return []
    seg = m.group(1)
    names = []
    for t in _split_names(seg):
        n = clean_name(t)
        if n and n not in names:
            names.append(n)
    return names


def main():
    with open("data/teachers_all.json", encoding="utf-8") as f:
        teachers = json.load(f)
    before = len(teachers)
    teachers = [x for x in teachers if x.get("college") != COLLEGE]

    seen = {}
    for pid in PAGE_IDS:
        names = parse_page(pid)
        print(f"  {pid}.htm -> {len(names)} 人: {'、'.join(names)}")
        for n in names:
            seen.setdefault(n, f"{BASE}{pid}.htm")
        time.sleep(0.4)

    for name, url in seen.items():
        teachers.append({
            "name": name,
            "title": "",
            "research_direction": "",
            "email": "",
            "intro": "",
            "url": url + "#" + name,
            "source": "硕博导师名单",
            "crawled_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "school": SCHOOL,
            "college": COLLEGE,
        })
    print(f"移除旧记录 {before - len(teachers) + len(seen)} 条，新增教育学院导师 {len(seen)} 人")

    with open("data/teachers_all.json", "w", encoding="utf-8") as f:
        json.dump(teachers, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
