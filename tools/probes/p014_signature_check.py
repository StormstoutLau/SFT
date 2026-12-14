#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 10：CHECKLIST §3 五组「签名与 DESIGN §4.x 一致」的机械核验（E1 可重放）。

为什么留这份脚本：CHECKLIST §3 的五行「签名一致」没有测试方法列，判据不能靠人眼对读——
DESIGN 的签名写在代码块里，实现的签名在运行时。本脚本把 DESIGN §4.1-§4.5 的每个 `def`
解析成「参数名 / 参数种类 / 是否有默认值」三元组，与 `inspect.signature` 的实际值逐条比对；
另核 IMPLEMENTATION §3.1 声明的函数名是否等于实现里的函数名（§3.1 写 `run`，实现是 `run_stage`）。

运行（数据层 venv）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_signature_check.py

只读：不改任何被测文件；只写同目录 `.readings.txt`。
"""
from __future__ import annotations

import importlib
import inspect
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DESIGN = ROOT / "spec" / "data-layer" / "DESIGN.md"
IMPLEMENTATION = ROOT / "spec" / "data-layer" / "IMPLEMENTATION.md"
OUT = Path(__file__).with_suffix(".readings.txt")

STAGES = ("normalize", "contract", "clean", "dedup", "decontam",
          "verify_math", "verify_exec", "deliver")
TARGETS = (
    ("pipeline.lib.dj", ("install_shims", "assert_shims_installed", "explicit_num_proc",
                         "make_op", "to_dataset", "from_dataset",
                         "assert_no_internal_columns", "strip_internal_columns", "project_text")),
    ("pipeline.lib.safe_math", ("safe_parse", "is_equivalent")),
    ("pipeline.cli", ("main",)),
    ("pipeline.lib.recheck", ("contamination_hits", "assert_recheck_independence")),
)

DEF_RE = re.compile(r"^def\s+(\w+)\s*\(")


def design_defs() -> dict[str, tuple[int, str]]:
    """返回 {函数名: (行号, 参数原文)}，只取 §4 内的 def。"""
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    out: dict[str, tuple[int, str]] = {}
    in_section = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("## 4."):
            in_section = True
        elif line.startswith("## 5."):
            in_section = False
        match = DEF_RE.match(line) if in_section else None
        if match:
            start = index
            depth = line.count("(") - line.count(")")
            buffer = [line]
            while depth > 0 and index + 1 < len(lines):
                index += 1
                buffer.append(lines[index])
                depth += lines[index].count("(") - lines[index].count(")")
            joined = " ".join(part.strip() for part in buffer)
            params = joined[joined.index("(") + 1: joined.rindex(")")]
            out[match.group(1)] = (start + 1, params)
        index += 1
    return out


def split_params(text: str) -> list[str]:
    parts, depth, current = [], 0, []
    for char in text:
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if "".join(current).strip():
        parts.append("".join(current).strip())
    return [part for part in parts if part]


def design_triples(params: str) -> list[tuple[str, str, bool]]:
    out: list[tuple[str, str, bool]] = []
    keyword_only = False
    for part in split_params(params):
        if part == "*":
            keyword_only = True
            continue
        if part.startswith("**"):
            out.append((part.lstrip("*").split(":")[0].split("=")[0].strip(), "var-keyword", "=" in part))
            continue
        if part.startswith("*"):
            keyword_only = True
            part = part[1:]
            if part.startswith("*"):
                out.append((part.lstrip("*").split(":")[0].split("=")[0].strip(),
                            "var-keyword", "=" in part))
                continue
        name = part.split(":")[0].split("=")[0].strip()
        out.append((name, "keyword-only" if keyword_only else "positional", "=" in part))
    return out


def actual_triples(func) -> list[tuple[str, str, bool]]:
    out: list[tuple[str, str, bool]] = []
    for name, param in inspect.signature(func).parameters.items():
        kind = {inspect.Parameter.POSITIONAL_ONLY: "positional",
                inspect.Parameter.POSITIONAL_OR_KEYWORD: "positional",
                inspect.Parameter.KEYWORD_ONLY: "keyword-only",
                inspect.Parameter.VAR_POSITIONAL: "var-positional",
                inspect.Parameter.VAR_KEYWORD: "var-keyword"}[param.kind]
        out.append((name, kind, param.default is not inspect.Parameter.empty))
    return out


def main() -> int:
    defs = design_defs()
    rows: list[str] = []
    bad: list[str] = []

    def check(label: str, name: str, func, design_line: int, design_params: str) -> None:
        want = design_triples(design_params)
        got = actual_triples(func)
        ok = want == got
        if not ok:
            bad.append(f"{label}::{name}")
        rows.append(f"| {label} | `{name}` | DESIGN.md:{design_line} | "
                    f"`{design_params.strip()}` | `{want}` | `{got}` | {'一致' if ok else '**不一致**'} |")

    for stage in STAGES:
        module = importlib.import_module(f"pipeline.stages.{stage}")
        line, params = defs["run_stage"]
        check(f"§4.1 / stages.{stage}", "run_stage", module.run_stage, line, params)

    for module_path, names in TARGETS:
        module = importlib.import_module(module_path)
        for name in names:
            if name not in defs:
                bad.append(f"{module_path}::{name}（DESIGN §4 无此 def）")
                rows.append(f"| {module_path} | `{name}` | — | DESIGN §4 未声明 | — | — | **缺声明** |")
                continue
            line, params = defs[name]
            check(f"DESIGN §4 / {module_path}", name, getattr(module, name), line, params)

    impl_text = IMPLEMENTATION.read_text(encoding="utf-8")
    declared = re.search(r"### 3\.1 normalize.*?\n- \*\*签名\*\*：`def (\w+)\(", impl_text, re.S)
    declared_name = declared.group(1) if declared else "(未解析)"
    actual_name = "run_stage"
    name_ok = declared_name == actual_name
    if not name_ok:
        bad.append("IMPLEMENTATION §3.1 声明名")
    rows.append(f"| IMPLEMENTATION §3.1 | 声明函数名 | IMPLEMENTATION.md:142 | "
                f"`def {declared_name}(...)` | `{declared_name}` | `{actual_name}` | "
                f"{'一致' if name_ok else '**不一致**'} |")

    header = [
        "## CHECKLIST §3 签名一致性核验",
        f"DESIGN: {DESIGN.relative_to(ROOT).as_posix()}（§4.1-§4.5）",
        f"IMPLEMENTATION: {IMPLEMENTATION.relative_to(ROOT).as_posix()}（§3.1 声明名）",
        f"阶段模块数 = {len(STAGES)}（run_stage 实际定义数 = "
        f"{sum(1 for s in STAGES if hasattr(importlib.import_module(f'pipeline.stages.{s}'), 'run_stage'))}）",
        "",
        "| 落点 | 函数 | DESIGN 出处 | DESIGN 参数原文 | DESIGN 三元组 | 实际三元组 | 判定 |",
        "|---|---|---|---|---|---|---|",
    ]
    footer = ["", f"不一致项 = {len(bad)}", *(f"  - {item}" for item in bad),
              "", f"判定：{'PASS' if not bad else 'FAIL'}"]
    OUT.write_text("\n".join(header + rows + footer) + "\n", encoding="utf-8")
    print("\n".join(header + rows + footer))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
