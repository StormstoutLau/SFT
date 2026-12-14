"""lib/safe_math 验收：AST 白名单解析边界 · is_equivalent 四条判定路径 · 白名单扩充流程 ·
sympy golden vector（≥20 正例 + ≥10 负例，每条带 `文件:行号` 锚点）。

对应 CHECKLIST §2.11 与 IMPLEMENTATION §8.1 的 `lib/safe_math` 行。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import sympy as sp

from pipeline.lib import safe_math

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "pipeline" / "data" / "fixtures" / "sympy_golden.jsonl"

ALL_PATHS = {"symbolic", "numeric-fallback", "not-numeric", "parse-error"}


def _load_golden() -> list[dict]:
    return [json.loads(ln) for ln in GOLDEN.read_text(encoding="utf-8").splitlines() if ln.strip()]


# ---------------------------------------------------------------- safe_parse

def test_parse_accepts_whitelist():
    for expr in ("1 + 2", "sqrt(2) ** 2", "Rational(1, 2) + Rational(1, 2)",
                 "exp(1)", "log(E)", "sin(pi / 2)", "abs(-3)", "pow(2, 10)",
                 "1_000 + 1e-9", "-pi", "2 // 3", "7 % 4", "1 < 2", "1 == 1"):
        assert isinstance(safe_math.safe_parse(expr), sp.Basic), expr


def test_parse_rejects_literals():
    for expr in ("1j", "'abc'", "b'x'", "True", "False", "None"):
        with pytest.raises(safe_math.SafeMathError):
            safe_math.safe_parse(expr)


def test_parse_rejects_nodes_and_names():
    for expr in ("__import__('os').system('x')", "x", "(1).bit_length()", "a[0]",
                 "lambda: 1", "[i for i in (1,2)]", "1 if True else 2", "1 and 2",
                 "floor(1.5)", "ceil(1.5)", "round(1.5)", "min(1,2)", "max(1,2)",
                 "sum((1,2))", "sqrt(2, 3)", "sqrt(x=2)", "*[1]", "f'{1}'", ""):
        with pytest.raises(safe_math.SafeMathError):
            safe_math.safe_parse(expr)


def test_parse_error_names_token_and_node():
    with pytest.raises(safe_math.SafeMathError) as exc:
        safe_math.safe_parse("floor(1.5)")
    assert exc.value.token == "floor"
    assert exc.value.node_type == "Call"

    with pytest.raises(safe_math.SafeMathError) as exc2:
        safe_math.safe_parse("x + 1")
    assert exc2.value.token == "x"
    assert exc2.value.node_type == "Name"

    with pytest.raises(safe_math.SafeMathError) as exc3:
        safe_math.safe_parse("'abc'")
    assert exc3.value.node_type == "Constant"


# ---------------------------------------------------------------- is_equivalent

def test_equivalent_four_paths():
    assert safe_math.is_equivalent("sqrt(2) ** 2", "2") == (True, "symbolic")
    assert safe_math.is_equivalent("1 + 1", "3") == (False, "symbolic")
    assert safe_math.is_equivalent("floor(1.5)", "1") == (False, "parse-error")
    assert safe_math.is_equivalent("1", "1.0000000001") == (True, "numeric-fallback")
    assert safe_math.is_equivalent("1 < 2", "2 < 1") == (False, "not-numeric")


def test_equivalent_numeric_tolerance():
    ok, path = safe_math.is_equivalent("1/3", "0.3333333333333333")
    assert (ok, path) == (True, "symbolic")
    assert safe_math.is_equivalent("1", "1.0000000001", numeric_tol=1e-12) == (False, "symbolic")
    assert safe_math.is_equivalent("1/3", "0.3") == (False, "symbolic")


# ---------------------------------------------------------------- 扩充流程

def test_expand_flow():
    tokens = ["floor", "floor", "x", "x", "cbrt"]
    assert safe_math.expand_candidates(tokens) == {"floor": 2}
    plan = safe_math.expansion_plan(tokens)
    assert [p["token"] for p in plan] == ["floor"]
    assert plan[0]["count"] == 2
    assert set(plan[0]["requires"]) == set(safe_math.EXPANSION_TARGETS)
    assert safe_math.expand_candidates(["cbrt"]) == {}


# ---------------------------------------------------------------- golden vector

def test_golden_vectors():
    vectors = _load_golden()
    positives = [v for v in vectors if v["kind"] == "positive"]
    negatives = [v for v in vectors if v["kind"] == "negative"]
    assert len(positives) >= 20, f"正例 {len(positives)} < 20"
    assert len(negatives) >= 10, f"负例 {len(negatives)} < 10"

    for v in vectors:
        assert v.get("source"), f"向量缺来源锚点：{v}"
        ok, path = safe_math.is_equivalent(v["expr"], v["expected"])
        assert path in ALL_PATHS, (v, path)
        if v["kind"] == "positive":
            assert ok is True, (v, path)
        else:
            assert ok is False, (v, path)
        if v.get("expect_path"):
            assert path == v["expect_path"], (v, path)


def test_golden_vector_sources_are_file_line_anchors():
    for v in _load_golden():
        src = v["source"]
        assert ":" in src, src
        head, _, tail = src.rpartition(":")
        assert head and tail.isdigit(), src
