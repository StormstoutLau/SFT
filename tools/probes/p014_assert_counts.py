#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 9：§8.1「实际断言数」列的机械计数器（E1 可重放）。

为什么留这份脚本：IMPLEMENTATION §8.1 要求 Step 9 落地后追加「实际断言数」列，而 AGENTS.md
禁止「文档中的计数声明与机械重数不一致」——手数 assert 会漏（嵌套 / helper 内断言），
本脚本用 ast 逐文件重数 test 函数与 assert 语句，输出可直接粘贴的 markdown 行。

运行（任意解释器；不导入 pipeline / data_juicer）：
    python tools/probes/p014_assert_counts.py

只读：不写任何文件。
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests"

# 与 IMPLEMENTATION §8.1 的 13 行一一对应（顺序同 §3.0 / §10）
FILES = (
    "test_normalize.py",
    "test_contract.py",
    "test_clean.py",
    "test_dedup.py",
    "test_decontam.py",
    "test_verify_math.py",
    "test_verify_exec.py",
    "test_deliver.py",
    "test_dj.py",
    "test_recheck.py",
    "test_safe_math.py",
    "test_cli.py",
    "test_integration.py",
)


def count(path: Path) -> tuple[int, int, int]:
    """返回 (test 函数数, assert 语句数, pytest.raises 调用数)。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tests = sum(1 for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.startswith("test_"))
    asserts = sum(1 for node in ast.walk(tree) if isinstance(node, ast.Assert))
    raises = sum(1 for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                 and node.func.attr == "raises")
    return tests, asserts, raises


def main() -> int:
    missing = [name for name in FILES if not (TESTS / name).exists()]
    if missing:
        print(f"[P1] 缺测试文件：{missing}")
        return 1

    total_tests = total_asserts = total_raises = 0
    for name in FILES:
        tests, asserts, raises = count(TESTS / name)
        total_tests += tests
        total_asserts += asserts
        total_raises += raises
        print(f"| `tests/{name}` | {tests} | {asserts} | {raises} |")

    print(f"| **合计（{len(FILES)} 文件）** | **{total_tests}** | **{total_asserts}** "
          f"| **{total_raises}** |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
