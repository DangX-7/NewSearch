# -*- coding: utf-8 -*-
"""测试 DeepSeek API 是否可用。

读 .env 里的配置 → 连 DeepSeek → 发一句问候 → 打印回复。
运行：cd 到项目根目录，执行  py backend/test_deepseek.py
"""
import os
import sys

# 让中文输出不乱码（Windows 控制台默认 GBK）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
from openai import OpenAI

# 1. 读取 .env 里的配置
#    override=True：让 .env 的值优先于系统环境变量（避免被系统里旧的环境变量干扰）
load_dotenv(override=True)
api_key = os.getenv("DEEPSEEK_API_KEY")
base_url = os.getenv("DEEPSEEK_BASE_URL")
model = os.getenv("DEEPSEEK_MODEL")

print("读取到的配置：")
print("  API key 前缀:", (api_key[:8] + "……" if api_key else "❌ 未找到，请检查 .env"))
print("  base_url   :", base_url)
print("  model      :", model)

if not api_key:
    print("\n未找到 API key，请先填写 .env 文件。")
    sys.exit(1)

# 2. 创建 DeepSeek 客户端（DeepSeek 兼容 OpenAI 格式，所以用 openai 库）
client = OpenAI(api_key=api_key, base_url=base_url)

# 3. 发一句测试
try:
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "你好，请用一句话介绍你自己。"}],
    )
    print("\n✅ 连接成功！DeepSeek 回复：")
    print(resp.choices[0].message.content)
except Exception as e:
    print("\n❌ 连接失败，错误信息：")
    print(type(e).__name__, ":", e)
