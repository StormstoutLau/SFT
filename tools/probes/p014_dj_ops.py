#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ①：Data-Juicer 官方 op.run() 可用性 + reject 归因取证路径。

为什么留这份脚本（E1 可重放）：RESEARCH 的 DJ 结论全部来自本脚本的读数，
tmp/ 下的临时探针不入库，故把**决定设计形态的最小可重放集**固化在此。

运行（需数据层 venv，见 spec/data-layer/IMPLEMENTATION.md §环境）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_dj_ops.py

两处 shim 的理由（DESIGN §11.4 适配层边界）：
  1. LazyLoader._install_package 置为抛错 —— 运行期静默装包破坏可复现性
     （实测：mapper 跑完后自动安装 torch 120.9MiB）。
  2. base_op.free_models 置空 —— 该函数唯一作用是释放模型并调 torch.cuda.empty_cache()；
     本层算子全无模型，不置空则每个 op.run() 结尾强制依赖 torch。
num_proc=1 —— 探针取单进程以保证读数确定；**不是**平台铁律：probe_num_proc 实测
带 __main__ 守卫的独立脚本在 Windows 上 num_proc=2 可跑（RESULT OK n=2）。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from data_juicer.utils import lazy_loader as ll


def _no_install(cls, package_spec, pip_args=None):
    raise ImportError(f"auto-install disabled; missing dependency: {package_spec}")


ll.LazyLoader._install_package = classmethod(_no_install)

import data_juicer.ops.base_op as base_op  # noqa: E402

base_op.free_models = lambda *a, **k: None

from datasets import Dataset  # noqa: E402

from data_juicer.utils.constant import Fields  # noqa: E402

NP = dict(num_proc=1)
BASE = "gradient descent minimizes the loss by iteratively updating weights"
BENCH_SENT = "the quick brown fox jumps over the lazy dog and keeps running"

# 对抗性 fixture：每条对应一种预期失败（场景选择理由见 RESEARCH §2.2）
SAMPLES = [
    {"id": "s1", "text": BASE},                                        # 应全程保留
    {"id": "s2", "text": "hi"},                                        # 过短 → 长度过滤删
    {"id": "s3", "text": BASE},                                        # 精确重复 → 去重删
    {"id": "s4", "text": f"some prefix {BENCH_SENT} some suffix"},      # 含评测集原句 → 去污染删
    {"id": "s5", "text": BASE.replace("weights", "weight")},           # 近似重复 → MinHash 删
    {"id": "s6", "text": "  alpha\t beta   gamma  "},                  # 空白脏 → mapper 改写
]

RESULTS: dict = {}
FAILURES: list = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not cond:
        FAILURES.append(name)


def ids(ds) -> list:
    return [r["id"] for r in ds]


def mk() -> Dataset:
    return Dataset.from_list([dict(s) for s in SAMPLES])


def probe_mapper() -> None:
    from data_juicer.ops.mapper import WhitespaceNormalizationMapper

    op = WhitespaceNormalizationMapper(**NP)
    out = op.run(mk())
    before = {s["id"]: s["text"] for s in SAMPLES}
    changed = {r["id"]: r["text"] for r in out if r["text"] != before[r["id"]]}
    RESULTS["mapper"] = {"n": len(out), "changed": changed}
    check("mapper 行数守恒", len(out) == len(SAMPLES), f"n={len(out)}")
    check("mapper 改写 s6", "s6" in changed, repr(changed.get("s6")))
    check("mapper 不改写 s1", "s1" not in changed)


def probe_filter(tag: str, make_op) -> None:
    op = make_op()
    stats_ds = op.run(mk(), reduce=False)      # 官方：只算 stats，不删行
    kept = op.run(mk(), reduce=True)           # 官方：按 stats 过滤
    stats = {r["id"]: r[Fields.stats] for r in stats_ds}
    kept_ids, all_ids = ids(kept), ids(stats_ds)
    rejected = [i for i in all_ids if i not in kept_ids]
    RESULTS[tag] = {"kept": kept_ids, "rejected": rejected,
                    "rejected_stats": {i: stats[i] for i in rejected}}
    check(f"{tag} 有 reject 且带 stats 证据", bool(rejected) and all(stats.get(i) for i in rejected),
          json.dumps(RESULTS[tag]["rejected_stats"], ensure_ascii=False))
    return rejected


