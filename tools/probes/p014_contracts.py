#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ②：数据契约（Pandera）可判定性 + math_eq 安全解析。

为什么留这份脚本（E1 可重放）：契约形态与安全解析是 DESIGN 的两个硬约束来源，
读数须可重放；tmp/ 临时探针不入库。

运行：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_contracts.py

要点：
  * 记录形态按 roadmap §6.3（source / verifier 为**对象**，非扁平字符串）
  * Pandera 无 List/Struct/Array 构造器 ⇒ 嵌套字段只能 object 列 + 自定义 Check
  * sympify 会 eval：注入载荷真的执行（探针用临时文件作副作用哨兵）
"""
from __future__ import annotations

import ast
import json
import os
import sys
import tempfile
import traceback

import pandas as pd
import pandera.pandas as pa
import sympy as sp

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES: list = []
READINGS: dict = {}


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not cond:
        FAILURES.append(name)


# ---------------------------------------------------------------- 记录形态

def rec(rid, task="math_eq", split="train", license_="CC-BY-4.0", messages=None, tools=None,
        verifier=None, source=None):
    return {
        "id": rid,
        "messages": messages if messages is not None else [
            {"role": "user", "content": "1+1=?"},
            {"role": "assistant", "content": "2"},
        ],
        "tools": tools if tools is not None else [],
        "source": source if source is not None else {
            "name": "synthetic", "url": "local://fixture", "license": license_, "fetched_at": "2026-12-10"},
        "task": task,
        "difficulty": "easy",
        "verifier": verifier if verifier is not None else {
            "type": "math_eq", "result": "pass", "evidence": "sympy simplify == 0"},
        "license": license_,
        "split": split,
        "hash": "0" * 64,
    }


ROLES = {"system", "user", "assistant", "tool"}


def _roles_ok(series):
    return series.map(lambda ms: isinstance(ms, list) and all(
        isinstance(m, dict) and m.get("role") in ROLES and isinstance(m.get("content"), str) for m in ms))


def _role_seq_ok(series):
    def one(ms):
        if not isinstance(ms, list) or len(ms) < 2:
            return False
        return ms[-1].get("role") == "assistant" and any(m.get("role") == "user" for m in ms)
    return series.map(one)


def _tools_ok(series):
    return series.map(lambda ts: isinstance(ts, list) and all(
        isinstance(t, dict) and isinstance(t.get("name"), str) for t in ts))


def _source_ok(series):
    return series.map(lambda s: isinstance(s, dict) and all(
        k in s for k in ("name", "url", "license", "fetched_at")))


def _verifier_ok(series):
    return series.map(lambda v: isinstance(v, dict) and v.get("type") in {"math_eq", "exec", "lean"})


SCHEMA = pa.DataFrameSchema(
    columns={
        "id": pa.Column(str, checks=pa.Check.str_length(min_value=1), unique=True),
        "messages": pa.Column(object, checks=[pa.Check(_roles_ok, name="messages_roles"),
                                             pa.Check(_role_seq_ok, name="messages_role_seq")]),
        "tools": pa.Column(object, checks=pa.Check(_tools_ok, name="tools_shape")),
        "source": pa.Column(object, checks=pa.Check(_source_ok, name="source_keys")),
        "task": pa.Column(str, checks=pa.Check.isin(["math", "code", "proof", "general", "math_eq", "exec"])),
        "difficulty": pa.Column(str, checks=pa.Check.isin(["easy", "medium", "hard"])),
        "verifier": pa.Column(object, checks=pa.Check(_verifier_ok, name="verifier_type")),
        "license": pa.Column(str, checks=pa.Check.str_length(min_value=1)),
        "split": pa.Column(str, checks=pa.Check.isin(["train", "val", "test", "holdout"])),
        "hash": pa.Column(str, checks=pa.Check.str_matches(r"^[0-9a-f]{64}$")),
    },
    strict=False, ordered=False,
)


def probe_contract() -> None:
    print("\n== 契约：正例 ==", flush=True)
    good = pd.DataFrame([rec("r1"), rec("r2", task="exec", split="val")])
    try:
        SCHEMA.validate(good, lazy=True)
        check("正例通过", True)
    except pa.errors.SchemaErrors as e:
        check("正例通过", False, str(len(e.failure_cases)))

    print("\n== 契约：对抗例（每行一种违规）==", flush=True)
    bad_rows = [
        rec("r1"),                                                        # 0 干净
        rec("r2", task="unknown_task"),                                   # 1 task 越域
        rec("r3", messages=[{"role": "user", "content": "x"}]),          # 2 末条非 assistant
        rec("r4", messages=[{"role": "root", "content": "x"},
                            {"role": "assistant", "content": "y"}]),      # 3 角色越域
        rec("r5", tools=[{"description": "no name"}]),                    # 4 tool 缺 name
        rec("r6", source={"name": "s"}),                                 # 5 source 缺键
        rec("r7", verifier={"type": "oracle"}),                           # 6 verifier 类型越域
        rec("r8", split="dev"),                                           # 7 split 越域
        rec("r9", license_=""),                                           # 8 license 空
    ]
    bad = pd.DataFrame(bad_rows)
    bad.loc[9] = rec("r1")                                                # 9 id 与 r1 重复
    bad.loc[9, "hash"] = "zz"                                             #    且 hash 非 hex
    try:
        SCHEMA.validate(bad, lazy=True)
        check("对抗例被拒", False, "契约未捕获任何违规")
    except pa.errors.SchemaErrors as e:
        fc = e.failure_cases
        READINGS["contract_failure_cases"] = fc[["column", "check", "index"]].to_dict("records")
        got = {(r["column"], r["index"]) for r in READINGS["contract_failure_cases"]}
        expect_cols = {"task", "messages", "tools", "source", "verifier", "split", "license", "id", "hash"}
        check("对抗例被拒", len(fc) > 0, f"failure_cases={len(fc)}")
        check("违规列全覆盖", expect_cols <= {c for c, _ in got},
              json.dumps(sorted({c for c, _ in got}), ensure_ascii=False))
        check("failure_cases 带行索引（可映射回 id）", all("index" in r for r in READINGS["contract_failure_cases"]))


def probe_dtype_availability() -> None:
    print("\n== pandera.pandas 嵌套 dtype 可用性 ==", flush=True)
    avail = {n: hasattr(pa, n) for n in ("List", "Struct", "Array", "Object", "DateTime")}
    READINGS["pandera_dtypes"] = avail
    check("Object 可用", avail["Object"])
    check("List/Struct/Array 不可用（⇒ 嵌套只能 object+Check）",
          not (avail["List"] or avail["Struct"] or avail["Array"]), json.dumps(avail))


# ---------------------------------------------------------------- 安全解析

X = sp.Symbol("x", real=True)
SYMS = {"x": X, "X": X}
FUNCS = {"sqrt": sp.sqrt, "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "exp": sp.exp,
         "log": sp.log, "ln": sp.log, "Abs": sp.Abs, "abs": sp.Abs,
         "Rational": sp.Rational, "Pow": sp.Pow}
BINOPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
          ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b}
UNARYOPS = {ast.USub: lambda a: -a, ast.UAdd: lambda a: a}


class UnsafeExpression(ValueError):
    pass


def safe_parse(text, syms=None, funcs=None):
    syms = SYMS if syms is None else syms
    funcs = FUNCS if funcs is None else funcs
    try:
        tree = ast.parse(str(text).strip(), mode="eval")
    except SyntaxError as e:
        raise UnsafeExpression(f"syntax: {e}") from e

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise UnsafeExpression(f"literal not allowed: {type(node.value).__name__}")
            return sp.Integer(node.value) if isinstance(node.value, int) else sp.Float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in syms:
                raise UnsafeExpression(f"unknown symbol: {node.id}")
            return syms[node.id]
        if isinstance(node, ast.BinOp):
            op = BINOPS.get(type(node.op))
            if op is None:
                raise UnsafeExpression(f"operator not allowed: {type(node.op).__name__}")
            return op(walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp):
            op = UNARYOPS.get(type(node.op))
            if op is None:
                raise UnsafeExpression(f"unary not allowed: {type(node.op).__name__}")
            return op(walk(node.operand))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in funcs:
                raise UnsafeExpression("only whitelisted bare functions allowed")
            if node.keywords:
                raise UnsafeExpression("keyword args not allowed")
            return funcs[node.func.id](*[walk(a) for a in node.args])
        raise UnsafeExpression(f"node not allowed: {type(node).__name__}")

    return walk(tree)


def eq_symbolic(cand: str, ref: str):
    try:
        return bool(sp.simplify(safe_parse(cand) - safe_parse(ref)) == 0)
    except UnsafeExpression as e:
        return f"BLOCKED({e})"
    except Exception as e:
        return f"ERR {type(e).__name__}"


def eq_numeric(cand: str, ref: str, tol: float = 1e-9):
    try:
        a, b = safe_parse(cand), safe_parse(ref)
        return abs(float(sp.N(a)) - float(sp.N(b))) <= tol
    except UnsafeExpression as e:
        return f"BLOCKED({e})"
    except Exception as e:
        return f"NOT-NUMERIC({type(e).__name__})"


def probe_math() -> None:
    print("\n== math_eq：正例 / 反例 ==", flush=True)
    pos = [("2", "1+1"), ("2*x", "x*2"), ("(x+1)**2", "x**2+2*x+1"), ("2/4", "1/2"), ("sqrt(4)", "2")]
    neg = [("2", "3"), ("2*x", "3*x")]
    for c, r in pos:
        check(f"正例 {c} == {r}", eq_symbolic(c, r) is True)
    for c, r in neg:
        check(f"反例 {c} != {r}", eq_symbolic(c, r) is False)

    print("\n== math_eq：数值兜底 ==", flush=True)
    check("浮点近似走数值兜底", eq_symbolic("0.3333333333", "1/3") is False
          and eq_numeric("0.3333333333", "1/3") is True)
    check("符号式不误入数值兜底", str(eq_numeric("2*x", "x*2")).startswith("NOT-NUMERIC"),
          str(eq_numeric("2*x", "x*2")))

    print("\n== math_eq：对抗输入必须被拦 ==", flush=True)
    blocked = ["__import__('os').system('echo x')", "(1).__class__.__bases__[0].__subclasses__()",
               "[1,2][0]", "(lambda: 1)()", "答案是二", "", "True"]
    for payload in blocked:
        res = eq_symbolic(payload, "2")
        check(f"拦截 {payload[:34]!r}", isinstance(res, str) and res.startswith("BLOCKED"), str(res)[:60])


def probe_sympify_is_unsafe(td: str) -> None:
    """用**相对路径**哨兵：绝对路径里的反斜杠会被 Python 当转义（\\U = unicode escape），
    载荷直接语法失败，反而掩盖了 sympify 会执行代码这一事实。"""
    print("\n== 对照：sympify 真的执行代码 ==", flush=True)
    sentinel_name = "pwned.txt"
    payload = f"__import__('os').system('echo pwned > {sentinel_name}')"
    cwd = os.getcwd()
    os.chdir(td)
    try:
        eq_symbolic(payload, "2")
        safe_created = os.path.exists(sentinel_name)
        check("安全解析未产生副作用", not safe_created, sentinel_name)

        if safe_created:
            os.remove(sentinel_name)
        try:
            sp.simplify(sp.sympify(payload, locals=SYMS) - sp.sympify("2", locals=SYMS))
        except Exception:
            pass
        sympify_created = os.path.exists(sentinel_name)
        READINGS["sympify_executes_code"] = sympify_created
        check("sympify 确实执行了注入（故不可用于模型输出）", sympify_created,
              "副作用哨兵文件是否生成")
    finally:
        os.chdir(cwd)


def main() -> int:
    probe_contract()
    probe_dtype_availability()
    probe_math()
    with tempfile.TemporaryDirectory() as td:
        probe_sympify_is_unsafe(td)
    print("\nREADINGS " + json.dumps(READINGS, ensure_ascii=False, default=str)[:2000], flush=True)
    if FAILURES:
        print("FAILURES: " + ", ".join(FAILURES), flush=True)
        return 1
    print("ALL PROBES PASS", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
