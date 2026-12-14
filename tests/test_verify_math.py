"""stages/verify_math 验收：AST 白名单正反例 / parse-error 点名 token 与节点类型 /
注入对抗（I-7）/ 非 math_eq 行直通 / 保留行顺序 / 输入行不被原地改。

对应 CHECKLIST §2.6 与 IMPLEMENTATION §8.1 的 verify_math 行。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.lib.safe_math import is_equivalent
from pipeline.models import StageConfig
from pipeline.stages import verify_math

ROOT = Path(__file__).resolve().parents[1]


def _row(rid: str, answer: str, expected: str | None = "1", verifier_type: str | None = "math_eq") -> dict:
    verifier = None if verifier_type is None else {
        "type": verifier_type,
        "result": expected,
        "evidence": {},
    }
    return {
        "id": rid,
        "messages": [
            {"role": "user", "content": "compute the value"},
            {"role": "assistant", "content": answer},
        ],
        "verifier": verifier,
    }


def test_whitelist_accepts_allowed_expressions():
    rows = [
        _row("w1", "1/3", "Rational(1, 3)"),
        _row("w2", "sqrt(2) * sqrt(2)", "2"),
        _row("w3", "pow(2, 10)", "1024"),
        _row("w4", "sin(pi / 2)", "1"),
        _row("w5", "log(E)", "1"),
        _row("w6", "abs(-5) + 1", "6"),
    ]
    kept, rejects = verify_math.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["w1", "w2", "w3", "w4", "w5", "w6"]
    assert rejects == []


@pytest.mark.parametrize("token", ["floor(1.5)", "ceil(1.5)", "round(1.5)",
                                   "min(1, 2)", "max(1, 2)", "sum([1, 2])"])
def test_whitelist_rejects_non_whitelisted_functions(token):
    kept, rejects = verify_math.run_stage([_row("x1", token, "1")], StageConfig())
    assert kept == []
    entry = rejects[0]
    assert entry.stage == "verify_math"
    assert entry.reason == "parse-error"
    assert entry.evidence["path"] == "parse-error"
    assert entry.evidence["token"] == token.split("(")[0]
    assert entry.evidence["node_type"] == "Call"
    assert entry.evidence["side"] == "candidate"


def test_parse_error_names_token_and_node_type():
    kept, rejects = verify_math.run_stage([_row("p1", "x + 1", "2")], StageConfig())
    assert kept == []
    assert rejects[0].evidence == {
        "path": "parse-error", "token": "x", "node_type": "Name", "side": "candidate",
    }


def test_parse_error_on_expected_side():
    kept, rejects = verify_math.run_stage([_row("p2", "2", "y")], StageConfig())
    assert kept == []
    assert rejects[0].evidence == {
        "path": "parse-error", "token": "y", "node_type": "Name", "side": "expected",
    }


def test_inequality_rejected_with_path():
    kept, rejects = verify_math.run_stage([_row("m1", "1", "2")], StageConfig())
    assert kept == []
    entry = rejects[0]
    assert entry.reason == "not-equivalent"
    assert entry.evidence["path"] == "symbolic"
    assert entry.evidence["candidate"] == "1"
    assert entry.evidence["expected"] == "2"


def test_numeric_close_values_kept():
    kept, rejects = verify_math.run_stage([_row("n1", "0.3333333333333333", "Rational(1, 3)")],
                                          StageConfig())
    assert [r["id"] for r in kept] == ["n1"]
    assert rejects == []


@pytest.mark.parametrize("payload", [
    "open('pwned.txt', 'w').write('x')",
    "__import__('os').system('echo pwned')",
])
def test_injection_not_executed(tmp_path, monkeypatch, payload):
    monkeypatch.chdir(tmp_path)
    kept, rejects = verify_math.run_stage([_row("i1", payload, "1")], StageConfig())
    assert kept == []
    assert rejects[0].reason == "parse-error"
    assert rejects[0].evidence["node_type"] == "Call"
    assert list(tmp_path.iterdir()) == []


def test_static_no_sympify_in_pipeline():
    hits = sorted(
        str(path.relative_to(ROOT))
        for path in (ROOT / "pipeline").rglob("*.py")
        if "sympify" in path.read_text(encoding="utf-8")
    )
    assert hits == []


def test_non_math_rows_pass_through():
    rows = [
        _row("e1", "print(1)", "1", verifier_type="exec"),
        _row("l1", "theorem", "1", verifier_type="lean"),
        _row("n1", "anything", "1", verifier_type=None),
    ]
    kept, rejects = verify_math.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["e1", "l1", "n1"]
    assert rejects == []


def test_kept_order_and_input_not_mutated():
    rows = [_row("a", "1", "1"), _row("b", "1", "2"), _row("c", "3", "3")]
    snapshot = [dict(row) for row in rows]
    kept, rejects = verify_math.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["a", "c"]
    assert [e.id for e in rejects] == ["b"]
    assert rows == snapshot
    assert kept[0] is not rows[0]


def test_empty_rows():
    assert verify_math.run_stage([], StageConfig()) == ([], [])


# ---------------------------------------------------------------- 判定路径（不只是 kept）

def test_whitelist_expressions_take_symbolic_path():
    """白名单放行表达式的判定路径必须是 symbolic，而非 numeric 兜底（DESIGN §4.3）。"""
    for candidate, expected in (
        ("1/3", "Rational(1, 3)"),
        ("sqrt(2) * sqrt(2)", "2"),
        ("pow(2, 10)", "1024"),
        ("sin(pi / 2)", "1"),
        ("log(E)", "1"),
        ("abs(-5) + 1", "6"),
        ("0.3333333333333333", "Rational(1, 3)"),
    ):
        assert is_equivalent(candidate, expected) == (True, "symbolic"), candidate


def test_not_equivalent_path_is_symbolic():
    assert is_equivalent("1", "2") == (False, "symbolic")
    assert is_equivalent("x + 1", "2") == (False, "parse-error")
