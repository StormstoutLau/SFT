# 08 依赖关系

## 1. 运行时依赖：Python 标准库

本仓治理脚本与 Spec_Runner **零第三方依赖**（stdlib only）。逐模块 import 清单：

| 模块 | 标准库 import | 本地 import |
|---|---|---|
| `dc_validator.py` | argparse, os, re, sys, dataclasses；selftest 内 shutil, tempfile | — |
| `m7_stats.py` | argparse, datetime, json, os, re, sys, dataclasses | — |
| `repo_stats.py` | argparse, json, os, re, sys, tempfile, shutil, dataclasses | — |
| `degradation_gate.py` | argparse, os, re, sys | — |
| `step_enforce.py` | argparse, hashlib, json, re, subprocess, sys, dataclasses, pathlib | `spec_map` |
| `console_gen.py` | argparse, ast, json, os, re, subprocess, sys, tempfile, dataclasses, pathlib | `spec_map` |
| `spec_map.py` | re | — |
| `spec_runner_adapter.py` | argparse, os, subprocess, sys, datetime, pathlib | — |
| `sft_decision.py` | argparse, json, sys, pathlib | `spec_runner`（EventWriter, sessions_dir） |
| `sft_review.py` | argparse, json, os, sys, urllib.error, urllib.request, pathlib | — |
| `spec_runner.py` | argparse, json, os, re, subprocess, sys, time, urllib.request, datetime, pathlib | — |

**供应链含义**：

- 没有 `requirements.txt` / `pyproject.toml` / lockfile；
- 没有 pip 安装步骤；
- 没有第三方包升级导致的漂移面；
- 审计只需读 Python 源码。

## 2. 开发与运行工具

> 下表版本来自 `spec/sft-bootstrap/IMPLEMENTATION.md` 的 E1 核验（2026-11-11）；本快照只重测了 runner 版本与门禁读数，未重跑 `python --version` / `git --version` / `pip list`。

| 工具 | 实测版本 | 用途 | 缺失影响 |
|---|---|---|---|
| Python | 3.13.5 | 运行所有脚本 | 全部不可用 |
| git | 2.53.0.windows.2 | `step_enforce`、`console_gen`、runner 快照、提交 | 相关命令 fail-closed / 降级 |
| pre-commit | 4.7.0 | 提交时自动跑 5 道 hook | 只能手工跑门禁 |
| pytest | 8.3.4（可选） | 本仓未使用 | 无 |
| mypy | 1.14.1（可选） | 本仓未使用 | 无 |
| black | 24.10.0（可选） | 本仓未使用 | 无 |

## 3. 跨仓依赖

### 3.1 依赖矩阵

| 外部对象 | 路径/端点 | 依赖类型 | 使用方 | 不可用时的行为 |
|---|---|---|---|---|
| Spec_Workflow 宪法 | `F:\Spec_Workflow\SPEC_PROCESS.md` v1.7.2 | 指针（不复制） | 人读、AGENTS.md | 本仓自述不完整；规则判断须回源 |
| 断言框架 | `F:\Spec_Workflow\docs\ASSERTION_EVIDENCE_FRAMEWORK.md` v1.4.2 | 指针 | M7/证据分级 | 同上 |
| 决策记录契约 | `F:\Spec_Workflow\docs\DECISION_RECORD_CONTRACT.md` | 指针 | `sft_decision` / runner | 同上 |
| 上游模板 | `F:\Spec_Workflow\spec\templates\` | 副本 | `spec/templates/` | 本仓有本地副本，可独立改 |
| 旧 Runner | `F:\Spec_Runner` | 冻结存档 | 无（P-004 后改用本仓副本） | 无影响 |
| 算力集群 | `D:\RPC` 三站（A/B/C） | 运行时/证据来源 | 领域设计、训练实测 | 训练相关全部 `blocked` |
| 集群管理面 | `D:\RPC\ops\cluster.py` | 运行时 | 未来的编排/卸载 | 设计只声明需求，不实现 |
| OpenRouter 密钥 | `D:\RPC\secrets\openrouter.key` | 运行时 | `sft_review.py` | 审查不可用 |
| 集群密钥配置 | `D:\RPC\secrets\openrouter.conf` | 参考 | 默认模型来源 | 可用 `--model` 覆盖 |
| OpenRouter API | `https://openrouter.ai/api/v1` | 网络 | `sft_review.py` | HTTP 失败 exit 1 |
| 本地 LLM 端点 | 运行期注入（`SR_ENDPOINT` 等） | 网络 | runner `run` | 预检失败 exit 1 |

### 3.2 依赖方向

```
F:\Spec_Workflow  ──指针──▶  AGENTS.md / 文档判断
        │
        └──副本──▶  spec/templates/ 与 scripts/ 校验器（复制后独立）

D:\RPC  ──证据/算力──▶  spec/ 领域设计
   │
   └──secrets──▶  sft_review.py  ──HTTPS──▶ OpenRouter

D:\SFT 内部：
  spec_map ◀── step_enforce
      ▲
      └────── console_gen

  spec_runner ◀── sft_decision（import EventWriter）
      ▲
      └────── spec_runner_adapter（subprocess）
      ▲
      └────── step_enforce（subprocess step-gate）
```

