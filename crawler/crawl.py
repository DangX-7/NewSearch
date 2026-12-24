# -*- coding: utf-8 -*-
"""
爬虫主程序：抓取「导师队伍」栏目下所有导师的资料，存成 JSON。

工作流程（两层抓取）：
  1. 抓列表页 szdw/dsdw.htm  → 得到每位导师的 (姓名, 个人主页链接)
  2. 逐个抓个人主页           → 提取 姓名/职称/研究方向/邮箱/简介
  3. 结果存到 data/teachers.json

运行：cd 到项目根目录，执行  py crawler/crawl.py
"""
import re
import sys
import time
import json
from datetime import datetime
from urllib.parse import urljoin

import urllib3
import requests
from bs4 import BeautifulSoup

# 中文输出不乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings()  # 关掉 SSL 证书校验警告（国内高校网站证书常不规范）

# ============ 配置 ============
BASE = "https://www.scuec.edu.cn/math/"
LIST_URL = "https://www.scuec.edu.cn/math/szdw/dsdw.htm"  # 导师队伍列表页
OUTPUT_FILE = "data/teachers.json"
SLEEP_SECONDS = 0.5          # 每次请求之间停 0.5 秒，别把别人服务器打爆（礼貌爬虫）
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def fetch_soup(url):
    """下载网页并解析成 BeautifulSoup 对象。失败返回 None。"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20, verify=False)
        resp.encoding = resp.apparent_encoding   # 自动判断编码，避免中文乱码
        if resp.status_code != 200:
            print(f"  ⚠️ 状态码异常 {resp.status_code}: {url}")
            return None
        return BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        print(f"  ❌ 请求失败: {url} ({e})")
        return None


def get_teacher_list(soup):
    """
    从列表页解析出所有导师的 (姓名, 完整链接)。
    列表页里导师链接的 href 是相对路径（../info/1010/xxx.htm），
    用 urljoin 拼成完整网址。
    """
    result = []
    for a in soup.find_all("a", href=True):
        text = a.get_text(strip=True)
        href = a["href"]
        # 导师个人主页链接都带 "info/"，且链接文字是姓名（非空）
        if "info/" in href and text:
            full_url = urljoin(LIST_URL, href)   # 相对路径 → 完整网址
            result.append((text, full_url))
    return result


# 提取职称：注意「副教授」必须排在「教授」前面，否则会误匹配成"教授"
TITLE_RE = re.compile(r"副教授|助理教授|副研究员|研究员|教授|讲师|助教|高级工程师|工程师")

# 提取邮箱
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def extract_title(text):
    """从正文里找职称（教授/副教授/讲师…），找不到返回空字符串。"""
    m = TITLE_RE.search(text)
    return m.group(0) if m else ""


def extract_email(text):
    """从正文里找邮箱，找不到返回空字符串。"""
    m = EMAIL_RE.search(text)
    return m.group(0) if m else ""


def extract_direction(text):
    """
    从正文里尽力找「研究方向」。每位老师写法不一样，这里"尽力而为"：
      情况1：正文里有"研究方向"四个字 → 取它后面一段，直到句号/分号/下一个栏目关键词
      情况2：没有"研究方向" → 退而求其次找"从事XXX研究/方面"
    抓不到就返回空串（第 3 步数据清洗时人工补）。
    """
    # 情况1：找到"研究方向"
    m = re.search(r"研究方向", text)
    if m:
        rest = text[m.end():]
        # 吃掉"研究方向"后面的连接词/标点：为 / 是 / ： / 主要集中（在） / 主要
        rest = re.sub(r"^[\s:：=为是，,、]*(?:主要集中(?:在)?|主要)?", "", rest)
        # 截断点：句号/分号，或明显是"下一段"的栏目关键词
        stop = re.search(
            r"[。；;]|讲授|主讲|承担|主持|获奖|Email|E-mail|电子邮箱|邮箱|电话|联系|基本情况|教育经历|教育背景|近年|现为|目前|已在|已获",
            rest,
        )
        direction = rest[:stop.start()] if stop else rest
        direction = direction.strip(" ，,、。；;")
        direction = direction.rstrip(" l|·•")  # 去掉结尾的乱字符（如列表项目符号）
        return direction[:80]

    # 情况2：退而求其次，找"从事XXX研究"或"从事XXX方面"
    m2 = re.search(r"(?:主要)?从事\s*.{2,60}?\s*(?:研究|方面)", text)
    if m2:
        return m2.group(0).strip()[:80]
    return ""


def clean_text(text):
    """
    清洗文本的通用规则：去掉源网页造成的"碎空格"。
    - 中文字与中文字之间的空格（"副 教授"→"副教授"）
    - 数字与数字之间的空格（"20 13"→"2013"）
    - 数字与中文之间的空格（"13 年"→"13年"）
    - 标点两侧的空格（"分析 ，多"→"分析，多"）
    注意：中英文之间的空格保留（"Banach 空间"、"AI 赋能" 不能拼成 "Banach空间"）。
    """
    if not text:
        return text
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=\d)\s+(?=\d)", "", text)
    text = re.sub(r"(?<=\d)\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=\d)", "", text)
    text = re.sub(r"\s*([，。、；：,;])\s*", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text


def clean_direction(d):
    """清洗"研究方向"字段：在 clean_text 基础上，再去掉"从事"前缀和"等/方面/研究"尾巴。"""
    if not d:
        return d
    d = re.sub(r"^(?:主要\s*)?从事\s*", "", d)   # 去"主要从事/从事"前缀
    d = clean_text(d)
    d = re.sub(r"(?:等|等方面|的研究|方面|研究)$", "", d)   # 去结尾的"等/方面/研究"
    return d.strip(" ，,、。；;：的")


# 人工修正表：正则实在抓不出的研究方向，手动指定正确值（key 是姓名）。
# 这是"人工抽查"的结果，做成常量固化下来，保证以后重跑爬虫也正确。
MANUAL_DIRECTION_FIXES = {
    "罗敬":   "网络数据、机器学习及高维数据分析",
    "胡军浩": "随机微分方程理论与应用、动力系统理论与应用",
    "吴念慈": "反问题、数值代数",
    "王维峰": "随机动力系统，最优控制",
}


def parse_detail(url, name_from_list):
    """
    抓单个导师主页，提取所有字段，返回 dict。
    - 姓名：优先用 div.psgTitle（个人主页上的正式姓名）
    - 正文：div.psgCon（干净正文，不含导航/页脚）
    """
    soup = fetch_soup(url)
    if soup is None:
        return None

    # 姓名
    title_tag = soup.find("div", class_="psgTitle")
    name = title_tag.get_text(strip=True) if title_tag else name_from_list

    # 正文
    con_tag = soup.find("div", class_="psgCon")
    body = con_tag.get_text(" ", strip=True) if con_tag else ""
    # 清洗：把换行压成空格，并去掉源网页造成的"副 教授""20 13"这类碎空格
    body = clean_text(body)

    return {
        "name": name,
        "title": extract_title(body),          # 职称
        "research_direction": MANUAL_DIRECTION_FIXES.get(name, clean_direction(extract_direction(body))),  # 研究方向
        "email": extract_email(body),          # 邮箱
        "intro": body,                          # 简介（整段正文，给后续检索用）
        "url": url,                             # 个人主页链接
        "source": "导师队伍",                    # 数据来源栏目
        "crawled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def main():
    print("=" * 60)
    print("第 1 步：抓取导师队伍列表页")
    list_soup = fetch_soup(LIST_URL)
    if list_soup is None:
        print("列表页抓取失败，程序结束。")
        return

    teachers = get_teacher_list(list_soup)
    print(f"列表页解析到 {len(teachers)} 位导师\n")

    print("第 2 步：逐个抓取个人主页")
    results = []
    for i, (name, url) in enumerate(teachers, 1):
        print(f"  [{i}/{len(teachers)}] 抓取 {name} ... ", end="", flush=True)
        data = parse_detail(url, name)
        if data is None:
            print("失败")
            continue
        results.append(data)
        # 打印一条简短摘要，方便你看到效果
        print(f"✅ 职称={data['title'] or '未识别'} 邮箱={data['email'] or '无'} "
              f"方向={data['research_direction'][:20] or '未识别'}")
        time.sleep(SLEEP_SECONDS)

    # 第 3 步：存成 JSON（临时格式，第 3 步再导入 SQLite）
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print(f"完成！成功抓取 {len(results)} 位导师，结果已保存到 {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
