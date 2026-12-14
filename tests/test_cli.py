"""pipeline/cli 验收：入口守卫与阶段顺序（-k entry）· 参数与退出码（-k exit_codes）·
`--only` 剥离路径（-k only_stage）。

对应 CHECKLIST §2.12 / §3.4 与 IMPLEMENTATION §3.12 / §8.1 的 cli 行。
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

from pipeline import cli, models, stages
from pipeline.lib import dj
from pipeline.models import (
    STAGE_ORDER,
    AttributionCoverageError,
    DependencyMissingError,
    StageConfig,
)
from pipeline.stages import clean

ROOT = Path(__file__).resolve().parents[1]
BENCH_TEXT = "the quick brown fox jumps over the lazy dog and keeps running"


def _record(rid: str, text: str = "a perfectly ordinary training sample text") -> dict:
    return {
        "id": rid,
        "messages": [
            {"role": "user", "content": "question"},
            {"role": "assistant", "content": text},
        ],
        "tools": [],
        "source": {"name": "synthetic", "url": "https://example.invalid/synthetic",
                   "license": "CC0-1.0", "fetched_at": "2026-12-11"},
        "task": "general",
        "difficulty": "easy",
        "verifier": None,
        "license": "CC0-1.0",
        "split": "train",
        "hash": "ab" * 32,
    }


def _bench(tmp_path) -> str:
    path = tmp_path / "bench.jsonl"
    path.write_text(json.dumps({"text": BENCH_TEXT}, ensure_ascii=False) + "\n", encoding="utf-8")
    return str(path)


def _argv(tmp_path, rows=None, extra=()) -> tuple[list[str], Path]:
    if rows is None:
        rows = [_record("r1"), _record("r2", "another perfectly ordinary sample text")]
    input_path = tmp_path / "raw.jsonl"
    input_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    out = tmp_path / "out"
    argv = ["--input", str(input_path), "--bench", _bench(tmp_path), "--out", str(out), *extra]
    return argv, out


def _stub_stages(monkeypatch, order: list[str], *, raise_at: str | None = None, exc=None) -> None:
    """把 8 个阶段换成记账桩：记录调用顺序，normalize 桩产出合法 record。"""
    for name in STAGE_ORDER:
        def run(rows, cfg, _name=name):
            order.append(_name)
            if _name == raise_at:
                raise exc
            if _name == "normalize":
                return [_record(f"r{index}") for index in range(len(rows))], []
            return [dict(row) for row in rows], []
        monkeypatch.setattr(getattr(stages, name), "run_stage", run)


# ---------------------------------------------------------------- -k entry

def _is_main_guard(test: ast.expr) -> bool:
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
            and test.left.id == "__name__" and len(test.ops) == 1
            and isinstance(test.ops[0], ast.Eq) and len(test.comparators) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value == "__main__")


def test_entry_guarded_by_main():
    tree = ast.parse((ROOT / "pipeline" / "cli.py").read_text(encoding="utf-8"))
    guards = [node for node in tree.body if isinstance(node, ast.If) and _is_main_guard(node.test)]
    assert len(guards) == 1
    called = {node.func.id for node in ast.walk(guards[0])
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert "main" in called
    assert "main" in {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def test_stage_dispatch_reads_module_constant(monkeypatch, tmp_path):
    order: list[str] = []
    _stub_stages(monkeypatch, order)
    argv, _ = _argv(tmp_path)
    assert cli.main(argv) == 0
    assert order == list(STAGE_ORDER)

    order.clear()
    monkeypatch.setattr(models, "STAGE_ORDER", ("normalize", "contract"))
    assert cli.main(argv) == 0
    assert order == ["normalize", "contract"]


# ---------------------------------------------------------------- -k exit_codes

def test_exit_zero_writes_three_artifacts(tmp_path, capsys):
    argv, out = _argv(tmp_path)
    assert cli.main(argv) == 0
    names = {path.name for path in out.iterdir()}
    assert {"delivered.jsonl", "dataset-manifest.json", "quality-report.json",
            "reject-log.jsonl"} <= names
    manifest = json.loads((out / "dataset-manifest.json").read_text(encoding="utf-8"))
    assert manifest["records"] == 2
    assert manifest["dataset_id"] == "raw"
    assert "records=2 rejects=0" in capsys.readouterr().out


def test_exit_one_fail_closed_reports_error_code(monkeypatch, tmp_path, capsys):
    _stub_stages(monkeypatch, [], raise_at="deliver",
                 exc=AttributionCoverageError("缺失 id：ghost"))
    argv, out = _argv(tmp_path)
    assert cli.main(argv) == 1
    assert "error_code=E_ATTR_COVERAGE" in capsys.readouterr().err
    assert not (out / "delivered.jsonl").exists()
    failure = json.loads((out / "quality-report.failure").read_text(encoding="utf-8"))
    assert failure["error_code"] == "E_ATTR_COVERAGE"
    assert failure["exit_code"] == 1


def test_exit_two_dependency_missing(monkeypatch, tmp_path, capsys):
    _stub_stages(monkeypatch, [], raise_at="contract", exc=DependencyMissingError("ray 缺失"))
    argv, out = _argv(tmp_path)
    assert cli.main(argv) == 2
    assert "error_code=E_DEP_MISSING" in capsys.readouterr().err
    assert not (out / "delivered.jsonl").exists()


def test_import_failure_maps_to_dependency_missing(monkeypatch, tmp_path, capsys):
    """顶层导入失败（data_juicer / datasets 未装）必须映射为 E_DEP_MISSING，不炸裸 traceback。"""
    monkeypatch.setattr(cli, "_IMPORT_ERROR",
                        ModuleNotFoundError("No module named 'data_juicer'"))
    argv, out = _argv(tmp_path)
    assert cli.main(argv) == 2
    err = capsys.readouterr().err
    assert "error_code=E_DEP_MISSING" in err
    assert "data_juicer" in err
    assert not (out / "delivered.jsonl").exists()


def test_exit_two_unclassified(monkeypatch, tmp_path, capsys):
    _stub_stages(monkeypatch, [], raise_at="dedup", exc=ValueError("boom"))
    argv, out = _argv(tmp_path)
    assert cli.main(argv) == 2
    err = capsys.readouterr().err
    assert "error_code=UNCLASSIFIED" in err
    assert "ValueError" in err


def test_exit_two_attribution_timeout(tmp_path, capsys):
    argv, out = _argv(tmp_path, extra=["--attribution-timeout", "0"])
    assert cli.main(argv) == 2
    assert "error_code=E_ATTR_TIMEOUT" in capsys.readouterr().err
    assert not (out / "delivered.jsonl").exists()


def test_exit_three_usage_error(tmp_path, capsys):
    assert cli.main(["--bench", _bench(tmp_path), "--out", str(tmp_path / "out")]) == 3
    assert "error_code=E_USAGE" in capsys.readouterr().err

    argv, _ = _argv(tmp_path, extra=["--only", "bogus"])
    assert cli.main(argv) == 3
    assert "error_code=E_USAGE" in capsys.readouterr().err


# ---------------------------------------------------------------- -k only_stage

def test_only_stage_strips_internal_columns_before_stage(tmp_path):
    row = _record("s1", "abc")
    row["messages"] = [{"role": "user", "content": "abc"}]      # 投影长度 9 < min_len 10
    row[dj.Fields.stats] = {dj.StatsKeys.text_len: 999}

    kept, rejects = clean.run_stage([row], StageConfig())        # 阶段内部不剥离 ⇒ 陈旧值生效
    assert [r["id"] for r in kept] == ["s1"]
    assert rejects == []

    argv, out = _argv(tmp_path, rows=[row], extra=["--only", "clean"])
    assert cli.main(argv) == 0

    entries = [json.loads(line) for line in
               (out / "only-clean.rejects.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [entry["id"] for entry in entries] == ["s1"]
    assert entries[0]["stage"] == "clean"
    assert entries[0]["evidence"]["text_len"] == 9
    assert (out / "only-clean.kept.jsonl").read_text(encoding="utf-8") == ""


def test_only_stage_internal_column_leak_fails_closed(monkeypatch, tmp_path, capsys):
    """`--only` 阶段后若仍带 `__dj__*` 列，必须 exit 1 + E_SCHEMA_RECHECK 且不落盘 kept。"""

    def _leaky(rows, cfg):
        kept = [dict(row) for row in rows]
        kept[0][dj.Fields.stats] = {dj.StatsKeys.text_len: 5}
        return kept, []

    monkeypatch.setattr(stages.clean, "run_stage", _leaky)
    argv, out = _argv(tmp_path, extra=["--only", "clean"])
    assert cli.main(argv) == 1
    assert "error_code=E_SCHEMA_RECHECK" in capsys.readouterr().err
    assert not (out / "only-clean.kept.jsonl").exists()


def test_exit_one_decontam_index_empty(tmp_path, capsys):
    """全短 bench ⇒ canary fail-closed：退出码 1 + `E_DECONTAM_INDEX_EMPTY`，不写交付物。"""
    bench = tmp_path / "short-bench.jsonl"
    bench.write_text(json.dumps({"text": "abc"}, ensure_ascii=False) + "\n", encoding="utf-8")
    input_path = tmp_path / "raw.jsonl"
    input_path.write_text(json.dumps(_record("r1"), ensure_ascii=False) + "\n", encoding="utf-8")
    out = tmp_path / "out"
    argv = ["--input", str(input_path), "--bench", str(bench), "--out", str(out)]
    assert cli.main(argv) == 1
    assert "error_code=E_DECONTAM_INDEX_EMPTY" in capsys.readouterr().err
    assert not (out / "delivered.jsonl").exists()
