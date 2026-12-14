#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ④：Step 6 **第二轮**异构审查（p014-implementation.review2.md）的取证复测。

第二轮（`--mode implement`）有三条**可证伪的事实断言**，必须读数判定，不能靠辩论：
  发现 2  numpy 2.5.5 的 Requires-Python 真是 >=3.12 吗？（审查者称实为 >=3.10）
  发现 3  pandera 0.36.0 真的没有 List / Struct / Array 构造器吗？
  发现 4  BenchmarkContaminationFilter 真的没有 compute_stats_single 吗？（总评称必崩）
另补三条为处置其它发现提供判据：
  发现 11 data_juicer 内是否有**模块顶层**触发 _install_package / LazyLoader 的调用点
  发现 14 sympy tests 里可作 golden vector 的候选规模与筛选口径
  发现 15 itertools.batched / pathlib.Path.walk / typing.override 在 3.12 是否可用

运行：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_round2_checks.py
"""
from __future__ import annotations

import ast
import inspect
import sys
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from data_juicer.utils import lazy_loader as ll  # noqa: E402


def _no_install(cls, package_spec, pip_args=None):
    raise ImportError(f"auto-install disabled; missing dependency: {package_spec}")


ll.LazyLoader._install_package = classmethod(_no_install)

import data_juicer.ops.base_op as base_op  # noqa: E402

base_op.free_models = lambda *a, **k: None

import importlib.metadata as im  # noqa: E402

import data_juicer  # noqa: E402

FAILURES: list = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not cond:
        FAILURES.append(name)


print(f"== p014_round2_checks == exe={sys.executable}", flush=True)
print(f"== python={sys.version.split()[0]} "
      f"ts={datetime.now(timezone.utc).isoformat(timespec='seconds')} ==", flush=True)

# ---------------------------------------------------------------- A Requires-Python
print("\n== A Requires-Python 原始读数（处置发现 2）==", flush=True)
PKGS = ["numpy", "pandas", "pyarrow", "pandera", "datasets", "py-data-juicer",
        "ray", "sympy", "dvc", "pytest", "regex"]
rp = {}
for p in PKGS:
    try:
        d = im.distribution(p)
        rp[p] = {"version": d.version,
                 "Requires-Python": d.metadata.get("Requires-Python")}
    except Exception as e:  # noqa: BLE001
        rp[p] = {"error": f"{type(e).__name__}: {e}"}
    print(f"  {p:>16} = {rp[p]}", flush=True)
numpy_rp = (rp.get("numpy") or {}).get("Requires-Python")
check("numpy Requires-Python 读数非空", bool(numpy_rp), str(numpy_rp))

# ---------------------------------------------------------------- B compute_stats_single
print("\n== B compute_stats_single 存在性（处置发现 4 / 总评）==", flush=True)
from data_juicer.ops.filter import BenchmarkContaminationFilter  # noqa: E402

cls = BenchmarkContaminationFilter
stats_methods = sorted(m for m in dir(cls) if "stats" in m)
print(f"  类内含 stats 的成员: {stats_methods}", flush=True)
has_single = hasattr(cls, "compute_stats_single")
print(f"  hasattr(cls, 'compute_stats_single') = {has_single}", flush=True)
if has_single:
    fn = cls.compute_stats_single
    print(f"  signature = {inspect.signature(fn)}", flush=True)
    print(f"  定义于 = {fn.__module__}.{fn.__qualname__}", flush=True)
    try:
        lines, first = inspect.getsourcelines(fn)
        print(f"  源码行号 = L{first}-L{first + len(lines) - 1}（{len(lines)} 行）", flush=True)
        print(f"  首行 = {lines[0].rstrip()}", flush=True)
    except (OSError, TypeError) as e:
        print(f"  取源码失败: {type(e).__name__}: {e}", flush=True)
    print(f"  是否公开名（无前导下划线）= {not 'compute_stats_single'.startswith('_')}", flush=True)
    print(f"  继承来源 = {'本类自定义' if 'compute_stats_single' in vars(cls) else '继承自基类'}", flush=True)
    print(f"  vars(cls) 内的 compute_stats* = "
          f"{sorted(k for k in vars(cls) if k.startswith('compute_stats'))}", flush=True)
check("compute_stats_single 存在（总评「必崩」断言被读数检验）", has_single)

# ---------------------------------------------------------------- C pandera 嵌套 dtype
print("\n== C pandera 0.36.0 嵌套 dtype 构造器（处置发现 3）==", flush=True)
import pandera  # noqa: E402
import pandera.dtypes as pdt  # noqa: E402
import pandera.pandas as pa  # noqa: E402

names = sorted(n for n in dir(pdt) if n[:1].isupper())
hits = [n for n in names if any(k in n for k in ("List", "Struct", "Array"))]
print(f"  pandera.dtypes 公开名共 {len(names)} 个；含 List/Struct/Array 的 = {hits}", flush=True)
print(f"  pandera.__version__ = {pandera.__version__}", flush=True)
for target in ("List", "Struct", "Array"):
    exists = hasattr(pdt, target)
    print(f"  hasattr(pandera.dtypes, {target!r}) = {exists}", flush=True)
    if not exists:
        continue
    try:
        col = pa.Column(pdt.__dict__[target])
        print(f"    pa.Column({target}) 构造 OK -> {col!r}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"    pa.Column({target}) 抛 {type(e).__name__}: {str(e)[:160]}", flush=True)

import pandas as pd  # noqa: E402

df = pd.DataFrame({"messages": [[{"role": "user", "content": "hi"}]]})
for target in ("List", "Struct"):
    if not hasattr(pdt, target):
        continue
    try:
        schema = pa.DataFrameSchema({"messages": pa.Column(pdt.__dict__[target])})
        schema.validate(df)
        print(f"    用 {target} 校验 object 列（含 list）= 通过", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"    用 {target} 校验 object 列（含 list）= 抛 {type(e).__name__}: {str(e)[:200]}",
              flush=True)
check("pandera.dtypes 嵌套类型读数已取（不预判结论）", True)

# ---------------------------------------------------------------- D 模块顶层 _install_package
print("\n== D data_juicer 模块顶层 _install_package / LazyLoader 调用点（处置发现 11）==", flush=True)
dj_root = Path(data_juicer.__file__).resolve().parent
print(f"  site-packages 根 = {dj_root}", flush=True)
MODULE_CONTAINERS = (ast.If, ast.Try, ast.With, ast.For, ast.While, ast.Expr)


def top_level_calls(tree: ast.Module):
    """只看模块体（含 If/Try/With/For/While/Expr 容器），不进函数 / 类体。"""
    out = []
    stack = list(tree.body)
    while stack:
        node = stack.pop(0)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.Call):
            f = node.func
            name = None
            if isinstance(f, ast.Attribute):
                name = f.attr
            elif isinstance(f, ast.Name):
                name = f.id
            if name in ("_install_package", "LazyLoader"):
                out.append((node.lineno, name))
        stack.extend(getattr(node, "body", []) or [])
        stack.extend(getattr(node, "orelse", []) or [])
        stack.extend(getattr(node, "finalbody", []) or [])
        for h in getattr(node, "handlers", []) or []:
            stack.extend(h.body)
    return out


total_occ, toplevel = 0, []
for py in sorted(dj_root.rglob("*.py")):
    try:
        src = py.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        continue
    n_occ = src.count("_install_package") + src.count("LazyLoader(")
    total_occ += n_occ
    if n_occ == 0:
        continue
    try:
        tree = ast.parse(src)
    except SyntaxError:
        continue
    for lineno, name in top_level_calls(tree):
        toplevel.append((py.relative_to(dj_root).as_posix(), lineno, name))
print(f"  全量出现次数（_install_package + LazyLoader(）= {total_occ}", flush=True)
print(f"  **模块顶层调用点** = {len(toplevel)}", flush=True)
for rel, lineno, name in toplevel:
    print(f"    {rel}:L{lineno} {name}()", flush=True)
check("模块顶层 _install_package / LazyLoader 调用点已枚举", True)

# ---------------------------------------------------------------- E sympy golden vector 候选
print("\n== E sympy tests 可作 golden vector 的候选规模（处置发现 14）==", flush=True)
import sympy  # noqa: E402

sp_root = Path(sympy.__file__).resolve().parent
test_files = sorted(sp_root.rglob("tests/test_*.py"))
print(f"  sympy 根 = {sp_root}", flush=True)
print(f"  tests/test_*.py 文件数 = {len(test_files)}", flush=True)
core = [p for p in test_files if p.parent.name == "tests" and p.parent.parent.name == "core"]
print(f"  其中 sympy/core/tests/ 下 = {len(core)}", flush=True)
eq_total = 0
for p in core:
    try:
        eq_total += sum(1 for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()
                        if ln.strip().startswith("assert") and "==" in ln)
    except OSError:
        continue
print(f"  sympy/core/tests/ 内 `assert ... == ...` 行数 = {eq_total}", flush=True)
print("  候选样例（前 5 个 core 测试文件）:", flush=True)
for p in core[:5]:
    print(f"    {p.relative_to(sp_root).as_posix()}", flush=True)
check("sympy 候选规模读数已取", len(test_files) > 0)

# ---------------------------------------------------------------- F 3.12 新增 API 可用性
print("\n== F 3.12 新增 API 在本解释器是否可用（处置发现 15）==", flush=True)
import itertools  # noqa: E402
import pathlib  # noqa: E402
import typing  # noqa: E402

avail = {
    "itertools.batched": hasattr(itertools, "batched"),
    "pathlib.Path.walk": hasattr(pathlib.Path, "walk"),
    "typing.override": hasattr(typing, "override"),
}
for k, v in avail.items():
    print(f"  {k} = {v}（python {sys.version.split()[0]}）", flush=True)
check("3.12 新增 API 可用性读数已取", True)

print("\n== 汇总 ==", flush=True)
print(f"  FAILURES = {FAILURES}", flush=True)
print("ALL CHECKS PASS" if not FAILURES else f"CHECKS FAILED: {FAILURES}", flush=True)
sys.exit(1 if FAILURES else 0)
