# -*- coding: utf-8 -*-
"""
把过长的「研究方向」用 DeepSeek 压缩成简短短语（<= 25 字），覆盖写回 JSON。

运行：py crawler/compress_directions.py
结果另存 data/direction_override.json，以后重新清洗时可复用。
"""
import json
import re
import sys
import time

sys.path.insert(0, "backend")
from rag import client, MODEL

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

JSON_PATH = "data/teachers_all.json"
OVERRIDE_PATH = "data/direction_override.json"
MAX_LEN = 40      # 超过这个长度就压缩


def compress(text):
    """调 DeepSeek 把研究方向压成短语；失败返回空串。"""
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content":
                    "把给定的导师研究方向精简成一句简短短语（不超过 25 个字），"
                    "保留核心关键词，用顿号或斜杠分隔。只输出精简后的短语，不要解释。"},
                {"role": "user", "content": text},
            ],
            temperature=0,
        )
        out = resp.choices[0].message.content.strip()
        out = out.splitlines()[0].strip().strip("。；; \"'“”")
        out = re.sub(r"^(研究方向[:：]\s*|精简后[:：]\s*)", "", out)
        return out[:30]
    except Exception as e:
        print("  ⚠️ API 失败:", e)
        return ""


def main():
    with open(JSON_PATH, encoding="utf-8") as f:
        teachers = json.load(f)

    try:
        with open(OVERRIDE_PATH, encoding="utf-8") as f:
            override = json.load(f)
    except Exception:
        override = {}

    targets = [t for t in teachers if len(t.get("research_direction") or "") > MAX_LEN]
    print(f"需要压缩的方向: {len(targets)} 条")
    done = 0
    for t in targets:
        key = t["college"] + "|" + t["name"] + "|" + t["url"]
        if key in override and override[key]:
            t["research_direction"] = override[key]
            continue
        old = t["research_direction"]
        new = compress(old)
        if new and new != old:
            override[key] = new
            t["research_direction"] = new
            done += 1
            print(f"  ✅ {t['name']}: {old[:40]}… → {new}")
        else:
            print(f"  ⚠️ {t['name']}: 压缩失败，保留原值")
        time.sleep(0.2)

    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(teachers, f, ensure_ascii=False, indent=2)
    with open(OVERRIDE_PATH, "w", encoding="utf-8") as f:
        json.dump(override, f, ensure_ascii=False, indent=2)
    print(f"完成：新压缩 {done} 条")


if __name__ == "__main__":
    main()
