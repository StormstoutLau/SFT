#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 9：sympy golden vector 的锚点可解析性机械核验（E1 可重放）。

为什么留这份脚本：IMPLEMENTATION §11.5 的筛选判据 ⑤ 要求每条向量带 `文件:行号` 锚点，
而 `tests/test_safe_math.py::test_golden_vector_sources_are_file_line_anchors` 只校验
**锚点形态**（含 `:` 且尾部是数字）——形态正确不等于锚点指向真实行。本脚本按
`origin` 分桶，逐条把锚点解析到实际文件（sympy 锚点相对 site-packages，仓内锚点相对仓库根），
核对行号是否在文件范围内、该行是否出现表达式的标识符 token，并统计正/负例数量
是否满足 ≥20 正例 + ≥10 负例。

运行（数据层 venv；需已安装 sympy）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_golden_anchors.py

只读：不改 fixture，不改测试；只写同目录 `.readings.txt`。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "pipeline" / "data" / "fixtures" / "sympy_golden.jsonl"
OUT = Path(__file__).with_suffix(".readings.txt")

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def load() -> list[dict]:
    return [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def main() -> int:
    try:
        import sympy
    except ImportError:
        print("[P1] sympy 未安装，无法核验 sympy 锚点")
        return 1
    site_packages = Path(sympy.__file__).resolve().parent.parent

    rows = load()
    by_origin = Counter((row["origin"], row["kind"]) for row in rows)
    kinds = Counter(row["kind"] for row in rows)

    resolved: list[str] = []
    missing: list[str] = []
    out_of_range: list[str] = []
    token_miss: list[str] = []
    for row in rows:
        head, _, tail = row["source"].rpartition(":")
        base = site_packages if head.startswith("sympy/") else ROOT
        path = base / head
        if not path.exists():
            missing.append(f"{row['source']}  ({row['origin']} / {row['expr'][:40]})")
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        number = int(tail)
        if not 1 <= number <= len(lines):
            out_of_range.append(f"{row['source']}  (文件共 {len(lines)} 行)")
            continue
        text = lines[number - 1]
        tokens = [tok for tok in TOKEN_RE.findall(row["expr"]) if len(tok) > 1][:2]
        if tokens and not any(tok in text for tok in tokens):
            token_miss.append(f"{row['source']}  expr={row['expr'][:40]}  line={text.strip()[:70]}")
            continue
        resolved.append(row["source"])

    sympy_pos = sum(n for (origin, kind), n in by_origin.items()
                    if kind == "positive" and origin.startswith(("sympy", "derived")))
    sympy_neg = sum(n for (origin, kind), n in by_origin.items()
                    if kind == "negative" and origin.startswith(("sympy", "derived")))

    lines_out = [
        "## sympy golden vector 锚点核验",
        f"fixture: {GOLDEN.relative_to(ROOT).as_posix()}",
        f"sympy site-packages: {site_packages}",
        f"向量总数 = {len(rows)}；正例 = {kinds['positive']}；负例 = {kinds['negative']}",
        f"sympy/derived 来源：正例 = {sympy_pos}（门槛 ≥20）；负例 = {sympy_neg}（门槛 ≥10）",
        "",
        "| origin | kind | 条数 |",
        "|---|---|---|",
        *(f"| {origin} | {kind} | {n} |" for (origin, kind), n in sorted(by_origin.items())),
        "",
        f"锚点可解析且行内含表达式 token = {len(resolved)}",
        f"文件不存在 = {len(missing)}",
        f"行号越界 = {len(out_of_range)}",
        f"行内无 token = {len(token_miss)}",
    ]
    for label, bucket in (("文件不存在", missing), ("行号越界", out_of_range), ("行内无 token", token_miss)):
        for item in bucket:
            lines_out.append(f"  - {label}：{item}")

    verdict_ok = (len(missing) == 0 and len(out_of_range) == 0 and len(token_miss) == 0
                  and sympy_pos >= 20 and sympy_neg >= 10)
    lines_out += ["", f"判定：{'PASS' if verdict_ok else 'FAIL'}"]
    OUT.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print("\n".join(lines_out))
    return 0 if verdict_ok else 1


if __name__ == "__main__":
    sys.exit(main())
