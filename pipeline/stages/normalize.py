"""阶段 1 normalize：BOM / 首尾空白 / 重复键 / id / 角色序列；不可解析行 reject。

不做投影（投影在 `lib/dj.py::project_text`，DR-8）；不折叠内部空白（折叠由 DJ 侧算子负责）。
输入行形态 = `{"raw": <行文本>, "line_no": <int>}`（由 cli reader 产生），
保持 §4.1 统一签名 `run_stage(rows, cfg)`。
"""
from __future__ import annotations

import json

from pipeline.models import RejectEntry, StageConfig

STAGE = "normalize"
_ROLES = frozenset({"system", "user", "assistant", "tool"})
_SNIPPET_MAX = 200


def _first_wins(pairs: list[tuple[str, object]]) -> dict:
    """重复键以首次出现为准（与 DJ 去重「保留首个」同向）。"""
    out: dict = {}
    for key, value in pairs:
        if key not in out:
            out[key] = value
    return out


def _messages_violation(obj: dict) -> str | None:
    messages = obj.get("messages")
    if not isinstance(messages, list) or not messages:
        return "messages 必须为非空 list"
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            return f"messages[{index}] 非 dict"
        if message.get("role") not in _ROLES:
            return f"messages[{index}].role 非法：{message.get('role')!r}"
        if not isinstance(message.get("content"), str):
            return f"messages[{index}].content 非 str"
    return None


def _entry(row_id: str, reason: str, evidence: dict) -> RejectEntry:
    return RejectEntry(id=row_id, stage=STAGE, reason=reason, evidence=evidence)


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    kept: list[dict] = []
    rejects: list[RejectEntry] = []
    seen: dict[str, int] = {}

    for row in rows:
        line_no = row.get("line_no")
        raw = row.get("raw", "")
        text = (raw[1:] if raw.startswith("\ufeff") else raw).strip()
        synthetic = f"<line:{line_no}>"

        try:
            obj = json.loads(text, object_pairs_hook=_first_wins)
        except json.JSONDecodeError as exc:
            rejects.append(_entry(synthetic, "unparsable", {
                "line_no": line_no,
                "error_type": type(exc).__name__,
                "message": str(exc),
                "snippet": text[:_SNIPPET_MAX],
            }))
            continue

        if not isinstance(obj, dict):
            rejects.append(_entry(synthetic, "unparsable", {
                "line_no": line_no,
                "error_type": "NotADict",
                "message": "顶层不是 JSON 对象",
                "snippet": text[:_SNIPPET_MAX],
            }))
            continue

        row_id = obj.get("id")
        if not isinstance(row_id, str) or not row_id.strip():
            rejects.append(_entry(synthetic, "missing_id", {
                "line_no": line_no,
                "error_type": type(row_id).__name__,
                "snippet": text[:_SNIPPET_MAX],
            }))
            continue

        if row_id in seen:
            rejects.append(_entry(row_id, "duplicate_id", {
                "line_no": line_no,
                "first_line_no": seen[row_id],
            }))
            continue
        seen[row_id] = line_no

        violation = _messages_violation(obj)
        if violation is not None:
            rejects.append(_entry(row_id, "bad_role_sequence", {
                "line_no": line_no,
                "detail": violation,
            }))
            continue

        kept.append(obj)

    return kept, rejects
