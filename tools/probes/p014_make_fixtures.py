#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 Step 9 步骤 8：自造合成 fixture 生成器（E1 可重放）。

为什么留这份脚本：IMPLEMENTATION §10 步骤 8 要求 fixture「带来源标注 + 含故意违规样本」，
手写 JSONL 容易算错 sha256 或漏契约字段；本脚本把构造规则钉死，fixture 可随时重算。

运行（数据层 venv）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_make_fixtures.py

只写 `pipeline/data/fixtures/` 下 5 个文件（覆盖写，重跑幂等）；不触碰 sympy_golden.jsonl。
"""
from __future__ import annotations

import hashlib
import itertools
import json
import string
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FIXTURES = Path(__file__).resolve().parents[2] / "pipeline" / "data" / "fixtures"

BASE = "gradient descent minimizes the loss by iteratively updating weights"
OTHER = "a completely unrelated sentence about manifolds and topology"
BENCH_SENT = "the quick brown fox jumps over the lazy dog and keeps running"

# 契约合法记录的投影长度下界 = "user: " + "" + "\n" + "assistant: " + "" = 18 > DJ 默认 min_len=10
# ⇒ 默认配置下 clean 阶段不可触发；集成用例 A/B/C 显式取 MIN_LEN 才能构造「过短」样本。
MIN_LEN = 40

SOURCE = "synthetic-p014"
URL = "https://example.invalid/synthetic-p014"
FETCHED_AT = "2026-12-12"


def projection_len(user: str, assistant: str) -> int:
    return len(f"user: {user}\nassistant: {assistant}")


def record(rid: str, user: str, assistant: str, *, source: str = SOURCE,
           task: str = "general", difficulty: str = "easy",
           verifier: dict | None = None, split: str = "train") -> dict:
    return {
        "id": rid,
        "messages": [{"role": "user", "content": user},
                     {"role": "assistant", "content": assistant}],
        "tools": [],
        "source": {"name": source, "url": URL, "license": "CC0-1.0",
                   "fetched_at": FETCHED_AT},
        "task": task,
        "difficulty": difficulty,
        "verifier": verifier,
        "license": "CC0-1.0",
        "split": split,
        "hash": hashlib.sha256(assistant.encode("utf-8")).hexdigest(),
    }


def raw_rows() -> list[dict]:
    """用例 A / B / C 的主 fixture：多拒因组合 + 边界长度 + MinHash 近重复对。"""
    short_contam = "quick brown fox"                       # 过短 + 含 bench 13-gram + 与 a2 精确重复
    long_contam = f"prefix {BENCH_SENT} suffix"            # 污染 + 与 b2 精确重复
    diluted = ("unique filler text about quantum error correction and surface codes "
               "quick brown fox plus more unique filler words to dilute similarity")
    rows = [
        record("a1", "q", short_contam),
        record("a2", "q", short_contam),
        record("b1", "q", long_contam),
        record("b2", "q", long_contam),
        record("c1", "q", diluted),
        record("d1", "q", "abcdefghijklmnopqrst"),         # 投影 39 = MIN_LEN - 1 ⇒ 删
        record("d2", "q", "abcdefghijklmnopqrstu"),        # 投影 40 = MIN_LEN ⇒ 留（区间双闭）
        record("h1", "explain", BASE),
        record("i1", "explain", BASE + " in practice"),    # 与 h1 近似重复 ⇒ MinHash 簇
    ]
    assert projection_len("q", short_contam) < MIN_LEN
    assert projection_len("q", "abcdefghijklmnopqrst") == MIN_LEN - 1
    assert projection_len("q", "abcdefghijklmnopqrstu") == MIN_LEN
    return rows


def cluster_rows() -> list[dict]:
    """用例 D：24 成员簇（内联）+ 40 成员簇（>32 ⇒ 外溢）+ 1 条无关样本。

    尾词必须纯字母：精确去重的 `ignore_non_character=True` 会抹掉数字，数字尾词会让
    全部变体在精确阶段塌成同一个 hash，MinHash 阶段无簇可测。
    """
    tok2 = ["".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2)]
    tok3 = ["".join(triple) for triple in itertools.product(string.ascii_lowercase, repeat=3)]
    rows = [record(f"a{i + 1:02d}", "q", f"{BASE} tail word {tok2[i]} with a few extra words")
            for i in range(24)]
    rows += [record(f"b{i + 1:02d}", "q",
                    f"{OTHER} variant {tok3[i]} of the second family plus extra filler")
             for i in range(40)]
    rows.append(record("solo", "q", "single sentence with no sibling in the batch at all"))
    return rows


def verifier_rows() -> list[dict]:
    """用例 F：验证器样本（math 通过 / math parse-error 点名 token / exec 超时 / exec 通过）
    + PII 形态样本（无检测器，只验 manifest 落 `not-run`）。"""
    return [
        record("v1", "compute one third", "1/3", source="synthetic-p014-math",
               verifier={"type": "math_eq", "result": "Rational(1, 3)", "evidence": {}}),
        record("v2", "round down", "floor(3.5)", source="synthetic-p014-math",
               verifier={"type": "math_eq", "result": "3", "evidence": {}}),
        record("v3", "infinite loop", "while True:\n    pass", source="synthetic-p014-exec",
               verifier={"type": "exec", "result": "0", "evidence": {}}),
        record("v4", "print hello", "print('ok')", source="synthetic-p014-exec",
               verifier={"type": "exec", "result": "ok", "evidence": {}}),
        record("v5", "contact", "call me at 555-0100 or email jane.doe@example.invalid"),
        record("v6", "explain", BASE),
    ]


def contract_fail_lines() -> list[str]:
    """用例 E：normalize 先剔除两行，再送一条契约失败行（`task` 不在枚举内）。"""
    bad = record("c-bad", "q", BASE + " extra")
    bad["task"] = "unknown-task"
    good = [record("c-ok", "q", BASE), record("c-ok2", "q", OTHER)]
    return [
        '{"id": "broken", "messages": [',                       # 不可解析 ⇒ normalize reject
        json.dumps({"messages": [{"role": "user", "content": "no id here"}]},
                   ensure_ascii=False),                        # 缺 id ⇒ normalize reject
        json.dumps(bad, ensure_ascii=False),                   # 契约失败 ⇒ contract reject
        *[json.dumps(row, ensure_ascii=False) for row in good],
    ]


def write_jsonl(name: str, rows: list[dict]) -> Path:
    path = FIXTURES / name
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                    encoding="utf-8")
    return path


def main() -> int:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    written = [
        write_jsonl("raw.jsonl", raw_rows()),
        write_jsonl("minhash_cluster.jsonl", cluster_rows()),
        write_jsonl("verifier_samples.jsonl", verifier_rows()),
    ]
    bench = FIXTURES / "bench.jsonl"
    bench.write_text(json.dumps({"text": BENCH_SENT}, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(bench)

    lines = contract_fail_lines()
    contract_fail = FIXTURES / "contract_fail.jsonl"
    contract_fail.write_text("\n".join(lines) + "\n", encoding="utf-8")
    written.append(contract_fail)

    for path in written:
        print(f"[written] {path.relative_to(FIXTURES.parents[2])} "
              f"bytes={path.stat().st_size}")
    print(f"[reading] 契约合法记录投影长度下界 = {projection_len('', '')} "
          f"（DJ 默认 min_len=10 ⇒ 默认配置下 clean 不可触发）")
    print(f"[reading] 集成用例 A/B/C 使用 MIN_LEN={MIN_LEN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
