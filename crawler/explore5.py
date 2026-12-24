# -*- coding: utf-8 -*-
"""
探查脚本 5：看个人主页的原始 HTML 骨架（标签名 + class），
找出"标题(姓名)"和"正文"分别在哪个标签里，方便写精确的选择器。
"""
import sys
import urllib3

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings()

import requests
from bs4 import BeautifulSoup

headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
url = "https://www.scuec.edu.cn/math/info/1010/3075.htm"
resp = requests.get(url, headers=headers, timeout=15, verify=False)
resp.encoding = resp.apparent_encoding

soup = BeautifulSoup(resp.text, "html.parser")

print("① 页面标题 <title>：", soup.title.get_text(strip=True) if soup.title else "无")
print("② 所有 <h1>~<h4> 标题：")
for tag in soup.find_all(["h1", "h2", "h3", "h4"]):
    print(f"   <{tag.name}> {tag.get('class')} : {tag.get_text(strip=True)}")
print()
print("③ 正文区：找含 '研究方向' 或 '马涛' 的最近容器，打印它的标签和 class")
for node in soup.find_all(string=lambda t: t and "马涛" in t):
    parent = node.parent
    # 往上找 2 层，打印标签名和 class
    for _ in range(2):
        if parent:
            print(f"   <{parent.name}> class={parent.get('class')}")
            parent = parent.parent
