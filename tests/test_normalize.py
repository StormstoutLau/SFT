"""stages/normalize 验收：不可解析 / 缺 id / 重复 id / BOM 与首尾空白 / 角色序列 /
重复键首次为准 / 不原地改输入行 / evidence 截断（I-13）。

对应 CHECKLIST §2.1 与 IMPLEMENTATION §8.1 的 normalize 行。
"""
from __future__ import annotations

import json

from pipeline.models import EVIDENCE_MAX_BYTES, StageConfig
from pipeline.stages import normalize


def _good(rid: str = "r1") -> dict:
    return {
        "id": rid,
        "messages": [{"role": "user", "content": "1+1=?"},
                     {"role": "assistant", "content": "2"}],
        "tools": [],
        "source": {"name": "synthetic", "url": "local://fixture",
                   "license": "CC-BY-4.0", "fetched_at": "2026-12-10"},
        "task": "math_eq",
        "difficulty": "easy",
        "verifier": {"type": "math_eq", "result": "pass", "evidence": "sympy"},
        "license": "CC-BY-4.0",
        "split": "train",
        "hash": "0" * 64,
    }


def _line(obj: dict | None, line_no: int, raw: str | None = None) -> dict:
    text = raw if raw is not None else json.dumps(obj, ensure_ascii=False)
    return {"raw": text, "line_no": line_no}


# ---------------------------------------------------------------- unparsable

def test_unparsable_row_rejected():
    rows = [_line(_good("r1"), 1), _line(None, 2, raw='{"id": "r2", ')]
    kept, rejects = normalize.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["r1"]
    assert len(rejects) == 1
    entry = rejects[0]
    assert entry.stage == "normalize"
    assert entry.reason == "unparsable"
    assert entry.id == "<line:2>"
    assert entry.evidence["error_type"] == "JSONDecodeError"
    assert entry.evidence["snippet"] == '{"id": "r2",'
    assert entry.evidence["line_no"] == 2


def test_unparsable_snippet_truncated():
    raw = "{" + "x" * 5000
    kept, rejects = normalize.run_stage([_line(None, 1, raw=raw)], StageConfig())
    assert kept == []
    assert len(rejects[0].evidence["snippet"]) == 200
    assert rejects[0].serialized_size() <= EVIDENCE_MAX_BYTES


def test_non_object_json_rejected():
    kept, rejects = normalize.run_stage([_line(None, 1, raw="[1, 2, 3]")], StageConfig())
    assert kept == []
    assert rejects[0].reason == "unparsable"
    assert rejects[0].evidence["error_type"] == "NotADict"


# ---------------------------------------------------------------- id

def test_missing_id_rejected():
    obj = _good()
    del obj["id"]
    kept, rejects = normalize.run_stage([_line(obj, 1), _line(_good("r2"), 2)], StageConfig())
    assert [r["id"] for r in kept] == ["r2"]
    assert rejects[0].reason == "missing_id"
    assert rejects[0].id == "<line:1>"


def test_duplicate_id_keeps_first():
    first = _good("dup")
    first["messages"][0]["content"] = "first"
    second = _good("dup")
    second["messages"][0]["content"] = "second"
    kept, rejects = normalize.run_stage([_line(first, 1), _line(second, 2)], StageConfig())
    assert len(kept) == 1
    assert kept[0]["messages"][0]["content"] == "first"
    assert rejects[0].reason == "duplicate_id"
    assert rejects[0].id == "dup"
    assert rejects[0].evidence["first_line_no"] == 1
    assert rejects[0].evidence["line_no"] == 2


# ---------------------------------------------------------------- BOM / 空白

def test_bom_and_outer_whitespace_stripped_internal_kept():
    obj = _good("r1")
    obj["messages"][0]["content"] = "a  b"
    raw = "\ufeff   " + json.dumps(obj, ensure_ascii=False) + "   "
    kept, rejects = normalize.run_stage([_line(obj, 1, raw=raw)], StageConfig())
    assert rejects == []
    assert kept[0]["messages"][0]["content"] == "a  b"


def test_duplicate_json_keys_first_wins():
    raw = ('{"id": "r1", "task": "math_eq", "task": "exec", '
           '"messages": [{"role": "user", "content": "x"}]}')
    kept, rejects = normalize.run_stage([_line(None, 1, raw=raw)], StageConfig())
    assert rejects == []
    assert kept[0]["task"] == "math_eq"


# ---------------------------------------------------------------- 角色序列

def test_bad_role_sequence_three_cases():
    bad_role = _good("b1")
    bad_role["messages"] = [{"role": "root", "content": "x"},
                            {"role": "assistant", "content": "y"}]
    bad_content = _good("b2")
    bad_content["messages"] = [{"role": "user", "content": 1},
                               {"role": "assistant", "content": "y"}]
    empty = _good("b3")
    empty["messages"] = []
    rows = [_line(bad_role, 1), _line(bad_content, 2), _line(empty, 3), _line(_good("ok"), 4)]
    kept, rejects = normalize.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["ok"]
    assert [e.reason for e in rejects] == ["bad_role_sequence"] * 3
    assert [e.id for e in rejects] == ["b1", "b2", "b3"]


# ---------------------------------------------------------------- 不原地改

def test_input_rows_not_mutated():
    rows = [_line(_good("r1"), 1)]
    snapshot = [dict(row) for row in rows]
    kept, _ = normalize.run_stage(rows, StageConfig())
    assert rows == snapshot
    assert kept[0] is not rows[0]


# ---------------------------------------------------------------- 空输入（CHECKLIST §3.1 边界）

def test_empty_rows():
    assert normalize.run_stage([], StageConfig()) == ([], [])
