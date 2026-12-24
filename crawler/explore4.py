# -*- coding: utf-8 -*-
"""
探查脚本 4：看一位导师的个人主页结构（以"马涛"为例）。
搞清楚个人主页上有哪些字段（姓名/职称/研究方向/简介/邮箱等），
好决定爬虫要抓什么、数据库要存什么。
"""
import sys
import urllib3

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings()

import requests
from bs4 import BeautifulSoup

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# 马涛教授的个人主页（相对路径 info/1010/3075.htm 拼上域名）
url = "https://www.scuec.edu.cn/math/info/1010/3075.htm"
print("正在抓取:", url)
resp = requests.get(url, headers=headers, timeout=15, verify=False)
resp.encoding = resp.apparent_encoding
print("状态码:", resp.status_code)
print("=" * 60)

soup = BeautifulSoup(resp.text, "html.parser")

# 个人主页的正文一般在一个 <article> 或 class 含 content/article 的 div 里。
# 先尝试常见容器，找不到就退而求其次打印整页文字。
content = (
    soup.find("article")
    or soup.find("div", class_=lambda c: c and ("content" in c or "article" in c))
)

if content:
    text = content.get_text("\n", strip=True)
else:
    # 兜底：去掉 script/style 后打印整页文字
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)

print("个人主页文字内容：\n")
print(text[:2000])  # 先看前 2000 字，够判断字段结构了
