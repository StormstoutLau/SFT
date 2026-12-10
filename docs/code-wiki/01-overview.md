# 01 项目总览

## 1. 一句话定位

`D:\SFT` 是一个**分布式微调工作区**：在 `D:\RPC` 的三机 Strix Halo 集群上研究「哪种形态的分布式微调可行、代价是什么」，并把研究过程固化成可审查、可重放的规格文档与证据链。

它不是训练框架，也不包含训练引擎。仓内实际代码全部服务于**规格治理**——文档契约、证据账本、视图对账、流程强制与事件流执行。

## 2. 要解决的问题

| 问题 | 本仓的回答 |
|---|---|
| `D:\RPC` 是推理集群、无训练代码，它的互联能力能支撑哪种训练？ | `spec/distributed-sft/`：调研 + L0（各站独立训练后合并）设计 |
| 在 AMD gfx1151 上能否训练？ | `spec/a1-smoke-test/`：六闸门冒烟测试设计（G0-G5） |
| 数理/编程/证明类数据的全流程怎么走？ | `spec/domain-sft-pipeline/`：七段流程设计 |
| 研究过程中「声明了未验证、结论却当已验证用」反复复发怎么办？ | `scripts/degradation_gate.py`：机械门禁 |
| 文档里的计数、版本、索引经常与事实不一致怎么办？ | `scripts/repo_stats.py` + `m7_stats.py`：声明 = 机械重数 |
| 决策过程无法复盘怎么办？ | Spec_Runner 的 append-only JSONL 事件流 + 决策链校验 |
| 同一基座既写又审、盲区共享怎么办？ | `sft_review.py` + RULE-5 异构基座审查 |

## 3. 两个工作平面

本仓的内容可以清楚分成两层，理解这一点是读懂仓库的关键。

### 3.1 治理工具链平面（可执行代码）

实际运行、可被门禁验证的部分：

- `scripts/` 下 10 个 Python 模块；
- `tools/spec_runner/` 下的 Spec_Runner v1.11.0；
- `.pre-commit-config.yaml` 的 5 道 hook；
- `tools/spec_runner/sessions/` 下 16 个事件流文件（截至快照）。

### 3.2 领域研究与设计平面（纸面制品）

不包含可执行训练代码，只包含调研、设计、决策与验收文档：

- `spec/distributed-sft/`：L0 方案设计（接口已定，实施待硬件）；
- `spec/a1-smoke-test/`：A-1 冒烟测试设计（六闸门，未实跑）；
- `spec/domain-sft-pipeline/`：七段流程设计（接口已定，未实跑）；
- `spec/sft-bootstrap/`：骨架自举的四文档与验收记录。

⚠ **不要把设计文档里的脚本名当成已存在的代码**。例如 `sft_split.py`、`sft_train1.py`、`sft_merge.py`、`sft_eval.py`、`smoke_a1.py` 目前都只是**设计中的落点**，仓内没有这些文件。当前 `scripts/` 只有治理工具。

## 4. 当前状态（2026-12-03 快照）

### 4.1 已实测

| 项 | 读数 | 命令 |
|---|---|---|
| 文档契约门禁 | 56 文件，0 违规（含本 wiki） | `python scripts\dc_validator.py --check-all` |
| M7 账本门禁 | 0 结果，0 违规 | `python scripts\m7_stats.py` |
| 视图层对账 | 0 违规（P3 提示 0） | `python scripts\repo_stats.py` |
| 降级传播门禁 | 56 文件，0 违规 | `python scripts\degradation_gate.py` |
| 批次绑定门禁 | `mode=nothing`，exit 0 | `python scripts\step_enforce.py` |
| Runner 版本 | `1.11.0` | `python tools\spec_runner\spec_runner.py --version` |
| Runner 自测 | **79/83 passed** | `python tools\spec_runner\spec_runner.py selftest` |
| 控制台视图 | 不存在（`--check` 报过期） | `python scripts\console_gen.py --check` |

Runner 的 4 个失败项（F30/F35/F36/F46）是**自测夹具依赖上游仓文档**所致（详见 [05 §5.12](05-spec-runner.md)），不是本仓运行逻辑崩溃；其余 79 项通过。

### 4.2 仓内登记但本快照未重测

| 项 | 登记内容 | 来源 |
|---|---|---|
| 三站在线状态 | 2026-11-11 ping 全不通，训练相关实测标 `blocked` | `AGENTS.md`、`docs/PROGRESS.md` |
| 互联吞吐 | USB4 实测 9.0~9.46 Gb/s ≈ 1.1 GB/s，无 RDMA | `spec/distributed-sft/RESEARCH.md` |
| 平台 | Ryzen AI Max+ 395 ×3 / 128 GB UMA / USB4 三角环 | `AGENTS.md` |
| 许可边界 | Unsloth 核心库 Apache-2.0，Studio UI AGPL-3.0 | `spec/distributed-sft/DESIGN.md` §5.5 |

### 4.3 台账规模

