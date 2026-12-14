"""cli：参数 · 阶段编排 · 交付前独立性断言 · 退出码映射（DESIGN §4.4 / §7）。

入口置于 `if __name__ == "__main__":` 守卫内（I-9）；阶段顺序读模块常量 `models.STAGE_ORDER`；
`--only <stage>` 复跑由 cli 在**构造阶段之前**剥离 `__dj__*`（DR-3），阶段内部不剥离。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from pipeline import models, stages
from pipeline.models import (
    AttributionTimeoutError,
    DependencyMissingError,
    PipelineError,
    RecheckNgramMismatchError,
    SchemaRecheckError,
    StageConfig,
    UsageError,
)

# 依赖缺失（data_juicer / datasets 未装）必须落到 DESIGN §7 的退出码 2 + `E_DEP_MISSING`，
# 不能在 import 期炸成裸 traceback ⇒ 顶层导入失败延后到 main() 映射。
_IMPORT_ERROR: Exception | None = None
try:
    from pipeline.lib import dj, recheck
    # 仅注册子模块；编排顺序一律读 models.STAGE_ORDER
    from pipeline.stages import (  # noqa: F401
        clean,
        contract,
        decontam,
        dedup,
        deliver,
        normalize,
        verify_exec,
        verify_math,
    )
except (ImportError, DependencyMissingError) as exc:
    _IMPORT_ERROR = exc


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise UsageError(message)


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = _Parser(prog="pipeline", description="SFT 数据层 P1 最小闭环")
    parser.add_argument("--input", required=True)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--num-proc", type=int, default=1)
    parser.add_argument("--attribution-timeout", type=int, default=300)
    parser.add_argument("--only", choices=list(models.STAGE_ORDER))
    return parser.parse_args(argv)


def _read_raw(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            if line.strip():
                rows.append({"raw": line, "line_no": line_no})
    return rows


def _read_records(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _check_timeout(started: float, cfg: StageConfig) -> None:
    """粗粒度 wall 检查：Windows 无信号中断，只能在阶段边界判超时（DESIGN §7）。"""
    elapsed = time.perf_counter() - started
    if elapsed > cfg.attribution_timeout:
        raise AttributionTimeoutError(
            f"归因断言超时：已耗时 {elapsed:.3f}s > 阈值 {cfg.attribution_timeout}s"
            f"（已归因 {len(cfg.rejects)} 条）"
        )


def _assert_recheck_independence() -> None:
    try:
        recheck.assert_recheck_independence()
    except recheck.RecheckIndependenceError as exc:
        raise RecheckNgramMismatchError(str(exc)) from exc


def _run_all(args: argparse.Namespace, cfg: StageConfig) -> list[dict]:
    started = time.perf_counter()
    rows = _read_raw(Path(args.input))
    for name in models.STAGE_ORDER:
        _check_timeout(started, cfg)
        if name == "deliver":
            _assert_recheck_independence()
        kept, rejects = getattr(stages, name).run_stage(rows, cfg)
        if name == "normalize":
            cfg.parsed_ids = [row["id"] for row in kept] + [entry.id for entry in rejects]
        cfg.rejects.extend(rejects)
        cfg.stage_stats[name] = {"input": len(rows), "kept": len(kept), "rejected": len(rejects)}
        rows = kept
    return rows


def _run_only(args: argparse.Namespace, cfg: StageConfig) -> list[dict]:
    name = args.only
    if name == "normalize":
        rows = _read_raw(Path(args.input))
    else:
        ds = dj.to_dataset(_read_records(Path(args.input)), cfg.text_key)
        rows = dj.from_dataset(dj.strip_internal_columns(ds))
    kept, rejects = getattr(stages, name).run_stage(rows, cfg)
    try:
        dj.assert_no_internal_columns(kept)
    except AssertionError as exc:
        raise SchemaRecheckError(str(exc)) from exc
    _write_jsonl(Path(cfg.out_dir) / f"only-{name}.kept.jsonl", kept)
    _write_jsonl(Path(cfg.out_dir) / f"only-{name}.rejects.jsonl",
                 [entry.to_dict() for entry in rejects])
    return kept


def _fail(error_code: str, exit_code: int, message: str, out_dir: str | None) -> None:
    print(f"error_code={error_code}", file=sys.stderr)
    print(message, file=sys.stderr)
    if out_dir and error_code != UsageError.error_code:
        payload = {"error_code": error_code, "exit_code": exit_code, "message": message}
        (Path(out_dir) / "quality-report.failure").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    out_dir: str | None = None
    try:
        args = _parse(argv)
        out_dir = args.out
        Path(args.out).mkdir(parents=True, exist_ok=True)
        if _IMPORT_ERROR is not None:
            raise DependencyMissingError(
                f"依赖缺失：{type(_IMPORT_ERROR).__name__}: {_IMPORT_ERROR}")
        cfg = StageConfig(
            bench_path=args.bench,
            out_dir=args.out,
            num_proc=args.num_proc,
            attribution_timeout=args.attribution_timeout,
            dataset_id=Path(args.input).stem,
            input_path=args.input,
        )
        if args.only:
            rows = _run_only(args, cfg)
            print(f"only={args.only} records={len(rows)}")
        else:
            rows = _run_all(args, cfg)
            print(f"records={len(rows)} rejects={len(cfg.rejects)}")
        return 0
    except PipelineError as exc:
        _fail(exc.error_code, exc.exit_code, str(exc), out_dir)
        return exc.exit_code
    except Exception as exc:  # 未分类异常：退出码 2，error_code 待 Step 10 登记
        _fail("UNCLASSIFIED", 2, f"{type(exc).__name__}: {exc}", out_dir)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
