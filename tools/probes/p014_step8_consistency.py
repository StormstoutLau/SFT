#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ⑥：Step 8 文档一致性 Review 的机械读数。

为什么留这份脚本（E1 可重放）：权威源 `F:\Spec_Workflow\SPEC_PROCESS.md` v1.8.1 Step 8 的
最小能力集是「机械校验器」，且硬约束要求「机械结果必须贴读数」。本脚本把九项一致性检查
固化成一条可重放命令，输出即为 CHECKLIST §1.5 的机械读数来源。

  A 四文档 front-matter 链（七个字段 + depends 可解析）
  B 模块对齐            DESIGN §3.3 ↔ IMPLEMENTATION §3.0
  C 接口签名对齐        DESIGN §4.1-§4.5 ↔ IMPLEMENTATION §4.1-§4.5
  D 不变式对齐          DESIGN §8 ↔ IMPLEMENTATION §7
  E 错误处理对齐        DESIGN §7 ↔ IMPLEMENTATION §6
  F 验收覆盖            IMPLEMENTATION §8.1 / §10 / §6 / §7 ↔ CHECKLIST §2 / §5 / §4
  G 未决项承继          RESEARCH §6.4 U-N ↔ DESIGN §11 U-N ↔ IMPLEMENTATION U-N
  H 派生需求登记        IMPLEMENTATION §12 DR-N 的「回 DESIGN？」列
  I 术语重数            复核 CHECKLIST §1.4 的四组机械重数
  J 双向引用            正向相对链接可解析 + 反向文件名引用计数
  K 断言延续            RESEARCH 是否有 B/H 类 ID 与断言统计表（无则判 N/A）

运行：
    python tools/probes/p014_step8_consistency.py            # 打印读数
    python tools/probes/p014_step8_consistency.py --write    # 同时写 .readings.txt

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
DIR = ROOT / "spec" / "data-layer"
DOCS = {n: DIR / f"{n}.md" for n in ("RESEARCH", "DESIGN", "IMPLEMENTATION", "CHECKLIST")}

OUT: list[str] = []
FINDINGS: list[str] = []


def emit(line: str = "") -> None:
    OUT.append(line)


def finding(tag: str, msg: str) -> None:
    FINDINGS.append(f"[{tag}] {msg}")
    OUT.append(f"  !! [{tag}] {msg}")


# ---------- 解析工具 ----------
def read_lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8").splitlines()


def find_heading(lines: list[str], pat: str) -> int | None:
    rx = re.compile(pat)
    for i, l in enumerate(lines):
        if rx.match(l):
            return i
    return None


def section_end(lines: list[str], start: int) -> int:
    m = re.match(r"^(#{1,6})\s", lines[start])
    level = len(m.group(1)) if m else 6
    for j in range(start + 1, len(lines)):
        m2 = re.match(r"^(#{1,6})\s", lines[j])
        if m2 and len(m2.group(1)) <= level:
            return j
    return len(lines)


def section(lines: list[str], pat: str) -> tuple[int, int] | None:
    s = find_heading(lines, pat)
    if s is None:
        return None
    return s, section_end(lines, s)


def fenced_blocks(lines: list[str], start: int, end: int) -> list[list[str]]:
    out, buf, in_f = [], [], False
    for i in range(start, end):
        s = lines[i].strip()
        if s.startswith("```"):
            if in_f:
                out.append(buf)
                buf = []
            in_f = not in_f
            continue
        if in_f:
            buf.append(lines[i])
    return out


