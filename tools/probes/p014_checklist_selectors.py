#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 10：CHECKLIST §2 逐项「测试方法」选择器机械核验（E1 可重放）。

为什么留这份脚本：CHECKLIST §2 的 50 个验收项各写了 `pytest <文件> -k <选择器>`，
「该项有没有对应测试」不能靠人眼判断（选择器可能拼错、测试可能改名后失配、
选择器可能命中**另一条**测试）。本脚本逐条**真实执行**
`pytest <文件> --collect-only -q -k <选择器>`，把「命中用例数 + 全部 node id」
写成可回填的表；任一子命令命中 0 的项即判「无测试覆盖」。

v2（Step 10）：一个单元格允许写**多条** pytest 命令（DoD 跨文件时必需），
选择器允许带引号与 `or` / `and` / `not` 布尔表达式。

运行（数据层 venv）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_checklist_selectors.py

只读：不改 CHECKLIST，不改任何被测文件；只写同目录 `.readings.txt`。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
CHECKLIST = ROOT / "spec" / "data-layer" / "CHECKLIST.md"
OUT = Path(__file__).with_suffix(".readings.txt")

SECTION_RE = re.compile(r"^###\s+(2\.\d+)\s")
ROW_RE = re.compile(r"^\|(.+)\|\s*$")
CMD_RE = re.compile(r"pytest\s+(\S+)\s+-k\s+(\"[^\"]+\"|'[^']+'|[A-Za-z0-9_]+)")
SUMMARY_RE = re.compile(r"(\d+)\s+tests?\s+collected|(\d+)/\d+\s+tests?\s+collected")
MAX_NODES = 8


def parse_items() -> list[tuple[str, str, str, list[tuple[str, str]]]]:
    """返回 [(小节, 验收项, 命令原文, [(文件, 选择器)])]，只取 §2 且测试方法含 pytest -k 的行。"""
    items: list[tuple[str, str, str, list[tuple[str, str]]]] = []
    section = ""
    for line in CHECKLIST.read_text(encoding="utf-8").splitlines():
        m = SECTION_RE.match(line)
        if m:
            section = m.group(1)
            continue
        if not section or not line.startswith("|"):
            continue
        row = ROW_RE.match(line)
        if not row:
            continue
        cells = [cell.strip() for cell in row.group(1).split("|")]
        if len(cells) < 6 or cells[0] in ("验收项", "") or set(cells[0]) <= {"-", ":"}:
            continue
        if "pytest" not in cells[2]:
            continue
        commands = [(path, selector.strip("\"'"))
                    for path, selector in CMD_RE.findall(cells[2])]
        items.append((section, cells[0], cells[2], commands))
    return items


def collect(path: str, selector: str) -> tuple[int, str, list[str]]:
    """执行 --collect-only，返回 (命中数, 摘要行, node id 列表)。"""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", path, "--collect-only", "-q", "-k", selector],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    body = (proc.stdout or "") + (proc.stderr or "")
    lines = [line for line in body.splitlines() if line.strip()]
    node_ids = [line for line in lines if "::" in line and not line.startswith("=")]
    summary = next((line for line in reversed(lines)
                    if "collected" in line or "no tests ran" in line), lines[-1] if lines else "")
    hit = SUMMARY_RE.search(summary)
    if hit:
        count = int(hit.group(1) or hit.group(2))
    else:
        count = len(node_ids) if "no tests ran" not in summary else 0
    return count, summary.strip(), node_ids


def main() -> int:
    items = parse_items()
    if not items:
        print("[P1] 未解析到任何 §2 验收项")
        return 1

    rows: list[str] = []
    zero: list[str] = []
    unparsed: list[str] = []
    for section, name, command, commands in items:
        if not commands:
            unparsed.append(f"{section} {name}")
            rows.append(f"| {section} | {name} | `{command}` | 命令无法解析 | — |")
            print(rows[-1], flush=True)
            continue
        total = 0
        details: list[str] = []
        row_zero = False
        for path, selector in commands:
            count, _summary, nodes = collect(path, selector)
            total += count
            if count <= 0:
                row_zero = True
            shown = " ".join(node.split("::")[-1] for node in nodes[:MAX_NODES])
            if len(nodes) > MAX_NODES:
                shown += f" …(+{len(nodes) - MAX_NODES})"
            details.append(f"`{path} -k {selector}` → {count}：{shown or '—'}")
        if row_zero:
            zero.append(f"{section} {name}")
        rows.append(f"| {section} | {name} | {total} | {'<br>'.join(details)} |")
        print(rows[-1], flush=True)

    header = [
        "| 小节 | 验收项 | 命中合计 | 逐命令命中与 node id |",
        "|---|---|---|---|",
    ]
    footer = [
        "",
        f"解析项数 = {len(items)}；命中 0 的项 = {len(zero)}；命令无法解析的项 = {len(unparsed)}",
        *(f"  - 命中 0：{item}" for item in zero),
        *(f"  - 无法解析：{item}" for item in unparsed),
    ]
    OUT.write_text("\n".join(header + rows + footer) + "\n", encoding="utf-8")
    print("\n".join(footer))
    return 1 if (zero or unparsed) else 0


if __name__ == "__main__":
    sys.exit(main())
