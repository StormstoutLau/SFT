#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 9 红→绿读数记录器（E1 可重放）。

为什么留这份脚本：IMPLEMENTATION §8.4 要求每条红/绿读数都带「命令 + 输出摘录 + 时点」，
手抄会漏时点或抄错输出；本脚本把三者机械追加到同目录 `.readings.txt`。

运行（解释器 = 数据层 venv，命令以 `-m pytest ...` 形式给出）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_step9_redgreen.py \
        "RED tests/test_dj.py" -- -m pytest tests/test_dj.py -q

只读：不修改任何被测文件；只写 `.readings.txt`。
"""
from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

OUT = Path(__file__).with_suffix(".readings.txt")
MAX_LINES = 60


def main(argv: list[str]) -> int:
    if "--" not in argv:
        print("用法: p014_step9_redgreen.py <标签> -- <以 -m 开头的参数...>")
        return 3
    cut = argv.index("--")
    label = " ".join(argv[:cut]).strip() or "(no-label)"
    args = argv[cut + 1:]
    if not args:
        print("缺少命令")
        return 3
    cmd = [sys.executable, *args]
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    body = (proc.stdout or "") + (proc.stderr or "")
    lines = body.splitlines()
    tail = lines[-MAX_LINES:]
    block = [
        "=" * 78,
        f"## {label}",
        f"utc: {ts}",
        f"cmd: {' '.join(cmd)}",
        f"exit: {proc.returncode}",
        f"output_lines: {len(lines)}（摘录末 {len(tail)} 行）",
        "-" * 78,
        *tail,
        "",
    ]
    with OUT.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(block) + "\n")
    print(f"[recorded] {label} exit={proc.returncode} -> {OUT.name}")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
