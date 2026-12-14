#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ③：Step 6 异构审查（p014-implementation.review.md）点名的取证复测。

为什么留这份脚本（E1 可重放）：审查发现 1/10/15 指出 IMPLEMENTATION 档「用 E1 标签代替
可复现证据」；发现 2/3/13 指出三条派生需求缺可判判据或上界。本脚本把相关读数固化为
**一条命令可重放**的最小集：

  A 依赖版本 + Requires-Python + 索引 LATEST      （发现 1 / 14）
  B venv 全量 METADATA 许可证扫描 + 反向依赖      （发现 10 / U-17 前提）
  C 各依赖 dist-info RECORD 中的 tests 条目计数    （发现 10 / §11.5 第 7 条）
  D 去污染 canary 自检（替代私有属性 op._index）  （发现 2 / DR-1）
  E MinHash show_num=len(dataset) 覆盖与物化上界   （发现 3 / DR-4）
  F stats 复用（陈旧 text_len）vs 剥离后重算       （发现 13 / DR-3）

运行：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_impl_checks.py

两处 shim 与 p014_dj_ops.py 同法（LazyLoader._install_package 置抛错、base_op.free_models 置空），
理由见该脚本 docstring；本脚本不触发任何自动安装。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from data_juicer.utils import lazy_loader as ll


def _no_install(cls, package_spec, pip_args=None):
    raise ImportError(f"auto-install disabled; missing dependency: {package_spec}")


ll.LazyLoader._install_package = classmethod(_no_install)

import data_juicer.ops.base_op as base_op  # noqa: E402

base_op.free_models = lambda *a, **k: None

import importlib.metadata as im  # noqa: E402

from datasets import Dataset  # noqa: E402

from data_juicer.utils.constant import Fields  # noqa: E402

NP = dict(num_proc=1)
BASE = "gradient descent minimizes the loss by iteratively updating weights"
BASE2 = "the transformer encoder stacks self attention layers with residual connections"
BENCH_SENT = "the quick brown fox jumps over the lazy dog and keeps running"

RESULTS: dict = {}
FAILURES: list = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""), flush=True)
    if not cond:
        FAILURES.append(name)


def ids(ds) -> list:
    return [r["id"] for r in ds]


# ---------------------------------------------------------------- A 版本读数
PKGS = ["numpy", "pandas", "pyarrow", "pandera", "datasets", "py-data-juicer",
        "ray", "sympy", "dvc", "pytest", "regex"]
INDEX_PKGS = ["py-data-juicer", "pandera", "sympy", "datasets", "dvc"]


