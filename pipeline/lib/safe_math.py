"""安全数学解析：AST 白名单 → sympy 构造器（I-7）。

模型输出**只**经本模块的 AST 白名单进入 sympy；不使用 sympy 的字符串解析入口
（该入口会执行任意代码，E2 实测可注入）。

判定路径（DESIGN §4.3）：
  symbolic          —— sympy `equals` 给出确定结论（等 / 不等）
  numeric-fallback  —— 符号判定为不等，但数值差在 `numeric_tol` 之内
  not-numeric       —— 符号判定为不等且无法数值求值（如比较式 / 布尔）
  parse-error       —— 白名单解析失败（evidence 须点名 token 与 AST 节点类型）
"""
from __future__ import annotations

import ast
import operator
import re
from typing import Any, Callable

import sympy as sp

__all__ = [
    "SafeMathError",
    "safe_parse",
    "is_equivalent",
    "expand_candidates",
    "expansion_plan",
    "EXPANSION_TARGETS",
]

_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_BINOPS: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARYOPS: dict[type, Callable[[Any], Any]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_CMPOPS: dict[type, Callable[[Any, Any], Any]] = {
    ast.Eq: sp.Eq,
    ast.NotEq: sp.Ne,
    ast.Lt: sp.Lt,
    ast.LtE: sp.Le,
    ast.Gt: sp.Gt,
    ast.GtE: sp.Ge,
}
_FUNCS: dict[str, Callable[..., Any]] = {
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
    "exp": sp.exp,
    "log": sp.log,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "pow": sp.Pow,
    "Rational": sp.Rational,
}
_ARITY: dict[str, tuple[int, int]] = {
    "sqrt": (1, 1), "abs": (1, 1), "exp": (1, 1), "log": (1, 2),
    "sin": (1, 1), "cos": (1, 1), "tan": (1, 1),
    "pow": (2, 2), "Rational": (2, 2),
}
_SYMBOLS: dict[str, Any] = {"pi": sp.pi, "E": sp.E}

ALLOWED_NODES = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare,
    ast.Call, ast.Name, ast.Constant, ast.Load,
)

EXPANSION_TARGETS = ("spec/data-layer/DESIGN.md §4.3", "pipeline/lib/safe_math.py")

_KNOWN_MATH_FUNCS = frozenset({
    "floor", "ceil", "round", "min", "max", "sum", "cbrt", "log2", "log10",
    "exp2", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "gamma",
    "factorial", "gcd", "lcm", "binomial", "sign", "trunc", "fmod", "hypot",
    "degrees", "radians",
})


class SafeMathError(ValueError):
    """白名单解析失败；token 与 node_type 供 reject evidence 点名。"""

    def __init__(self, token: str, node_type: str) -> None:
        super().__init__(f"token={token!r} node_type={node_type}")
        self.token = token
        self.node_type = node_type


def _token(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant):
        return repr(node.value)
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node, ast.Starred):
        return "*"
    return type(node).__name__


def _eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant):
        value = node.value
        if type(value) is int:
            return sp.Integer(value)
        if type(value) is float:
            return sp.Float(value)
        raise SafeMathError(repr(value), "Constant")

    if isinstance(node, ast.Name):
        name = node.id
        if not _NAME_RE.match(name) or name not in _SYMBOLS:
            raise SafeMathError(name, "Name")
        return _SYMBOLS[name]

    if isinstance(node, ast.BinOp):
        op = type(node.op)
        if op not in _BINOPS:
            raise SafeMathError(type(node.op).__name__, "BinOp")
        return _BINOPS[op](_eval(node.left), _eval(node.right))

    if isinstance(node, ast.UnaryOp):
        op = type(node.op)
        if op not in _UNARYOPS:
            raise SafeMathError(type(node.op).__name__, "UnaryOp")
        return _UNARYOPS[op](_eval(node.operand))

    if isinstance(node, ast.Compare):
        left = _eval(node.left)
        rels = []
        for op, comparator in zip(node.ops, node.comparators):
            if type(op) not in _CMPOPS:
                raise SafeMathError(type(op).__name__, "Compare")
            right = _eval(comparator)
            rels.append(_CMPOPS[type(op)](left, right))
            left = right
        return rels[0] if len(rels) == 1 else sp.And(*rels)

    if isinstance(node, ast.Call):
        if node.keywords:
            raise SafeMathError("keyword-arg", "Call")
        if not isinstance(node.func, ast.Name):
            raise SafeMathError(_token(node.func), "Call")
        name = node.func.id
        if name not in _FUNCS:
            raise SafeMathError(name, "Call")
        args = [_eval(a) for a in node.args]
        lo, hi = _ARITY[name]
        if not (lo <= len(args) <= hi):
            raise SafeMathError(name, "Call")
        try:
            return _FUNCS[name](*args)
        except SafeMathError:
            raise
        except Exception as exc:
            raise SafeMathError(name, "Call") from exc

    raise SafeMathError(_token(node), type(node).__name__)


def safe_parse(expr: str) -> "sp.Expr":
    """AST 白名单解析（DESIGN §4.3）。失败抛 SafeMathError。"""
    if not isinstance(expr, str) or not expr.strip():
        raise SafeMathError("", "SyntaxError")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise SafeMathError(expr.strip()[:40], "SyntaxError") from exc
    return _eval(tree.body)


def _numeric_equal(a: Any, b: Any, tol: float) -> tuple[bool, str]:
    try:
        va = float(a.evalf())
        vb = float(b.evalf())
    except Exception:
        return False, "not-numeric"
    return abs(va - vb) <= tol, "numeric-fallback"


def is_equivalent(a: str, b: str, *, numeric_tol: float = 1e-9) -> tuple[bool, str]:
    """返回 (是否等价, 判定路径)，路径取值见模块 docstring。"""
    try:
        ea = safe_parse(a)
        eb = safe_parse(b)
    except SafeMathError:
        return False, "parse-error"

    try:
        res = ea.equals(eb)
    except Exception:
        res = None

    if res is True:
        return True, "symbolic"
    if res is None:
        return _numeric_equal(ea, eb, numeric_tol)

    ok, path = _numeric_equal(ea, eb, numeric_tol)
    if path == "not-numeric":
        return False, "not-numeric"
    if ok:
        return True, "numeric-fallback"
    return False, "symbolic"


def expand_candidates(tokens: list[str]) -> dict[str, int]:
    """白名单扩充流程：同一 token ≥2 次且属数学函数才进候选（IMPLEMENTATION §3.11）。"""
    counts: dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    return {t: c for t, c in counts.items() if c >= 2 and t in _KNOWN_MATH_FUNCS}


def expansion_plan(tokens: list[str]) -> list[dict]:
    return [
        {"token": token, "count": count, "requires": list(EXPANSION_TARGETS)}
        for token, count in expand_candidates(tokens).items()
    ]
