#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ⑦：CHECKLIST §10.1 验收统计的机械重数核验。

为什么留这份脚本（E1 可重放）：CHECKLIST §10.1 的每一格都声明「= 机械重数」，且
§10.1 的「核验命令」指向本文件；放在 gitignore 的 `tmp/` 等于声明不可重放，故入库。

口径（与 CHECKLIST §10.1「机械计数规则」一致）：
  计数对象 = 文件中三个状态字形的每一次出现：
      U+2610 ☐ = 待办 · U+2611 ☑ = 通过 · U+2717 ✗ = 失败
  §1 + §9 → 文档一致性；§2 → 功能；§3 → 接口；§4 → 不变式；
  §5 → 错误处理；§6 → 性能；§7 → 兼容性；§8.1 + §8.3 → ADD 审计；
  §8.2 / §10 / §11 / 文件头 必须为 0（这四处不承载状态单元格）。

运行：
    python tools/probes/p014_checklist_counts.py        # 读数 + 逐类比对
    python tools/probes/p014_checklist_counts.py --write # 同时写 .readings.txt

只读：不修改任何文档；只依赖标准库。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "spec" / "data-layer" / "CHECKLIST.md"
OUT_FILE = Path(__file__).with_suffix(".readings.txt")

PENDING, PASS, FAIL = "\u2610", "\u2611", "\u2717"
GLYPHS = (PENDING, PASS, FAIL)

RE_TOP = re.compile(r"^##\s*(\d+)\.")
RE_SUB8 = re.compile(r"^###\s*8\.(\d)")

CATEGORY = {
    "文档一致性": ["1", "9"],
    "功能": ["2"],
    "接口": ["3"],
    "不变式": ["4"],
    "错误处理": ["5"],
    "性能": ["6"],
    "兼容性": ["7"],
    "ADD 审计": ["8.1", "8.3"],
}
MUST_BE_ZERO = ["head", "8.2", "10", "11"]


def main(argv: list[str]) -> int:
    text = DOC.read_text(encoding="utf-8")
    lines = text.splitlines()

    buckets: dict[str, list[int]] = {}
    top = None
    sub8 = None
    for ln in lines:
        m = RE_TOP.match(ln)
        if m:
            top = m.group(1)
            sub8 = None
        m8 = RE_SUB8.match(ln)
        if m8 and top == "8":
            sub8 = m8.group(1)
        key = f"{top}.{sub8}" if (top == "8" and sub8) else top
        if key is None:
            key = "head"
        cur = buckets.setdefault(key, [0, 0, 0])
        cur[0] += ln.count(PENDING)
        cur[1] += ln.count(PASS)
        cur[2] += ln.count(FAIL)

    # --- 解析 §10.1 表 ---
    head = re.search(r"^###\s*10\.1\s*验收统计\s*$", text, re.M)
    declared: dict[str, tuple[str, ...]] = {}
    total = None
    if head:
        for ln in text[head.end():].splitlines():
            s = ln.strip()
            if not s.startswith("|"):
                if declared or total:
                    break
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) < 5:
                continue
            label = cells[0].replace("*", "").strip()
            if not label or set(label) <= set("-: "):
                continue
            vals = tuple(cells[1:5])
            if label == "总计":
                total = vals
            elif label in CATEGORY:
                declared[label] = vals

    out: list[str] = []
    fail = 0

    def emit(line: str = "") -> None:
        out.append(line)

    def tot(key: str) -> int:
        return sum(buckets.get(key, [0, 0, 0]))

    emit("== 章节重数（待办/通过/失败）==")
    for k in sorted(buckets, key=lambda x: (len(x), x)):
        p, a, f = buckets[k]
        if p or a or f:
            emit(f"  §{k}: 待办 {p} / 通过 {a} / 失败 {f}")

    emit("== 类别重数 vs §10.1 声明 ==")
    for cat, keys in CATEGORY.items():
        act = [sum(buckets.get(k, [0, 0, 0])[i] for k in keys) for i in range(3)]
        n_act = sum(act)
        decl = declared.get(cat)
        ok = False
        if decl is not None and all(v.isdigit() for v in decl):
            ok = [int(v) for v in decl] == [n_act, act[1], act[2], act[0]]
        emit(f"  {cat}: 机械 总数 {n_act} 通过 {act[1]} 失败 {act[2]} 待办 {act[0]}"
             f" / 声明 {decl} -> {'OK' if ok else 'MISMATCH'}")
        if not ok:
            fail += 1

    emit("== 必须为 0 的章节 ==")
    for k in MUST_BE_ZERO:
        v = tot(k)
        emit(f"  §{k}: {v} -> {'OK' if v == 0 else 'VIOLATION'}")
        if v:
            fail += 1

    all_cnt = {g: text.count(g) for g in GLYPHS}
    n_all = sum(all_cnt.values())
    emit(f"== 全文件字形：待办 {all_cnt[PENDING]} / 通过 {all_cnt[PASS]} / 失败 {all_cnt[FAIL]}"
         f" / 合计 {n_all}；§10.1 总计行 = {total}")
    if total is None or not all(v.isdigit() for v in total):
        emit("  TOTAL 不可解析")
        fail += 1
    elif [int(v) for v in total] != [n_all, all_cnt[PASS], all_cnt[FAIL], all_cnt[PENDING]]:
        emit("  TOTAL MISMATCH")
        fail += 1

    # 行内算术自洽
    for cat, vals in list(declared.items()) + ([("总计", total)] if total else []):
        try:
            n, p, f, t = (int(x) for x in vals)
        except (TypeError, ValueError):
            emit(f"  {cat}: 非纯整数 {vals}")
            fail += 1
            continue
        if n != p + f + t:
            emit(f"  {cat}: 总数 {n} ≠ 通过+失败+待办 {p + f + t}")
            fail += 1

    emit("RESULT: " + ("FAIL" if fail else "PASS"))
    body = "\n".join(out)
    print(body)
    if "--write" in argv:
        OUT_FILE.write_text(body + "\n", encoding="utf-8")
        print(f"(已写 {OUT_FILE.relative_to(ROOT).as_posix()})")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
