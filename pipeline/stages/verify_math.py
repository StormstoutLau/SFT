"""阶段 6 verify_math：math_eq 行经 AST 白名单解析 + 符号/数值等价判定（I-7）。

只验证 `verifier.type == "math_eq"` 的行，其余行原样通过（lean 后置，见 DESIGN §3.1）。
候选答案 = 最后一条 assistant 消息的 `content`；期望答案 = `verifier["result"]`。
解析失败一律 reject（退出码 0），evidence 点名 token 与 AST 节点类型 —— 用来区分
「白名单漏配」与「样本写错」（DESIGN §3.2）。
"""
from __future__ import annotations

from pipeline.lib.safe_math import SafeMathError, is_equivalent, safe_parse
from pipeline.models import RejectEntry, StageConfig

STAGE = "verify_math"
PARSE_REASON = "parse-error"
MISMATCH_REASON = "not-equivalent"
_EXCERPT_MAX = 200


def _candidate(row: dict) -> object:
    for message in reversed(row.get("messages") or []):
        if isinstance(message, dict) and message.get("role") == "assistant":
            return message.get("content")
    return None


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    kept: list[dict] = []
    rejects: list[RejectEntry] = []

    for row in rows:
        verifier = row.get("verifier")
        if not isinstance(verifier, dict) or verifier.get("type") != "math_eq":
            kept.append(dict(row))
            continue

        candidate = _candidate(row)
        expected = verifier.get("result")
        failure: tuple[str, str, str] | None = None
        for side, expr in (("candidate", candidate), ("expected", expected)):
            if not isinstance(expr, str):
                failure = (side, type(expr).__name__, "TypeError")
                break
            try:
                safe_parse(expr)
            except SafeMathError as exc:
                failure = (side, exc.token, exc.node_type)
                break

        if failure is not None:
            side, token, node_type = failure
            rejects.append(RejectEntry(id=row["id"], stage=STAGE, reason=PARSE_REASON, evidence={
                "path": PARSE_REASON,
                "token": token,
                "node_type": node_type,
                "side": side,
            }))
            continue

        equivalent, path = is_equivalent(candidate, expected)
        if equivalent:
            kept.append(dict(row))
            continue

        rejects.append(RejectEntry(id=row["id"], stage=STAGE, reason=MISMATCH_REASON, evidence={
            "path": path,
            "candidate": candidate[:_EXCERPT_MAX],
            "expected": expected[:_EXCERPT_MAX],
        }))

    return kept, rejects
