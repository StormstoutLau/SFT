"""stages/clean 验收：区间双闭边界 / `text_len` 口径 = 投影文本字符数 / stats 复用与剥离 /
保留行顺序 / 输入行不被原地改 / 输出不含 `__dj__*`（I-3）。

对应 CHECKLIST §2.3 与 IMPLEMENTATION §8.1 的 clean 行。
"""
from __future__ import annotations

from pipeline.lib import dj
from pipeline.models import StageConfig
from pipeline.stages import clean


def _row(rid: str, content: str) -> dict:
    return {"id": rid, "messages": [{"role": "user", "content": content}]}


def _cfg(min_len: int = 10) -> StageConfig:
    return StageConfig(min_len=min_len)


def test_boundary_is_double_closed():
    rows = [_row("short", "abc"), _row("exact", "abcd")]      # 投影长度 9 / 10
    kept, rejects = clean.run_stage(rows, _cfg(min_len=10))
    assert [r["id"] for r in kept] == ["exact"]
    assert [e.id for e in rejects] == ["short"]
    assert rejects[0].stage == "clean"
    assert rejects[0].reason == "text_len"
    assert rejects[0].evidence == {"text_len": 9, "min_len": 10}


def test_text_len_is_projection_length():
    row = _row("r1", "x")
    kept, rejects = clean.run_stage([row], _cfg(min_len=100))
    assert kept == []
    assert rejects[0].evidence["text_len"] == len(dj.project_text(row))
    assert rejects[0].evidence["text_len"] != sum(len(m["content"]) for m in row["messages"])


def test_stats_reuse_then_strip():
    row = _row("stale", "abc")
    row[dj.Fields.stats] = {dj.StatsKeys.text_len: 999}
    kept, rejects = clean.run_stage([row], _cfg(min_len=10))
    assert [r["id"] for r in kept] == ["stale"]              # 陈旧值生效 ⇒ 保留
    assert rejects == []
    assert dj.Fields.stats not in kept[0]

    stripped = {k: v for k, v in row.items() if not k.startswith(dj.DEFAULT_PREFIX)}
    kept2, rejects2 = clean.run_stage([stripped], _cfg(min_len=10))
    assert kept2 == []                                        # 剥离后重算 ⇒ 删除
    assert rejects2[0].evidence["text_len"] == 9


def test_kept_order_and_input_not_mutated():
    rows = [_row("a", "long enough text"), _row("b", "x"), _row("c", "another long text")]
    snapshot = [dict(row) for row in rows]
    kept, rejects = clean.run_stage(rows, _cfg(min_len=10))
    assert [r["id"] for r in kept] == ["a", "c"]
    assert [e.id for e in rejects] == ["b"]
    assert rows == snapshot
    assert all(not key.startswith(dj.DEFAULT_PREFIX) for row in kept for key in row)


def test_empty_rows():
    assert clean.run_stage([], _cfg()) == ([], [])
