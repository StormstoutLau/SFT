#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ⑤：pandera 0.36.0 嵌套 dtype 构造器的**引擎级**实况（第二轮审查发现 3）。

为什么单独一支（E1 可重放）：p014_round2_checks.py C 段只枚举了 `pandera.dtypes` 的公开名
（首字母大写口径 40 个，无 List / Struct / Array），第二轮审查仍称「pandera.dtypes 中有
List、Struct」。本探针把判定推进到**引擎层**并实测 validate 行为，以回答本批真正关心的问题：
**能不能用现成构造器表达 `messages` 的元素 schema**（而不只是「有没有这个名字」）。

  A `pandera.dtypes`（两种计数口径）与三个 engine 的嵌套类型成员枚举
  B polars 是否安装（决定 polars_engine 成员是否可用）
  C `PythonList`：object 列（list[dict] / list[int] / str）validate 行为 ⇒ 是否校验元素 schema
  D `ArrowList`：object 列 / ArrowDtype `list<struct<role,content>>` 列的报错原文
  E `ArrowStruct`：object 列的报错原文
  F narwhals `List` / `Struct` 经 pandas API 的报错原文（构造期即抛）
  G 顶层 `import pandera` vs `import pandera.pandas` 的弃用警告（Step 9 导入路径判据）

运行：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_pandera_nested.py

不 import data_juicer，不触发任何自动安装。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import pandas as pd  # noqa: E402
import pandera  # noqa: E402
import pandera.dtypes as pdt  # noqa: E402
import pandera.pandas as pa  # noqa: E402
import pyarrow as pa_arrow  # noqa: E402
import pandera.engines.pandas_engine as pen  # noqa: E402

FAILURES: list = []
RESULTS: dict = {}


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not cond:
        FAILURES.append(name)


def members(mod) -> list:
    return sorted(n for n in dir(mod)
                  if not n.startswith("_")
                  and any(k in n for k in ("List", "Struct", "Array")))


def attempt(label: str, build, df) -> dict:
    """build: 无参 callable，返回 schema；构造期异常与 validate 期异常分别记录。"""
    try:
        schema = build()
    except Exception as exc:  # noqa: BLE001
        msg = f"{type(exc).__name__}: {exc}"
        print(f"  {label}: 构造期抛 {msg[:300]}", flush=True)
        return {"stage": "construct", "ok": False, "error": msg[:400]}
    try:
        schema.validate(df)
        print(f"  {label}: validate **通过**（无异常）", flush=True)
        return {"stage": "validate", "ok": True, "error": None}
    except Exception as exc:  # noqa: BLE001
        msg = f"{type(exc).__name__}: {exc}"
        print(f"  {label}: validate 抛 {msg[:400]}", flush=True)
        return {"stage": "validate", "ok": False, "error": msg[:400]}


print("== p014_pandera_nested ==", flush=True)
print(f"== exe={sys.executable}", flush=True)
print(f"== python={sys.version.split()[0]} pandera={pandera.__version__} "
      f"pandas={pd.__version__} pyarrow={pa_arrow.__version__} "
      f"ts={datetime.now(timezone.utc).isoformat(timespec='seconds')} ==", flush=True)

# ---------------------------------------------------------------- A 成员枚举
print("\n== A 嵌套类型成员枚举 ==", flush=True)
dtypes_upper = sorted(n for n in dir(pdt) if n[:1].isupper())
dtypes_all = sorted(n for n in dir(pdt) if not n.startswith("_"))
dtypes_hits_upper = [n for n in dtypes_upper if any(k in n for k in ("List", "Struct", "Array"))]
dtypes_hits_all = [n for n in dtypes_all if any(k in n for k in ("List", "Struct", "Array"))]
print(f"  pandera.dtypes 首字母大写名 = {len(dtypes_upper)}；含 List/Struct/Array = {dtypes_hits_upper}",
      flush=True)
print(f"  pandera.dtypes 全部非下划线名 = {len(dtypes_all)}；含 List/Struct/Array = {dtypes_hits_all}",
      flush=True)
pen_members = members(pen)
print(f"  pandas_engine 含 List/Struct/Array 的成员 = {pen_members}", flush=True)

nen_members: list = []
try:
    import pandera.engines.narwhals_engine as nen
    nen_members = members(nen)
    print(f"  narwhals_engine 含 List/Struct/Array 的成员 = {nen_members}", flush=True)
except Exception as exc:  # noqa: BLE001
    print(f"  narwhals_engine 导入失败: {type(exc).__name__}: {exc}", flush=True)

polars_installed = False
pol_members: list = []
try:
    import polars  # noqa: F401
    polars_installed = True
except Exception as exc:  # noqa: BLE001
    print(f"  polars 未安装: {type(exc).__name__}: {exc}", flush=True)
try:
    import pandera.engines.polars_engine as pol
    pol_members = members(pol)
    print(f"  polars_engine 含 List/Struct/Array 的成员 = {pol_members}", flush=True)
except Exception as exc:  # noqa: BLE001
    print(f"  polars_engine 导入失败: {type(exc).__name__}: {exc}", flush=True)

RESULTS["members"] = {
    "dtypes_upper_count": len(dtypes_upper), "dtypes_upper_hits": dtypes_hits_upper,
    "dtypes_all_count": len(dtypes_all), "dtypes_all_hits": dtypes_hits_all,
    "pandas_engine": pen_members, "narwhals_engine": nen_members,
    "polars_engine": pol_members,
}
check("pandera.dtypes 两种口径均无 List/Struct/Array",
      not dtypes_hits_upper and not dtypes_hits_all)