def probe_dedup_exact() -> None:
    from data_juicer.ops.deduplicator import DocumentDeduplicator

    op = DocumentDeduplicator(lowercase=True, ignore_non_character=True, **NP)
    hashed = op.run(mk(), reduce=False)        # 官方：全量行带 __dj__hash
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))   # 官方 process：返回 (ds, dup_pairs)
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    hash_of = {r["id"]: r["__dj__hash"] for r in hashed}
    kept_by_hash = {}
    for i in kept_ids:
        kept_by_hash.setdefault(hash_of[i], i)
    attribution = {i: kept_by_hash.get(hash_of[i]) for i in dropped}
    RESULTS["dedup_exact"] = {"kept": kept_ids, "dropped": dropped, "attribution": attribution,
                              "dup_pairs_keys": len(dup_pairs)}
    check("exact 去重删掉重复行", set(dropped) == {"s3"}, f"dropped={dropped}")
    check("exact 归因指向保留行", attribution.get("s3") == "s1", json.dumps(attribution))
    check("exact 输出保留 __dj__hash 列", "__dj__hash" in kept.column_names)


def probe_dedup_exact_cluster() -> None:
    """3 条完全相同 + 1 条不同：dup_pairs 能否覆盖**全部**重复成员。

    设计后果：若 dup_pairs 只给部分成员，则 reject-log 的归因不能只靠 dup_pairs，
    必须用 __dj__hash 等值自建映射（否则漏记被删样本）。
    """
    from data_juicer.ops.deduplicator import DocumentDeduplicator

    op = DocumentDeduplicator(lowercase=True, ignore_non_character=True, **NP)
    ds = Dataset.from_list([
        {"id": "c1", "text": BASE},
        {"id": "c2", "text": BASE},
        {"id": "c3", "text": BASE},
        {"id": "c4", "text": BASE + " plus an extra clause"},
    ])
    hashed = op.run(ds, reduce=False)
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    members = [[m["id"] for m in v] for v in dup_pairs.values()]
    covered = {i for grp in members for i in grp}
    hash_of = {r["id"]: r["__dj__hash"] for r in hashed}
    kept_by_hash: dict = {}
    for i in kept_ids:
        kept_by_hash.setdefault(hash_of[i], i)
    attribution = {i: kept_by_hash.get(hash_of[i]) for i in dropped}
    RESULTS["dedup_exact_cluster"] = {"kept": kept_ids, "dropped": dropped,
                                      "dup_pairs_members": members,
                                      "dup_pairs_covered": sorted(covered & set(dropped)),
                                      "attribution": attribution}
    check("3 重复：删 2 留 2", len(dropped) == 2 and len(kept_ids) == 2, f"dropped={dropped}")
    check("hash 归因覆盖全部 dropped", all(attribution.values()), json.dumps(attribution))
    check("dup_pairs 未覆盖全部 dropped（⇒ 归因不能只靠 dup_pairs）",
          set(dropped) - covered != set(),
          f"dup_pairs 成员={members}，漏记={sorted(set(dropped) - covered)}")


def probe_dedup_minhash() -> None:
    from data_juicer.ops.deduplicator import DocumentMinhashDeduplicator

    op = DocumentMinhashDeduplicator(tokenization="character", window_size=5, num_permutations=64,
                                     jaccard_threshold=0.5, num_bands=8, num_rows_per_band=8, **NP)
    hashed = op.run(mk(), reduce=False)
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    clusters = [[m["id"] for m in v] for v in dup_pairs.values()]
    RESULTS["dedup_minhash"] = {"kept": kept_ids, "dropped": dropped, "clusters": clusters}
    check("minhash 删掉近似行", "s5" in dropped, f"dropped={dropped}")
    check("minhash 簇覆盖全部 dropped", set(dropped) <= {i for c in clusters for i in c},
          json.dumps(clusters))
    check("minhash 输出已移除签名列", "__dj__minhash" not in kept.column_names,
          str(kept.column_names))


def probe_strip_internal() -> None:
    from data_juicer.ops.filter import TextLengthFilter

    op = TextLengthFilter(min_len=1, **NP)
    out = op.run(mk(), reduce=True)
    internal = [c for c in out.column_names if c.startswith("__dj__")]
    clean = out.remove_columns(internal)
    RESULTS["strip"] = {"internal": internal, "clean_cols": clean.column_names}
    check("DJ 内部列可剔除", internal and all(c not in clean.column_names for c in internal),
          str(internal))