**关键约束**：本仓对 `F:\Spec_Workflow` 是**指针依赖**，不是代码依赖；上游不可达时门禁仍能跑，但「规则是否最新」无法自证。

## 4. 文件级数据依赖

| 消费者 | 读取 | 写入 |
|---|---|---|
| `dc_validator` | 全仓 `.md` | — |
| `m7_stats` | `docs/M7_EVIDENCE_LOG.md` | 同文件（仅 `--write`，仅 hits 块） |
| `repo_stats` | `CODE_WIKI.md`、`docs/PROGRESS.md`、`docs/M7_EVIDENCE_LOG.md`、`docs/discoveries/README.md`、`.pre-commit-config.yaml`、`spec/`、`adr/`、`scripts/` | — |
| `degradation_gate` | 全仓 `.md` | — |
| `step_enforce` | `docs/PROGRESS.md`、`CODE_WIKI.md`、`sessions/*.jsonl`、`spec/<f>/` 四文档、git 对象 | — |
| `console_gen` | `docs/PROGRESS.md`、`sessions/`、`spec/`、`CODE_WIKI.md`、`.pre-commit-config.yaml`、`scripts/*.py`、`docs/rework-graph.json`（可选） | `docs/CONSOLE.md` |
| `spec_runner` | `sessions/*.jsonl`、`docs/rework-graph.json`（可选）、环境变量 | `sessions/*.jsonl`（append）、可选 git commit |
| `sft_decision` | 输入 JSON、`sessions/` | `sessions/*.jsonl` |
| `sft_review` | 被审文档、上下文文档、key 文件 | `--out` 指定的 review 文件 |
| `spec_runner_adapter` | 环境变量、GATES 表 | 通过 runner 间接写 sessions |

## 5. 版本矩阵

| 组件 | 版本/值 | 证据 |
|---|---|---|
| Python | 3.13.5 | `IMPLEMENTATION.md` 环境核验（E1） |
| git | 2.53.0.windows.2 | 同上 |
| pre-commit | 4.7.0 | 同上 |
| Spec_Runner | 1.11.0 | `spec_runner.py --version`（E1，本次快照） |
| SPEC_PROCESS | 1.7.2 | 上游 front-matter（E3） |
| ASSERTION_EVIDENCE_FRAMEWORK | 1.4.2 | 上游 front-matter（E3） |
| 本仓 Python 脚本 | 10 个 | `repo_stats` 机械重数 |
| pre-commit hooks | 5 道 | `.pre-commit-config.yaml` |

## 6. 缺失依赖的失效模式

| 缺失项 | 表现 | 是否静默 |
|---|---|---|
| `F:\Spec_Workflow` 不可达 | 文档中的指针悬空；规则判断无回源 | 否（人可感知） |
| `D:\RPC` 三站离线 | 训练/传输实测无法进行 | 否（登记为 `blocked`） |
| `D:\RPC\secrets\openrouter.key` 缺失 | `sft_review.py` 立即报错退出 | 否 |
| LLM 端点不可达 | runner `run` 先写 `endpoint_unreachable` 再 exit 1 | 否 |
| `docs/rework-graph.json` 缺失 | `fork` 注册不可用；`backflow-audit` exit 2 | 否（显式降级） |
| git 不可用 | `step_enforce` exit 2；`console_gen --stage` 无法暂存（只读生成仍可用） | 否（fail-closed） |
| pre-commit 未安装 | 提交不跑门禁 | **是**（最危险；需人工记得跑） |
| `docs/CONSOLE.md` 未生成 | `console_gen --check` exit 1 | 否 |

## 7. 离线可用性评估

| 场景 | 可用的部分 | 不可用的部分 |
|---|---|---|
| 完全离线（无 `F:`、无 `D:\RPC`、无网） | 五道门禁、runner 本地命令、`console_gen`、所有文档阅读 | `sft_review`、runner `run`、训练实测 |
| 仅 `D:\RPC` 不可达 | 全部治理工具链 | 训练/传输实测；`sft_review` 若无本地 key 也不可用 |
| 仅 `F:` 不可达 | 全部脚本与门禁 | 规则回源、宪法全文 |
| 仅网络不可达 | 全部本地脚本 | OpenRouter 审查；本地 LLM 端点若在本机则仍可用 |

## 8. 依赖治理建议

1. **不要把 Python 第三方包引入门禁**：会破坏「离线可跑 + 零供应链」的现有属性。
2. **不要把 `F:\Spec_Workflow` 的规则复制进来**：ADR-0001 已裁决指针；复制会产生第三副本。
3. **`D:\RPC` 的密钥只运行时读**：`sft_review.py` 已如此实现，不要改成配置文件入库。
4. **新增跨仓依赖时登记失效模式**：本文件的 §6 是清单，新增一行比口口相传可靠。
5. **`console_gen` 接 `sft-` 前缀前不要接 pre-commit**：否则每次提交都会生成一个缺数据的控制台。
