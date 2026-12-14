"""阶段 5 decontam：BenchmarkContaminationFilter 去污染 + 独立复核（I-6）。

失败即拒：① canary 探针证明索引非空（否则空索引会静默放行全部样本）；
② 索引与 `lib/recheck.py` 的 n-gram 哈希集合必须相等（口径漂移即拒）；
③ DJ 判污染的每一行，独立复核必须同样命中（判定分歧即拒）。
DJ 放行但复核命中的行不在本阶段处置 —— 由 deliver 的泄漏复核兜底（E_CONTAM_LEAK）。
"""
from __future__ import annotations

from pipeline.lib import dj, recheck
from pipeline.models import (
    DecontamIndexEmptyError,
    RecheckNgramMismatchError,
    RejectEntry,
    StageConfig,
)

STAGE = "decontam"
REASON = "contamination"
NGRAM_SIZE = 13
THRESHOLD = 0.0


def _strip(row: dict, text_key: str) -> dict:
    return {k: v for k, v in row.items() if not k.startswith(dj.DEFAULT_PREFIX) and k != text_key}


def _assert_canary(op, bench_path: str | None, text_key: str) -> None:
    texts = recheck.bench_texts(bench_path) if bench_path else []
    probe = {text_key: texts[0] if texts else "", dj.Fields.stats: {}}
    op.compute_stats_single(probe)
    ratio = probe[dj.Fields.stats].get(dj.StatsKeys.contamination_ratio, 0.0)
    if not ratio > 0:
        raise DecontamIndexEmptyError(
            f"去污染索引为空（bench={bench_path!r}）：空索引会静默放行全部样本，拒绝交付"
        )


def _assert_cross_validation(op, bench_path: str) -> None:
    if set(op._index.tolist()) != recheck.bench_ngram_hashes(bench_path, ngram_size=NGRAM_SIZE):
        raise RecheckNgramMismatchError("主检测器索引与独立复核的 n-gram 哈希集合不一致")


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    if not rows:
        return [], []

    op = dj.make_op(
        dj.BenchmarkContaminationFilter,
        benchmark_path=cfg.bench_path,
        ngram_size=NGRAM_SIZE,
        tokenization="char",
        threshold=THRESHOLD,
        text_key=cfg.text_key,
        num_proc=cfg.num_proc,
    )
    _assert_canary(op, cfg.bench_path, cfg.text_key)
    _assert_cross_validation(op, cfg.bench_path)

    stats_ds = op.run(dj.to_dataset(rows, cfg.text_key), reduce=False)
    kept_ds = op.run(stats_ds, reduce=True)

    stats = {r["id"]: r[dj.Fields.stats] for r in dj.from_dataset(stats_ds)}
    kept_ids = [r["id"] for r in dj.from_dataset(kept_ds)]
    kept_set = set(kept_ids)
    by_id = {row["id"]: row for row in rows}

    dropped = [row["id"] for row in rows if row["id"] not in kept_set]
    hits = set(recheck.contamination_hits(rows, cfg.bench_path, ngram_size=NGRAM_SIZE))
    missing = [rid for rid in dropped if rid not in hits]
    if missing:
        raise RecheckNgramMismatchError(f"主检测器判污染但独立复核未命中：{missing[:10]}")

    kept = [_strip(by_id[rid], cfg.text_key) for rid in kept_ids]
    rejects = [
        RejectEntry(
            id=rid,
            stage=STAGE,
            reason=REASON,
            evidence={
                "contamination_ngram_count": stats[rid][dj.StatsKeys.contamination_ngram_count],
                "contamination_ratio": stats[rid][dj.StatsKeys.contamination_ratio],
                "ngram_size": NGRAM_SIZE,
                "threshold": THRESHOLD,
                "recheck": "hit",
            },
        )
        for rid in dropped
    ]
    return kept, rejects