def probe_dedup_minhash_cluster() -> None:
    """5 条近似重复 + 1 条无关：dup_pairs 的簇能否覆盖**全部**被删样本。

    3 成员簇（probe_dedup_minhash）已全覆盖；本探针把簇放大到 5 成员，
    免得把「小簇全覆盖」外推成「任意簇全覆盖」。
    """
    from data_juicer.ops.deduplicator import DocumentMinhashDeduplicator

    op = DocumentMinhashDeduplicator(tokenization="character", window_size=5, num_permutations=64,
                                     jaccard_threshold=0.5, num_bands=8, num_rows_per_band=8, **NP)
    ds = Dataset.from_list([
        {"id": "m1", "text": BASE},
        {"id": "m2", "text": BASE.replace("weights", "weight")},
        {"id": "m3", "text": BASE.replace("loss", "cost")},
        {"id": "m4", "text": BASE.replace("iteratively", "repeatedly")},
        {"id": "m5", "text": BASE.replace("gradient", "gradients")},
        {"id": "m6", "text": "a completely unrelated sentence about manifolds and topology"},
    ])
    hashed = op.run(ds, reduce=False)
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    clusters = [[m["id"] for m in v] for v in dup_pairs.values()]
    covered = {i for c in clusters for i in c}
    RESULTS["dedup_minhash_cluster"] = {"kept": kept_ids, "dropped": dropped,
                                        "clusters": clusters,
                                        "max_cluster": max((len(c) for c in clusters), default=0),
                                        "uncovered": sorted(set(dropped) - covered)}
    check("minhash 5 成员簇确实形成（≥3 成员）",
          max((len(c) for c in clusters), default=0) >= 3, json.dumps(clusters))
    check("minhash 大簇：dropped 全部落在 dup_pairs 簇内",
          set(dropped) <= covered, f"漏记={sorted(set(dropped) - covered)}")


CHILD_NO_RAY = r'''
import sys


class _Block:
    def find_spec(self, name, path=None, target=None):
        if name == "ray" or name.startswith("ray."):
            raise ImportError("ray blocked by p014 probe")
        return None


sys.meta_path.insert(0, _Block())

from data_juicer.utils import lazy_loader as ll


def _no_install(cls, spec, pip_args=None):
    raise ImportError("auto-install disabled; missing dependency: %s" % spec)


ll.LazyLoader._install_package = classmethod(_no_install)

try:
    from data_juicer.ops.mapper import WhitespaceNormalizationMapper
    WhitespaceNormalizationMapper(num_proc=1)
    print("RESULT INSTANTIATED")
except Exception as e:
    print("RESULT BLOCKED %s %s" % (type(e).__name__, str(e)[:160]))
'''

CHILD_NO_FREEMODELS_SHIM = r'''
import sys

from data_juicer.utils import lazy_loader as ll


def _no_install(cls, spec, pip_args=None):
    raise ImportError("auto-install disabled; missing dependency: %s" % spec)


ll.LazyLoader._install_package = classmethod(_no_install)

import data_juicer.ops.base_op as base_op  # noqa: E402  —— 故意不置空 free_models

from datasets import Dataset  # noqa: E402
from data_juicer.ops.mapper import WhitespaceNormalizationMapper  # noqa: E402

op = WhitespaceNormalizationMapper(num_proc=1)
ds = Dataset.from_list([{"id": "a", "text": "  x  y  "}])
try:
    op.run(ds)
    print("RESULT RAN torch_loaded=%s" % ("torch" in sys.modules))
except Exception as e:
    print("RESULT BLOCKED %s %s" % (type(e).__name__, str(e)[:200]))
'''


def _run_child(code: str) -> str:
    import subprocess

    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    lines = [ln for ln in (r.stdout or "").splitlines() if ln.startswith("RESULT")]
    return lines[-1] if lines else "RESULT NONE exit=%d tail=%r" % (r.returncode, (r.stderr or "")[-200:])


def probe_env_boundaries() -> None:
    """两个**子进程**负例：把「ray 硬依赖」「free_models→torch」从会话观察变成可重放读数。

    子进程隔离是必须的：主进程已 import ray，且 free_models 已被置空，
    在主进程里做这两个负例都不成立。
    """
    no_ray = _run_child(CHILD_NO_RAY)
    RESULTS["env_no_ray"] = no_ray
    check("无 ray 时算子不可用（硬依赖）", "BLOCKED" in no_ray and "ray" in no_ray.lower(), no_ray)

    no_shim = _run_child(CHILD_NO_FREEMODELS_SHIM)
    RESULTS["env_no_free_models_shim"] = no_shim
    check("不置空 free_models 则 op.run 触 torch（故 shim 必要）",
          "BLOCKED" in no_shim and "torch" in no_shim.lower(), no_shim)


