"""deliver 阶段验收：RejectEntry 构造期校验（I-4）· 六条交付前断言 · manifest 复算 ·
quality-report 口径 · 内部列断言 · evidence 上界与外溢。

Step 9 按 IMPLEMENTATION §10 分步落地：本文件在步骤 1 先落 I-4 构造期校验，
步骤 7 再补 deliver / cli 相关用例（同一文件追加，不改已落部分）。
"""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

from pipeline.lib import dj
from pipeline.models import (
    CLUSTER_MAX_MEMBERS,
    EVIDENCE_MAX_BYTES,
    PROJECTION,
    AttributionCoverageError,
    AttributionDupIdError,
    ContaminationLeakError,
    EvidenceOversizeError,
    RejectEntry,
    Record,
    STAGE_ORDER,
    SchemaRecheckError,
    StageConfig,
)
from pipeline.stages import deliver


# ---------------------------------------------------------------- 步骤 1：I-4 构造期校验

def test_reject_entry_rejects_empty_evidence():
    """I-4：evidence 为空 dict 必须构造期失败。"""
    with pytest.raises(ValueError):
        RejectEntry(id="x1", stage="clean", reason="too_short", evidence={})


def test_reject_entry_rejects_non_dict_evidence():
    with pytest.raises(ValueError):
        RejectEntry(id="x1", stage="clean", reason="too_short", evidence="text_len=3")


def test_reject_entry_rejects_empty_id_stage_reason():
    for kwargs in ({"id": ""}, {"stage": ""}, {"reason": ""}):
        base = {"id": "x1", "stage": "clean", "reason": "too_short", "evidence": {"a": 1}}
        base.update(kwargs)
        with pytest.raises(ValueError):
            RejectEntry(**base)


def test_reject_entry_rejects_oversized_cluster():
    """簇成员 > 32 必须走外溢，构造期即拦。"""
    members = tuple(f"m{i:02d}" for i in range(CLUSTER_MAX_MEMBERS + 1))
    with pytest.raises(ValueError):
        RejectEntry(id="x1", stage="dedup", reason="minhash_cluster",
                    evidence={"cluster_size": len(members)}, cluster=members)


def test_reject_entry_serialized_size_under_bound():
    e = RejectEntry(id="x1", stage="clean", reason="too_short",
                    evidence={"text_len": 3, "min_len": 10})
    assert e.serialized_size() < EVIDENCE_MAX_BYTES
    assert e.to_dict()["evidence"] == {"text_len": 3, "min_len": 10}


def test_record_fields_match_design_6_1():
    """Record 字段集 = DESIGN §6.1（顺序与名称都钉死）。"""
    assert Record.__dataclass_fields__.keys() == {
        "id", "messages", "tools", "source", "task",
        "difficulty", "verifier", "license", "split", "hash",
    }


def test_stage_order_is_module_constant():
    """DESIGN §3.1：阶段顺序是模块常量，不是散落硬编码。"""
    assert STAGE_ORDER == (
        "normalize", "contract", "clean", "dedup",
        "decontam", "verify_math", "verify_exec", "deliver",
    )
    assert isinstance(STAGE_ORDER, tuple)


def test_reject_entry_json_serializable():
    e = RejectEntry(id="x1", stage="dedup", reason="exact_duplicate",
                    evidence={"content_hash": "ab12"}, kept_id="x0",
                    cluster=("x0", "x1"))
    assert json.loads(json.dumps(e.to_dict(), ensure_ascii=False))["cluster"] == ["x0", "x1"]


# ---------------------------------------------------------------- 步骤 7：交付前断言与三件交付物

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
        "hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def _bench(tmp_path) -> str:
    path = tmp_path / "bench.jsonl"
    path.write_text(json.dumps({"text": BENCH_TEXT}, ensure_ascii=False) + "\n", encoding="utf-8")
    return str(path)


def _cfg(tmp_path, **over) -> StageConfig:
    base = {"out_dir": str(tmp_path), "bench_path": _bench(tmp_path)}
    base.update(over)
    return StageConfig(**base)


def _artifacts(tmp_path) -> list[str]:
    return sorted(p.name for p in tmp_path.iterdir() if p.name != "bench.jsonl")


