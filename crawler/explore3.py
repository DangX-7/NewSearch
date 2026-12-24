# -*- coding: utf-8 -*-
"""
探查脚本 3：精确找「师资队伍」列表页里的导师条目。
修正上一版的 bug：个人主页链接是相对路径 info/1010/xxx.htm，不是 /info/。
"""
import sys
import urllib3

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings()

import requests
from bs4 import BeautifulSoup

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
url = "https://www.scuec.edu.cn/math/szdw.htm"
print("正在抓取:", url)
resp = requests.get(url, headers=headers, timeout=15, verify=False)
resp.encoding = resp.apparent_encoding
print("状态码:", resp.status_code)
print("=" * 60)

soup = BeautifulSoup(resp.text, "html.parser")

# 找出所有 href 里含 "info/" 的链接（导师个人主页）
teacher_links = []
for a in soup.find_all("a", href=True):
    href = a["href"]
    text = a.get_text(strip=True)
    if "info/" in href and text:
        teacher_links.append((text, href))

print(f"找到 {len(teacher_links)} 条导师条目：\n")
for text, href in teacher_links:
    print(f"  {text}  ->  {href}")