def table_rows(lines: list[str], start: int, end: int) -> list[tuple[int, list[str]]]:
    out = []
    for i in range(start, end):
        s = lines[i].strip()
        if not (s.startswith("|") and s.endswith("|")):
            continue
        cells = [c.strip() for c in s[1:-1].split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        out.append((i + 1, cells))
    return out


def norm(s: str) -> str:
    s = re.sub(r"`+", "", s)
    s = re.sub(r"\*+", "", s)
    s = re.sub(r"（[^）]*）", "", s)
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def front_matter(lines: list[str]) -> dict[str, str]:
    idx = [i for i, l in enumerate(lines) if l.strip() == "---"]
    if len(idx) < 2:
        return {}
    fm = {}
    for l in lines[idx[0] + 1 : idx[1]]:
        if ":" in l:
            k, v = l.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm


SEVEN = ("id", "type", "version", "status", "date", "depends", "upstream")


def sig_map(blocks: list[list[str]]) -> dict[str, tuple[str, str]]:
    out: dict[str, tuple[str, str]] = {}
    for b in blocks:
        for raw in b:
            s = raw.strip()
            m = re.match(
                r"^def\s+([A-Za-z_]\w*)\s*\((.*)\)\s*(?:->\s*(.+?))?\s*:\s*(?:\.\.\.)?\s*(?:#.*)?$",
                s,
            )
            if m:
                out[m.group(1)] = (m.group(2).strip(), (m.group(3) or "").strip())
    return out


# ---------- A front-matter ----------
def check_a(L: dict[str, list[str]]) -> None:
    emit("== A front-matter 七字段 + depends 链 ==")
    ids = {}
    fms = {}
    for n, lines in L.items():
        fm = front_matter(lines)
        fms[n] = fm
        ids[fm.get("id", "?")] = n
    repo_ids = set()
    for p in (ROOT / "spec").rglob("*.md"):
        fm = front_matter(read_lines(p))
        if fm.get("id"):
            repo_ids.add(fm["id"])
    for n, fm in fms.items():
        missing = [k for k in SEVEN if k not in fm]
        emit(f"  {n}: id={fm.get('id')} v{fm.get('version')} status={fm.get('status')} "
             f"date={fm.get('date')} depends={fm.get('depends')} upstream={fm.get('upstream')}")
        if missing:
            finding("A", f"{n} front-matter 缺字段 {missing}")
    for n, fm in fms.items():
        dep = fm.get("depends", "null").strip("[]")
        for d in [x.strip() for x in dep.split(",") if x.strip() and x.strip() != "null"]:
            where = "本批" if d in ids else ("仓内他批" if d in repo_ids else "不可解析")
            emit(f"  {n} depends → {d}（{where}）")
            if where == "不可解析":
                finding("A", f"{n} 的 depends 不可解析：{d}")
    emit()


# ---------- B 模块 ----------
def check_b(L: dict[str, list[str]]) -> None:
    emit("== B 模块对齐 DESIGN §3.3 ↔ IMPLEMENTATION §3.0 ==")
    d = section(L["DESIGN"], r"^###\s*3\.3\s")
    i = section(L["IMPLEMENTATION"], r"^###\s*3\.0\s")
    if not d or not i:
        finding("B", "定位不到 §3.3 / §3.0")
        return
    drows = table_rows(L["DESIGN"], *d)[1:]
    irows = table_rows(L["IMPLEMENTATION"], *i)[1:]
    dm = {r[1][0]: r[1][1] for r in drows}
    im = {r[1][1]: r[1][2] for r in irows}
    emit(f"  DESIGN 模块 {len(dm)} 个 / IMPLEMENTATION 模块 {len(im)} 个")
    emit(f"  DESIGN 落点一致：{sum(1 for k in dm if im.get(k) == dm[k])}/{len(dm)}")
    for k in sorted(set(dm) - set(im)):
        finding("B", f"DESIGN 有模块而 IMPLEMENTATION 无：{k}")
    for k in sorted(set(im) - set(dm)):
        finding("B", f"IMPLEMENTATION 有模块而 DESIGN 无：{k}")
    for k in sorted(set(dm) & set(im)):
        if dm[k] != im[k]:
            finding("B", f"模块 {k} 落点不一致：DESIGN={dm[k]} IMPL={im[k]}")
    emit()


# ---------- C 接口签名 ----------
def check_c(L: dict[str, list[str]]) -> None:
    emit("== C 接口签名对齐 DESIGN §4 ↔ IMPLEMENTATION §4 ==")
    res = {}
    for name in ("DESIGN", "IMPLEMENTATION"):
        s = find_heading(L[name], r"^##\s*4\.")
        e = section_end(L[name], s)
        res[name] = sig_map(fenced_blocks(L[name], s, e))
    ds, is_ = res["DESIGN"], res["IMPLEMENTATION"]
    emit(f"  DESIGN 签名 {len(ds)} 条 / IMPLEMENTATION 签名 {len(is_)} 条")
    for k in sorted(set(ds) & set(is_)):
        if ds[k] != is_[k]:
            finding("C", f"签名不一致 {k}: DESIGN={ds[k]} IMPL={is_[k]}")
    for k in sorted(set(ds) - set(is_)):
        finding("C", f"DESIGN 声明而 IMPLEMENTATION 未列：{k}")
    for k in sorted(set(is_) - set(ds)):
        finding("C", f"IMPLEMENTATION 新增而 DESIGN 未定义：{k}")
    # CLI 参数集
    dp = set(re.findall(r"--[a-z][a-z-]+", "".join(
        "".join(b) for b in fenced_blocks(L["DESIGN"], find_heading(L["DESIGN"], r"^###\s*4\.4\s"),
                                          section_end(L["DESIGN"], find_heading(L["DESIGN"], r"^###\s*4\.4\s"))))))
    s = find_heading(L["IMPLEMENTATION"], r"^###\s*3\.12\s")
    ip = set(re.findall(r"--[a-z][a-z-]+", "".join(L["IMPLEMENTATION"][s : section_end(L["IMPLEMENTATION"], s)])))
    emit(f"  CLI 参数集 DESIGN={sorted(dp)}")
    emit(f"  CLI 参数集 IMPL§3.12={sorted(ip)}")
    for p in sorted(dp - ip):
        finding("C", f"CLI 参数 {p} 在 IMPLEMENTATION §3.12 未出现")
    for p in sorted(ip - dp):
        finding("C", f"CLI 参数 {p} 在 DESIGN §4.4 未声明")
    # DR-3 要求 DESIGN §4.4 补 --only 复跑前的内部列剥离语义
    s44 = find_heading(L["DESIGN"], r"^###\s*4\.4\s")
    txt44 = "\n".join(L["DESIGN"][s44 : section_end(L["DESIGN"], s44)])
    if "剥离" not in txt44 and "__dj__" not in txt44:
        finding("C", "DESIGN §4.4 未写 `--only` 复跑前剥离 `__dj__*` 的语义（DR-3 要求回 DESIGN）")
    emit()


# ---------- D 不变式 ----------
def check_d(L: dict[str, list[str]]) -> None:
    emit("== D 不变式对齐 DESIGN §8 ↔ IMPLEMENTATION §7 ==")
    ds = section(L["DESIGN"], r"^##\s*8\.")
    is_ = section(L["IMPLEMENTATION"], r"^##\s*7\.")
    dtext = "\n".join(L["DESIGN"][ds[0] : ds[1]])
    dmap = {}
    for m in re.finditer(r"^-\s*\*\*(I-\d+)[^*]*\*\*\s*(.+)$", dtext, re.M):
        dmap[m.group(1)] = m.group(2).strip()
    irows = table_rows(L["IMPLEMENTATION"], is_[0], is_[1])[1:]
    imap = {}
    for ln, cells in irows:
        m = re.match(r"^(I-\d+)", cells[0])
        if m:
            imap[m.group(1)] = cells[2]
    emit(f"  DESIGN I-N {len(dmap)} 条 / IMPLEMENTATION I-N {len(imap)} 条")
    for k in sorted(set(dmap) - set(imap), key=lambda x: int(x[2:])):
        finding("D", f"DESIGN 有不变式而 IMPLEMENTATION 未列：{k}")
    for k in sorted(set(imap) - set(dmap), key=lambda x: int(x[2:])):
        finding("D", f"IMPLEMENTATION 有不变式而 DESIGN 未列：{k}")
    for k in ("I-6", "I-8"):
        if k in dmap and k in imap:
            emit(f"  {k} DESIGN 措辞：{dmap[k][:150]}")
            emit(f"  {k} IMPL  验证：{imap[k][:150]}")
    emit()


# ---------- E 错误处理 ----------
def bigrams(s: str) -> set[str]:
    return {s[i : i + 2] for i in range(len(s) - 1)} or {s}


def overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def check_e(L: dict[str, list[str]]) -> None:
    emit("== E 错误处理对齐 DESIGN §7 ↔ IMPLEMENTATION §6 ==")
    ds = section(L["DESIGN"], r"^##\s*7\.")
    is_ = section(L["IMPLEMENTATION"], r"^##\s*6\.")
    drows = table_rows(L["DESIGN"], ds[0], ds[1])
    irows = table_rows(L["IMPLEMENTATION"], is_[0], is_[1])
    dhead, ihead = drows[0][1], irows[0][1]
    emit(f"  DESIGN §7 表头 {len(dhead)} 列：{dhead}")
    emit(f"  IMPL  §6 表头 {len(ihead)} 列：{ihead}")
    if norm(dhead[-1]) != norm(ihead[-1]):
        finding("E", f"末列语义不同：DESIGN §7 末列=「{dhead[-1]}」，IMPL §6 末列=「{ihead[-1]}」"
                     f"（error_code 列 DESIGN 未定义）")
    dsc = [(ln, c[0], norm(c[0])) for ln, c in drows[1:]]
    isc = [(ln, c[0], norm(c[0])) for ln, c in irows[1:]]
    emit(f"  DESIGN 场景 {len(dsc)} 行 / IMPL 场景 {len(isc)} 行")
    used_i: set[int] = set()
    matched: list[tuple[int, int, float]] = []
    for dln, draw, dn in dsc:
        best, score = None, 0.0
        for k, (iln, iraw, inn) in enumerate(isc):
            if k in used_i:
                continue
            s = overlap(bigrams(dn), bigrams(inn))
            if s > score:
                best, score = k, s
        if best is not None and score >= 0.6:
            used_i.add(best)
            matched.append((dln, isc[best][0], score))
        else:
            finding("E", f"DESIGN §7 L{dln} 场景在 IMPLEMENTATION §6 无对应行：{draw}")
    emit(f"  配对成功 {len(matched)} 对（最低重合度 {min((m[2] for m in matched), default=0):.2f}）")
    for k, (iln, iraw, _) in enumerate(isc):
        if k not in used_i:
            finding("E", f"IMPLEMENTATION §6 L{iln} 场景在 DESIGN §7 无对应行：{iraw}")
    emit()


# ---------- F 验收覆盖 ----------
def check_f(L: dict[str, list[str]]) -> None:
    emit("== F 验收覆盖 IMPLEMENTATION §8.1/§10/§6/§7 ↔ CHECKLIST §2/§5/§4 ==")
    impl = L["IMPLEMENTATION"]
    cl = L["CHECKLIST"]

    s81 = section(impl, r"^###\s*8\.1\s")
    rows81 = table_rows(impl, s81[0], s81[1])[1:]
    mod81 = {}
    for ln, cells in rows81:
        files = re.findall(r"`(?:tests/)?(test_[\w]+\.py)`", cells[1])
        mod81[cells[0]] = (ln, files)
    emit(f"  §8.1 模块行 {len(mod81)} 条：{sorted(mod81)}")

    s10 = section(impl, r"^##\s*10\.")
    files10 = set(re.findall(r"`(?:tests/)?(test_[\w]+\.py)`", "\n".join(impl[s10[0] : s10[1]])))
    emit(f"  §10 出现的测试文件 {len(files10)} 个：{sorted(files10)}")

    f81 = {f for _, fs in mod81.values() for f in fs}
    emit(f"  §8.1 引用的测试文件 {len(f81)} 个：{sorted(f81)}")
    for f in sorted(f81 - files10):
        finding("F", f"§8.1 引用了 §10 未列出的测试文件：{f}")
    for f in sorted(files10 - f81):
        finding("F", f"§10 列出而 §8.1 未引用的测试文件：{f}")

    # §3.0 模块 ↔ §8.1 测试行 覆盖
    s30 = section(impl, r"^###\s*3\.0\s")
    m30 = {r[1][1] for r in table_rows(impl, s30[0], s30[1])[1:]}
    alias = {"tests": "集成用例 A-F", "dj": "lib/dj", "recheck": "lib/recheck",
             "safe_math": "lib/safe_math", "cli": "pipeline/cli"}
    m30n = {alias.get(x, x) for x in m30}
    emit(f"  §3.0 模块 {len(m30)} 个 → 归一后 {sorted(m30n)}")
    for m in sorted(m30n - set(mod81)):
        finding("F", f"IMPLEMENTATION §3.0 有模块而 §8.1 无测试行：{m}")
    for m in sorted(set(mod81) - m30n):
        finding("F", f"IMPLEMENTATION §8.1 有测试行而 §3.0 无模块：{m}")

    # CHECKLIST §2 小节名
    s2 = section(cl, r"^##\s*2\.")
    names = []
    for i in range(s2[0], s2[1]):
        m = re.match(r"^###\s*2\.(\d+)\s*(.+)$", cl[i])
        if m:
            names.append((m.group(1), m.group(2).strip()))
    emit(f"  CHECKLIST §2 小节 {len(names)} 个：{[n[1] for n in names]}")

    cl_mod = set()
    for _, title in names:
        base = re.sub(r"（.*）", "", title).strip()
        cl_mod.add(base)
    m81 = set(mod81)
    for m in sorted(cl_mod - m81):
        finding("F", f"CHECKLIST §2 有验收小节而 IMPLEMENTATION §8.1 无对应模块行：{m}")
    for m in sorted(m81 - cl_mod):
        finding("F", f"IMPLEMENTATION §8.1 有模块行而 CHECKLIST §2 无验收小节：{m}")

    # CHECKLIST 引用的测试文件须在 IMPLEMENTATION 声明过
    cl_files = set(re.findall(r"`?(?:tests/)?(test_[\w]+\.py)`?", "\n".join(cl[s2[0] : s2[1]])))
    declared = f81 | files10
    emit(f"  CHECKLIST §2 引用测试文件 {len(cl_files)} 个：{sorted(cl_files)}")
    for f in sorted(cl_files - declared):
        finding("F", f"CHECKLIST §2 引用了 IMPLEMENTATION §8.1/§10 均未声明的测试文件：{f}")

    # §6 / §7 行数
    s6 = section(impl, r"^##\s*6\.")
    n6 = len(table_rows(impl, s6[0], s6[1])) - 1
    s7 = section(impl, r"^##\s*7\.")
    n7 = len(table_rows(impl, s7[0], s7[1])) - 1
    c5 = section(cl, r"^##\s*5\.")
    nc5 = len(table_rows(cl, c5[0], c5[1])) - 1
    c4 = section(cl, r"^##\s*4\.")
    nc4 = len(table_rows(cl, c4[0], c4[1])) - 1
    emit(f"  错误处理行数 IMPL§6={n6} / CHECKLIST§5={nc5}")
    emit(f"  不变式行数 IMPL§7={n7} / CHECKLIST§4={nc4}")
    if n6 != nc5:
        finding("F", f"错误处理行数不等：IMPL§6={n6} CHECKLIST§5={nc5}")
    if n7 != nc4:
        finding("F", f"不变式行数不等：IMPL§7={n7} CHECKLIST§4={nc4}")

    # §8.2 用例 A-F
    s82 = section(impl, r"^###\s*8\.2\s")
    cases = set(re.findall(r"^\|\s*([A-F])\s", "\n".join(impl[s82[0] : s82[1]]), re.M))
    emit(f"  §8.2 用例：{sorted(cases)}")
    c213 = section(cl, r"^###\s*2\.13\s")
    ccases = set(re.findall(r"\b用例\s*([A-F])\b", "\n".join(cl[c213[0] : c213[1]]))) if c213 else set()
    emit(f"  CHECKLIST §2.13 覆盖用例：{sorted(ccases)}")
    if cases != ccases:
        finding("F", f"用例集不等：IMPL §8.2={sorted(cases)} CHECKLIST §2.13={sorted(ccases)}")
    emit()


# ---------- G 未决项承继 ----------
def check_g(L: dict[str, list[str]]) -> None:
    emit("== G 未决项承继 U-N ==")
    sets = {}
    for n, lines in L.items():
        sets[n] = {m.group(1) for m in re.finditer(r"\bU-(\d+)\b", "\n".join(lines))}
    for n in ("RESEARCH", "DESIGN", "IMPLEMENTATION", "CHECKLIST"):
        ids = sorted(sets[n], key=int)
        emit(f"  {n}: {len(ids)} 个 → {['U-' + x for x in ids]}")
    r = set(sets["RESEARCH"])
    d = set(sets["DESIGN"])
    for x in sorted(r - d, key=int):
        finding("G", f"RESEARCH 的 U-{x} 在 DESIGN 中未出现")
    emit(f"  DESIGN 新增（RESEARCH 无）：{['U-' + x for x in sorted(d - r, key=int)]}")
    # 语义承继：RESEARCH §6.4 表行首列
    rs = section(L["RESEARCH"], r"^###\s*6\.4\s")
    rows = table_rows(L["RESEARCH"], rs[0], rs[1])[1:]
    rmap = {r[1][0]: r[1][1] for r in rows}
    ds = section(L["DESIGN"], r"^##\s*11\.")
    drows = table_rows(L["DESIGN"], ds[0], ds[1])[1:]
    dmap = {r[1][0]: r[1][1] for r in drows}
    emit(f"  RESEARCH §6.4 登记 {len(rmap)} 条 / DESIGN §11 登记 {len(dmap)} 条")
    for k in sorted(rmap, key=lambda x: int(x[2:])):
        if k in dmap and norm(rmap[k]) != norm(dmap[k]):
            emit(f"  ~ {k} 措辞已演进：RESEARCH={rmap[k][:60]} || DESIGN={dmap[k][:60]}")
    # ID 命名空间：DESIGN 正文提到的 U-N 必须在 DESIGN §11 或 RESEARCH §6.4 有登记
    for x in sorted(d, key=int):
        uid = f"U-{x}"
        if uid not in dmap and uid not in rmap:
            finding("G", f"DESIGN 正文引用了未在本档 §11 或 RESEARCH §6.4 登记的 ID：{uid}")
    emit()


# ---------- H 派生需求 ----------
def check_h(L: dict[str, list[str]]) -> None:
    emit("== H 派生需求登记 IMPLEMENTATION §12 ==")
    s = section(L["IMPLEMENTATION"], r"^##\s*12\.")
    rows = table_rows(L["IMPLEMENTATION"], s[0], s[1])
    emit(f"  表头：{rows[0][1]}")
    body = rows[1:]
    emit(f"  DR 行数：{len(body)}")
    back = {}
    for ln, cells in body:
        val = cells[-1]
        if val.startswith("**已回") or val.startswith("已回"):
            key = "已回 DESIGN"
        elif val.startswith("**是**") or val.startswith("是"):
            key = "是（待回）"
        elif val.startswith("否"):
            key = "否"
        else:
            key = "其他"
        back.setdefault(key, []).append(cells[0])
    for k in ("是（待回）", "已回 DESIGN", "否", "其他"):
        if k in back:
            emit(f"  回 DESIGN={k}：{back[k]}")
    ids = [c[0] for _, c in body]
    expect = [f"DR-{i}" for i in range(1, len(ids) + 1)]
    if ids != expect:
        finding("H", f"DR 编号不连续：{ids}")
    # 「回 DESIGN」的条目须在 DESIGN 中找到落点关键词
    probes = {
        "DR-1": ["E_DECONTAM_INDEX_EMPTY", "canary"],
        "DR-2": ["口径对齐", "归一化"],
        "DR-3": ["strip_internal_columns", "剥离"],
        "DR-8": ["project_text", "projection", "投影"],
    }
    dtext = "\n".join(L["DESIGN"])
    for ln, cells in body:
        if not cells[-1].startswith(("**是**", "是", "**已回", "已回")):
            continue
        keys = probes.get(cells[0], [])
        hit = [k for k in keys if k in dtext]
        emit(f"  {cells[0]} 回 DESIGN 落点关键词 {keys} → DESIGN 命中 {hit}")
        if not hit:
            finding("H", f"{cells[0]} 标记「回 DESIGN」但 DESIGN 中找不到任一落点关键词 {keys}")
    emit()


# ---------- I 术语重数 ----------
def check_i(L: dict[str, list[str]]) -> None:
    emit("== I 术语重数（复核 CHECKLIST §1.4）==")
    terms = {
        "归因": ["归因"],
        "投影": ["投影"],
        "交付集": ["交付集"],
        "not-run": ["not-run"],
        "not-computable": ["not-computable"],
        "not-computed": ["not-computed"],
    }
    for t, keys in terms.items():
        cells = []
        for n in ("RESEARCH", "DESIGN", "IMPLEMENTATION"):
            txt = "\n".join(L[n])
            cells.append(sum(txt.count(k) for k in keys))
        emit(f"  {t}: RESEARCH={cells[0]} DESIGN={cells[1]} IMPLEMENTATION={cells[2]}")
    emit()


# ---------- J 双向引用 ----------
def check_j(L: dict[str, list[str]]) -> None:
    emit("== J 双向引用 ==")
    names = {n: f"{n}.md" for n in L}
    for n, lines in L.items():
        txt = "\n".join(lines)
        links = re.findall(r"\]\(([^)]+)\)", txt)
        bad = []
        for lk in links:
            if lk.startswith(("http://", "https://", "#")):
                continue
            target = lk.split("#")[0]
            if not target:
                continue
            p = (DIR / target).resolve()
            if not p.exists():
                bad.append(lk)
        emit(f"  {n}: 相对链接 {len(links)} 条，解析失败 {len(bad)} 条 {bad if bad else ''}")
        if bad:
            finding("J", f"{n} 有不可解析的相对链接：{bad}")
    for a in L:
        row = []
        for b in L:
            if a == b:
                continue
            row.append(f"{b}={sum(1 for l in L[a] if names[b] in l)}")
        emit(f"  {a} 提及他文档行数：{row}")
    emit()


# ---------- K 断言延续 ----------
def check_k(L: dict[str, list[str]]) -> None:
    emit("== K 断言延续 ==")
    r = "\n".join(L["RESEARCH"])
    b_ids = re.findall(r'"id":\s*"B\d+"', r) + re.findall(r"\bB-\d+\b", r)
    h_ids = re.findall(r"\[H\d+\]", r)
    a_marks = r.count("【A】")
    has_stat = bool(re.search(r"^##\s*0\.\s*断言统计表", r, re.M))
    emit(f"  RESEARCH B 类 ID {len(b_ids)} 个 / H 类条目 {len(h_ids)} 个 / 【A】标记 {a_marks} 处 / "
         f"断言统计表 {'有' if has_stat else '无'}")
    if not b_ids and not h_ids and not a_marks and not has_stat:
        emit("  → 判定：RESEARCH 无断言分级 ID 体系，「断言延续」一项在本批 N/A；")
        emit("    等价承继载体 = RESEARCH §6.4 U-1~U-10 → DESIGN §11（见 G 段读数）")
    grades = {g: r.count(g) for g in ("T1", "T2", "T3", "E1", "E2", "E3", "E4", "E5")}
    emit(f"  RESEARCH 证据等级标记出现次数：{grades}")
    emit()


def main() -> int:
    L = {n: read_lines(p) for n, p in DOCS.items()}
    emit("P-014 Step 8 文档一致性机械读数")
    emit(f"仓库根：{ROOT}")
    emit("")
    for fn in (check_a, check_b, check_c, check_d, check_e, check_f, check_g, check_h, check_i, check_j, check_k):
        fn(L)
    emit("== 汇总 ==")
    emit(f"  机械发现 {len(FINDINGS)} 项：")
    for f in FINDINGS:
        emit(f"    {f}")
    text = "\n".join(OUT) + "\n"
    sys.stdout.write(text)
    if "--write" in sys.argv:
        out = Path(__file__).with_suffix(".readings.txt")
        out.write_text(text, encoding="utf-8")
        sys.stdout.write(f"\n[written] {out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
