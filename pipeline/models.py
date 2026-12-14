"""阶段间共享的数据结构（DESIGN §6.1 / §6.2）+ 阶段顺序常量（DESIGN §3.1）。

行在阶段之间以 `list[dict]` 传递（DESIGN §4.1 统一签名）；`Record` 是该 dict 的
字段契约来源，`contract` 阶段据此构造 Pandera schema。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from typing import Any

STAGE_ORDER: tuple[str, ...] = (
    "normalize", "contract", "clean", "dedup",
    "decontam", "verify_math", "verify_exec", "deliver",
)

TEXT_KEY = "text"
PROJECTION = "role-content-newline-v1"
SCHEMA_VERSION = "1.0"
EVIDENCE_MAX_BYTES = 64 * 1024
CLUSTER_MAX_MEMBERS = 32


@dataclass(frozen=True)
class Record:
    """DESIGN §6.1（总纲 §6.3）。"""

    id: str
    messages: list[dict]
    tools: list[dict]
    source: dict
    task: str
    difficulty: str | None
    verifier: dict | None
    license: str
    split: str
    hash: str


RECORD_FIELDS: tuple[str, ...] = tuple(f.name for f in fields(Record))


@dataclass(frozen=True)
class RejectEntry:
    """DESIGN §6.2。构造期校验 I-4（evidence 非空）与簇上界（§6.2 外溢规则）。"""

    id: str
    stage: str
    reason: str
    evidence: dict
    kept_id: str | None = None
    cluster: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in ("id", "stage", "reason"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise ValueError(f"RejectEntry.{name} 必须为非空 str，实得 {value!r}")
        if not isinstance(self.evidence, dict) or not self.evidence:
            raise ValueError("I-4：RejectEntry.evidence 必须为非空 dict")
        if len(self.cluster) > CLUSTER_MAX_MEMBERS:
            raise ValueError(
                f"cluster 成员 {len(self.cluster)} > {CLUSTER_MAX_MEMBERS}，必须走外溢文件"
            )

    def to_dict(self) -> dict:
        out: dict[str, Any] = {
            "id": self.id,
            "stage": self.stage,
            "reason": self.reason,
            "evidence": self.evidence,
        }
        if self.kept_id is not None:
            out["kept_id"] = self.kept_id
        if self.cluster:
            out["cluster"] = list(self.cluster)
        return out

    def serialized_size(self) -> int:
        return len(json.dumps(self.to_dict(), ensure_ascii=False, default=str).encode("utf-8"))


@dataclass
class StageConfig:
    """阶段配置。cli 在编排期填充 rejects / parsed_ids / stage_stats 供 deliver 断言。"""

    min_len: int = 10
    bench_path: str | None = None
    out_dir: str | None = None
    num_proc: int = 1
    text_key: str = TEXT_KEY
    attribution_timeout: int = 300
    minhash_show_num: int | None = None
    dataset_id: str = "sft-dataset"
    dataset_version: str = "0.1.0"
    input_path: str | None = None

    rejects: list[RejectEntry] = field(default_factory=list)
    parsed_ids: list[str] = field(default_factory=list)
    stage_stats: dict[str, dict] = field(default_factory=dict)


class PipelineError(Exception):
    """阶段失败：携带 DESIGN §7 的 error_code 与退出码，cli 只按这两个属性映射。"""

    error_code = ""
    exit_code = 2


class AttributionCoverageError(PipelineError):
    error_code = "E_ATTR_COVERAGE"
    exit_code = 1


class AttributionDupIdError(PipelineError):
    error_code = "E_ATTR_DUP_ID"
    exit_code = 1


class SchemaRecheckError(PipelineError):
    error_code = "E_SCHEMA_RECHECK"
    exit_code = 1


class ContaminationLeakError(PipelineError):
    error_code = "E_CONTAM_LEAK"
    exit_code = 1


class RecheckNgramMismatchError(PipelineError):
    error_code = "E_RECHECK_NGRAM_MISMATCH"
    exit_code = 1


class EvidenceOversizeError(PipelineError):
    error_code = "E_EVIDENCE_OVERSIZE"
    exit_code = 1


class DecontamIndexEmptyError(PipelineError):
    error_code = "E_DECONTAM_INDEX_EMPTY"
    exit_code = 1


class DependencyMissingError(PipelineError):
    error_code = "E_DEP_MISSING"
    exit_code = 2


class AttributionTimeoutError(PipelineError):
    error_code = "E_ATTR_TIMEOUT"
    exit_code = 2


class ContractIndexError(PipelineError):
    error_code = "E_CONTRACT_INDEX"
    exit_code = 2


class UsageError(PipelineError):
    error_code = "E_USAGE"
    exit_code = 3