SEQ_SAMPLES = [
    {"id": "t1", "text": "hi"},                                        # 过短
    {"id": "t2", "text": f"prefix {BENCH_SENT} suffix"},                # 污染
    {"id": "t3", "text": f"prefix {BENCH_SENT} suffix"},                # 污染 + 与 t2 重复
    {"id": "t4", "text": BASE + " extra clause one"},                   # 保留
    {"id": "t5", "text": BASE + " extra clause one"},                   # 与 t4 精确重复
    {"id": "t6", "text": "an unrelated sentence about manifolds and topology"},
]


def probe_sequential_stages(bench: str) -> None:
    """多拒因合并模型实测：长度 → 污染 → 精确去重 顺序执行。

    验证三条：
      (a) 各阶段 dropped 互不相交（顺序执行下前序已删样本不进后序）；
      (b) 每条被删样本恰有一个阶段 + 一份证据（stats 或 hash 归因）；
      (c) 合并日志 = 各阶段 dropped 并集，无漏记、无重复归因。
    t2/t3 同时「污染」且「互相重复」：污染阶段先删光两者 ⇒ 去重阶段看不到它们，
    即多拒因样本被**首个命中阶段**单点归因，而非多阶段重复归因。
    """
    from data_juicer.ops.deduplicator import DocumentDeduplicator
    from data_juicer.ops.filter import BenchmarkContaminationFilter, TextLengthFilter

    ds = Dataset.from_list([dict(s) for s in SEQ_SAMPLES])
    log: list = []
    dropped_by_stage: dict = {}

    op = TextLengthFilter(min_len=10, **NP)
    stats_ds = op.run(ds, reduce=False)
    kept = op.run(ds, reduce=True)
    stats = {r["id"]: r[Fields.stats] for r in stats_ds}
    dropped = [i for i in ids(stats_ds) if i not in ids(kept)]
    dropped_by_stage["length"] = dropped
    for i in dropped:
        log.append({"id": i, "stage": "length", "evidence": stats[i]})
    ds = kept

    op = BenchmarkContaminationFilter(benchmark_path=bench, ngram_size=13,
                                      tokenization="char", threshold=0.0, **NP)
    stats_ds = op.run(ds, reduce=False)
    kept = op.run(ds, reduce=True)
    stats = {r["id"]: r[Fields.stats] for r in stats_ds}
    dropped = [i for i in ids(stats_ds) if i not in ids(kept)]
    dropped_by_stage["contamination"] = dropped
    for i in dropped:
        log.append({"id": i, "stage": "contamination", "evidence": stats[i]})
    ds = kept

    op = DocumentDeduplicator(lowercase=True, ignore_non_character=True, **NP)
    hashed = op.run(ds, reduce=False)
    kept, _pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    hash_of = {r["id"]: r["__dj__hash"] for r in hashed}
    kept_by_hash: dict = {}
    for i in kept_ids:
        kept_by_hash.setdefault(hash_of[i], i)
    dropped_by_stage["exact_dedup"] = dropped
    for i in dropped:
        log.append({"id": i, "stage": "exact_dedup",
                    "evidence": {"__dj__hash": hash_of[i], "kept_id": kept_by_hash.get(hash_of[i])}})
    ds = kept

    all_dropped = [i for st in dropped_by_stage.values() for i in st]
    log_ids = [e["id"] for e in log]
    RESULTS["sequential"] = {"dropped_by_stage": dropped_by_stage, "log": log, "survivors": ids(ds)}
    check("顺序阶段：dropped 集合两两不相交",
          sum(len(v) for v in dropped_by_stage.values()) == len(set(all_dropped)),
          json.dumps(dropped_by_stage, ensure_ascii=False))
    check("合并日志每条被删样本恰一条记录",
          sorted(log_ids) == sorted(all_dropped) and len(log_ids) == len(set(log_ids)),
          f"log_ids={log_ids}")
    check("每条记录都带证据", all(e["evidence"] for e in log),
          json.dumps(log, ensure_ascii=False, default=str))
    check("多拒因样本止于首个命中阶段（t2/t3 归污染，t5 归去重）",
          dropped_by_stage["length"] == ["t1"] and dropped_by_stage["contamination"] == ["t2", "t3"]
          and dropped_by_stage["exact_dedup"] == ["t5"],
          json.dumps(dropped_by_stage, ensure_ascii=False))


