#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""未守卫导入窗口探针：`data_juicer.utils.lazy_loader` 在 shims 安装前被导入时是否触发安装副作用。

场景选择理由（对抗性）：`pipeline/lib/dj.py::install_shims()` 的第一步 `_guard_lazy_loader()`
本身就 `importlib.import_module("data_juicer.utils.lazy_loader")`——即**有一个 data_juicer 子模块
在守卫安装前被导入**。本探针在**不安装 shims** 的裸解释器里导入该模块，并用审计钩子监视
「起子进程 / 起 socket / 发 HTTP 请求」三类副作用，用于判定「守卫窗口内会静默下载 torch」这一
主张是否成立。

判据：watched 审计事件数 = 0 且 `torch` 未进入 `sys.modules` ⇒ 导入期不触发 `_install_package`。
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

WATCH = {
    "subprocess.Popen",
    "os.system",
    "os.exec",
    "os.posix_spawn",
    "socket.connect",
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "urllib.Request",
    "http.client.connect",
}

events: list[tuple[str, str]] = []


def _hook(event: str, args) -> None:
    if event in WATCH:
        events.append((event, repr(args)[:140]))


sys.addaudithook(_hook)

import data_juicer.utils.lazy_loader as lazy_loader  # noqa: E402

dj_mods = sorted(n for n in sys.modules if n.startswith("data_juicer"))
heavy_roots = sorted({n.split(".")[0] for n in sys.modules
                      if n.split(".")[0] in {"torch", "datasets", "transformers", "numpy", "pandas"}})
torch_loaded = "torch" in sys.modules

lines = [
    "## 未守卫导入窗口探针（data_juicer.utils.lazy_loader，shims 未安装）",
    f"utc = {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
    f"interpreter = {sys.executable}",
    f"module file = {lazy_loader.__file__}",
    f"data_juicer 子模块数 = {len(dj_mods)}",
    f"  {dj_mods}",
    f"heavy 顶层模块 = {heavy_roots}",
    f"torch in sys.modules = {torch_loaded}",
    f"watched 审计事件数 = {len(events)}",
]
for ev, arg in events:
    lines.append(f"  EVENT {ev} {arg}")
lines.append("")
lines.append("判定：" + ("PASS（导入期无安装副作用）" if not events and not torch_loaded
                        else "FAIL（导入期出现安装副作用）"))

out = Path(__file__).with_suffix(".readings.txt")
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
sys.exit(0 if not events and not torch_loaded else 1)
