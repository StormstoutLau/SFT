"""stages/dedup 验收：精确去重归因 / MinHash 簇归因 / `show_num` 对照（漏记）/ 簇 >32 外溢 /
归因先于剥离（I-3）/ 保留行顺序。

对应 CHECKLIST §2.4 与 IMPLEMENTATION §8.1 的 dedup 行。
"""
from __future__ import annotations

import itertools
import json
import string

from pipeline.lib import dj
from pipeline.models import StageConfig
from pipeline.stages import dedup

BASE = "gradient descent minimizes the loss by iteratively updating weights"
OTHER = "a completely unrelated sentence about manifolds and topology"
# 变体尾词必须纯字母：精确去重的 `ignore_non_character=True` 会抹掉数字，
# 用数字做尾词会让全部变体在精确去重阶段就塌成同一个 hash，MinHash 阶段无簇可测。
_TOKENS = ["".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2)]


def _row(rid: str, content: str) -> dict:
    return {"id": rid, "messages": [{"role": "user", "content": content}]}


def _variants(base: str, n: int) -> list[str]:
    return [f"{base} tail word {token} with a few extra words" for token in _TOKENS[:n]]


def _cluster_fixture() -> list[dict]:
    rows = [_row(f"a{i:02d}", text) for i, text in enumerate(_variants(BASE, 24), 1)]
    rows += [_row(f"b{i:02d}", text) for i, text in enumerate(_variants(OTHER, 8), 1)]
    rows.append(_row("solo", "single sentence with no sibling in the batch at all"))
    return rows


def test_exact_hash_attribution():
    rows = [_row("c1", BASE), _row("c2", BASE), _row("c3", BASE), _row("c4", OTHER)]
    kept, rejects = dedup.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["c1", "c4"]
    assert [e.id for e in rejects] == ["c2", "c3"]
    assert all(e.reason == "exact_duplicate" for e in rejects)
    assert all(e.kept_id == "c1" for e in rejects)
    assert all(e.evidence["kept_id"] == "c1" for e in rejects)
    assert rejects[0].evidence["__dj__hash"] == rejects[1].evidence["__dj__hash"]
    assert set(rejects[0].evidence) == {"__dj__hash", "kept_id"}


def test_minhash_cluster_attribution_full_show_num():
    rows = _cluster_fixture()
    kept, rejects = dedup.run_stage(rows, StageConfig())
    dropped = {e.id for e in rejects}
    assert len(dropped) >= 24
    assert "solo" not in dropped
    assert all(e.reason == "minhash_duplicate" for e in rejects)
    assert all(e.evidence["covered"] for e in rejects)
    assert all(e.kept_id is not None for e in rejects)
    assert all(e.evidence["cluster_size"] >= 2 for e in rejects)


def test_minhash_show_num_control_reading():
    rows = _cluster_fixture()
    kept, rejects = dedup.run_stage(rows, StageConfig(minhash_show_num=1))
    uncovered = [e for e in rejects if not e.evidence["covered"]]
    assert uncovered, "show_num=1 只追最大簇 ⇒ 应出现漏记（对照读数）"
    assert all(e.kept_id is None for e in uncovered)
    assert all(e.evidence["cluster_size"] == 1 for e in uncovered)
    assert len(rejects) >= 24


def test_cluster_overflow_writes_file(tmp_path):
    rows = [_row(f"n{i:02d}", text) for i, text in enumerate(_variants(BASE, 40), 1)]
    rows.append(_row("solo", OTHER))
    kept, rejects = dedup.run_stage(rows, StageConfig(out_dir=str(tmp_path)))
    overflow = [e for e in rejects if "overflow_ref" in e.evidence]
    assert overflow, "簇 >32 成员应外溢到文件"
    entry = overflow[0]
    assert entry.evidence["cluster_size"] > 32
    assert len(entry.cluster) == 1
    path = tmp_path / entry.evidence["overflow_ref"]
    assert path.exists()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert len(payload["members"]) == entry.evidence["cluster_size"]
    assert entry.id in payload["members"]


def test_attribution_before_strip():
    rows = [_row("c1", BASE), _row("c2", BASE)]
    kept, rejects = dedup.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["c1"]
    assert [e.id for e in rejects] == ["c2"]
    assert all(not key.startswith(dj.DEFAULT_PREFIX) for row in kept for key in row)
    assert "messages" not in rejects[0].evidence


def test_kept_order_and_input_not_mutated():
    rows = [_row("c1", BASE), _row("c2", BASE), _row("c3", OTHER)]
    snapshot = [dict(row) for row in rows]
    kept, rejects = dedup.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["c1", "c3"]
    assert rows == snapshot


def test_empty_rows():
    assert dedup.run_stage([], StageConfig()) == ([], [])


# ---------------------------------------------------------------- 精确归因不读 dup_pairs

def test_exact_attribution_ignores_dup_pairs(monkeypatch):
    """对抗性：精确去重归因只认 `__dj__hash` 等值，被污染的 dup_pairs 不得改变 kept_id。"""
    rows = [_row("c1", BASE), _row("c2", BASE), _row("c3", OTHER)]
    original = dj.DocumentDeduplicator.process

    def _poisoned(self, dataset, show_num=0):
        kept, _pairs = original(self, dataset, show_num)
        return kept, {0: [{"id": "c3"}, {"id": "c1"}, {"id": "c2"}]}

    monkeypatch.setattr(dj.DocumentDeduplicator, "process", _poisoned)
    kept, rejects = dedup.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["c1", "c3"]
    assert [e.id for e in rejects] == ["c2"]
    assert rejects[0].reason == "exact_duplicate"
    assert rejects[0].kept_id == "c1"
    assert rejects[0].evidence["kept_id"] == "c1"
    assert set(rejects[0].evidence) == {"__dj__hash", "kept_id"}