def probe_dedup_minhash_cluster12() -> None:
    """12 条近似重复 + 1 条无关：把「簇归因全覆盖」的实测边界从 5 成员推到 12。

    设计后果：若大簇仍全覆盖，MinHash 簇归因在 fixture 量级可用；
    更大簇未测 ⇒ DESIGN 仍须带「dropped 全覆盖」断言并 fail-closed。
    """
    from data_juicer.ops.deduplicator import DocumentMinhashDeduplicator

    op = DocumentMinhashDeduplicator(tokenization="character", window_size=5, num_permutations=64,
                                     jaccard_threshold=0.5, num_bands=8, num_rows_per_band=8, **NP)
    variants = [
        BASE,
        BASE.replace("weights", "weight"),
        BASE.replace("loss", "cost"),
        BASE.replace("iteratively", "repeatedly"),
        BASE.replace("gradient", "gradients"),
        BASE.replace("minimizes", "reduces"),
        BASE.replace("updating", "adjusting"),
        BASE.replace("descent", "decent"),
        BASE.replace("the loss", "a loss"),
        BASE.replace("by iteratively", "by"),
        BASE + " today",
        BASE + " again",
    ]
    ds = Dataset.from_list([{"id": f"b{i + 1}", "text": t} for i, t in enumerate(variants)]
                           + [{"id": "b13", "text": "a completely unrelated sentence about manifolds and topology"}])
    hashed = op.run(ds, reduce=False)
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    clusters = [[m["id"] for m in v] for v in dup_pairs.values()]
    covered = {i for c in clusters for i in c}
    RESULTS["dedup_minhash_cluster12"] = {"kept": kept_ids, "dropped": dropped, "clusters": clusters,
                                          "max_cluster": max((len(c) for c in clusters), default=0),
                                          "uncovered": sorted(set(dropped) - covered)}
    check("12 成员簇确实形成（≥8 成员）",
          max((len(c) for c in clusters), default=0) >= 8, json.dumps(clusters))
    check("12 成员簇：dropped 全部落在 dup_pairs 簇内",
          set(dropped) <= covered, f"漏记={sorted(set(dropped) - covered)}")


DESIGN_SAMPLES = [
    {"id": "x1", "text": "hi"},                                          # 仅过短
    {"id": "x2", "text": f"p {BENCH_SENT} s"},                           # 污染 + 与 x3 精确重复
    {"id": "x3", "text": f"p {BENCH_SENT} s"},                           # 污染 + 与 x2 精确重复
    {"id": "x4", "text": "short"},                                       # 过短 + 与 x5 精确重复
    {"id": "x5", "text": "short"},                                       # 过短 + 与 x4 精确重复
    {"id": "x6", "text": BASE + " tail"},                                # 干净 + 与 x7 精确重复
    {"id": "x7", "text": BASE + " tail"},                                # 干净 + 与 x6 精确重复
    {"id": "x8", "text": f"another {BENCH_SENT} sample"},                # 仅污染
    {"id": "x9", "text": "a completely unrelated sentence about manifolds and topology"},
    {"id": "x10", "text": BASE.replace("weights", "weight") + " extra"},  # 近似重复候选
]


def _dedup_stage(ds, kind: str):
    """跑一次去重阶段，返回 (kept, dropped, evidence_map, extra)。"""
    from data_juicer.ops.deduplicator import DocumentDeduplicator, DocumentMinhashDeduplicator

    if kind == "exact":
        op = DocumentDeduplicator(lowercase=True, ignore_non_character=True, **NP)
    else:
        op = DocumentMinhashDeduplicator(tokenization="character", window_size=5,
                                         num_permutations=64, jaccard_threshold=0.5,
                                         num_bands=8, num_rows_per_band=8, **NP)
    hashed = op.run(ds, reduce=False)
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    ev: dict = {}
    extra: dict = {}
    if kind == "exact":
        hash_of = {r["id"]: r["__dj__hash"] for r in hashed}
        kept_by_hash: dict = {}
        for i in kept_ids:
            kept_by_hash.setdefault(hash_of[i], i)
        for i in dropped:
            ev[i] = {"__dj__hash": hash_of[i], "kept_id": kept_by_hash.get(hash_of[i])}
    else:
        clusters = [[m["id"] for m in v] for v in dup_pairs.values()]
        covered = {i for c in clusters for i in c}
        for i in dropped:
            cl = next((c for c in clusters if i in c), [])
            ev[i] = {"cluster": cl, "cluster_size": len(cl),
                     "kept_id": next((m for m in cl if m in kept_ids), None)}
        extra = {"clusters": clusters, "uncovered": sorted(set(dropped) - covered)}
    return kept, dropped, ev, extra