| 台账 | 规模 | 说明 |
|---|---|---|
| `docs/PROGRESS.md` | 12 个批次（P-001~P-012） | 待办真值源 |
| `docs/M7_EVIDENCE_LOG.md` | 9 个样本，形态 II 合计 14 | 证据账本 |
| `docs/discoveries/README.md` | 3 条（DIS-100/101/102） | 发现日志 |
| `adr/` | 2 份（ADR-0001/0002） | 架构决策 |
| `spec/` | 7 个 feature 目录 + 1 个模板目录 | 四文档管道 |
| `tools/spec_runner/sessions/` | 16 个 `.jsonl` | 事件流 |

## 5. 术语表

### 5.1 流程与制品

| 术语 | 含义 |
|---|---|
| **批次 / P 编号** | 一次工作单元，形如 `P-012`；在 `docs/PROGRESS.md` 登记一行 |
| **四文档管道** | `RESEARCH → DESIGN → IMPLEMENTATION → CHECKLIST`；偶数步（2/4/6/8/10）为 Review 门禁 |
| **feature** | `spec/<feature>/` 目录，承载某个主题的四文档 |
| **档位 T1 / T3** | T1 = 完整管线；T3 = 轻批。判定：改动路径与 `scripts/`、`tests/`、`tools/`、`.pre-commit-config.yaml` 的交集为空 → Layer-0 → T3；否则 T1 |
| **RULE-1** | 独立 pass：Review 不能与正文同次写完就自称通过，须有时序独立的复核 |
| **RULE-4** | 自查须标注视角；同基座自查只能标「自查（单视角）」 |
| **RULE-5** | 异构基座审查：reviewer 与 implementer 不同模型家族 |
| **ADD 审计** | 批次收口前的审计阶段（Phase 0-4），对齐设计、实施与验收 |

### 5.2 断言与证据

| 术语 | 含义 |
|---|---|
| **A 类** | 事实类断言，须有可核验来源 |
| **B 类** | 推断类断言，须给出推理链 |
| **C 类** | 判断/设计选择类，不必有外部来源，但须说明理由 |
| **E1** | 可重放命令（本快照真实执行） |
| **E2** | 运行时脚本取证（须附场景选择理由或对抗性场景） |
| **E3** | 静态读码行号（**强制绑 commit hash**，如 `L124@<hash>`） |
| **E4** | 盲区扫描 / 判断（须以「发现 N 项」语气，禁止裸 ✅） |
| **E5** | 推测（禁止出现在审计结论，只能进「未覆盖项」） |

### 5.3 门禁术语

| 术语 | 含义 |
|---|---|
| **DC1-DC5** | 文档契约五条：七字段 front-matter、type/status 词表、相对链接可解析、id 全仓唯一、版本引用一致 |
| **R7** | 「声明 = 机械重数」：文档里写的计数必须等于脚本数出来的数 |
| **M7** | 证据账本：每轮审查/审计一行样本 + 形态 II 分桶 + hits 机读块 |
| **形态 II** | 「精确-looking 低语义载荷字段」出错：版本号、章节号、数值常量、行号、计数、转述引文、映射闭合 |
| **降级传播** | 某标识符在降级语境被标未验证，却在结论语境被裸引用 |
| **stats 块** | `CODE_WIKI.md` §10 的机读 JSON，登记视图层声明与模式库 |
| **hits 块** | `docs/M7_EVIDENCE_LOG.md` §5 的机读 JSON，登记账本统计 |
| **session** | 一次 Spec_Runner 事件流，落 `tools/spec_runner/sessions/<sid>.jsonl` |
| **decision 事件** | 决策记录，八字段 + `metadata.step_id/step_seq/evidence` |

## 6. 边界与明确不做的事

| 不做 | 原因 |
|---|---|
| 不包含训练引擎 | 算力与训练栈在 `D:\RPC`；本仓只做调研、设计与证据 |
| 不复制 `SPEC_PROCESS.md` 等宪法文档 | ADR-0001：宪法用指针，避免第三副本与同步滞后 |
| 不改上游校验器语义 | `scripts/` 是上游副本；本仓差异就地登记 |
| 不伪造训练结论 | 三站离线期间，一切训练实测标 `blocked`，不预写结论 |
| 不把设计稿当实现 | 设计文档中的脚本落点不等于仓内已有文件 |
| 不手改 M7 hits 统计 | 由 `m7_stats.py --write` 机械重写 |
| 不推送 `local/` 与代理调研 | 含凭据与运维敏感信息，已在 `.gitignore` |

## 7. 相关入口

- 门面：[README.md](../../README.md)
- 知识库索引：[CODE_WIKI.md](../../CODE_WIKI.md)
- 流程摘要桥：[AGENTS.md](../../AGENTS.md)
- 待办台账：[docs/PROGRESS.md](../PROGRESS.md)
- 证据账本：[docs/M7_EVIDENCE_LOG.md](../M7_EVIDENCE_LOG.md)
- 发现日志：[docs/discoveries/README.md](../discoveries/README.md)
