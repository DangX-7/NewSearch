# -*- coding: utf-8 -*-
"""
探查脚本 2：看「师资队伍」列表页（szdw.htm）的结构。
搞清楚：导师是怎么列出来的？点击名字跳转到哪里（个人主页）？
"""
import sys
import urllib3

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings()

import requests
from bs4 import BeautifulSoup

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# 师资队伍列表页
url = "https://www.scuec.edu.cn/math/szdw.htm"
print("正在抓取:", url)
resp = requests.get(url, headers=headers, timeout=15, verify=False)
resp.encoding = resp.apparent_encoding
print("状态码:", resp.status_code)
print("=" * 60)

soup = BeautifulSoup(resp.text, "html.parser")

# 找出所有指向 /info/ 的链接（个人主页通常都是 /math/info/... 这种）
print("列表页里指向个人主页的链接（前 30 条）：\n")
count = 0
for a in soup.find_all("a", href=True):
    href = a["href"]
    text = a.get_text(strip=True)
    if "/info/" in href or ".htm" in href:
        # 只关心有文字、像"某某老师"的链接
        if text:
            print(f"  {text}  ->  {href}")
            count += 1
            if count >= 30:
                break