def _run_order(bench: str, kind: str, order: tuple):
    """按给定阶段顺序跑一遍，返回 (dropped_by_stage, log, survivors, texts, extra)。"""
    from data_juicer.ops.filter import BenchmarkContaminationFilter, TextLengthFilter

    ds = Dataset.from_list([dict(s) for s in DESIGN_SAMPLES])
    dropped_by_stage: dict = {}
    log: list = []
    extra: dict = {}
    for stage in order:
        if stage == "dedup":
            kept, dropped, ev, extra = _dedup_stage(ds, kind)
            for i in dropped:
                log.append({"id": i, "stage": f"dedup_{kind}", "evidence": ev[i]})
        else:
            if stage == "length":
                op = TextLengthFilter(min_len=10, **NP)
            else:
                op = BenchmarkContaminationFilter(benchmark_path=bench, ngram_size=13,
                                                  tokenization="char", threshold=0.0, **NP)
            stats_ds = op.run(ds, reduce=False)
            kept = op.run(ds, reduce=True)
            stats = {r["id"]: r[Fields.stats] for r in stats_ds}
            dropped = [i for i in ids(stats_ds) if i not in ids(kept)]
            for i in dropped:
                log.append({"id": i, "stage": stage, "evidence": stats[i]})
        dropped_by_stage[stage] = dropped
        ds = kept
    return dropped_by_stage, log, ids(ds), {r["id"]: r["text"] for r in ds}, extra


def probe_order_sensitivity(bench: str) -> None:
    """顺序敏感性实测：同一份多拒因样本，探针顺序 vs 设计顺序（总纲 §6.2）。

    设计把阶段顺序定为「长度 → 去重 → 污染」，而 probe_sequential_stages 实测的是
    「长度 → 污染 → 去重」。本探针在同一份样本上跑两种顺序，读出：
      (a) 两种顺序下 dropped 是否都两两不相交、日志是否都唯一且全覆盖；
      (b) 交付集是否相同（顺序是否影响交付物）；
      (c) 归因分布如何移动（哪一阶段的拒因被前序阶段吃掉）；
      (d) 交付集是否仍 0 污染（去污染排在最后时红线是否受顺序影响）。
    """
    orders = {
        "probe_order": ("length", "contamination", "dedup"),
        "design_order": ("length", "dedup", "contamination"),
    }
    input_ids = sorted(s["id"] for s in DESIGN_SAMPLES)
    out: dict = {}
    for kind in ("exact", "minhash"):
        for name, order in orders.items():
            tag = f"{kind}/{name}"
            dropped_by_stage, log, survivors, texts, extra = _run_order(bench, kind, order)
            all_dropped = [i for v in dropped_by_stage.values() for i in v]
            log_ids = [e["id"] for e in log]
            contaminated = sorted(i for i, t in texts.items() if BENCH_SENT in t)
            out[tag] = {"dropped_by_stage": dropped_by_stage, "survivors": survivors,
                        "log": log, "contaminated_survivors": contaminated, "extra": extra}
            check(f"{tag} dropped 两两不相交",
                  sum(len(v) for v in dropped_by_stage.values()) == len(set(all_dropped)),
                  json.dumps(dropped_by_stage, ensure_ascii=False))
            check(f"{tag} 日志唯一且覆盖全部 dropped",
                  sorted(log_ids) == sorted(all_dropped) and len(log_ids) == len(set(log_ids)),
                  f"log={log_ids}")
            check(f"{tag} 每条记录带证据", all(e["evidence"] for e in log))
            check(f"{tag} 覆盖率：输入−幸存 == dropped 全集",
                  sorted(set(input_ids) - set(survivors)) == sorted(all_dropped),
                  f"survivors={survivors}")
            check(f"{tag} 交付集 0 污染", not contaminated, json.dumps(contaminated))
    RESULTS["order_sensitivity"] = out

    e_probe = out["exact/probe_order"]["dropped_by_stage"]
    e_design = out["exact/design_order"]["dropped_by_stage"]
    RESULTS["order_shift_exact"] = {
        "probe_order": e_probe,
        "design_order": e_design,
        "contamination_lost_to_dedup": sorted(set(e_probe["contamination"]) - set(e_design["contamination"])),
        "dedup_gained": sorted(set(e_design["dedup"]) - set(e_probe["dedup"])),
        "survivors_equal": out["exact/probe_order"]["survivors"] == out["exact/design_order"]["survivors"],
    }
    print("  [READ] order_shift_exact " + json.dumps(RESULTS["order_shift_exact"], ensure_ascii=False),
          flush=True)
    check("★ 精确去重：两种顺序的交付集相同",
          RESULTS["order_shift_exact"]["survivors_equal"],
          f"probe={out['exact/probe_order']['survivors']} design={out['exact/design_order']['survivors']}")
    check("★ 精确去重：归因分布随顺序移动（污染计数 design < probe）",
          len(e_design["contamination"]) < len(e_probe["contamination"]),
          json.dumps(RESULTS["order_shift_exact"], ensure_ascii=False))
    m_probe = out["minhash/probe_order"]
    m_design = out["minhash/design_order"]
    RESULTS["order_shift_minhash"] = {
        "probe_survivors": m_probe["survivors"], "design_survivors": m_design["survivors"],
        "survivors_equal": m_probe["survivors"] == m_design["survivors"],
        "probe_uncovered": m_probe["extra"].get("uncovered"),
        "design_uncovered": m_design["extra"].get("uncovered"),
    }
    print("  [READ] order_shift_minhash " + json.dumps(RESULTS["order_shift_minhash"], ensure_ascii=False),
          flush=True)


