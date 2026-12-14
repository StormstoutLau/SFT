"""lib/recheck 验收：独立性静态断言 · 归一化口径五项对齐 · 命中语义 · n-gram 集合交叉验证 ·
后缀数组正确性 · 签名与 DESIGN §4.5 一致。

对应 CHECKLIST §2.10 / §3.5 与 IMPLEMENTATION §8.1 的 `lib/recheck` 行。
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from pipeline.lib import dj, recheck

BENCH_DOCS = [
    "The quick brown fox jumps over the lazy dog near the river bank at dawn.",
    "纯中文基准句子用于验证十三元字符匹配口径是否一致以及归一化行为是否对齐。",
    "Mixed ＣＡＳＥ　text with　fullwidth spaces and\ttabs\nand newlines to exercise normalization.",
]


@pytest.fixture()
def bench(tmp_path: Path) -> Path:
    p = tmp_path / "bench.jsonl"
    p.write_text(
        "".join(json.dumps({"text": d}, ensure_ascii=False) + "\n" for d in BENCH_DOCS),
        encoding="utf-8",
    )
    return p


def _op(bench: Path):
    return dj.make_op(
        dj.BenchmarkContaminationFilter,
        benchmark_path=str(bench),
        ngram_size=13,
        tokenization="char",
        threshold=0.0,
    )


def _rows() -> list[dict]:
    return [
        {"id": "clean", "messages": [{"role": "user", "content": "今天天气不错，我们去公园散步吧。"}]},
        {"id": "dirty", "messages": [
            {"role": "user", "content": "The quick brown fox jumps over the lazy dog near the river bank at dawn."}]},
    ]


# ---------------------------------------------------------------- 独立性

def test_independence_static_gate():
    recheck.assert_recheck_independence()
    src = Path(recheck.__file__).read_text(encoding="utf-8")
    for token in ("data_juicer", "datasets", "pipeline.lib.dj"):
        assert token not in src, token


def test_independence_negative_control():
    good = Path(recheck.__file__).read_text(encoding="utf-8")
    recheck._assert_source_independent(good)
    for bad in (
        good + "\nimport data_juicer\n",
        good + "\nfrom datasets import Dataset\n",
        good + "\nfrom pipeline.lib.dj import make_op\n",
        good + "\nimport requests\n",
        good.replace("def suffix_array", "def _not_suffix_array"),
    ):
        with pytest.raises(recheck.RecheckIndependenceError):
            recheck._assert_source_independent(bad)


# ---------------------------------------------------------------- 归一化口径

def test_normalize_five_items_alignment(bench: Path):
    assert recheck.normalize("ＡＢＣ") == "abc"                      # ① NFKC
    assert recheck.normalize("ABC") == "abc"                         # ② lowercase
    assert recheck.normalize("a \t\n b") == "a b"                    # ③ 空白折叠
    assert recheck.normalize("  x  ") == "x"                         # ④ strip
    assert recheck.ngrams("abcdefghijklmnop", 13) == [                # ⑤ char tokenization
        "abcdefghijklm", "bcdefghijklmn", "cdefghijklmno", "defghijklmnop",
    ]
    assert recheck.ngrams("abc", 13) == []

    op = _op(bench)
    for sample in ("ＡＢＣ　ＤＥＦ", "MiXeD CaSe TeXt", "  a\t\tb \n c  ",
                   "naïve café", "汉字 and english 混排", ""):
        assert recheck.normalize(sample) == op._normalize(sample), sample


def test_normalize_ngram_hashes_match_dj(bench: Path):
    op = _op(bench)
    for sample in ("ＡＢＣ　ＤＥＦ　ＧＨＩ　ＪＫＬ　ＭＮＯ", "The Quick Brown Fox Jumps Over"):
        expected = set(op._ngram_hashes(op._normalize(sample)).tolist())
        got = {recheck._hash64(g) for g in recheck.ngrams(recheck.normalize(sample), 13)}
        assert got == expected, sample


# ---------------------------------------------------------------- n-gram 集合交叉验证

def test_ngram_cross_validation_sets_equal(bench: Path):
    dj_hashes = set(_op(bench)._index.tolist())
    rc_hashes = recheck.bench_ngram_hashes(str(bench), ngram_size=13)
    assert dj_hashes
    assert dj_hashes == rc_hashes


def test_ngram_cross_validation_detects_drift(bench: Path, monkeypatch):
    dj_hashes = set(_op(bench)._index.tolist())
    monkeypatch.setattr(recheck, "normalize", lambda text: text)
    rc_hashes = recheck.bench_ngram_hashes(str(bench), ngram_size=13)
    assert dj_hashes != rc_hashes


# ---------------------------------------------------------------- 命中语义

def test_hits_detects_contaminated_row(bench: Path):
    assert recheck.contamination_hits(_rows(), str(bench)) == ["dirty"]


def test_hits_ignores_cross_document_boundary(tmp_path: Path):
    bench = tmp_path / "b.jsonl"
    bench.write_text(
        json.dumps({"text": "ABCDEFGHIJKLM"}, ensure_ascii=False) + "\n"
        + json.dumps({"text": "NOPQRSTUVWXYZ"}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    rows = [
        {"id": "in-doc", "messages": [{"role": "user", "content": "ABCDEFGHIJKLM"}]},
        {"id": "cross", "messages": [{"role": "user", "content": "GHIJKLMNOPQRS"}]},
    ]
    assert recheck.contamination_hits(rows, str(bench)) == ["in-doc"]


def test_hits_empty_rows_and_empty_bench(tmp_path: Path):
    bench = tmp_path / "empty.jsonl"
    bench.write_text("", encoding="utf-8")
    assert recheck.contamination_hits([], str(bench)) == []
    rows = [{"id": "x", "messages": [{"role": "user", "content": "hello world"}]}]
    assert recheck.contamination_hits(rows, str(bench)) == []


def test_hits_missing_bench_raises(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        recheck.contamination_hits([], str(tmp_path / "nope.jsonl"))


# ---------------------------------------------------------------- 后缀数组 / 投影 / 签名

def test_suffix_array_matches_naive():
    text = "banana bandana banana"
    assert recheck.suffix_array(text) == sorted(range(len(text)), key=lambda i: text[i:])
    assert recheck.suffix_array("") == []


def test_projection_matches_dj():
    rows = [
        {"id": "a", "messages": [{"role": "system", "content": "s"},
                                 {"role": "user", "content": "line1\nline2 \\ x"}]},
        {"id": "b", "messages": [{"role": "tool", "content": "t"}]},
    ]
    for row in rows:
        assert recheck.project_text(row) == dj.project_text(row)


def test_signature_matches_design_4_5():
    sig = inspect.signature(recheck.contamination_hits)
    assert list(sig.parameters) == ["rows", "bench_path", "ngram_size"]
    assert sig.parameters["ngram_size"].default == 13
    assert sig.parameters["ngram_size"].kind is inspect.Parameter.KEYWORD_ONLY
    assert list(inspect.signature(recheck.assert_recheck_independence).parameters) == []
