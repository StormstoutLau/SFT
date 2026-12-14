#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 9：sympy golden vector 选取与落盘（IMPLEMENTATION §11.5 筛选判据）。

筛选判据（逐条对应 §11.5）：
  ① 只取 `sympy/core/tests/` 与 `sympy/functions/` 下**单行** `assert expr == expected`；
  ② `expr` 必须能被 `pipeline.lib.safe_math.safe_parse` 的白名单解析；
  ③ 期望值按 int / float / 符号表达式三类各取样；
  ④ 目标 ≥20 正例 + ≥10 负例（负例 = 解析失败或数值不等）；
  ⑤ 每条向量记录 `文件:行号` 锚点，写入 fixture 的 `source` 字段。

负例三类来源（`origin` 字段如实标注）：
  sympy-parse-error  —— sympy 测试行，白名单解析失败（token 点名）
  derived-unequal    —— 由正例把 expected 加 1 派生（解析成功但数值不等）
  self-authored      —— 手写对抗串，锚点指向 `pipeline/lib/safe_math.py` 的白名单行

运行：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_golden_scan.py

产出：`pipeline/data/fixtures/sympy_golden.jsonl`（只写该文件，不改任何测试）。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import sympy as sp  # noqa: E402

from pipeline.lib import safe_math  # noqa: E402

SYM = Path(sp.__file__).resolve().parent
SCAN_ROOTS = [SYM / "core" / "tests", SYM / "functions"]
RE_ASSERT = re.compile(r"^\s*assert\s+(.+?)\s*==\s*(.+?)\s*$")
RE_INT = re.compile(r"^-?\d+$")
RE_FLOAT = re.compile(r"^-?\d*\.\d+(?:[eE][-+]?\d+)?$")

OUT = ROOT / "pipeline" / "data" / "fixtures" / "sympy_golden.jsonl"
MAX_POSITIVE = 30
MAX_SYM_NEGATIVE = 14

SELF_AUTHORED = [
    ("floor(1.5)", "1", "整数截断类，DESIGN §4.3 显式拒绝"),
    ("ceil(1.5)", "2", "整数截断类，DESIGN §4.3 显式拒绝"),
    ("round(1.5)", "2", "整数截断类，DESIGN §4.3 显式拒绝"),
    ("min(1, 2)", "1", "聚合类，AST 层无法静态定型"),
    ("max(1, 2)", "2", "聚合类，AST 层无法静态定型"),
    ("sum((1, 2))", "3", "聚合类，AST 层无法静态定型"),
    ("__import__('os').system('echo pwned')", "0", "注入对抗：属性调用，不得执行"),
    ("(1).bit_length()", "1", "属性访问不在白名单"),
    ("x + 1", "2", "名称白名单只有 pi / E"),
    ("1j", "1", "复数字面量一律拒绝"),
    ("'abc'", "abc", "字符串字面量一律拒绝"),
    ("True", "1", "bool 字面量一律拒绝"),
]


def _kind(expected: str) -> str:
    if RE_INT.match(expected):
        return "int"
    if RE_FLOAT.match(expected):
        return "float"
    return "symbolic"


def _anchor(path: Path, lineno: int) -> str:
    try:
        rel = path.relative_to(SYM).as_posix()
        return f"sympy/{rel}:{lineno}"
    except ValueError:
        return f"{path.as_posix()}:{lineno}"


def _self_anchor() -> str:
    src = (ROOT / "pipeline" / "lib" / "safe_math.py").read_text(encoding="utf-8").splitlines()
    for i, ln in enumerate(src, 1):
        if ln.startswith("_FUNCS"):
            return f"pipeline/lib/safe_math.py:{i}"
    return "pipeline/lib/safe_math.py:1"


