"""lib/dj 验收：shims 幂等与断言 · num_proc 取值域 · 内部列剔除与剥离 · shims 时序双判据 ·
静态扫描门禁 · 投影冻结规则（role-content-newline-v1）· Dataset 互转。

对应 CHECKLIST §2.9 与 IMPLEMENTATION §8.1 的 `lib/dj` 行。
"""
from __future__ import annotations

import ast
import sys
import types
from pathlib import Path

import pytest

from pipeline.lib import dj
from pipeline.models import DependencyMissingError

ROOT = Path(__file__).resolve().parents[1]


def _rows() -> list[dict]:
    return [
        {
            "id": "r1",
            "messages": [{"role": "user", "content": "hello  world"},
                         {"role": "assistant", "content": "line1\nline2"}],
            "tools": [],
            "source": {"name": "synthetic-p014"},
            "verifier": None,
        },
        {
            "id": "r2",
            "messages": [{"role": "system", "content": "sys"},
                         {"role": "user", "content": "q"},
                         {"role": "tool", "content": "t"}],
            "tools": [{"name": "calc"}],
            "source": {"name": "synthetic-p014"},
            "verifier": {"type": "math_eq"},
        },
    ]


# ---------------------------------------------------------------- shims

def test_shims_idempotent_and_assert():
    """重复调用不报错；未装 shims 时 assert_shims_installed 抛 RuntimeError。"""
    dj.install_shims()
    dj.install_shims()
    dj.assert_shims_installed()

    saved = dj._SHIMS_INSTALLED
    dj._SHIMS_INSTALLED = False
    try:
        with pytest.raises(RuntimeError):
            dj.assert_shims_installed()
    finally:
        dj._SHIMS_INSTALLED = saved
    dj.assert_shims_installed()


def test_shims_order_static_and_runtime():
    """静态：install_shims() 行号 < 首个 import data_juicer 行号；运行时：torch 未加载。"""
    src = (ROOT / "pipeline" / "lib" / "dj.py").read_text(encoding="utf-8")
    tree = ast.parse(src)

    call_lines = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "install_shims"
    ]
    import_lines = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("data_juicer")
    ] + [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        and any(a.name.startswith("data_juicer") for a in node.names)
    ]
    assert call_lines, "lib/dj.py 必须顶层调用 install_shims()"
    assert import_lines, "lib/dj.py 必须 import data_juicer"
    assert min(call_lines) < min(import_lines), (call_lines, import_lines)

    assert "torch" not in sys.modules
    assert "data_juicer.utils.unittest_utils" not in sys.modules


def test_shims_defensive_rescan():
    """预置 unittest_utils 模块后 install_shims() 仍置空其 free_models。"""
    name = "data_juicer.utils.unittest_utils"
    fake = types.ModuleType(name)
    fake.free_models = lambda *a, **k: "original"
    sys.modules[name] = fake
    try:
        dj.install_shims()
        assert fake.free_models is dj._noop
    finally:
        sys.modules.pop(name, None)


# ---------------------------------------------------------------- num_proc

def test_num_proc_range():
    import os

    cpu = os.cpu_count() or 1
    assert dj.explicit_num_proc(1) == {"num_proc": 1}
    assert dj.explicit_num_proc(cpu) == {"num_proc": cpu}
    for bad in (0, -1, cpu + 1):
        with pytest.raises(ValueError):
            dj.explicit_num_proc(bad)
    with pytest.raises(ValueError):
        dj.explicit_num_proc(True)
    assert dj.explicit_num_proc() == {"num_proc": 1}


def test_make_op_injects_num_proc():
    seen: dict = {}

    def factory(**kwargs):
        seen.update(kwargs)
        return object()

    dj.make_op(factory, num_proc=1, text_key="text")
    assert seen == {"num_proc": 1, "text_key": "text"}


# ---------------------------------------------------------------- 内部列

def test_internal_columns_strip_and_assert():
    rows = [
        {"id": "a", "messages": [{"role": "user", "content": "x"}]},
        {"id": "b", "messages": [{"role": "user", "content": "y"}],
         "__dj__stats__": {"text_len": 9}},
    ]
    with pytest.raises(AssertionError):
        dj.assert_no_internal_columns(rows)
    dj.assert_no_internal_columns([{"id": "a", "text": "x"}])

    ds = dj.to_dataset(rows, "text")
    stripped = dj.strip_internal_columns(ds)
    assert "__dj__stats__" not in stripped.column_names
    assert "text" in stripped.column_names


def test_static_scan_gate():
    """唯一允许 import data_juicer 的位置是 lib/dj.py；unittest_utils 全仓 pipeline/ 零命中。"""
    scanned = 0
    hits: list[str] = []
    for rel in ("pipeline/stages", "pipeline/lib/recheck.py"):
        p = ROOT / rel
        files = [p] if p.is_file() else sorted(p.rglob("*.py")) if p.is_dir() else []
        for f in files:
            scanned += 1
            if "data_juicer" in f.read_text(encoding="utf-8"):
                hits.append(f.relative_to(ROOT).as_posix())
    assert hits == [], f"stages/ 与 lib/recheck.py 不得出现 data_juicer：{hits}"

    pipeline_hits = [
        f.relative_to(ROOT).as_posix()
        for f in (ROOT / "pipeline").rglob("*.py")
        if "unittest_utils" in f.read_text(encoding="utf-8")
    ]
    assert pipeline_hits == [], f"pipeline/ 不得出现 unittest_utils：{pipeline_hits}"
    assert scanned >= 0


# ---------------------------------------------------------------- 投影 / 互转

def test_project_text_newline_disambiguation():
    """冻结规则：换行符只出现在消息边界；反斜杠与换行先转义为字面量。"""
    rows = _rows()
    text = dj.project_text(rows[0])
    assert text.count("\n") == len(rows[0]["messages"]) - 1
    assert "assistant: line1\\nline2" in text
    assert "user: hello  world" in text          # 内部双空格不折叠
    assert "tools" not in text and "calc" not in text

    for bad in ({"messages": "not-a-list"},
                {"messages": [{"role": "user"}]},
                {"messages": [{"role": "user", "content": 1}]},
                {"messages": [{"role": "hacker", "content": "x"}]}):
        with pytest.raises(ValueError):
            dj.project_text(bad)


def test_dataset_roundtrip():
    rows = _rows()
    ds = dj.to_dataset(rows, "text")
    back = dj.from_dataset(ds)
    assert len(back) == len(rows)
    for src, got in zip(rows, back):
        assert got["text"] == dj.project_text(src)
        assert {k: v for k, v in got.items() if k != "text"} == src
    assert all("text" not in r for r in rows), "to_dataset 不得原地改输入行"


def test_empty_roundtrip():
    ds = dj.to_dataset([], "text")
    assert dj.from_dataset(ds) == []


# ---------------------------------------------------------------- 依赖缺失映射（CHECKLIST §5 第 9 行）

def test_dependency_missing_maps_to_pipeline_error(monkeypatch):
    """shims 期间的 ImportError 必须包成 DependencyMissingError（E_DEP_MISSING / 退出码 2）。"""
    class _Boom:
        @staticmethod
        def import_module(name: str):
            raise ModuleNotFoundError(f"No module named {name!r}")

    monkeypatch.setattr(dj, "importlib", _Boom)
    monkeypatch.setattr(dj, "_SHIMS_INSTALLED", False)
    with pytest.raises(DependencyMissingError) as exc:
        dj.install_shims()
    assert exc.value.error_code == "E_DEP_MISSING"
    assert exc.value.exit_code == 2
