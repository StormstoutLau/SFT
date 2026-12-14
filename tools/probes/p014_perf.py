#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""P-014 探针 ⑨：CHECKLIST §6 性能验收的实测读数（E1 可重放）。

为什么留这份脚本：§6 明确「不设阈值，只记录实测值 + 口径」，但「记录实测值」若无可重放命令，
与「不测」不可区分。本脚本对 fixture 各跑一次 cli，读 wall time 与产物规模。

口径（写进读数，勿在文档里另行声明）：
  - wall = 进程内 `cli.main(argv)` 的 `time.perf_counter()` 差值，**不含**解释器启动与 import；
  - fixture 规模 = 输入 jsonl 的非空行数与字节数；
  - 不设阈值、不判达标（IMPLEMENTATION §8.1 已删覆盖率目标；§6 节级 DoR 同）。

运行（数据层 venv）：
    D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_perf.py [--write]
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipeline import cli  # noqa: E402
from pipeline.stages import verify_exec  # noqa: E402

FIXTURES = ROOT / "pipeline" / "data" / "fixtures"
BENCH = str(FIXTURES / "bench.jsonl")
OUT_FILE = Path(__file__).with_suffix(".readings.txt")

out: list[str] = []


def emit(line: str = "") -> None:
    out.append(line)


def fixture_scale(name: str) -> str:
    path = FIXTURES / name
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return f"{name} 行数={len(lines)} 字节={path.stat().st_size}"


def timed(argv: list[str]) -> tuple[int, float, str]:
    started = time.perf_counter()
    code = cli.main(argv)
    elapsed = time.perf_counter() - started
    return code, elapsed, f"exit={code} wall={elapsed:.3f}s"


def run_full(name: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        argv = ["--input", str(FIXTURES / name), "--bench", BENCH, "--out", tmp]
        code, elapsed, _ = timed(argv)
        delivered = [json.loads(ln) for ln in
                     (Path(tmp) / "delivered.jsonl").read_text(encoding="utf-8").splitlines()]
        rejects = [json.loads(ln) for ln in
                   (Path(tmp) / "reject-log.jsonl").read_text(encoding="utf-8").splitlines()]
        manifest = json.loads((Path(tmp) / "dataset-manifest.json").read_text(encoding="utf-8"))
        emit(f"  [{name}] {fixture_scale(name)}")
        emit(f"    全流程（8 阶段）exit={code} wall={elapsed:.3f}s "
             f"delivered={len(delivered)} rejects={len(rejects)} "
             f"manifest.records={manifest['records']}")
        by_stage: dict[str, int] = {}
        for entry in rejects:
            by_stage[entry["stage"]] = by_stage.get(entry["stage"], 0) + 1
        emit(f"    拒因分布（stage: 条数）= {by_stage}")
        timeouts = [e for e in rejects if e["reason"] == "timeout"]
        for entry in timeouts:
            emit(f"    timeout 样本 id={entry['id']} evidence={entry['evidence']}")


def run_only_dedup(name: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        argv = ["--input", str(FIXTURES / name), "--bench", BENCH, "--out", tmp,
                "--only", "dedup"]
        code, elapsed, _ = timed(argv)
        rejects = [json.loads(ln) for ln in
                   (Path(tmp) / "only-dedup.rejects.jsonl").read_text(encoding="utf-8").splitlines()]
        sizes = [e["evidence"]["cluster_size"] for e in rejects if "cluster_size" in e["evidence"]]
        overflow = [e for e in rejects if "overflow_ref" in e["evidence"]]
        emit(f"  [{name}] {fixture_scale(name)}")
        emit(f"    --only dedup exit={code} wall={elapsed:.3f}s rejects={len(rejects)} "
             f"evidence.cluster_size 最大值={max(sizes) if sizes else 'n/a'}")
        grouped: dict[str, list[dict]] = {}
        for entry in overflow:
            grouped.setdefault(entry["evidence"]["overflow_ref"], []).append(entry)
        for ref, entries in grouped.items():
            path = Path(tmp) / ref
            payload = json.loads(path.read_text(encoding="utf-8"))
            emit(f"    外溢 ref={ref} 引用条数={len(entries)} "
                 f"cluster_size={entries[0]['evidence']['cluster_size']} "
                 f"members={len(payload['members'])} 字节={path.stat().st_size}")
        max_bytes = max(len(json.dumps(e, ensure_ascii=False).encode("utf-8")) for e in rejects)
        emit(f"    单条 reject 序列化最大字节={max_bytes}（I-13 上界 65536）")


def main(argv: list[str]) -> int:
    emit("== p014_perf == exe=" + sys.executable)
    emit(f"== utc={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} ==")
    emit()
    emit("== A 配置读数（不判达标）==")
    emit(f"  verify_exec.EXEC_TIMEOUT_S = {verify_exec.EXEC_TIMEOUT_S}")
    parsed = cli._parse(["--input", "x", "--bench", "y", "--out", "z"])
    emit(f"  --attribution-timeout 默认 = {parsed.attribution_timeout}")
    emit(f"  --num-proc 默认 = {parsed.num_proc}")
    emit()
    emit("== B 端到端 wall（进程内 cli.main，不含解释器启动与 import）==")
    run_full("raw.jsonl")
    run_full("verifier_samples.jsonl")
    emit()
    emit("== C MinHash 簇归因规模（--only dedup）==")
    run_only_dedup("minhash_cluster.jsonl")
    emit()
    emit("== D 口径声明 ==")
    emit("  本探针不设阈值、不判达标；真实数据规模不在本批判据面（U-19）。")
    body = "\n".join(out)
    print(body)
    if "--write" in argv:
        OUT_FILE.write_text(body + "\n", encoding="utf-8")
        print(f"(已写 {OUT_FILE.relative_to(ROOT).as_posix()})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