def test_preconditions_coverage_fails_closed(tmp_path):
    cfg = _cfg(tmp_path, parsed_ids=["r1", "ghost"])
    with pytest.raises(AttributionCoverageError) as exc:
        deliver.run_stage([_record("r1")], cfg)
    assert exc.value.error_code == "E_ATTR_COVERAGE"
    assert exc.value.exit_code == 1
    assert _artifacts(tmp_path) == []


def test_preconditions_duplicate_id_fails_closed(tmp_path):
    entry = RejectEntry(id="r9", stage="clean", reason="text_len", evidence={"text_len": 3})
    cfg = _cfg(tmp_path, parsed_ids=["r1", "r9"], rejects=[entry, entry])
    with pytest.raises(AttributionDupIdError) as exc:
        deliver.run_stage([_record("r1")], cfg)
    assert exc.value.error_code == "E_ATTR_DUP_ID"
    assert exc.value.exit_code == 1
    assert _artifacts(tmp_path) == []


def test_preconditions_schema_recheck_fails_closed(tmp_path):
    row = _record("r1")
    row["task"] = "unknown-task"
    cfg = _cfg(tmp_path, parsed_ids=["r1"])
    with pytest.raises(SchemaRecheckError) as exc:
        deliver.run_stage([row], cfg)
    assert exc.value.error_code == "E_SCHEMA_RECHECK"
    assert exc.value.exit_code == 1
    assert _artifacts(tmp_path) == []


def test_preconditions_contamination_leak_fails_closed(tmp_path):
    row = _record("r1", f"prefix {BENCH_TEXT} suffix")
    cfg = _cfg(tmp_path, parsed_ids=["r1"])
    with pytest.raises(ContaminationLeakError) as exc:
        deliver.run_stage([row], cfg)
    assert exc.value.error_code == "E_CONTAM_LEAK"
    assert exc.value.exit_code == 1
    assert _artifacts(tmp_path) == []


def test_internal_cols_blocked_before_write(tmp_path):
    row = _record("r1")
    row[dj.Fields.stats] = {dj.StatsKeys.text_len: 5}
    cfg = _cfg(tmp_path, parsed_ids=["r1"])
    with pytest.raises(SchemaRecheckError) as exc:
        deliver.run_stage([row], cfg)
    assert exc.value.error_code == "E_SCHEMA_RECHECK"
    assert exc.value.exit_code == 1
    assert _artifacts(tmp_path) == []


def test_evidence_oversize_fails_closed(tmp_path):
    entry = RejectEntry(id="r9", stage="clean", reason="text_len",
                        evidence={"blob": "x" * (EVIDENCE_MAX_BYTES + 10)})
    cfg = _cfg(tmp_path, parsed_ids=["r1", "r9"], rejects=[entry])
    with pytest.raises(EvidenceOversizeError) as exc:
        deliver.run_stage([_record("r1")], cfg)
    assert exc.value.error_code == "E_EVIDENCE_OVERSIZE"
    assert exc.value.exit_code == 1
    assert _artifacts(tmp_path) == []


def test_manifest_fields_and_sha256_recompute(tmp_path):
    rows = [_record("r1"), _record("r2", "another perfectly ordinary sample text")]
    cfg = _cfg(tmp_path, parsed_ids=["r1", "r2"], dataset_id="fixture", input_path="raw.jsonl")
    delivered, rejects = deliver.run_stage(rows, cfg)
    assert rejects == []
    assert [r["id"] for r in delivered] == ["r1", "r2"]

    manifest = json.loads((tmp_path / "dataset-manifest.json").read_text(encoding="utf-8"))
    assert set(manifest) == {"dataset_id", "version", "source", "license", "records", "sha256",
                             "schema_version", "projection", "dedup", "pii", "contamination",
                             "verifier", "split"}
    assert manifest["dataset_id"] == "fixture"
    assert manifest["records"] == 2
    assert manifest["projection"] == PROJECTION
    assert manifest["pii"] == {"status": "not-run", "reason": "P1 范围外，见 RESEARCH U-3"}
    assert manifest["contamination"] == {"delivered_hits": 0, "recheck": "independent",
                                         "input_hits": "not-computed"}
    digest = hashlib.sha256((tmp_path / "delivered.jsonl").read_bytes()).hexdigest()
    assert manifest["sha256"] == digest
    assert [json.loads(line)["id"] for line in
            (tmp_path / "delivered.jsonl").read_text(encoding="utf-8").splitlines()] == ["r1", "r2"]


