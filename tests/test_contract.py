"""stages/contract 验收：object 列 + 自定义 Check / `failure_cases.index` → `ids` 映射 /
索引越界 / 字段缺失与类型预检 / 可空列 / evidence 上界（I-13）。

对应 CHECKLIST §2.2 与 IMPLEMENTATION §8.1 的 contract 行。
"""
from __future__ import annotations

import ast
import copy
from pathlib import Path

import pandas as pd
import pytest

from pipeline.models import EVIDENCE_MAX_BYTES, ContractIndexError, StageConfig
from pipeline.stages import contract

ROOT = Path(__file__).resolve().parents[1]


def _good(rid: str = "r1", **over) -> dict:
    row = {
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
    row.update(over)
    return row


# ---------------------------------------------------------------- object 列 + Check

def test_object_check_catches_nested_violations():
    rows = [
        _good("r1"),
        _good("r2", tools=[{"description": "no name"}]),
        _good("r3", source={"name": "s"}),
        _good("r4", verifier={"type": "oracle"}),
        _good("r5", messages=[{"role": "user", "content": "x"}]),
        _good("r6", messages=[{"role": "root", "content": "x"},
                              {"role": "assistant", "content": "y"}]),
    ]
    kept, rejects = contract.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["r1"]
    by_id = {e.id: e for e in rejects}
    assert set(by_id) == {"r2", "r3", "r4", "r5", "r6"}
    assert by_id["r2"].evidence["column"] == "tools"
    assert by_id["r3"].evidence["column"] == "source"
    assert by_id["r4"].evidence["column"] == "verifier"
    assert by_id["r5"].evidence["column"] == "messages"
    assert by_id["r6"].evidence["column"] == "messages"
    assert all(e.stage == "contract" and e.reason == "contract_violation" for e in rejects)


def test_object_check_import_path():
    src = (ROOT / "pipeline" / "stages" / "contract.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported = [alias.name for node in ast.walk(tree)
                if isinstance(node, ast.Import) for alias in node.names]
    imported += [node.module or "" for node in ast.walk(tree)
                 if isinstance(node, ast.ImportFrom)]
    assert "pandera.pandas" in imported
    assert "pandera" not in imported


# ---------------------------------------------------------------- ids 映射

def test_ids_map_uses_original_id():
    rows = [_good("r1"), _good("r2", split="dev"), _good("r3")]
    kept, rejects = contract.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["r1", "r3"]
    assert len(rejects) == 1
    entry = rejects[0]
    assert entry.id == "r2"
    assert entry.evidence["id"] == "r2"
    assert entry.evidence["index"] == 1
    assert entry.evidence["column"] == "split"


def test_index_oob_raises():
    ok = {"schema_context": "Column", "column": "task", "check": "isin",
          "check_number": 0, "failure_case": "unknown", "index": 1}
    assert contract.map_failure_cases(pd.DataFrame([ok]), ["r1", "r2"]) == {
        1: [{"column": "task", "check": "isin", "failure_case": "unknown",
             "index": 1, "id": "r2"}]
    }
    for bad in (7, None, 1.5, "1"):
        row = dict(ok, index=bad)
        with pytest.raises(ContractIndexError):
            contract.map_failure_cases(pd.DataFrame([row]), ["r1", "r2"])


# ---------------------------------------------------------------- 预检 / 可空 / 空输入

def test_missing_field_and_type_prepass():
    missing = _good("m1")
    del missing["source"]
    wrong_type = _good("m2", task=123)
    kept, rejects = contract.run_stage([missing, wrong_type, _good("ok")], StageConfig())
    assert [r["id"] for r in kept] == ["ok"]
    by_id = {e.id: e for e in rejects}
    assert by_id["m1"].evidence["check"] == "field_present"
    assert by_id["m1"].evidence["column"] == "source"
    assert by_id["m2"].evidence["check"] == "field_type"
    assert by_id["m2"].evidence["column"] == "task"


def test_nullable_optional_columns_pass():
    rows = [_good("r1", difficulty=None, verifier=None), _good("r2")]
    kept, rejects = contract.run_stage(rows, StageConfig())
    assert rejects == []
    assert [r["id"] for r in kept] == ["r1", "r2"]


def test_all_null_optional_columns_pass():
    rows = [_good("r1", difficulty=None, verifier=None),
            _good("r2", difficulty=None, verifier=None)]
    kept, rejects = contract.run_stage(rows, StageConfig())
    assert rejects == []
    assert len(kept) == 2


def test_empty_rows():
    assert contract.run_stage([], StageConfig()) == ([], [])


# ---------------------------------------------------------------- I-13

def test_evidence_bounded_and_no_whole_row():
    rows = [_good("r1", tools=[{"description": "x" * 5000}]), _good("r2")]
    kept, rejects = contract.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["r2"]
    entry = rejects[0]
    assert entry.evidence["column"] == "tools"
    assert len(entry.evidence["failure_case"]) <= 200
    assert "messages" not in entry.evidence
    assert entry.serialized_size() <= EVIDENCE_MAX_BYTES


# ---------------------------------------------------------------- ids ↔ DataFrame 行数失配

def test_ids_length_mismatch_fails_closed(monkeypatch):
    """ids 与 DataFrame 行数失配必须 fail-closed，不得按错位索引静默归因。"""

    class _ShortFrame:
        def __init__(self, rows):
            self._len = len(rows) - 1

        def __len__(self):
            return self._len

    monkeypatch.setattr(contract, "pd", type("_pd", (), {"DataFrame": _ShortFrame}))
    with pytest.raises(ContractIndexError) as exc:
        contract.run_stage([_good("r1"), _good("r2")], StageConfig())
    assert "ids 长度 2" in str(exc.value)
    assert exc.value.error_code == "E_CONTRACT_INDEX"
    assert exc.value.exit_code == 2


# ---------------------------------------------------------------- 输入行不被原地改（§3.1 第 2 行）

def test_input_rows_not_mutated():
    """§3.1 第 2 行：contract 不得原地改写输入行，嵌套字段（messages / source / verifier）也在内。"""
    rows = [_good("r1"), _good("r2", split="dev"), _good("r3")]
    snapshot = copy.deepcopy(rows)
    kept, rejects = contract.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["r1", "r3"]
    assert [e.id for e in rejects] == ["r2"]
    assert rows == snapshot
