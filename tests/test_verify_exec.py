"""stages/verify_exec 验收：wall timeout / 隔离 cwd 与最小 env / socket 守卫单测 /
已知绕过如实登记（I-8：约定级守卫，**不是** OS 级沙箱）。

对应 CHECKLIST §2.7 与 IMPLEMENTATION §8.1 的 verify_exec 行。
"""
from __future__ import annotations

import socket
from pathlib import Path

from pipeline.models import StageConfig
from pipeline.stages import verify_exec


def _row(rid: str, code: str, verifier_type: str | None = "exec") -> dict:
    verifier = None if verifier_type is None else {"type": verifier_type, "result": "0", "evidence": {}}
    return {
        "id": rid,
        "messages": [
            {"role": "user", "content": "run the snippet"},
            {"role": "assistant", "content": code},
        ],
        "verifier": verifier,
    }


def test_timeout_rejects_without_blocking():
    kept, rejects = verify_exec.run_stage([_row("t1", "while True:\n    pass")], StageConfig())
    assert kept == []
    entry = rejects[0]
    assert entry.stage == "verify_exec"
    assert entry.reason == "timeout"
    assert entry.evidence["timeout_s"] == 10
    assert entry.evidence["cwd_isolated"] is True
    assert entry.evidence["network_guard"] == "python-level"
    assert entry.evidence["exit_code"] is None


def test_exec_error_rejects_nonzero_exit():
    kept, rejects = verify_exec.run_stage([_row("e1", "raise ValueError('boom')")], StageConfig())
    assert kept == []
    entry = rejects[0]
    assert entry.reason == "exec_error"
    assert entry.evidence["exit_code"] == 1
    assert "ValueError" in entry.evidence["stderr_tail"]


def test_passing_code_is_kept():
    kept, rejects = verify_exec.run_stage([_row("ok1", "print('hi')")], StageConfig())
    assert [r["id"] for r in kept] == ["ok1"]
    assert rejects == []


def test_isolation_cwd_and_minimal_env():
    result = verify_exec._execute("import os\nprint(os.getcwd())\nprint(sorted(os.environ))")
    assert result["timeout"] is False
    assert result["exit_code"] == 0
    cwd_line, env_line = result["stdout"].strip().splitlines()[:2]
    assert cwd_line != str(Path.cwd())
    assert env_line == "['PYTHONHASHSEED', 'PYTHONIOENCODING']"
    assert not Path(cwd_line).exists()


def test_socket_guard_blocks_and_parent_unaffected():
    row = _row("s1", "import socket\nsocket.create_connection(('example.com', 80))")
    kept, rejects = verify_exec.run_stage([row], StageConfig())
    assert kept == []
    assert rejects[0].reason == "exec_error"
    assert "network guard" in rejects[0].evidence["stderr_tail"]
    assert socket.create_connection.__module__ == "socket"


def test_socket_guard_runs_before_user_code():
    result = verify_exec._execute("import socket\nprint(socket.create_connection.__name__)")
    assert result["exit_code"] == 0
    assert result["stdout"].strip() == "_deny"


def test_bypass_doc_listed():
    source = Path(verify_exec.__file__).read_text(encoding="utf-8")
    assert "不是 OS 级沙箱" in source
    assert len(verify_exec.KNOWN_BYPASSES) == 4
    assert all(isinstance(item, str) and item for item in verify_exec.KNOWN_BYPASSES)


def test_evidence_tails_are_bounded():
    code = "import sys\nsys.stderr.write('x' * 10000)\nraise SystemExit(1)"
    kept, rejects = verify_exec.run_stage([_row("b1", code)], StageConfig())
    evidence = rejects[0].evidence
    assert len(evidence["stdout_tail"]) <= verify_exec.TAIL_MAX
    assert len(evidence["stderr_tail"]) <= verify_exec.TAIL_MAX


def test_non_exec_rows_pass_through():
    rows = [_row("m1", "1", verifier_type="math_eq"), _row("n1", "x", verifier_type=None)]
    kept, rejects = verify_exec.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["m1", "n1"]
    assert rejects == []


def test_kept_order_and_input_not_mutated():
    rows = [_row("a", "print(1)"), _row("b", "raise SystemExit(1)"), _row("c", "print(2)")]
    snapshot = [dict(row) for row in rows]
    kept, rejects = verify_exec.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["a", "c"]
    assert [e.id for e in rejects] == ["b"]
    assert rows == snapshot


def test_empty_rows():
    assert verify_exec.run_stage([], StageConfig()) == ([], [])


# ---------------------------------------------------------------- 隔离读数强化（值 / 空 cwd / 异常类型）

def test_env_values_and_empty_cwd():
    result = verify_exec._execute(
        "import os\n"
        "print(sorted(os.environ.items()))\n"
        "print(os.listdir('.'))"
    )
    assert result["timeout"] is False
    assert result["exit_code"] == 0
    env_line, listing = result["stdout"].strip().splitlines()[:2]
    assert env_line == "[('PYTHONHASHSEED', '0'), ('PYTHONIOENCODING', 'utf-8')]"
    assert listing == "[]"


def test_socket_guard_raises_runtime_error():
    result = verify_exec._execute(
        "import socket\n"
        "try:\n"
        "    socket.socket()\n"
        "except RuntimeError as exc:\n"
        "    print(type(exc).__name__, exc)\n"
        "else:\n"
        "    print('NOT-BLOCKED')\n"
    )
    assert result["exit_code"] == 0
    assert result["stdout"].strip() == (
        "RuntimeError verify_exec network guard: socket access denied")


def test_timeout_does_not_block_following_rows():
    rows = [_row("t1", "while True:\n    pass"), _row("ok1", "print('hi')")]
    kept, rejects = verify_exec.run_stage(rows, StageConfig())
    assert [r["id"] for r in kept] == ["ok1"]
    assert [(e.id, e.reason) for e in rejects] == [("t1", "timeout")]
