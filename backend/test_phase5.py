# -*- coding: utf-8 -*-
"""阶段5 测试：跑一批问题，检查检索与回答准确性。
运行：cd 到项目根目录，执行  py -m backend.test_phase5
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.rag import ask

QUESTIONS = [
    "马涛研究什么方向？",
    "有哪些教授？",
    "谁研究统计学？",
    "有没有做人工智能的老师？",
    "机器学习方向有哪些导师？",
    "谁研究量子计算？",
    "这个学院有多少位导师？",
    "付海燕是哪个学院的？",
    "有没有研究密码学的老师？",
    "李浩光的邮箱是什么？",
]

for i, q in enumerate(QUESTIONS, 1):
    answer, results = ask(q)
    names = [r[0] for r in results]
    print(f"[{i}] 问：{q}")
    print(f"    检索到（{len(results)}）: {names}")
    print(f"    答：{answer.replace(chr(10), ' ')[:180]}")
    print()
