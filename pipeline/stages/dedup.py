"""阶段 4 dedup：精确去重 + MinHash 近重复；判定归 DJ，本阶段只归因（I-1 / I-3）。

精确去重的 `dup_pairs` 每 hash 最多 2 个成员，不足以归因 ⇒ 用 `__dj__hash` 等值自建。
MinHash 的 `dup_pairs` 覆盖前 `show_num` 个簇的全部成员：默认 `show_num = 行数`（全覆盖），
`cfg.minhash_show_num` 仅用于对照读数（漏记路径标 `covered=False`）。
簇 >32 成员时成员列表外溢到 `reject-log.overflow/dedup-<代表id>.json`，条目只留代表（§6.2）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from pipeline.lib import dj
from pipeline.models import CLUSTER_MAX_MEMBERS, RejectEntry, StageConfig, UsageError

STAGE = "dedup"
EXACT_REASON = "exact_duplicate"
MINHASH_REASON = "minhash_duplicate"
MINHASH_KWARGS = {
    "tokenization": "character",
    "window_size": 5,
    "num_permutations": 64,
    "jaccard_threshold": 0.5,
    "num_bands": 8,
    "num_rows_per_band": 8,
}
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


def _strip(row: dict, text_key: str) -> dict:
    return {k: v for k, v in row.items() if not k.startswith(dj.DEFAULT_PREFIX) and k != text_key}


def _write_overflow(cfg: StageConfig, kept_id: str, member_ids: list[str]) -> str:
    if not cfg.out_dir:
        raise UsageError("簇外溢需要 cfg.out_dir 才能落盘 reject-log.overflow")
    rel = f"reject-log.overflow/dedup-{_UNSAFE.sub('_', kept_id)[:64]}.json"
    path = Path(cfg.out_dir) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"stage": STAGE, "reason": MINHASH_REASON, "kept_id": kept_id, "members": member_ids}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return rel


def _run_exact(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], dict[str, RejectEntry]]:
    op = dj.make_op(
        dj.DocumentDeduplicator,
        lowercase=True,
        ignore_non_character=True,
        text_key=cfg.text_key,
        num_proc=cfg.num_proc,
    )
    hashed = op.run(dj.to_dataset(rows, cfg.text_key), reduce=False)
    kept_ds, _ = op.process(hashed, 0)

    hash_of = {r["id"]: r[dj.HashKeys.hash] for r in dj.from_dataset(hashed)}
    kept_ids = [r["id"] for r in dj.from_dataset(kept_ds)]
    kept_set = set(kept_ids)
    kept_by_hash = {hash_of[rid]: rid for rid in kept_ids}

    entries = {
        rid: RejectEntry(
            id=rid,
            stage=STAGE,
            reason=EXACT_REASON,
            evidence={dj.HashKeys.hash: hash_of[rid], "kept_id": kept_by_hash[hash_of[rid]]},
            kept_id=kept_by_hash[hash_of[rid]],
        )
        for rid in (row["id"] for row in rows)
        if rid not in kept_set
    }
    return [row for row in rows if row["id"] in kept_set], entries


def _run_minhash(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], dict[str, RejectEntry]]:
    if not rows:
        return [], {}
    op = dj.make_op(
        dj.DocumentMinhashDeduplicator,
        text_key=cfg.text_key,
        num_proc=cfg.num_proc,
        **MINHASH_KWARGS,
    )
    hashed = op.run(dj.to_dataset(rows, cfg.text_key), reduce=False)
    show_num = cfg.minhash_show_num if cfg.minhash_show_num is not None else len(rows)
    kept_ds, dup_pairs = op.process(hashed, show_num)

    kept_ids = [r["id"] for r in dj.from_dataset(kept_ds)]
    kept_set = set(kept_ids)

    covered: dict[str, dict] = {}
    for members in dup_pairs.values():
        member_ids = [member["id"] for member in members]
        for mid in member_ids[1:]:
            covered[mid] = {"kept_id": member_ids[0], "cluster": member_ids}

    entries: dict[str, RejectEntry] = {}
    for row in rows:
        rid = row["id"]
        if rid in kept_set:
            continue
        info = covered.get(rid)
        if info is None:
            entries[rid] = RejectEntry(
                id=rid,
                stage=STAGE,
                reason=MINHASH_REASON,
                evidence={"kept_id": None, "cluster_size": 1, "covered": False},
                cluster=(rid,),
            )
            continue
        member_ids = info["cluster"]
        evidence = {"kept_id": info["kept_id"], "cluster_size": len(member_ids), "covered": True}
        cluster = tuple(member_ids)
        if len(member_ids) > CLUSTER_MAX_MEMBERS:
            evidence["overflow_ref"] = _write_overflow(cfg, info["kept_id"], member_ids)
            cluster = (info["kept_id"],)
        entries[rid] = RejectEntry(
            id=rid,
            stage=STAGE,
            reason=MINHASH_REASON,
            evidence=evidence,
            kept_id=info["kept_id"],
            cluster=cluster,
        )
    return [row for row in rows if row["id"] in kept_set], entries


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    if not rows:
        return [], []

    kept_rows, entries = _run_exact(rows, cfg)
    kept_rows, minhash_entries = _run_minhash(kept_rows, cfg)
    entries.update(minhash_entries)

    rejects = [entries[row["id"]] for row in rows if row["id"] in entries]
    return [_strip(row, cfg.text_key) for row in kept_rows], rejects
