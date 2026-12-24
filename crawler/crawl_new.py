# -*- coding: utf-8 -*-
"""
按学院名补爬指定学院，并把结果合并进 data/teachers_all.json（按 url 去重）。

运行：py crawler/crawl_new.py 化学与材料科学学院 生物医学工程学院
"""
import sys
import json

sys.path.insert(0, "crawler")
from crawl_all import crawl_college

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

cfg = json.load(open("data/colleges.json", encoding="utf-8"))
school = cfg["schools"][0]
targets = sys.argv[1:]

existing = json.load(open("data/teachers_all.json", encoding="utf-8"))
existing_urls = {t["url"] for t in existing}
new_teachers = []

for c in school["colleges"]:
    if c["name"] in targets:
        got = crawl_college(school["name"], c)
        new_teachers.extend(got)

added = 0
for t in new_teachers:
    if t["url"] not in existing_urls:
        existing.append(t)
        existing_urls.add(t["url"])
        added += 1

with open("data/teachers_all.json", "w", encoding="utf-8") as f:
    json.dump(existing, f, ensure_ascii=False, indent=2)
print(f"\n补爬 {len(new_teachers)} 位，新增 {added} 位，合并后总计 {len(existing)} 位")
