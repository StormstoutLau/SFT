"""阶段 2 contract：Pandera object 列 + 自定义 Check；`failure_cases` → `ids` 映射。

必须 `import pandera.pandas as pa`（顶层 `import pandera` 触发 FutureWarning，DESIGN §10.1 约束 11）。
嵌套字段（`messages` / `tools` / `source` / `verifier`）用 object 列 + 自定义 Check（`U-22`）。

字段缺失与顶层类型由自写预检逐行判定：pandera 的缺列 / dtype 失败是**列级**失败，
`failure_cases.index` 为空，无法映射回 id（实测：`pa.Column(object)` 落在 str 列上报
`check="dtype('object')"` + `index=None`）⇒ 预检把这类违规转成逐行 reject，
幸存行再一次性 `validate(lazy=True)`。
"""
from __future__ import annotations

import pandas as pd
import pandera.pandas as pa

from pipeline.models import ContractIndexError, RejectEntry, StageConfig

STAGE = "contract"
REASON = "contract_violation"

ROLES = frozenset({"system", "user", "assistant", "tool"})
TASKS = ("math", "code", "proof", "general", "math_eq", "exec")
DIFFICULTY = ("easy", "medium", "hard")
SPLITS = ("train", "val", "test", "holdout")
VERIFIER_TYPES = frozenset({"math_eq", "exec", "lean"})
_FAILURE_CASE_MAX = 200

_REQUIRED_TYPES: dict[str, tuple[type, ...]] = {
    "id": (str,),
    "messages": (list,),
    "tools": (list,),
    "source": (dict,),
    "task": (str,),
    "license": (str,),
    "split": (str,),
    "hash": (str,),
}
_OPTIONAL_TYPES: dict[str, tuple[type, ...]] = {"difficulty": (str,), "verifier": (dict,)}
_STR_COLUMNS = ("id", "task", "difficulty", "license", "split", "hash")
_OBJECT_COLUMNS = ("messages", "tools", "source", "verifier")


def _messages_roles(series):
    return series.map(lambda ms: isinstance(ms, list) and all(
        isinstance(m, dict) and m.get("role") in ROLES and isinstance(m.get("content"), str)
        for m in ms))


def _messages_role_seq(series):
    def one(ms):
        if not isinstance(ms, list) or len(ms) < 2:
            return False
        return ms[-1].get("role") == "assistant" and any(m.get("role") == "user" for m in ms)

    return series.map(one)


def _tools_shape(series):
    return series.map(lambda ts: isinstance(ts, list) and all(
        isinstance(t, dict) and isinstance(t.get("name"), str) for t in ts))


def _source_keys(series):
    return series.map(lambda s: isinstance(s, dict) and all(
        key in s for key in ("name", "url", "license", "fetched_at")))


def _verifier_type(series):
    return series.map(lambda v: v is None or (isinstance(v, dict) and v.get("type") in VERIFIER_TYPES))


SCHEMA = pa.DataFrameSchema(
    columns={
        "id": pa.Column(str, checks=pa.Check.str_length(min_value=1), unique=True),
        "messages": pa.Column(object, checks=[pa.Check(_messages_roles, name="messages_roles"),
                                             pa.Check(_messages_role_seq, name="messages_role_seq")]),
        "tools": pa.Column(object, checks=pa.Check(_tools_shape, name="tools_shape")),
        "source": pa.Column(object, checks=pa.Check(_source_keys, name="source_keys")),
        "task": pa.Column(str, checks=pa.Check.isin(list(TASKS))),
        "difficulty": pa.Column(str, checks=pa.Check.isin(list(DIFFICULTY)), nullable=True),
        "verifier": pa.Column(object, checks=pa.Check(_verifier_type, name="verifier_type"),
                              nullable=True),
        "license": pa.Column(str, checks=pa.Check.str_length(min_value=1)),
        "split": pa.Column(str, checks=pa.Check.isin(list(SPLITS))),
        "hash": pa.Column(str, checks=pa.Check.str_matches(r"^[0-9a-f]{64}$")),
    },
    strict=False,
    ordered=False,
)


def _violation(column: str, check: str, failure_case: str, index: int, row_id: str) -> dict:
    return {"column": column, "check": check, "failure_case": failure_case,
            "index": index, "id": row_id}


def _precheck(row: dict, index: int) -> dict | None:
    row_id = row.get("id")
    if not isinstance(row_id, str) or not row_id:
        row_id = f"<index:{index}>"
    for column, types in _REQUIRED_TYPES.items():
        if column not in row:
            return _violation(column, "field_present", "<missing>", index, row_id)
        if not isinstance(row[column], types):
            return _violation(column, "field_type", type(row[column]).__name__, index, row_id)
    for column, types in _OPTIONAL_TYPES.items():
        if column not in row:
            return _violation(column, "field_present", "<missing>", index, row_id)
        value = row[column]
        if value is not None and not isinstance(value, types):
            return _violation(column, "field_type", type(value).__name__, index, row_id)
    return None


def map_failure_cases(failure_cases: "pd.DataFrame", ids: list[str]) -> dict[int, list[dict]]:
    """`failure_cases` → `{位置索引: [违规明细]}`；索引不可映射或越界即 `ContractIndexError`。"""
    out: dict[int, list[dict]] = {}
    for record in failure_cases.to_dict("records"):
        raw = record.get("index")
        try:
            index = int(raw)
        except (TypeError, ValueError) as exc:
            raise ContractIndexError(f"failure_cases.index 不可映射：{raw!r}") from exc
        if index != raw:
            raise ContractIndexError(f"failure_cases.index 非整数：{raw!r}")
        if not 0 <= index < len(ids):
            raise ContractIndexError(f"failure_cases.index 越界：{index}（len(ids)={len(ids)}）")
        out.setdefault(index, []).append({
            "column": str(record.get("column")),
            "check": str(record.get("check")),
            "failure_case": str(record.get("failure_case"))[:_FAILURE_CASE_MAX],
            "index": index,
            "id": ids[index],
        })
    return out


def _entry(row_id: str, violations: list[dict]) -> RejectEntry:
    evidence = dict(violations[0])
    evidence["violations"] = violations
    return RejectEntry(id=row_id, stage=STAGE, reason=REASON, evidence=evidence)


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    rejects: list[RejectEntry] = []
    survivors: list[dict] = []
    for index, row in enumerate(rows):
        violation = _precheck(row, index)
        if violation is not None:
            rejects.append(_entry(violation["id"], [violation]))
        else:
            survivors.append(row)

    if not survivors:
        return [], rejects

    ids = [row["id"] for row in survivors]
    df = pd.DataFrame(survivors)
    if len(ids) != len(df):
        raise ContractIndexError(f"ids 长度 {len(ids)} != DataFrame 行数 {len(df)}")
    for column in _STR_COLUMNS:
        df[column] = df[column].astype("string")
    for column in _OBJECT_COLUMNS:
        df[column] = df[column].astype(object)

    try:
        SCHEMA.validate(df, lazy=True)
    except pa.errors.SchemaErrors as exc:
        by_index = map_failure_cases(exc.failure_cases, ids)
        for index in sorted(by_index):
            rejects.append(_entry(ids[index], by_index[index]))
        return [row for index, row in enumerate(survivors) if index not in by_index], rejects

    return survivors, rejects
