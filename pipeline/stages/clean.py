"""阶段 3 clean：过短样本剔除；判定归 DJ（区间双闭），本阶段只归因。

`text_len` 口径 = 投影文本字符数（DR-8：投影在 `lib/dj.py::project_text`，本阶段不自行拼接）。
陈旧 `__dj__stats__.text_len` 会被 DJ 复用（DR-3：剥离责任在 cli，阶段内不预剥离）；
输出行按 id 从输入行重建并剥离 `__dj__*` 与投影列（I-3）。
"""
from __future__ import annotations

from pipeline.lib import dj
from pipeline.models import RejectEntry, StageConfig

STAGE = "clean"
REASON = "text_len"


def _strip(row: dict, text_key: str) -> dict:
    return {k: v for k, v in row.items() if not k.startswith(dj.DEFAULT_PREFIX) and k != text_key}


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    if not rows:
        return [], []

    op = dj.make_op(dj.TextLengthFilter, min_len=cfg.min_len, text_key=cfg.text_key, num_proc=cfg.num_proc)
    stats_ds = op.run(dj.to_dataset(rows, cfg.text_key), reduce=False)
    kept_ds = op.run(stats_ds, reduce=True)

    text_len = {r["id"]: r[dj.Fields.stats][dj.StatsKeys.text_len] for r in dj.from_dataset(stats_ds)}
    kept_ids = [r["id"] for r in dj.from_dataset(kept_ds)]
    kept_set = set(kept_ids)
    by_id = {row["id"]: row for row in rows}

    kept = [_strip(by_id[rid], cfg.text_key) for rid in kept_ids]
    rejects = [
        RejectEntry(
            id=row["id"],
            stage=STAGE,
            reason=REASON,
            evidence={"text_len": text_len[row["id"]], "min_len": cfg.min_len},
        )
        for row in rows
        if row["id"] not in kept_set
    ]
    return kept, rejects
