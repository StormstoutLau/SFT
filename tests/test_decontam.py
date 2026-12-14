"""stages/decontam 验收：canary 索引非空（失败即拒）/ threshold 判据 / 独立复核交叉验证。

对应 CHECKLIST §2.5、§3.6（I-6）与 IMPLEMENTATION §8.1 的 decontam 行。
"""
from __future__ import annotations

import json

import pytest

from pipeline.lib import dj, recheck
from pipeline.models import (
    DecontamIndexEmptyError,
    RecheckNgramMismatchError,
    StageConfig,
)
from pipeline.stages import decontam

BENCH = "the quick brown fox jumps over the lazy dog and keeps running"
CLEAN = "a completely unrelated sentence about manifolds and topology"


def _row(rid: str, content: str) -> dict:
    return {"id": rid, "messages": [{"role": "user", "content": content}]}


def _bench(tmp_path, text: str = BENCH, name: str = "bench.jsonl") -> str:
    path = tmp_path / name
    path.write_text(json.dumps({"text": text}, ensure_ascii=False) + "\n", encoding="utf-8")
    return str(path)


def test_canary_passes_with_normal_bench(tmp_path):
    cfg = StageConfig(bench_path=_bench(tmp_path))
    kept, rejects = decontam.run_stage([_row("r1", CLEAN)], cfg)
    assert [r["id"] for r in kept] == ["r1"]
    assert rejects == []


def test_canary_fails_closed_on_all_short_bench(tmp_path):
    cfg = StageConfig(bench_path=_bench(tmp_path, text="abc", name="short.jsonl"))
    with pytest.raises(DecontamIndexEmptyError) as exc:
        decontam.run_stage([_row("r1", CLEAN)], cfg)
    assert exc.value.error_code == "E_DECONTAM_INDEX_EMPTY"
    assert exc.value.exit_code == 1


def test_canary_fails_closed_on_missing_bench(tmp_path):
    cfg = StageConfig(bench_path=None)
    with pytest.raises(DecontamIndexEmptyError) as exc:
        decontam.run_stage([_row("r1", CLEAN)], cfg)
    assert exc.value.error_code == "E_DECONTAM_INDEX_EMPTY"
    assert exc.value.exit_code == 1


def test_threshold_rejects_contaminated_row(tmp_path):
    rows = [_row("dirty", f"prefix {BENCH} suffix"), _row("clean", CLEAN)]
    cfg = StageConfig(bench_path=_bench(tmp_path))
    kept, rejects = decontam.run_stage(rows, cfg)
    assert [r["id"] for r in kept] == ["clean"]
    assert [e.id for e in rejects] == ["dirty"]
    entry = rejects[0]
    assert entry.stage == "decontam"
    assert entry.reason == "contamination"
    assert entry.evidence["contamination_ngram_count"] > 0
    assert entry.evidence["contamination_ratio"] > 0
    assert entry.evidence["ngram_size"] == 13
    assert entry.evidence["threshold"] == 0.0
    assert entry.evidence["recheck"] == "hit"
    assert all(not key.startswith(dj.DEFAULT_PREFIX) for row in kept for key in row)


def test_threshold_stats_key_reuse(tmp_path):
    row = _row("dirty", f"prefix {BENCH} suffix")
    row[dj.Fields.stats] = {
        dj.StatsKeys.contamination_ratio: 0.0,
        dj.StatsKeys.contamination_ngram_count: 0,
    }
    kept, rejects = decontam.run_stage([row], StageConfig(bench_path=_bench(tmp_path)))
    assert [r["id"] for r in kept] == ["dirty"]      # 陈旧 ratio 生效 ⇒ 静默放行（剥离责任在 cli）
    assert rejects == []
    assert dj.Fields.stats not in kept[0]


def test_recheck_ngram_mismatch_detected(tmp_path, monkeypatch):
    monkeypatch.setattr(recheck, "normalize", lambda text: str(text))
    path = _bench(tmp_path, text="The  Quick Brown Fox Jumps Over The Lazy Dog", name="mixed.jsonl")
    cfg = StageConfig(bench_path=path)
    with pytest.raises(RecheckNgramMismatchError) as exc:
        decontam.run_stage([_row("r1", CLEAN)], cfg)
    assert exc.value.error_code == "E_RECHECK_NGRAM_MISMATCH"
    assert exc.value.exit_code == 1


def test_recheck_decision_mismatch_detected(tmp_path, monkeypatch):
    monkeypatch.setattr(recheck, "contamination_hits", lambda rows, bench, **kw: [])
    cfg = StageConfig(bench_path=_bench(tmp_path))
    with pytest.raises(RecheckNgramMismatchError) as exc:
        decontam.run_stage([_row("dirty", f"prefix {BENCH} suffix")], cfg)
    assert exc.value.error_code == "E_RECHECK_NGRAM_MISMATCH"
    assert exc.value.exit_code == 1


def test_kept_order_and_input_not_mutated(tmp_path):
    rows = [_row("a", CLEAN), _row("b", f"prefix {BENCH} suffix"), _row("c", CLEAN + " tail")]
    snapshot = [dict(row) for row in rows]
    kept, rejects = decontam.run_stage(rows, StageConfig(bench_path=_bench(tmp_path)))
    assert [r["id"] for r in kept] == ["a", "c"]
    assert [e.id for e in rejects] == ["b"]
    assert rows == snapshot


def test_empty_rows(tmp_path):
    assert decontam.run_stage([], StageConfig(bench_path=_bench(tmp_path))) == ([], [])


# ---------------------------------------------------------------- canary ratio（CHECKLIST §2.5 第 1 行 DoD）

def test_canary_ratio_positive_on_normal_bench(tmp_path):
    """正常 bench ⇒ canary 探针的 contamination_ratio > 0（不是「不抛异常」这种弱判据）。"""
    op = dj.make_op(
        dj.BenchmarkContaminationFilter,
        benchmark_path=_bench(tmp_path),
        ngram_size=decontam.NGRAM_SIZE,
        tokenization="char",
        threshold=decontam.THRESHOLD,
        text_key="text",
        num_proc=1,
    )
    probe = {"text": BENCH, dj.Fields.stats: {}}
    op.compute_stats_single(probe)
    assert probe[dj.Fields.stats][dj.StatsKeys.contamination_ratio] > 0
