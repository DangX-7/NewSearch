# -*- coding: utf-8 -*-
"""
通用爬虫：按 data/colleges.json 里的配置，爬取多个学院的「导师队伍」数据。

与 crawl.py 的区别：
  - 支持多个学院、多个「导师栏目」URL（有的学院硕导/博导分开）
  - 详情页不依赖特定 class（各学院模板不同），改用鲁棒文本解析：
      姓名：从列表页链接文字拿（比详情页更可靠）
      正文：取详情页文本最密集的容器
      职称/研究方向/邮箱：用正则从正文里找
  - 每条记录带上 school（学校）、college（学院）

运行：cd 到项目根目录，执行  py crawler/crawl_all.py
结果存到 data/teachers_all.json，再用 save_db.py 的逻辑导入 SQLite。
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

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
urllib3.disable_warnings()

# ============ 配置 ============
CONFIG_FILE = "data/colleges.json"
OUTPUT_FILE = "data/teachers_all.json"
SLEEP_SECONDS = 0.4        # 每次请求间隔，礼貌爬虫
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# 列表页里这些文字不是导师，是新闻/通知，要过滤掉
NOISE_WORDS = ["学院", "通知", "公示", "公告", "招聘", "会议", "讲座", "工作",
               "获奖", "喜报", "座谈", "培训", "走访", "活动", "新闻", "名单", "信箱"]


def fetch_soup(url, retries=2):
    """下载网页并解析。失败自动重试，仍失败返回 None。"""
    for _ in range(retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20, verify=False)
            resp.encoding = resp.apparent_encoding
            if resp.status_code == 200:
                return BeautifulSoup(resp.text, "html.parser")
        except Exception:
            pass
        time.sleep(1)   # 失败等 1 秒再试
    return None


NAME_RE = re.compile(r"^[\u4e00-\u9fff·]{2,5}$")


def clean_name(text):
    """从链接文字里提取人名。
    有的学院链接文字是「陈素教授，硕士生导师」「2020-09-22雷振扬」「吴海广(美术与书法)」
    「陈连清学科专业：…研究方向：…」，要截掉日期/括号/描述，只留姓名。"""
    t = text.replace("\u200b", "").replace("\u3000", "").replace(" ", "").strip()
    t = re.sub(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}", "", t)   # 去掉日期前缀（如 2020-09-22）
    t = re.sub(r"[（(].*?[)）]", "", t)                      # 去掉括号里的注解（如 (美术与书法)）
    # 去掉误粘在姓名末尾的职称/学位残留（如「刘超副」「张三副教授」「王贵学博士」）
    for suf in ("副教授", "教授", "讲师", "助教", "博士", "硕士", "副"):
        if t.endswith(suf) and len(t) - len(suf) >= 2:
            t = t[:-len(suf)]
            break
    if len(t) > 5:
        for sep in ["学科", "研究方向", "职称", "职务", "教授", "副教授", "讲师", "，", ","]:
            idx = t.find(sep)
            if idx >= 2:
                return t[:idx]
        return ""
    return t if NAME_RE.match(t) else ""


def get_teacher_list(soup, list_url, link_regex=None):
    """从列表页解析出导师 (姓名, 完整链接)。
    默认链接需含 info/；link_regex 传入时按正则匹配链接（用于特殊模板的学院）。"""
    result, seen = [], set()
    for a in soup.find_all("a", href=True):
        full = urljoin(list_url, a["href"]).strip()   # 去 URL 末尾的空格（否则请求会 400）
        if "scuec.edu.cn" not in full:
            continue
        if link_regex:
            if not re.search(link_regex, full):
                continue
        elif "info/" not in full:
            continue
        name = clean_name(a.get_text(strip=True))
        if not name or any(w in name for w in NOISE_WORDS):
            continue
        if full not in seen:
            seen.add(full)
            result.append((name, full))
    return result


# 职称提取（副教授必须在教授前，避免误匹配）
TITLE_RE = re.compile(r"副教授|助理教授|副研究员|研究员|教授|讲师|助教|高级工程师|工程师")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def extract_title(text):
    m = TITLE_RE.search(text)
    return m.group(0) if m else ""


def extract_email(text):
    m = EMAIL_RE.search(text)
    return m.group(0) if m else ""


# 研究方向字段里常见的「下一段」标记：出现就截断（这些是简介/项目/成果等正文的开头）
DIR_STOP_WORDS = [
    "个人简介", "个人简历", "个人情况", "基本情况", "简历", "学者简介", "教师简介", "简介",
    "学术经历", "工作经历", "学习经历", "教育经历", "教育背景", "主要经历", "研究经历", "经历",
    "进修经历", "访学经历", "教学教研", "科研情况",
    "科研项目", "科研和教研项目", "教研项目", "代表性成果", "代表性论文", "代表性研究",
    "科研成果", "研究成果", "科研及成果", "教学情况", "学术贡献", "主持项目", "招生方向", "招生",
    "近年毕业", "去向", "毕业", "研究内容",
    "学术兼职", "社会兼职", "兼职",
    "主要应用领域", "应用领域", "通讯地址",
    "讲授", "主讲", "承担", "主持", "参与", "论文", "发表", "获奖", "荣誉", "奖励", "专利",
    "主要教授", "教授课程", "讲授课程", "主讲课程",
    "邮箱", "Email", "E-mail", "电话", "联系", "地址", "◆", "（一）", "（二）", "(一)", "(二)",
]


def clean_direction(d):
    """清洗研究方向：截掉后面混进来的「个人简介 / 科研项目 / 代表性成果」等正文。"""
    if not d:
        return ""
    d = d.strip()
    cut = len(d)
    for w in DIR_STOP_WORDS:
        i = d.find(w)
        if 0 <= i < cut:
            cut = i
    d = d[:cut]
    # 中文序号小标题（如「四、科研及成果」）处截断
    m = re.search(r"[一二三四五六七八九十]+、", d)
    if m and m.start() > 1:
        d = d[:m.start()]
    # 句号/分号处截断（只留第一句）
    m = re.search(r"[。；;]", d)
    if m:
        d = d[:m.start()]
    # 去掉尾巴上的标点/字母残留（如「高校风险 u」）和「主要/包括」这类连接词
    d = re.sub(r"[\s，,、；;：:\-—·•]+$", "", d)
    d = re.sub(r"(?:\s+[A-Za-z0-9]\s*)+$", "", d).strip()
    d = re.sub(r"(?:主要|包括|如下)+$", "", d).strip()
    # 去掉开头「(长期)主要从事 / 包括：」和结尾「…的研究 / 等研究 / 方面」这类废话
    d = re.sub(r"^(?:长期)?(?:主要)?从事\s*", "", d).strip()
    d = re.sub(r"^包括\s*[:：]?\s*", "", d).strip()
    changed = True
    while changed:
        changed = False
        for suf in ("等方面的研究", "等领域的研究", "的研究工作", "的研究", "等研究", "研究工作", "研究", "方面"):
            if d.endswith(suf) and len(d) > len(suf) + 1:
                d = d[:-len(suf)].strip()
                changed = True
                break
    d = re.sub(r"[\s，,、；;：:]+$", "", d)
    return d[:80]


def _strip_dir_prefix(rest):
    """去掉「研究方向」后面的连接词/重复标签（：主要、为、研究领域：…）。"""
    for _ in range(3):
        new = re.sub(r"^[\s:：=为是，,、]*(?:（[^）]*）)?\s*(?:主要集中(?:在)?|主要)?\s*", "", rest)
        new = re.sub(r"^(?:研究)?(?:方向|领域)\s*(?:为|是|[:：])?\s*", "", new)
        if new == rest:
            break
        rest = new
    return rest


def extract_direction(text):
    """尽力从正文里找「研究方向 / 研究领域」。抓不到返回空串。"""
    m = None
    for mm in re.finditer(r"(?:主要)?研究(?:方向|领域)", text):
        tail = text[mm.end():mm.end() + 4]
        if re.match(r"^[及与和、]", tail):   # 跳过「研究领域及方向」这种标题
            continue
        m = mm
        break
    if m:
        rest = text[m.end():]
        rest = _strip_dir_prefix(rest)
        stop = re.search(r"[。；;]|讲授|主讲|承担|主持|获奖|Email|E-mail|电子邮箱|邮箱|电话|联系", rest)
        d = rest[:stop.start()] if stop else rest
        return clean_direction(d.strip(" ，,、。；;").rstrip(" l|·•电子")[:80])
    m2 = re.search(r"(?:主要)?从事\s*.{2,60}?\s*(?:研究|方面)", text)
    if m2:
        return clean_direction(m2.group(0).strip()[:80])
    return ""


def clean_text(text):
    """去掉源网页的碎空格（中文/数字/标点之间的空格）。"""
    if not text:
        return text
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=\d)\s+(?=\d)", "", text)
    text = re.sub(r"(?<=\d)\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=\d)", "", text)
    text = re.sub(r"\s*([，。、；：,;])\s*", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text


def extract_body(soup):
    """鲁棒提取详情页正文：去掉 script/style，取文本最密集的容器。"""
    for tag in soup(["script", "style"]):
        tag.decompose()
    best, best_len = "", 0
    for node in soup.find_all(["div", "article"]):
        text = node.get_text(" ", strip=True)
        if len(text) > best_len:
            best, best_len = text, len(text)
    return clean_text(best or soup.get_text(" ", strip=True))


def parse_detail(url, name_from_list):
    """抓单个导师主页，返回 dict。"""
    soup = fetch_soup(url)
    if soup is None:
        return None
    body = extract_body(soup)
    # 姓名直接用列表页链接文字（最可靠；详情页标题容易被面包屑导航干扰）
    name = name_from_list
    return {
        "name": name,
        "title": extract_title(body),
        "research_direction": extract_direction(body),
        "email": extract_email(body),
        "intro": body,
        "url": url,
        "source": "导师队伍",
        "crawled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def collect_list_items(list_url, link_regex=None, max_pages=40):
    """抓列表页并自动跟随「下页」翻页，返回 [(姓名, 详情URL)]。"""
    result, seen = [], set()
    visited = set()
    queue = [list_url]
    while queue and len(visited) < max_pages:
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)
        soup = fetch_soup(url)
        if soup is None:
            print(f"    ⚠️ 列表页抓取失败: {url}")
            continue
        for name, full in get_teacher_list(soup, url, link_regex):
            if full not in seen:
                seen.add(full)
                result.append((name, full))
        # 找「下页」链接（翻页）
        for a in soup.find_all("a", href=True):
            if a.get_text(strip=True) in ("下页", "下一页", ">", "›"):
                nxt = urljoin(url, a["href"]).strip()
                if nxt not in visited and "scuec.edu.cn" in nxt:
                    queue.append(nxt)
                break
        time.sleep(SLEEP_SECONDS)
    return result


def crawl_cards(url, school_name, college_name, max_pages=30):
    """卡片式列表（如民族学与社会学学院）：div.shitit 里有 h2 姓名 + p 职称 + 邮箱，
    没有详情页链接，直接从卡片里提信息（自动跟随「下页」翻页）。"""
    out, seen = [], set()
    visited, queue = set(), [url]
    while queue and len(visited) < max_pages:
        page = queue.pop(0)
        if page in visited:
            continue
        visited.add(page)
        soup = fetch_soup(page)
        if soup is None:
            continue
        for card in soup.select("div.shitit"):
            h = card.find("h2")
            if not h:
                continue
            name = clean_name(h.get_text(strip=True))
            if not name or name in seen:
                continue
            seen.add(name)
            text = card.get_text(" ", strip=True)
            out.append({
                "name": name,
                "title": extract_title(text),
                "research_direction": "",
                "email": extract_email(text),
                "intro": clean_text(text),
                "url": page,
                "source": "导师队伍",
                "crawled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "school": school_name,
                "college": college_name,
            })
            print(f"    ✅ {name} 职称={out[-1]['title'] or '未识别'}")
        for a in soup.find_all("a", href=True):
            if a.get_text(strip=True) in ("下页", "下一页", ">", "›"):
                nxt = urljoin(page, a["href"]).strip()
                if nxt not in visited and "scuec.edu.cn" in nxt:
                    queue.append(nxt)
                break
        time.sleep(SLEEP_SECONDS)
    return out


# 纯文字名单里的职称词（"教 授：" 中间可能夹空格）
TEXT_TITLE_RE = re.compile(r"(副\s*教\s*授|教\s*授|讲\s*师|助\s*教|实验教师)\s*[:：]")


def _split_names(seg):
    """把「张三 李四 王 五」这种文字段切成姓名列表。"""
    toks = [t for t in re.split(r"[、，,;；\s]+", seg) if t]
    names, i = [], 0
    while i < len(toks):
        t = toks[i]
        # 跳过括号注释（如「（兼职）」「（2026年3月更新）」）和页脚文字
        if re.search(r"[（()）]|更新|作者|责编|审核|上传|地址", t):
            i += 1
            continue
        # 两个字的姓名被空格拆成两个单字（如「刘 利」）→ 拼回来
        if len(t) == 1 and i + 1 < len(toks) and len(toks[i + 1]) == 1:
            names.append(t + toks[i + 1])
            i += 2
            continue
        if re.match(r"^[\u4e00-\u9fff·]{2,5}$", t):
            names.append(t)
        i += 1
    return names


def crawl_text_list(url, school_name, college_name):
    """纯文字名单式的师资页（国家安全学院、机器人学院）：
    正文形如「教授：张三 李四 副教授：王五 讲师：赵六」，没有详情页链接。"""
    soup = fetch_soup(url)
    if soup is None:
        return []
    for s in soup(["script", "style"]):
        s.decompose()
    text = soup.get_text(" ", strip=True)
    matches = list(TEXT_TITLE_RE.finditer(text))
    if not matches:
        return []
    end = len(text)
    for stop in ("责编", "作者", "上传", "地址"):
        idx = text.find(stop, matches[-1].end())
        if idx > 0:
            end = min(end, idx)
    out = []
    for j, m in enumerate(matches):
        title = re.sub(r"\s+", "", m.group(1))
        seg_end = matches[j + 1].start() if j + 1 < len(matches) else end
        seg = text[m.end():seg_end]
        for name in _split_names(seg):
            out.append({
                "name": name,
                "title": title,
                "research_direction": "",
                "email": "",
                "intro": "",
                # 一张名单页对应多位老师，URL 后加 #姓名 保证唯一（否则入库时会被去重掉）
                "url": url + "#" + name,
                "source": "师资名单",
                "crawled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "school": school_name,
                "college": college_name,
            })
            print(f"    ✅ {name} 职称={title}")
    return out


def crawl_college(school_name, college):
    """爬一个学院的所有导师栏目，返回该学院的导师列表。"""
    teachers, seen_names = [], set()
    # 特殊：卡片式列表
    for url in college.get("card_urls") or []:
        print(f"  卡片页：{url}")
        for t in crawl_cards(url, school_name, college["name"]):
            if t["name"] not in seen_names:
                seen_names.add(t["name"])
                teachers.append(t)
    # 特殊：纯文字名单
    for url in college.get("text_urls") or []:
        print(f"  文字名单：{url}")
        for t in crawl_text_list(url, school_name, college["name"]):
            if t["name"] not in seen_names:
                seen_names.add(t["name"])
                teachers.append(t)
    urls = college.get("teacher_urls") or []
    link_regex = college.get("link_regex")
    for list_url in urls:
        print(f"  列表页：{list_url}")
        items = collect_list_items(list_url, link_regex)
        print(f"    解析到 {len(items)} 个候选人链接")
        for name, url in items:
            if name in seen_names:
                continue
            seen_names.add(name)
            data = parse_detail(url, name)
            if data is None:
                print(f"    ❌ {name} 详情失败")
                continue
            data["school"] = school_name
            data["college"] = college["name"]
            teachers.append(data)
            print(f"    ✅ {name} 职称={data['title'] or '未识别'} "
                  f"方向={data['research_direction'][:20] or '未识别'}")
            time.sleep(SLEEP_SECONDS)
    return teachers


def main():
    cfg = json.load(open(CONFIG_FILE, encoding="utf-8"))
    all_teachers = []
    for school in cfg["schools"]:
        print("=" * 60)
        print(f"学校：{school['name']}")
        for college in school["colleges"]:
            print(f"\n学院：{college['name']}")
            if not college.get("teacher_urls"):
                print("  （未配置导师栏目 URL，跳过）")
                continue
            all_teachers.extend(crawl_college(school["name"], college))

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_teachers, f, ensure_ascii=False, indent=2)
    print("\n" + "=" * 60)
    print(f"完成！共抓取 {len(all_teachers)} 位导师，保存到 {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
