#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ⑧：四文档表格列数自洽终验。

为什么留这份脚本（E1 可重放）：Step 8 回写 DESIGN / IMPLEMENTATION 时新增了表格行与
`error_code` 列，行列数错位会静默改变表语义；本脚本按表块逐行核对列数。

口径：表格行 = 以 `|` 开头且以 `|` 结尾的散文行（代码围栏内不计）；**转义竖线 `\|`
不计入分隔符**（GFM 表格里 `\|` 是单元格内的字面竖线）；每行分隔符数须等于表头。

运行：
    python tools/probes/p014_table_columns.py                     # 四文档全扫
    python tools/probes/p014_table_columns.py spec/data-layer/DESIGN.md

只读：不修改任何文档；只依赖标准库。exit 1 = 存在列数不一致的行。
"""
from __future__ import annotations

import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = [ROOT / "spec" / "data-layer" / f"{n}.md"
           for n in ("RESEARCH", "DESIGN", "IMPLEMENTATION", "CHECKLIST")]

ESCAPED = "\x00"          # 占位：把转义竖线换成不可能出现在正文里的字符后再数


def count_sep(row: str) -> int:
    return row.replace("\\|", ESCAPED).count("|")


def scan(doc: Path) -> tuple[int, list[tuple[int, str, int, int]]]:
    lines = doc.read_text(encoding="utf-8").splitlines()
    in_fence = False
    tables: list[list[tuple[int, str]]] = []
    cur: list[tuple[int, str]] | None = None
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            if cur:
                tables.append(cur)
                cur = None
            continue
        if in_fence:
            continue
        if s.startswith("|") and s.endswith("|"):
            if cur is None:
                cur = []
            cur.append((i, s))
        elif cur:
            tables.append(cur)
            cur = None
    if cur:
        tables.append(cur)

    bad: list[tuple[int, str, int, int]] = []
    n_tables = 0
    for t in tables:
        if len(t) < 2:
            continue
        n_tables += 1
        head_n = count_sep(t[0][1])
        for ln, row in t:
            n = count_sep(row)
            if n != head_n:
                bad.append((ln, row, n, head_n))
    return n_tables, bad


def main(argv: list[str]) -> int:
    docs = [Path(a) for a in argv] or DEFAULT
    total_bad = 0
    for doc in docs:
        if not doc.is_absolute():
            doc = ROOT / doc
        n_tables, bad = scan(doc)
        rel = doc.resolve().relative_to(ROOT).as_posix()
        print(f"{rel}: tables={n_tables} rows_with_wrong_column_count={len(bad)}")
        for ln, row, n, head_n in bad:
            print(f"  L{ln}: pipes={n} head_pipes={head_n} :: {row[:110]}")
        total_bad += len(bad)
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
