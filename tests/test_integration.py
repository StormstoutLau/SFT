"""集成用例 A-F（IMPLEMENTATION §8.2 / DESIGN §3.5）。

fixture = `pipeline/data/fixtures/`（由 [p014_make_fixtures.py](../tools/probes/p014_make_fixtures.py)
生成，带来源标注与故意违规样本）。

★ 用例 A/B/C 在**阶段层**编排：契约合法记录的投影长度下界 = 18 > DJ 默认 `min_len=10`
⇒ 默认配置下 clean 阶段不可触发，必须显式取 `MIN_LEN` 才能构造「过短」样本。
用例 D 走 cli `--only dedup`；用例 E / F 走 cli 全量（退出码断言）。
★ 通过只证 fixture 级：真实数据的多拒因分布仍属 `U-10`。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import cli, models, stages
from pipeline.lib import recheck
from pipeline.models import (
    CLUSTER_MAX_MEMBERS,
    EVIDENCE_MAX_BYTES,
    ContractIndexError,
    StageConfig,
)
from pipeline.stages import (
    clean,
    contract,
    decontam,
    dedup,
    deliver,
    normalize,
    verify_exec,
    verify_math,
)

FIXTURES = Path(__file__).resolve().parents[1] / "pipeline" / "data" / "fixtures"
BENCH = str(FIXTURES / "bench.jsonl")
MIN_LEN = 40
PROBE_ORDER = ("normalize", "contract", "clean", "decontam", "dedup",
               "verify_math", "verify_exec", "deliver")


def _lines(name: str) -> list[str]:
    return [line for line in (FIXTURES / name).read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _records(name: str) -> list[dict]:
    return [json.loads(line) for line in _lines(name)]


def _raw_rows(name: str) -> list[dict]:
    return [{"raw": line, "line_no": number}
            for number, line in enumerate(_lines(name), 1)]


def _run_stages(order, out_dir) -> tuple[list[dict], StageConfig]:
    cfg = StageConfig(min_len=MIN_LEN, bench_path=BENCH, out_dir=str(out_dir))
    rows = _raw_rows("raw.jsonl")
    for name in order:
        kept, rejects = getattr(stages, name).run_stage(rows, cfg)
        if name == "normalize":
            cfg.parsed_ids = [row["id"] for row in kept] + [entry.id for entry in rejects]
        cfg.rejects.extend(rejects)
        cfg.stage_stats[name] = {"input": len(rows), "kept": len(kept), "rejected": len(rejects)}
        rows = kept
    return rows, cfg


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture(scope="module")
def design_run(tmp_path_factory):
    return _run_stages(models.STAGE_ORDER, tmp_path_factory.mktemp("design"))


@pytest.fixture(scope="module")
def probe_run(tmp_path_factory):
    return _run_stages(PROBE_ORDER, tmp_path_factory.mktemp("probe"))


# ---------------------------------------------------------------- 用例 A

def test_case_a_triple_hit_attributed_to_clean(design_run):
    """短 + 精确重复 + 污染三重命中 ⇒ 归因阶段 = clean（首个命中），reject-log 只出现一次。"""
    rows, cfg = design_run
    entries = [entry for entry in cfg.rejects if entry.id == "a1"]
    assert len(entries) == 1
    assert entries[0].stage == "clean"
    assert entries[0].reason == "text_len"
    assert entries[0].evidence["text_len"] < MIN_LEN
    assert "a1" not in {row["id"] for row in rows}

    on_disk = [entry for entry in _jsonl(Path(cfg.out_dir) / "reject-log.jsonl")
               if entry["id"] == "a1"]
    assert len(on_disk) == 1, "落盘 reject-log 也必须单点归因"
    assert on_disk[0]["stage"] == "clean"
    assert on_disk[0]["reason"] == "text_len"


# ---------------------------------------------------------------- 用例 B

def test_case_b_duplicate_absorbs_contamination(design_run):
    """设计顺序：dedup 先命中；被吸收的污染样本不出现在 decontam reject（I-14）。"""
    _rows, cfg = design_run
    by_id = {entry.id: entry for entry in cfg.rejects}
    assert by_id["b2"].stage == "dedup"
    assert by_id["b2"].reason == "exact_duplicate"
    assert by_id["b1"].stage == "decontam"

    decontam_ids = {entry.id for entry in cfg.rejects if entry.stage == "decontam"}
    assert "b2" not in decontam_ids

    input_hits = recheck.contamination_hits(_records("raw.jsonl"), BENCH)
    assert len(decontam_ids) < len(input_hits), "stage 计数不得当作输入集污染数（I-14）"


# ---------------------------------------------------------------- 用例 C

def test_case_c_probe_order_keeps_delivered_set(design_run, probe_run):
    """换成探针顺序（污染先于去重）：dropped 仍不相交；交付集相同；污染计数方向同 §2.4。"""
    design_rows, design_cfg = design_run
    probe_rows, probe_cfg = probe_run

    assert [row["id"] for row in probe_rows] == [row["id"] for row in design_rows]

    for rows, cfg in ((design_rows, design_cfg), (probe_rows, probe_cfg)):
        ids = [entry.id for entry in cfg.rejects]
        assert len(ids) == len(set(ids)), "dropped 必须两两不相交"
        assert set(ids) == set(cfg.parsed_ids) - {row["id"] for row in rows}, "覆盖率必须闭合"

    design_contam = sum(1 for entry in design_cfg.rejects if entry.stage == "decontam")
    probe_contam = sum(1 for entry in probe_cfg.rejects if entry.stage == "decontam")
    assert design_contam < probe_contam, "设计顺序的污染拒因被去重吸收（DESIGN §2.4 方向）"


# ---------------------------------------------------------------- 用例 D

def test_case_d_large_cluster_and_overflow(tmp_path):
    argv = ["--input", str(FIXTURES / "minhash_cluster.jsonl"), "--bench", BENCH,
            "--out", str(tmp_path), "--only", "dedup"]
    assert cli.main(argv) == 0

    kept = _jsonl(tmp_path / "only-dedup.kept.jsonl")
    rejects = _jsonl(tmp_path / "only-dedup.rejects.jsonl")
    dropped = {row["id"] for row in _records("minhash_cluster.jsonl")} - {row["id"] for row in kept}

    assert {entry["id"] for entry in rejects} == dropped, "dropped 必须全覆盖"
    assert len(rejects) == len(dropped), "单点归因"
    assert all(entry["evidence"]["covered"] for entry in rejects)

    inline = [entry for entry in rejects
              if "overflow_ref" not in entry["evidence"]
              and entry["evidence"]["cluster_size"] >= 24]
    assert inline, "≥24 成员簇应内联归因"

    overflow = [entry for entry in rejects if "overflow_ref" in entry["evidence"]]
    assert overflow, ">32 成员簇应外溢"
    for entry in overflow:
        assert entry["evidence"]["cluster_size"] > CLUSTER_MAX_MEMBERS
        assert len(entry["cluster"]) == 1
        path = tmp_path / entry["evidence"]["overflow_ref"]
        assert path.exists()
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert len(payload["members"]) == entry["evidence"]["cluster_size"]

    assert all(len(json.dumps(entry, ensure_ascii=False).encode("utf-8")) <= EVIDENCE_MAX_BYTES
               for entry in rejects), "单条 evidence ≤ 64 KiB（I-13）"


# ---------------------------------------------------------------- 用例 E

def test_case_e_contract_reject_keeps_original_id(tmp_path):
    argv = ["--input", str(FIXTURES / "contract_fail.jsonl"), "--bench", BENCH,
            "--out", str(tmp_path)]
    assert cli.main(argv) == 0

    log = _jsonl(tmp_path / "reject-log.jsonl")
    contract_entries = [entry for entry in log if entry["stage"] == "contract"]
    assert [entry["id"] for entry in contract_entries] == ["c-bad"], "必须是原始 id，不是位置索引"
    assert contract_entries[0]["evidence"]["column"] == "task"
    assert [entry["id"] for entry in log if entry["stage"] == "normalize"] == ["<line:1>", "<line:2>"]
    assert [row["id"] for row in _jsonl(tmp_path / "delivered.jsonl")] == ["c-ok", "c-ok2"]


def test_case_e_index_out_of_range_exits_two(tmp_path, monkeypatch, capsys):
    def boom(failure_cases, ids):
        raise ContractIndexError("failure_cases.index 越界：99（len(ids)=3）")

    monkeypatch.setattr(contract, "map_failure_cases", boom)
    argv = ["--input", str(FIXTURES / "contract_fail.jsonl"), "--bench", BENCH,
            "--out", str(tmp_path)]
    assert cli.main(argv) == 2
    assert "error_code=E_CONTRACT_INDEX" in capsys.readouterr().err


# ---------------------------------------------------------------- 用例 F

def test_case_f_verifier_samples_deliver(tmp_path):
    argv = ["--input", str(FIXTURES / "verifier_samples.jsonl"), "--bench", BENCH,
            "--out", str(tmp_path)]
    assert cli.main(argv) == 0

    by_id = {entry["id"]: entry for entry in _jsonl(tmp_path / "reject-log.jsonl")}
    assert by_id["v2"]["stage"] == "verify_math"
    assert by_id["v2"]["reason"] == "parse-error"
    assert by_id["v2"]["evidence"]["token"] == "floor"
    assert by_id["v3"]["stage"] == "verify_exec"
    assert by_id["v3"]["reason"] == "timeout"
    assert [row["id"] for row in _jsonl(tmp_path / "delivered.jsonl")] == ["v1", "v4", "v5", "v6"]

    manifest = json.loads((tmp_path / "dataset-manifest.json").read_text(encoding="utf-8"))
    assert manifest["pii"] == {"status": "not-run", "reason": "P1 范围外，见 RESEARCH U-3"}
    quality = json.loads((tmp_path / "quality-report.json").read_text(encoding="utf-8"))
    assert quality["pii_findings"] == "not-computable"
    assert quality["human_agreement"] == "not-computable"
    assert quality["input_contamination_hits"] == "not-computed"
    assert set(quality["verifier_pass_rate"]) == {"verify_math", "verify_exec"}


def test_case_f_dropped_without_attribution_exits_one(tmp_path, monkeypatch, capsys):
    real = clean.run_stage

    def leaky(rows, cfg):
        kept, rejects = real(rows, cfg)
        return kept[1:], rejects          # 人为漏记一条 dropped

    monkeypatch.setattr(clean, "run_stage", leaky)
    argv = ["--input", str(FIXTURES / "verifier_samples.jsonl"), "--bench", BENCH,
            "--out", str(tmp_path)]
    assert cli.main(argv) == 1
    assert "error_code=E_ATTR_COVERAGE" in capsys.readouterr().err
    assert not (tmp_path / "delivered.jsonl").exists()
    assert (tmp_path / "quality-report.failure").exists()
