"""阶段 8 deliver：交付前断言（I-1 / I-2 / I-3 / I-5 / I-6 / I-13）+ 三件交付物。

先断言后写盘：任一断言失败即抛 `PipelineError` 子类，**不写任何交付物**（DESIGN §7）。
manifest 13 键（DESIGN §6.3 的 12 字段 + `projection`）与 quality-report 9 指标（DESIGN §6.4）里的
未做项一律写 `not-run` / `not-computable` / `not-computed`，不得写 0（I-11）。
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from pipeline.lib import dj, recheck
from pipeline.models import (
    EVIDENCE_MAX_BYTES,
    PROJECTION,
    SCHEMA_VERSION,
    AttributionCoverageError,
    AttributionDupIdError,
    ContaminationLeakError,
    EvidenceOversizeError,
    RejectEntry,
    SchemaRecheckError,
    StageConfig,
    UsageError,
)
from pipeline.stages import contract, verify_exec

STAGE = "deliver"
NGRAM_SIZE = 13
PII = {"status": "not-run", "reason": "P1 范围外，见 RESEARCH U-3"}
CONTAMINATION = {"delivered_hits": 0, "recheck": "independent", "input_hits": "not-computed"}
DUP_BASIS = "去重阶段删除数 / 去重阶段输入数"
EXEC_CLAIM = ("socket 守卫只在 Python 层替换 socket.socket / socket.create_connection，"
              "不是 OS 级沙箱；内存与 CPU 无硬限（Windows 无 resource）")
VERIFIERS = ("verify_math", "verify_exec")


# ---------------------------------------------------------------- 交付前断言

def _assert_internal_columns(rows: list[dict]) -> None:
    try:
        dj.assert_no_internal_columns(rows)
    except AssertionError as exc:
        raise SchemaRecheckError(str(exc)) from exc


def _assert_evidence_bound(rejects: list[RejectEntry]) -> None:
    for entry in rejects:
        size = entry.serialized_size()
        if size > EVIDENCE_MAX_BYTES:
            raise EvidenceOversizeError(
                f"evidence 超 {EVIDENCE_MAX_BYTES} 字节且未外溢：id={entry.id} bytes={size}"
            )


def _assert_single_attribution(rejects: list[RejectEntry]) -> None:
    first_stage: dict[str, str] = {}
    for entry in rejects:
        if entry.id in first_stage:
            raise AttributionDupIdError(
                f"id={entry.id} 重复归因：{first_stage[entry.id]} 与 {entry.stage}"
            )
        first_stage[entry.id] = entry.stage


def _assert_coverage(rows: list[dict], cfg: StageConfig) -> None:
    attributed = {entry.id for entry in cfg.rejects} | {row["id"] for row in rows}
    missing = sorted(set(cfg.parsed_ids) - attributed)
    if missing:
        raise AttributionCoverageError(f"dropped 未归因：{missing[:20]}（共 {len(missing)} 条）")


def _assert_schema(rows: list[dict], cfg: StageConfig) -> None:
    _, rejects = contract.run_stage(rows, cfg)
    if rejects:
        raise SchemaRecheckError(f"交付集契约复算未达 100%：{[entry.id for entry in rejects][:20]}")


def _assert_no_leak(rows: list[dict], cfg: StageConfig) -> None:
    hits = recheck.contamination_hits(rows, cfg.bench_path, ngram_size=NGRAM_SIZE)
    if hits:
        raise ContaminationLeakError(f"交付集独立复核命中：{hits[:20]}")


# ---------------------------------------------------------------- 交付物

def _write_delivered(path: Path, rows: list[dict]) -> str:
    """逐行写 delivered.jsonl 并流式累计 sha256（I-10：可由交付物重算）。"""
    hasher = hashlib.sha256()
    with path.open("wb") as fh:
        for row in rows:
            data = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
            fh.write(data)
            hasher.update(data)
    return hasher.hexdigest()


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _dedup_block(cfg: StageConfig) -> dict:
    stats = cfg.stage_stats.get("dedup")
    return {
        "basis": DUP_BASIS,
        "input": stats["input"] if stats else "not-computed",
        "exact": {"rejected": sum(1 for e in cfg.rejects
                                  if e.stage == "dedup" and e.reason == "exact_duplicate")},
        "minhash": {"rejected": sum(1 for e in cfg.rejects
                                    if e.stage == "dedup" and e.reason == "minhash_duplicate")},
    }


def _verifier_counts(cfg: StageConfig) -> dict:
    out: dict = {}
    for name in VERIFIERS:
        stats = cfg.stage_stats.get(name)
        out[name] = {"passed": stats["kept"], "rejected": stats["rejected"]} if stats else "not-run"
    return out


def _verifier_rates(cfg: StageConfig) -> dict:
    out: dict = {}
    for name in VERIFIERS:
        stats = cfg.stage_stats.get(name)
        out[name] = stats["kept"] / stats["input"] if stats and stats["input"] else "not-run"
    return out


def _manifest(rows: list[dict], cfg: StageConfig, digest: str) -> dict:
    return {
        "dataset_id": cfg.dataset_id,
        "version": cfg.dataset_version,
        "source": {"input": cfg.input_path,
                   "names": sorted({row["source"]["name"] for row in rows})},
        "license": sorted({row["license"] for row in rows}),
        "records": len(rows),
        "sha256": digest,
        "schema_version": SCHEMA_VERSION,
        "projection": PROJECTION,
        "dedup": _dedup_block(cfg),
        "pii": dict(PII),
        "contamination": dict(CONTAMINATION),
        "verifier": _verifier_counts(cfg),
        "split": dict(Counter(row["split"] for row in rows)),
    }


def _quality(rows: list[dict], cfg: StageConfig) -> dict:
    dedup = cfg.stage_stats.get("dedup")
    licensed = sum(1 for row in rows if row.get("license"))
    return {
        "schema_pass_rate": 1.0,
        "duplicate_rate": (dedup["rejected"] / dedup["input"]
                           if dedup and dedup["input"] else "not-computed"),
        "pii_findings": "not-computable",
        "license_coverage": licensed / len(rows) if rows else "not-computable",
        "contamination_hits": 0,
        "input_contamination_hits": "not-computed",
        "verifier_pass_rate": _verifier_rates(cfg),
        "human_agreement": "not-computable",
        "coverage": {
            "task": dict(Counter(row["task"] for row in rows)),
            "difficulty": dict(Counter(row.get("difficulty") or "unset" for row in rows)),
            "source": dict(Counter(row["source"]["name"] for row in rows)),
        },
        "notes": {
            "duplicate_rate": DUP_BASIS,
            "contamination_hits": "交付集独立复核命中数",
            "input_contamination_hits": "设计顺序下污染拒因被去重吸收，本批不提供（U-15）",
            "pii_findings": "未做检测",
            "human_agreement": "未做人工抽样",
        },
        "exec_guard": {"claim": EXEC_CLAIM, "bypasses": list(verify_exec.KNOWN_BYPASSES)},
    }


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    if not cfg.out_dir:
        raise UsageError("deliver 需要 cfg.out_dir 才能落盘交付物")

    _assert_internal_columns(rows)
    _assert_evidence_bound(cfg.rejects)
    _assert_single_attribution(cfg.rejects)
    _assert_coverage(rows, cfg)
    _assert_schema(rows, cfg)
    _assert_no_leak(rows, cfg)

    out = Path(cfg.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    digest = _write_delivered(out / "delivered.jsonl", rows)
    _write_json(out / "dataset-manifest.json", _manifest(rows, cfg, digest))
    _write_json(out / "quality-report.json", _quality(rows, cfg))
    with (out / "reject-log.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for entry in cfg.rejects:
            fh.write(json.dumps(entry.to_dict(), ensure_ascii=False) + "\n")

    return [dict(row) for row in rows], []
