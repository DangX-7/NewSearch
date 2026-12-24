# -*- coding: utf-8 -*-
"""
探查脚本：搞清楚「中南民族大学数学与统计学学院」官网的结构。
目标：找到「师资队伍 / 教师」栏目的列表页真实链接。

爬虫第一步永远是"摸清网站"，而不是一上来就写完整爬虫。
这个脚本就是做这件事：抓首页 HTML → 找出和"师资/教师"有关的链接。
"""
import sys
import urllib3

# 让中文输出不乱码（Windows 控制台默认 GBK）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 有些国内高校网站 SSL 证书不规范，关闭 requests 的证书校验警告
urllib3.disable_warnings()

import requests
from bs4 import BeautifulSoup

BASE = "https://www.scuec.edu.cn/math/"

# 模拟浏览器访问，有些网站会拒绝没有 User-Agent 的请求（觉得你是爬虫）
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

print("正在抓取首页:", BASE)
resp = requests.get(BASE, headers=headers, timeout=15, verify=False)

# 关键：很多网站不写死编码，用 apparent_encoding 让 requests 自动判断，
# 否则中文会变成乱码（"????"）
resp.encoding = resp.apparent_encoding

print("状态码:", resp.status_code, "（200 表示成功）")
print("=" * 60)

soup = BeautifulSoup(resp.text, "html.parser")

# 遍历所有 <a> 标签，找出和"师资/教师/导师"有关的链接
print("首页上和'师资/教师'有关的链接：\n")
for a in soup.find_all("a", href=True):
    text = a.get_text(strip=True)          # 链接文字
    href = a["href"]                       # 链接地址
    if any(k in text for k in ["师资", "教师", "导师", "队伍"]) or "szdw" in href.lower():
        print(f"  {text}  ->  {href}")
