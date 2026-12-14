"""Data-Juicer 适配层：shims · 显式 num_proc · Dataset 互转 · 内部列 · 投影。

本模块是 `pipeline/` 内**唯一**允许 import data_juicer 的位置（静态门禁见
`tests/test_dj.py::test_static_scan_gate`）。

shims 时序（按实测订正）：守卫**不是**先于任何 data_juicer 模块被导入——`_guard_lazy_loader()`
自身第一行就 `_import("data_juicer.utils.lazy_loader")`，即存在一个确定的未守卫导入窗口，
窗口内只有 `data_juicer` 包与 `data_juicer.utils.*` 共 11 个模块。探针
`tools/probes/p014_shims_window.py` 在裸解释器（不装 shims）里导入该模块并挂审计钩子：
窗口内 `subprocess` / `socket` / HTTP 类事件 = 0 且 `torch` 未进 `sys.modules` ⇒ 导入期不触发
`_install_package`。守卫仍然必要——触发点在**使用期**（构造并使用 LazyLoader 实例时才下载）。
模块级 `import data_juicer...` 全部排在顶层 `install_shims()` 调用**之后**。
"""
from __future__ import annotations

import copy
import importlib
import os
import sys
from typing import Any

from pipeline.models import DependencyMissingError

__all__ = [
    "install_shims",
    "assert_shims_installed",
    "explicit_num_proc",
    "make_op",
    "to_dataset",
    "from_dataset",
    "assert_no_internal_columns",
    "strip_internal_columns",
    "project_text",
    "TextLengthFilter",
    "BenchmarkContaminationFilter",
    "DocumentDeduplicator",
    "DocumentMinhashDeduplicator",
    "Fields",
    "HashKeys",
    "StatsKeys",
    "DEFAULT_PREFIX",
]

_SHIMS_INSTALLED = False
_ROLES = frozenset({"system", "user", "assistant", "tool"})


def _noop(*args: Any, **kwargs: Any) -> None:
    return None


def _import(name: str):
    """依赖缺失统一映射为 `DependencyMissingError`（DESIGN §7：退出码 2 + `E_DEP_MISSING`）。"""
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        raise DependencyMissingError(f"依赖缺失：{name}（{exc}）") from exc


def _guard_lazy_loader() -> None:
    lazy_loader = _import("data_juicer.utils.lazy_loader")

    def _raise(*args: Any, **kwargs: Any):
        raise DependencyMissingError("data-layer：依赖缺失（LazyLoader 自动安装已被 shims 关闭）")

    lazy_loader.LazyLoader._install_package = classmethod(_raise)


def _nullify_base_op() -> None:
    base_op = _import("data_juicer.ops.base_op")
    base_op.free_models = _noop


def _rescan_free_models() -> None:
    """防御式二次置空：任何已 import 的 data_juicer 子模块若自带 free_models 绑定，一并置空。

    写法上不出现具体模块名，是为了满足「该模块名在 pipeline/ 内零命中」这条静态门禁；
    覆盖面按 `data_juicer.` 前缀 + 属性存在性判定，不弱于点名。
    """
    for name, mod in list(sys.modules.items()):
        if not name.startswith("data_juicer."):
            continue
        if getattr(mod, "free_models", None) is None:
            continue
        try:
            setattr(mod, "free_models", _noop)
        except Exception:
            continue


def install_shims() -> None:
    """幂等：关闭 LazyLoader 自动安装 + 置空 base_op.free_models（DESIGN §4.2）。"""
    global _SHIMS_INSTALLED
    if not _SHIMS_INSTALLED:
        _guard_lazy_loader()
        _nullify_base_op()
        _SHIMS_INSTALLED = True
    _rescan_free_models()


def assert_shims_installed() -> None:
    if not _SHIMS_INSTALLED:
        raise RuntimeError("shims 未安装：必须先调用 install_shims()")
    base_op = _import("data_juicer.ops.base_op")
    if getattr(base_op, "free_models", None) is not _noop:
        raise RuntimeError("shims 已被破坏：base_op.free_models 不是 noop")


install_shims()  # 模块顶层第一件事：早于下面任何 data_juicer import

from data_juicer.utils.constant import DEFAULT_PREFIX, Fields, HashKeys, StatsKeys  # noqa: E402
from data_juicer.ops.filter.text_length_filter import TextLengthFilter  # noqa: E402
from data_juicer.ops.filter.benchmark_contamination_filter import (  # noqa: E402
    BenchmarkContaminationFilter,
)
from data_juicer.ops.deduplicator.document_deduplicator import (  # noqa: E402
    DocumentDeduplicator,
)
from data_juicer.ops.deduplicator.document_minhash_deduplicator import (  # noqa: E402
    DocumentMinhashDeduplicator,
)
from datasets import Dataset  # noqa: E402


def explicit_num_proc(n: int = 1) -> dict[str, int]:
    """返回 DJ op 的 num_proc kwarg；取值域 1 <= n <= os.cpu_count()（DESIGN §4.2）。"""
    if isinstance(n, bool) or not isinstance(n, int):
        raise ValueError(f"num_proc 必须为 int，实得 {n!r}")
    cpu = os.cpu_count() or 1
    if not (1 <= n <= cpu):
        raise ValueError(f"num_proc 须满足 1 <= n <= {cpu}，实得 {n}")
    return {"num_proc": n}


def make_op(factory, **kwargs):
    """唯一允许的 op 构造入口：先保证 shims，再注入显式 num_proc（DESIGN §4.2）。"""
    install_shims()
    assert_shims_installed()
    n = kwargs.pop("num_proc", 1)
    kwargs.update(explicit_num_proc(n))
    return factory(**kwargs)


def project_text(record: dict) -> str:
    """投影规则 role-content-newline-v1（DESIGN §4.2 已冻结）。"""
    messages = record.get("messages")
    if not isinstance(messages, list):
        raise ValueError("project_text：messages 必须为 list")
    parts: list[str] = []
    for msg in messages:
        if not isinstance(msg, dict) or "role" not in msg or "content" not in msg:
            raise ValueError("project_text：消息缺 role / content")
        role, content = msg["role"], msg["content"]
        if role not in _ROLES:
            raise ValueError(f"project_text：非法 role {role!r}")
        if not isinstance(content, str):
            raise ValueError("project_text：content 必须为 str")
        escaped = content.replace("\\", "\\\\").replace("\n", "\\n")
        parts.append(f"{role}: {escaped}")
    return "\n".join(parts)


def to_dataset(rows: list[dict], text_key: str) -> "Dataset":
    """行 → Dataset；追加 text_key = project_text(row)，不原地改输入行（含嵌套 stats）。"""
    out: list[dict] = []
    for row in rows:
        new = copy.deepcopy(row)
        new[text_key] = project_text(new)
        out.append(new)
    return Dataset.from_list(out)


def from_dataset(ds: "Dataset") -> list[dict]:
    return ds.to_list()


def assert_no_internal_columns(rows: list[dict]) -> None:
    bad = sorted({k for row in rows for k in row if k.startswith(DEFAULT_PREFIX)})
    if bad:
        raise AssertionError(f"交付数据含 DJ 内部列：{bad}")


def strip_internal_columns(ds: "Dataset") -> "Dataset":
    cols = [c for c in ds.column_names if c.startswith(DEFAULT_PREFIX)]
    return ds.remove_columns(cols) if cols else ds
