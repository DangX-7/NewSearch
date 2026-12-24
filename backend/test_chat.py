# -*- coding: utf-8 -*-
"""测试多轮对话：验证 AI 能结合历史上下文理解追问。
运行：cd 到项目根目录，执行  py -m backend.test_chat
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)

# 第 1 轮
r1 = client.post("/ask", json={"question": "哪些老师研究偏微分方程？"})
d1 = r1.json()
print("第 1 轮问题：哪些老师研究偏微分方程？")
print("第 1 轮回答：", d1["answer"].replace("\n", " "))
print()

# 第 2 轮：带上第 1 轮的历史，用"他们"追问
# （模拟前端：assistant 内容里附带当时引用的导师资料）
src = "；".join(
    s["name"] + "（职称：" + (s["title"] or "未知") + "；方向：" + (s["direction"] or "未知") + "）"
    for s in d1["sources"]
)
history = [
    {"role": "user", "content": "哪些老师研究偏微分方程？"},
    {"role": "assistant", "content": d1["answer"] + "\n\n[本条回答引用的导师资料] " + src},
]
r2 = client.post("/ask", json={
    "question": "他们当中谁是副教授？",
    "history": history,
})
d2 = r2.json()
print("第 2 轮问题：他们当中谁是副教授？")
print("第 2 轮回答：", d2["answer"].replace("\n", " "))
