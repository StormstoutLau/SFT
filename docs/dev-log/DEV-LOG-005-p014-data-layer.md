# DEV-LOG-005 — P-014 数据层最小闭环

> **日期**: 2026-12-14 · **批次**: P-014 · **档位**: T1（新增 `pipeline/` + `tests/`）
> **执行**: MiniMax-M3-Pro · **裁决**: Scott（鹏）
> **证据**: [CHECKLIST](../../spec/data-layer/CHECKLIST.md) §10 · [第三轮裁决](../reviews/p014-implementation.adjudication3.md) · [PROGRESS](../PROGRESS.md) · [M7](../M7_EVIDENCE_LOG.md)

## 做了什么

把路线总纲 §6 的数据层从设计落成可执行管线与测试：

1. `pipeline/` 8 阶段：normalize → contract → clean → dedup → decontam → verify_exec / verify_math → deliver。
2. `pipeline/lib/` 适配层：Data-Juicer shims、safe_math、recheck（独立 n-gram 复核）。
3. `tests/` 13 个测试文件，149 个用例可收集；`test_normalize.py` 10 passed（venv）。
4. `tools/probes/` 17 支探针与读数，覆盖依赖版本、DJ op、Pandera 嵌套、性能、红绿、Step 8 一致性、CHECKLIST 计数。
5. 四文档与五轮 RULE-5：RESEARCH 1 轮、DESIGN 1 轮、IMPLEMENTATION 3 轮；第三轮判定见 [adjudication3](../reviews/p014-implementation.adjudication3.md)。

## 关键决策

| 决策 | 理由 | 代价 |
|---|---|---|
| 钉 `py-data-juicer 1.6.3` | 1.6.4 于 2026-12-10 发布，未 probe | 少一个补丁版本 |
| venv 放仓外 `D:\SFT-env\data-layer` | 仓内 venv 会被 `dc_validator` 扫到 site-packages | 换机需重建环境 |
| 去污染复核不 import Data-Juicer | I-6 要求算法独立，不能用同一实现自证 | 自写后缀数组 n-gram 复核 |
| 收口第三轮 RULE-5 主动做 | 前两轮发现审查者侧与实现者侧均有形态 II | 多一轮 token 成本 |

## 问题与处置

| # | 问题 | 根因 | 处置 |
|---|---|---|---|
| 1 | 默认 `python` 3.13 收集 pytest 时 9 个 `data_juicer` 缺失错误 | 依赖装在仓外 3.12 venv，不在默认解释器 | 用 `D:\SFT-env\data-layer\Scripts\python.exe`；integration 8 passed in 259.95s；全量 149 passed in 597.24s（CI 超时建议 ≥900s） |
| 2 | CHECKLIST 版本引用写 v1.4，IMPLEMENTATION 已 v1.5 | Step 10 回写后未同步头部 | 改 v1.5 |
| 3 | M7 hits 仍停在 samples=15 / total=41 | 新增样本 #16 与 §6 明细后未重生成 | `m7_stats --write` → samples=16 / total=51 |
| 4 | CODE_WIKI §9 三行版本停在 v1.2/v1.3/v1.1 | P-014 文档升级后未同步索引 | 改 v1.3/v1.5/v1.3 |
| 5 | P-014 决策链只有 4/5（缺 finalize） | Step 10 收口未补 finalize 事件 | `sft_decision.py` 追加 finalize，step-gate 5/5 pass |
| 6 | `step_enforce` 读 INDEX 时 P-014 不在 PROGRESS | 全部改动未 staged | 收口时 `git add` 后重跑 |

## 门禁读数（收口修复后）

```
dc_validator     75 文件 / 40 契约 / 0 违规
m7_stats         0 违规（samples=16, form2_total=51）
repo_stats       0 违规（dev_logs 已同步为 5）
degradation_gate 74 文件 / 0 违规
step-gate        research→finalize 5/5 pass
```

## 遗留

- `DIS-103`：`verify-anchor` 对 `.readings.txt` 锚点仍判 HARD；本批不改 vendored runner。
- `U-17` / `U-20` / `U-21`：copyleft 闭包、recheck 候选库、`make_op` 唯一入口判据，下一批。
- 全量 pytest：**149 passed in 597.24s（9:57）**；`tests/test_integration.py` 8 passed in 259.95s（4:19）。600s 超时余量仅 2.8s，CI 建议 ≥900s。
- 三站离线重测：`blocked`，等集群恢复。
- `AGENTS.md` 指针仍写 `SPEC_PROCESS` v1.7.2，实际 v1.8.1；不在本批范围。