# ---------------------------------------------------------------- B polars
print("\n== B polars 安装状态 ==", flush=True)
print(f"  polars_installed = {polars_installed}", flush=True)
RESULTS["polars_installed"] = polars_installed

# ---------------------------------------------------------------- C PythonList
print("\n== C PythonList（object 列）==", flush=True)
MSGS = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "yo"}]
df_obj = pd.DataFrame({"messages": [MSGS]})
df_bad = pd.DataFrame({"messages": ["not-a-list"]})
df_int = pd.DataFrame({"messages": [[1, 2, 3]]})

res_c: dict = {}
if hasattr(pen, "PythonList"):
    mk = lambda: pa.DataFrameSchema({"messages": pa.Column(pen.PythonList)})  # noqa: E731
    res_c["object_list_of_dict"] = attempt("PythonList / object(list[dict])", mk, df_obj)
    res_c["object_str"] = attempt("PythonList / object(str)", mk, df_bad)
    res_c["object_list_of_int"] = attempt("PythonList / object(list[int])", mk, df_int)
else:
    print("  pandas_engine 无 PythonList", flush=True)
RESULTS["python_list"] = res_c
check("PythonList 对 list[dict] 通过（⇒ 不校验元素 schema）",
      res_c.get("object_list_of_dict", {}).get("ok") is True)
check("PythonList 对 list[int] 亦通过（⇒ 元素类型完全不受检）",
      res_c.get("object_list_of_int", {}).get("ok") is True)
check("PythonList 对 str 报错（⇒ 只判「是不是 list」）",
      res_c.get("object_str", {}).get("ok") is False)

# ---------------------------------------------------------------- D ArrowList
print("\n== D ArrowList ==", flush=True)
res_d: dict = {}
if hasattr(pen, "ArrowList"):
    mk = lambda: pa.DataFrameSchema({"messages": pa.Column(pen.ArrowList)})  # noqa: E731
    res_d["object"] = attempt("ArrowList / object(list[dict])", mk, df_obj)
    arrow_dtype = pd.ArrowDtype(pa_arrow.list_(pa_arrow.struct(
        [("role", pa_arrow.string()), ("content", pa_arrow.string())])))
    df_arrow = pd.DataFrame({"messages": pd.Series([MSGS], dtype=arrow_dtype)})
    print(f"  构造 ArrowDtype 列 dtype = {df_arrow['messages'].dtype}", flush=True)
    res_d["arrow_list_of_struct"] = attempt(
        "ArrowList / ArrowDtype(list<struct<role,content>>)", mk, df_arrow)
else:
    print("  pandas_engine 无 ArrowList", flush=True)
RESULTS["arrow_list"] = res_d

# ---------------------------------------------------------------- E ArrowStruct
print("\n== E ArrowStruct ==", flush=True)
res_e: dict = {}
if hasattr(pen, "ArrowStruct"):
    mk = lambda: pa.DataFrameSchema({"messages": pa.Column(pen.ArrowStruct)})  # noqa: E731
    df_dict = pd.DataFrame({"messages": [{"role": "user", "content": "hi"}]})
    res_e["object"] = attempt("ArrowStruct / object(dict)", mk, df_dict)
else:
    print("  pandas_engine 无 ArrowStruct", flush=True)
RESULTS["arrow_struct"] = res_e

# ---------------------------------------------------------------- F narwhals
print("\n== F narwhals List / Struct（经 pandas API）==", flush=True)
res_f: dict = {}
if nen_members:
    for nm in ("List", "Struct"):
        if hasattr(nen, nm):
            target = getattr(nen, nm)
            mk = lambda t=target: pa.DataFrameSchema({"messages": pa.Column(t)})  # noqa: E731
            res_f[nm] = attempt(f"narwhals.{nm} / object(list[dict])", mk, df_obj)
RESULTS["narwhals"] = res_f

# ---------------------------------------------------------------- G 导入路径
print("\n== G 顶层 import pandera vs import pandera.pandas（子进程复现）==", flush=True)
import subprocess  # noqa: E402

SNIPPETS = {
    "top_level": "import pandera as pa; pa.DataFrameSchema({'x': pa.Column(int)})",
    "pandera_pandas": "import pandera.pandas as pa; pa.DataFrameSchema({'x': pa.Column(int)})",
}
imp: dict = {}
for tag, code in SNIPPETS.items():
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)
    err = (proc.stderr or "")
    dep = ("FutureWarning" in err) or ("removed in a future version" in err)
    imp[tag] = {"rc": proc.returncode, "deprecation_in_stderr": dep,
                "stderr_head": err.strip().splitlines()[:4]}
    print(f"  {tag}: rc={proc.returncode} 弃用警告={dep}", flush=True)
    for ln in imp[tag]["stderr_head"]:
        print(f"    | {ln}", flush=True)
RESULTS["import_path"] = imp
check("顶层 pandera 的弃用警告已被子进程复现（Step 9 导入路径判据）",
      imp["top_level"]["deprecation_in_stderr"] is True)

print("\nREADINGS " + json.dumps(RESULTS, ensure_ascii=False, default=str), flush=True)
if FAILURES:
    print(f"\nFAILED {len(FAILURES)}: {FAILURES}", flush=True)
    sys.exit(1)
print("\nALL CHECKS PASS", flush=True)
sys.exit(0)