def probe_versions() -> None:
    print("\n== A 依赖版本 + Requires-Python ==", flush=True)
    rows = {}
    for p in PKGS:
        try:
            d = im.distribution(p)
            rows[p] = {"version": d.version,
                       "requires_python": d.metadata.get("Requires-Python")}
            print(f"  {p:16s} {d.version:10s} Requires-Python={d.metadata.get('Requires-Python')!r}",
                  flush=True)
        except im.PackageNotFoundError:
            rows[p] = {"version": None, "requires_python": None}
            print(f"  {p:16s} NOT INSTALLED", flush=True)
    RESULTS["versions"] = rows

    idx = {}
    for p in INDEX_PKGS:
        cmd = [sys.executable, "-m", "pip", "index", "versions", p]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                                  encoding="utf-8", errors="replace")
            head = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()][:2]
            idx[p] = {"rc": proc.returncode, "head": head}
            print(f"  pip index versions {p}: rc={proc.returncode} | " + " || ".join(head), flush=True)
        except Exception as exc:  # noqa: BLE001
            idx[p] = {"rc": None, "error": f"{type(exc).__name__}: {exc}"}
            print(f"  pip index versions {p}: FAILED {type(exc).__name__}: {exc}", flush=True)
    RESULTS["pip_index"] = idx
    RESULTS["versions_read_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"  读取时点(UTC) = {RESULTS['versions_read_at']}", flush=True)


# ---------------------------------------------------------------- B 许可证扫描
# 词边界 + 可选版本后缀：避免 "I-mpl-ementation" 这类子串误命中（首版规则因此误报 67 条）
STRONG = re.compile(r"(?<![A-Za-z])(AGPL|LGPL|GPL|EPL|SSPL|CDDL)(v\d+(?:\.\d+)*)?(?![A-Za-z])",
                    re.IGNORECASE)
WEAK = re.compile(r"(?<![A-Za-z])MPL(?![A-Za-z])|Mozilla Public License", re.IGNORECASE)
FULLNAME = re.compile(r"GNU (?:General|Lesser|Affero) Public License|Eclipse Public License",
                      re.IGNORECASE)


def _scan(dist) -> dict:
    md = dist.metadata
    lic = " ".join(x for x in (md.get("License-Expression"), md.get("License")) if x)
    lic_classifiers = [c for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
    blob_lic = lic
    blob_cls = " | ".join(lic_classifiers)
    strong = STRONG.search(blob_lic) or STRONG.search(blob_cls) or FULLNAME.search(blob_cls)
    weak = WEAK.search(blob_lic) or WEAK.search(blob_cls)
    return {"strong": bool(strong), "weak": bool(weak), "license": lic.strip() or "(见 classifier)",
            "license_classifiers": lic_classifiers}


def probe_licenses() -> None:
    print("\n== B 许可证扫描（venv 全量 METADATA）==", flush=True)
    dists = list(im.distributions())
    names = {}
    for d in dists:
        try:
            nm = d.metadata["Name"]
        except Exception:  # noqa: BLE001
            continue
        if nm:
            names.setdefault(nm.lower(), (nm, d))

    strong, weak = [], []
    for nm_low, (nm, d) in sorted(names.items()):
        s = _scan(d)
        row = {"name": nm, "version": d.version, "license": s["license"],
               "license_classifiers": s["license_classifiers"]}
        if s["strong"]:
            strong.append(row)
        elif s["weak"]:
            weak.append(row)
    print(f"  TOTAL_DISTS = {len(names)}", flush=True)
    print(f"  STRONG_COPYLEFT = {len(strong)}", flush=True)
    for r in strong:
        print(f"    [strong] {r['name']} {r['version']} :: {r['license'][:110]}", flush=True)
    print(f"  WEAK_COPYLEFT(MPL) = {len(weak)}", flush=True)
    for r in weak:
        print(f"    [weak]   {r['name']} {r['version']} :: {r['license'][:110]}", flush=True)

    rev = {}
    for r in strong + weak:
        target = r["name"].lower()
        dependents = []
        for nm_low, (nm, d) in sorted(names.items()):
            for req in (d.metadata.get_all("Requires-Dist") or []):
                head = req.split(";")[0].strip()
                base = re.split(r"[\s\[<>=!~(]", head, maxsplit=1)[0].strip().lower()
                if base == target:
                    marker = req.split(";", 1)[1].strip() if ";" in req else "(hard)"
                    dependents.append(f"{nm} [{marker}]")
        rev[r["name"]] = sorted(set(dependents))
        print(f"    ← {r['name']}: " + ("; ".join(rev[r["name"]]) or "(无反向依赖)"), flush=True)
    RESULTS["license"] = {"total_dists": len(names), "strong": strong, "weak": weak,
                          "reverse_deps": rev}


# ---------------------------------------------------------------- C 上游测试分发
def _record_entries(dist) -> list:
    txt = dist.read_text("RECORD") or ""
    out = []
    for line in txt.splitlines():
        if not line.strip():
            continue
        out.append(line.split(",")[0])
    return out


def probe_upstream_tests() -> None:
    print("\n== C dist-info RECORD 中的 tests 条目 ==", flush=True)
    res = {}
    for p in ["py-data-juicer", "pandera", "datasets", "sympy"]:
        try:
            d = im.distribution(p)
        except im.PackageNotFoundError:
            res[p] = {"error": "not installed"}
            continue
        entries = _record_entries(d)
        tests = [e for e in entries if "tests" in e.replace("\\", "/").split("/")]
        res[p] = {"record_entries": len(entries), "tests_entries": len(tests),
                  "sample": tests[:3]}
        print(f"  {p:16s} RECORD={len(entries):6d} tests段={len(tests):5d} sample={tests[:2]}", flush=True)
    RESULTS["upstream_tests"] = res
    check("DJ 不随 wheel 分发测试", res.get("py-data-juicer", {}).get("tests_entries", -1) == 0,
          str(res.get("py-data-juicer")))


# ---------------------------------------------------------------- D canary 自检
def probe_canary(bench_ok: str, bench_short: str) -> None:
    from data_juicer.ops.filter import BenchmarkContaminationFilter

    print("\n== D 去污染 canary 自检（DR-1 判据，替代私有属性 op._index）==", flush=True)
    out = {}
    for tag, path in (("正常 bench", bench_ok), ("全部短于 ngram_size", bench_short)):
        op = BenchmarkContaminationFilter(benchmark_path=path, ngram_size=13,
                                          tokenization="char", threshold=0.0, **NP)
        canary = {"text": BENCH_SENT, Fields.stats: {}}
        op.compute_stats_single(canary)
        ratio = canary[Fields.stats][op.contamination_ratio_key]
        hits = canary[Fields.stats][op.contamination_ngram_count_key]
        idx_size = getattr(getattr(op, "_index", None), "size", None)
        out[tag] = {"ratio": float(ratio), "hits": int(hits), "index_size_diag": idx_size,
                    "keys": [op.contamination_ngram_count_key, op.contamination_ratio_key]}
        print(f"  {tag}: canary ratio={ratio} hits={hits} | 诊断 op._index.size={idx_size}", flush=True)
    RESULTS["canary"] = out
    check("正常 bench：canary ratio > 0", out["正常 bench"]["ratio"] > 0,
          f"ratio={out['正常 bench']['ratio']}")
    check("空索引（fail-open 路径）：canary ratio == 0 ⇒ 可判",
          out["全部短于 ngram_size"]["ratio"] == 0.0,
          f"ratio={out['全部短于 ngram_size']['ratio']}")
    check("canary 判据与私有属性读数一致（诊断值，非判据）",
          (out["正常 bench"]["index_size_diag"] > 0) == (out["正常 bench"]["ratio"] > 0)
          and (out["全部短于 ngram_size"]["index_size_diag"] == 0)
          == (out["全部短于 ngram_size"]["ratio"] == 0.0))


# ---------------------------------------------------------------- E MinHash show_num
def probe_minhash_show_num() -> None:
    from data_juicer.ops.deduplicator import DocumentMinhashDeduplicator

    print("\n== E MinHash show_num 上界（DR-4）==", flush=True)
    rows = []
    for i in range(12):
        rows.append({"id": f"a{i}", "text": BASE.replace("weights", f"weight{i}")})
    for i in range(12):
        rows.append({"id": f"b{i}", "text": BASE2.replace("layers", f"layer{i}")})
    rows.append({"id": "u1", "text": "an unrelated sentence about manifolds and topology"})
    rows.append({"id": "u2", "text": "another unrelated sentence about compilers and registers"})
    ds = Dataset.from_list(rows)

    op = DocumentMinhashDeduplicator(tokenization="character", window_size=5, num_permutations=64,
                                     jaccard_threshold=0.5, num_bands=8, num_rows_per_band=8, **NP)
    hashed = op.run(ds, reduce=False)
    res = {}
    for tag, show_num in (("show_num=len(dataset)", len(hashed)), ("show_num=1", 1)):
        kept, dup_pairs = op.process(hashed, show_num=show_num)
        kept_ids = ids(kept)
        dropped = [i for i in ids(hashed) if i not in kept_ids]
        covered = {m["id"] for v in dup_pairs.values() for m in v}
        materialized = sum(len(v) for v in dup_pairs.values())
        blob = json.dumps(dup_pairs, ensure_ascii=False, default=str)
        res[tag] = {"clusters": len(dup_pairs), "rows_materialized": materialized,
                    "json_bytes": len(blob.encode("utf-8")),
                    "dropped": len(dropped), "uncovered": sorted(set(dropped) - covered)}
        print(f"  {tag}: clusters={len(dup_pairs)} 物化行={materialized} "
              f"dup_pairs JSON={len(blob.encode('utf-8'))}B dropped={len(dropped)} "
              f"漏记={res[tag]['uncovered']}", flush=True)
    RESULTS["minhash_show_num"] = res
    check("show_num=len(dataset) 覆盖全部 dropped",
          res["show_num=len(dataset)"]["uncovered"] == [],
          str(res["show_num=len(dataset)"]["uncovered"]))
    check("show_num=1 确实截断（⇒ DR-4 必要）",
          res["show_num=1"]["uncovered"] != [], str(res["show_num=1"]["uncovered"]))


# ---------------------------------------------------------------- F stats 复用
def probe_stats_reuse() -> None:
    from data_juicer.ops.filter import TextLengthFilter

    print("\n== F stats 复用 vs 剥离重算（DR-3）==", flush=True)
    op = TextLengthFilter(min_len=10, **NP)
    stale = Dataset.from_list([{"id": "x", "text": "hi", Fields.stats: {"text_len": 999}}])
    kept_stale = ids(op.run(stale, reduce=True))
    stripped = stale.remove_columns([Fields.stats])
    kept_fresh = ids(op.run(stripped, reduce=True))
    RESULTS["stats_reuse"] = {"kept_with_stale_stats": kept_stale, "kept_after_strip": kept_fresh}
    print(f"  带陈旧 text_len=999（真实 len=2）：kept={kept_stale}", flush=True)
    print(f"  剥离 __dj__stats__ 后重算：kept={kept_fresh}", flush=True)
    check("陈旧 stats 被复用（⇒ 短样本被错误保留）", kept_stale == ["x"], str(kept_stale))
    check("剥离后重算（⇒ 短样本被正确删除）", kept_fresh == [], str(kept_fresh))


def main() -> int:
    print(f"python = {sys.version.split()[0]}  exe = {sys.executable}", flush=True)
    only = set(sys.argv[1:])          # 例：python p014_impl_checks.py B C（缺省 = 全跑）
    want = lambda tag: not only or tag in only
    with tempfile.TemporaryDirectory() as td:
        bench_ok = os.path.join(td, "bench_ok.jsonl")
        with open(bench_ok, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"text": BENCH_SENT}) + "\n")
        bench_short = os.path.join(td, "bench_short.jsonl")
        with open(bench_short, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"text": "short"}) + "\n")

        if want("A"):
            probe_versions()
        if want("B"):
            probe_licenses()
        if want("C"):
            probe_upstream_tests()
        if want("D"):
            probe_canary(bench_ok, bench_short)
        if want("E"):
            probe_minhash_show_num()
        if want("F"):
            probe_stats_reuse()

    print("\ntorch in sys.modules:", "torch" in sys.modules, flush=True)
    check("全程未加载 torch", "torch" not in sys.modules)
    print("\nREADINGS " + json.dumps(RESULTS, ensure_ascii=False, default=str), flush=True)
    if FAILURES:
        print(f"\nFAILED {len(FAILURES)}: {FAILURES}", flush=True)
        return 1
    print("\nALL CHECKS PASS", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
