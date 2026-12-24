# -*- coding: utf-8 -*-
"""
快速测试 FastAPI 接口（不起服务器，用 TestClient 直接调 /ask）。
运行：cd 到项目根目录，执行  py -m backend.test_api
（注意用 -m 从项目根目录运行，这样 backend 才会被当成包导入）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)

# 测 /ask 接口
resp = client.post("/ask", json={"question": "哪些老师研究偏微分方程？"})
print("状态码:", resp.status_code)
data = resp.json()
print("\n回答：\n", data["answer"])
print("\n来源：")
for s in data["sources"]:
    print(f"  - {s['name']}（{s['title'] or '职称未知'}） {s['url']}")