def probe_dedup_minhash_cluster24() -> None:
    """24 条近似重复 + 1 条无关：把「簇归因全覆盖」的实测边界从 12 推到 24。

    U-6 的判据是「>11 成员簇的 dup_pairs 仍覆盖全部 dropped」。本探针直接取 24 成员读数；
    若出现漏记，则 DESIGN 的 I-1 覆盖率断言必须独立兜底（不能依赖 dup_pairs）。
    """
    from data_juicer.ops.deduplicator import DocumentMinhashDeduplicator

    op = DocumentMinhashDeduplicator(tokenization="character", window_size=5, num_permutations=64,
                                     jaccard_threshold=0.5, num_bands=8, num_rows_per_band=8, **NP)
    variants = [BASE + f" tail number {i} with a few extra words" for i in range(1, 25)]
    ds = Dataset.from_list([{"id": f"n{i:02d}", "text": t} for i, t in enumerate(variants, 1)]
                           + [{"id": "n99", "text": "a completely unrelated sentence about manifolds and topology"}])
    hashed = op.run(ds, reduce=False)
    kept, dup_pairs = op.process(hashed, show_num=len(hashed))
    kept_ids = ids(kept)
    dropped = [i for i in ids(hashed) if i not in kept_ids]
    clusters = [[m["id"] for m in v] for v in dup_pairs.values()]
    covered = {i for c in clusters for i in c}
    RESULTS["dedup_minhash_cluster24"] = {"kept": kept_ids, "dropped": dropped, "clusters": clusters,
                                          "max_cluster": max((len(c) for c in clusters), default=0),
                                          "uncovered": sorted(set(dropped) - covered)}
    check("24 成员簇确实形成（≥16 成员）",
          max((len(c) for c in clusters), default=0) >= 16, json.dumps(clusters))
    check("24 成员簇：dropped 全部落在 dup_pairs 簇内",
          set(dropped) <= covered, f"漏记={sorted(set(dropped) - covered)}")


CHILD_SITE_SNAPSHOT = r'''
import os
import site
import sys


def snap():
    out = set()
    for d in site.getsitepackages() + [site.getusersitepackages()]:
        if os.path.isdir(d):
            for n in os.listdir(d):
                out.add(os.path.join(d, n))
    return out


before = snap()

from data_juicer.utils import lazy_loader as ll  # noqa: E402


def _no_install(cls, spec, pip_args=None):
    raise ImportError("auto-install disabled; missing dependency: %s" % spec)


ll.LazyLoader._install_package = classmethod(_no_install)

import data_juicer.ops.base_op as base_op  # noqa: E402

base_op.free_models = lambda *a, **k: None

from datasets import Dataset  # noqa: E402
from data_juicer.ops.mapper import WhitespaceNormalizationMapper  # noqa: E402

op = WhitespaceNormalizationMapper(num_proc=1)
op.run(Dataset.from_list([{"id": "a", "text": "  x  y  "}]))

after = snap()
added = sorted(after - before)
torch_present = [p for p in after if os.path.basename(p).lower().startswith("torch")]
print("RESULT added=%d torch_installed=%s torch_in_modules=%s added_sample=%s" % (
    len(added), bool(torch_present), "torch" in sys.modules, added[:5]))
'''

