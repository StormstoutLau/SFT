"""阶段 6 verify_exec：限时 / 隔离 cwd / 最小 env / socket 守卫的子进程执行（I-8）。

★ 守卫只在 Python 层替换 `socket.socket` / `socket.create_connection`，**不是 OS 级沙箱**：
已知绕过清单见 `KNOWN_BYPASSES` ⇒ 本模块只声称「约定级守卫」，不得声称网络已隔离。
★ Windows 无 `resource`：内存与 CPU **无硬限**，只靠 wall timeout 兜底（`U-13`）。

每样本新建空临时目录作 cwd，跑完即删；env 只含 `PYTHONHASHSEED` / `PYTHONIOENCODING`，
不继承代理变量（DESIGN §7 exec 判定参数）。
"""
from __future__ import annotations

import subprocess
import sys
import tempfile

from pipeline.models import RejectEntry, StageConfig

STAGE = "verify_exec"
TIMEOUT_REASON = "timeout"
ERROR_REASON = "exec_error"
EXEC_TIMEOUT_S = 10
TAIL_MAX = 2048
NETWORK_GUARD = "python-level"
KNOWN_BYPASSES: tuple[str, ...] = (
    "子进程再起 Python（subprocess.run([sys.executable, '-c', ...])）绕过守卫",
    "os.system / os.popen 调用外部程序",
    "C 扩展直接调用网络 API",
    "直接读写已打开的 socket fd",
)
_ENV = {"PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8"}
_GUARD = """import socket as _socket


def _deny(*args, **kwargs):
    raise RuntimeError("verify_exec network guard: socket access denied")


_socket.socket = _deny
_socket.create_connection = _deny
"""


def _candidate(row: dict) -> object:
    for message in reversed(row.get("messages") or []):
        if isinstance(message, dict) and message.get("role") == "assistant":
            return message.get("content")
    return None


def _execute(code: str) -> dict:
    """在隔离 cwd + 最小 env + socket 守卫下执行一段代码，返回判定所需的原始读数。"""
    with tempfile.TemporaryDirectory(prefix="verify_exec_") as cwd:
        try:
            proc = subprocess.run(
                [sys.executable, "-c", _GUARD + "\n" + code],
                cwd=cwd,
                env=dict(_ENV),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=EXEC_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "timeout": True,
                "exit_code": None,
                "stdout": exc.stdout if isinstance(exc.stdout, str) else "",
                "stderr": exc.stderr if isinstance(exc.stderr, str) else "",
            }
        return {
            "timeout": False,
            "exit_code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }


def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]:
    kept: list[dict] = []
    rejects: list[RejectEntry] = []

    for row in rows:
        verifier = row.get("verifier")
        if not isinstance(verifier, dict) or verifier.get("type") != "exec":
            kept.append(dict(row))
            continue

        code = _candidate(row)
        if isinstance(code, str):
            result = _execute(code)
        else:
            result = {"timeout": False, "exit_code": None, "stdout": "",
                      "stderr": "missing assistant content"}

        if result["timeout"]:
            reason = TIMEOUT_REASON
        elif result["exit_code"] == 0:
            kept.append(dict(row))
            continue
        else:
            reason = ERROR_REASON

        rejects.append(RejectEntry(id=row["id"], stage=STAGE, reason=reason, evidence={
            "timeout_s": EXEC_TIMEOUT_S,
            "cwd_isolated": True,
            "network_guard": NETWORK_GUARD,
            "exit_code": result["exit_code"],
            "stdout_tail": result["stdout"][-TAIL_MAX:],
            "stderr_tail": result["stderr"][-TAIL_MAX:],
        }))

    return kept, rejects