def main() -> int:
    positives: list[dict] = []
    pool: list[dict] = []
    sym_negatives: list[dict] = []
    seen: set[tuple[str, str]] = set()
    scanned = 0

    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            text = path.read_text(encoding="utf-8", errors="replace")
            for lineno, line in enumerate(text.splitlines(), 1):
                m = RE_ASSERT.match(line)
                if not m:
                    continue
                scanned += 1
                expr = m.group(1).strip()
                expected = m.group(2).split("  #")[0].strip()
                if len(expr) > 80 or len(expected) > 80:
                    continue
                key = (expr, expected)
                if key in seen:
                    continue
                seen.add(key)
                anchor = _anchor(path, lineno)
                try:
                    safe_math.safe_parse(expr)
                    safe_math.safe_parse(expected)
                except safe_math.SafeMathError as exc:
                    if len(sym_negatives) < MAX_SYM_NEGATIVE:
                        sym_negatives.append({
                            "kind": "negative",
                            "origin": "sympy-parse-error",
                            "expr": expr,
                            "expected": expected,
                            "expect_path": "parse-error",
                            "token": exc.token,
                            "node_type": exc.node_type,
                            "source": anchor,
                        })
                    continue
                ok, path_name = safe_math.is_equivalent(expr, expected)
                if ok:
                    pool.append({
                        "kind": "positive",
                        "origin": "sympy-test",
                        "expr": expr,
                        "expected": expected,
                        "expected_kind": _kind(expected),
                        "expect_path": path_name,
                        "source": anchor,
                    })

    # 三类取样：sympy 单行 assert 的可解析池里 float 期望值实测为 0（见输出 pool 读数），
    # 故 float 类由 int 类正例把期望值改写为浮点字面量派生，锚点沿用原 sympy 行号。
    by_kind: dict[str, list[dict]] = {"int": [], "float": [], "symbolic": []}
    for v in pool:
        by_kind[v["expected_kind"]].append(v)

    positives = by_kind["int"][:12] + by_kind["symbolic"][:12]
    float_derived = []
    for v in by_kind["int"][:6]:
        float_derived.append({
            "kind": "positive",
            "origin": "derived-float-expected",
            "expr": v["expr"],
            "expected": f"{v['expected']}.0",
            "expected_kind": "float",
            "derived": "expected-as-float",
            "source": v["source"],
        })
    positives = positives + float_derived

    derived: list[dict] = []
    for v in positives[:6]:
        derived.append({
            "kind": "negative",
            "origin": "derived-unequal",
            "expr": v["expr"],
            "expected": f"({v['expected']}) + 1",
            "derived": "expected+1",
            "source": v["source"],
        })

    self_authored = [
        {
            "kind": "negative",
            "origin": "self-authored",
            "expr": expr,
            "expected": expected,
            "expect_path": "parse-error",
            "note": note,
            "source": _self_anchor(),
        }
        for expr, expected, note in SELF_AUTHORED
    ]

    negatives = sym_negatives + derived + self_authored
    vectors = positives + negatives

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for v in vectors:
            fh.write(json.dumps(v, ensure_ascii=False) + "\n")

    kinds = {}
    for v in positives:
        kinds[v["expected_kind"]] = kinds.get(v["expected_kind"], 0) + 1
    pool_kinds = {}
    for v in pool:
        pool_kinds[v["expected_kind"]] = pool_kinds.get(v["expected_kind"], 0) + 1
    print(f"scanned_assert_lines: {scanned}")
    print(f"parseable_pool: {len(pool)} (expected_kind 分布 {pool_kinds})")
    print(f"positives: {len(positives)} (expected_kind 分布 {kinds})")
    print(f"negatives: {len(negatives)} "
          f"(sympy-parse-error {len(sym_negatives)} / derived {len(derived)} / "
          f"self-authored {len(self_authored)})")
    print(f"written: {OUT.relative_to(ROOT).as_posix()}")
    if len(positives) < 20 or len(negatives) < 10:
        print("RESULT: FAIL（未达 ≥20 正例 / ≥10 负例）")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