def test_quality_report_metrics_and_bases(tmp_path):
    rejects = [
        RejectEntry(id="d1", stage="dedup", reason="exact_duplicate",
                    evidence={"__dj__hash": "ab", "kept_id": "r1"}, kept_id="r1"),
        RejectEntry(id="d2", stage="dedup", reason="minhash_duplicate",
                    evidence={"kept_id": "r1", "cluster_size": 2, "covered": True}, kept_id="r1"),
    ]
    cfg = _cfg(
        tmp_path,
        parsed_ids=["r1", "d1", "d2"],
        rejects=rejects,
        stage_stats={
            "dedup": {"input": 8, "kept": 6, "rejected": 2},
            "verify_math": {"input": 6, "kept": 5, "rejected": 1},
            "verify_exec": {"input": 5, "kept": 5, "rejected": 0},
        },
    )
    deliver.run_stage([_record("r1")], cfg)

    quality = json.loads((tmp_path / "quality-report.json").read_text(encoding="utf-8"))
    assert set(quality) == {"schema_pass_rate", "duplicate_rate", "pii_findings", "license_coverage",
                            "contamination_hits", "input_contamination_hits", "verifier_pass_rate",
                            "human_agreement", "coverage", "notes", "exec_guard"}
    assert quality["schema_pass_rate"] == 1.0
    assert quality["duplicate_rate"] == 0.25
    assert quality["license_coverage"] == 1.0
    assert quality["contamination_hits"] == 0
    assert quality["pii_findings"] == "not-computable"
    assert quality["human_agreement"] == "not-computable"
    assert quality["input_contamination_hits"] == "not-computed"
    assert quality["verifier_pass_rate"] == {"verify_math": 5 / 6, "verify_exec": 1.0}
    assert quality["coverage"]["task"] == {"general": 1}
    assert quality["notes"]["duplicate_rate"].startswith("去重阶段删除数")
    assert len(quality["exec_guard"]["bypasses"]) == 4
    assert "不是 OS 级沙箱" in quality["exec_guard"]["claim"]

    log = [json.loads(line) for line in
           (tmp_path / "reject-log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [entry["id"] for entry in log] == ["d1", "d2"]


# ---------------------------------------------------------------- 空输入（CHECKLIST §3.1 边界）

def test_empty_rows(tmp_path):
    kept, rejects = deliver.run_stage([], _cfg(tmp_path))
    assert (kept, rejects) == ([], [])
    assert _artifacts(tmp_path) == ["dataset-manifest.json", "delivered.jsonl",
                                    "quality-report.json", "reject-log.jsonl"]


# ---------------------------------------------------------------- 未做项词表（CHECKLIST §2.8 第 3 行 / §4 I-11）

NOT_DONE = {"not-run", "not-computable", "not-computed"}


def test_quality_report_not_run_when_stage_stats_absent(tmp_path):
    cfg = _cfg(tmp_path, parsed_ids=["r1"])
    deliver.run_stage([_record("r1")], cfg)

    quality = json.loads((tmp_path / "quality-report.json").read_text(encoding="utf-8"))
    manifest = json.loads((tmp_path / "dataset-manifest.json").read_text(encoding="utf-8"))
    assert quality["verifier_pass_rate"] == {"verify_math": "not-run", "verify_exec": "not-run"}
    assert manifest["verifier"] == {"verify_math": "not-run", "verify_exec": "not-run"}
    assert quality["duplicate_rate"] == "not-computed"
    assert manifest["dedup"]["input"] == "not-computed"
    for field in ("duplicate_rate", "pii_findings", "input_contamination_hits", "human_agreement"):
        assert quality[field] in NOT_DONE, field
        assert quality[field] != 0, field
    assert manifest["pii"]["status"] in NOT_DONE


# ---------------------------------------------------------------- 输入行不被原地改（§3.1 第 2 行）

def test_input_rows_not_mutated(tmp_path):
    """§3.1 第 2 行：deliver 不得原地改写输入行，嵌套字段（messages / source）也在内。"""
    rows = [_record("r1"), _record("r2", "another perfectly ordinary sample text")]
    snapshot = copy.deepcopy(rows)
    delivered, rejects = deliver.run_stage(rows, _cfg(tmp_path, parsed_ids=["r1", "r2"]))
    assert [r["id"] for r in delivered] == ["r1", "r2"]
    assert rejects == []
    assert rows == snapshot