CHILD_NUM_PROC = r'''
import sys

from data_juicer.utils import lazy_loader as ll


def _no_install(cls, spec, pip_args=None):
    raise ImportError("auto-install disabled; missing dependency: %s" % spec)


ll.LazyLoader._install_package = classmethod(_no_install)

import data_juicer.ops.base_op as base_op  # noqa: E402

base_op.free_models = lambda *a, **k: None

from datasets import Dataset  # noqa: E402
from data_juicer.ops.mapper import WhitespaceNormalizationMapper  # noqa: E402


def run():
    op = WhitespaceNormalizationMapper(num_proc=2)
    ds = Dataset.from_list([{"id": "a", "text": "  x  y  "}, {"id": "b", "text": "  p  q  "}])
    out = op.run(ds)
    print("RESULT OK n=%d cols=%s" % (len(out), out.column_names), flush=True)


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        print("RESULT FAIL %s %s" % (type(e).__name__, str(e)[:200]), flush=True)
'''


def probe_install_side_effects() -> None:
    """site-packages 前后快照差：证明「关自动安装后不再装包」不只靠 sys.modules。

    sys.modules 断言有盲区：若 LazyLoader 以**子进程 pip** 安装，主进程永远看不到
    torch 进入 sys.modules。故本探针直接比对 site-packages 目录项集合。
    """
    res = _run_child(CHILD_SITE_SNAPSHOT)
    RESULTS["env_site_snapshot"] = res
    check("关自动安装后跑算子：site-packages 无新增、无 torch",
          "added=0" in res and "torch_installed=False" in res, res)


def probe_num_proc() -> None:
    """num_proc=2 实测：带 __main__ 守卫的独立脚本能否在 Windows 上跑多进程。

    原先「Windows 必须 num_proc=1」的理由是「无守卫时重跑主模块挂死」——但本仓探针
    自带守卫，故该约束不能当平台铁律。本探针取读数，结论写入 RESEARCH。
    """
    import subprocess

    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "np_child.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(CHILD_NUM_PROC)
        try:
            r = subprocess.run([sys.executable, path], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300)
            lines = [ln for ln in (r.stdout or "").splitlines() if ln.startswith("RESULT")]
            res = lines[-1] if lines else "RESULT NONE exit=%d tail=%r" % (r.returncode, (r.stderr or "")[-300:])
        except subprocess.TimeoutExpired:
            res = "RESULT TIMEOUT after 300s"
    RESULTS["num_proc_2"] = res
    check("num_proc=2 子进程给出确定结论（非静默挂死）", res.startswith("RESULT") and "NONE" not in res, res)


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        bench = os.path.join(td, "bench.jsonl")
        with open(bench, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"text": BENCH_SENT}) + "\n")

        import ray
        print("ray:", ray.__version__, flush=True)

        print("\n== mapper ==", flush=True)
        probe_mapper()

        print("\n== filter: text_length ==", flush=True)
        from data_juicer.ops.filter import TextLengthFilter
        probe_filter("filter_len", lambda: TextLengthFilter(min_len=10, **NP))

        print("\n== filter: contamination ==", flush=True)
        from data_juicer.ops.filter import BenchmarkContaminationFilter
        probe_filter("filter_contam", lambda: BenchmarkContaminationFilter(
            benchmark_path=bench, ngram_size=13, tokenization="char", threshold=0.0, **NP))

        print("\n== dedup: exact ==", flush=True)
        probe_dedup_exact()

        print("\n== dedup: exact 三重复簇 ==", flush=True)
        probe_dedup_exact_cluster()

        print("\n== dedup: minhash ==", flush=True)
        probe_dedup_minhash()

        print("\n== dedup: minhash 五成员簇 ==", flush=True)
        probe_dedup_minhash_cluster()

        print("\n== dedup: minhash 十二成员簇 ==", flush=True)
        probe_dedup_minhash_cluster12()

        print("\n== 内部列剔除 ==", flush=True)
        probe_strip_internal()

        print("\n== 多拒因顺序合并 ==", flush=True)
        probe_sequential_stages(bench)

        print("\n== 顺序敏感性（探针顺序 vs 设计顺序）==", flush=True)
        probe_order_sensitivity(bench)

        print("\n== dedup: minhash 二十四成员簇 ==", flush=True)
        probe_dedup_minhash_cluster24()

    print("\n== 环境边界（子进程负例）==", flush=True)
    probe_env_boundaries()

    print("\n== 安装副作用（site-packages 快照差）==", flush=True)
    probe_install_side_effects()

    print("\n== num_proc=2 可行性 ==", flush=True)
    probe_num_proc()

    print("\ntorch in sys.modules:", "torch" in sys.modules, flush=True)
    check("全程未加载 torch", "torch" not in sys.modules)
    print("\nREADINGS " + json.dumps(RESULTS, ensure_ascii=False, default=str), flush=True)
    if FAILURES:
        print("FAILURES: " + ", ".join(FAILURES), flush=True)
        return 1
    print("ALL PROBES PASS", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
