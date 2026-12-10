# D:\SFT Code Wiki

> **快照日期**: 2026-12-03
> **快照基线**: `282f92c`（P-012 七段全流程定形）+ 工作树未提交改动
> **阅读对象**: 需要理解、维护或扩展本仓工具链与规格体系的工程师／研究者
> **权威边界**: 本 wiki 解释「仓内实际有什么、怎么跑、怎么连」；流程规则的最终权威源仍是 `F:\Spec_Workflow\SPEC_PROCESS.md`（见 [ADR-0001](../../adr/ADR-0001-spec-carrier-pointer-not-copy.md)）

---

## 1. 这套文档回答什么

本仓不是训练引擎，而是一个**分布式微调工作区**：算力底座在 `D:\RPC` 三机集群，本仓负责调研、设计、规格管线和证据门禁。因此 Code Wiki 的重心是：

1. **工具链架构**——10 个 Python 脚本 + 1 个 Spec_Runner + 5 道 pre-commit 门禁如何协作；
2. **真值源与派生视图**——哪些文件是事实来源，哪些只是机器生成的视图；
3. **模块与 API**——每个脚本的职责、输入输出、退出码、关键类与函数；
4. **运行方式**——从零安装、健康检查、按批次推进的完整命令面；
5. **依赖关系**——仓内依赖、跨仓依赖、外部服务与失效模式。

不在本 wiki 范围内：训练算法细节、`D:\RPC` 集群运维手册、上游 Spec_Workflow 的规则全文。

## 2. 阅读路径

| 你的目的 | 建议顺序 |
|---|---|
| 第一次接触本仓 | [01 总览](01-overview.md) → [02 架构](02-architecture.md) → [03 模块](03-modules.md) |
| 要改代码/查函数 | [03 模块](03-modules.md) → [04 关键类与函数](04-key-api.md) → [05 Spec_Runner](05-spec-runner.md) |
| 要跑起来 | [07 运行手册](07-running.md)（含实测读数与故障排查） |
| 要新增一个批次 | [06 工作流](06-workflow.md) → [07 运行手册 §7.9](07-running.md) |
| 要排查依赖/环境 | [08 依赖关系](08-dependencies.md) |
| 要理解台账/事件/JSON 结构 | [09 数据与制品](09-data-artifacts.md) |

## 3. 文档地图

| 文档 | 内容 | 主要读者 |
|---|---|---|
| [01-overview.md](01-overview.md) | 项目定位、两个工作平面、当前状态、术语表、边界 | 所有人 |
| [02-architecture.md](02-architecture.md) | 分层架构、数据流、目录契约、设计原则、架构缺口 | 架构/维护者 |
| [03-modules.md](03-modules.md) | 12 个模块的职责、输入输出、退出码、依赖 | 开发者 |
| [04-key-api.md](04-key-api.md) | 关键类、数据类、函数签名与行为说明 | 开发者 |
| [05-spec-runner.md](05-spec-runner.md) | 事件流模型、命令面、决策链、锚点、返工图 | 流程维护者 |
| [06-workflow.md](06-workflow.md) | 10 步规格流程、批次档位、断言/证据分级、RULE-5 | 流程使用者 |
| [07-running.md](07-running.md) | 安装、健康检查、命令配方、批次操作清单、故障排查 | 运维/执行者 |
| [08-dependencies.md](08-dependencies.md) | 运行时依赖、跨仓依赖、版本矩阵、失效模式 | 运维/架构 |
| [09-data-artifacts.md](09-data-artifacts.md) | 台账、事件、决策、stats/hits、规格四文档的数据契约 | 所有人 |

## 4. 一页纸系统摘要

```
                       ┌──────────────────────────────────────────┐
                       │  权威源（仓外）                            │
                       │  F:\Spec_Workflow\SPEC_PROCESS.md        │
                       │  D:\RPC 三机集群（算力 + secrets）         │
                       └───────────────┬──────────────────────────┘
                                       │ 指针引用（不复制宪法）
┌──────────────────────────────────────▼──────────────────────────────────────┐
│ D:\SFT                                                                       │
│                                                                              │
│  真值源                         门禁（pre-commit ×5）              派生视图    │
│  ├ docs/PROGRESS.md       ──┐   ├ dc_validator   （文档契约）  ──┐           │
│  ├ docs/M7_EVIDENCE_LOG.md ─┤   ├ m7_stats       （证据账本）    ├→ CONSOLE.md │
│  ├ docs/discoveries/       ─┤   ├ repo_stats     （声明=重数）    │  （派生）   │
│  ├ spec/<feature>/ 四文档   ─┼─→ ├ degradation_gate（降级传播）    │           │
│  └ tools/.../sessions/*.jsonl┘   └ step_enforce   （批次绑定）   ──┘           │
│                                                                              │
│  执行器：tools/spec_runner/spec_runner.py v1.11.0（事件流 = 状态）           │
│  接入壳：scripts/spec_runner_adapter.py（GATES 表 + sessions 注入）           │
│  审查臂：scripts/sft_review.py（OpenRouter 异构基座，RULE-5）                 │
│  决策写入口：scripts/sft_decision.py（补 runner CLI 缺口）                    │
└──────────────────────────────────────────────────────────────────────────────┘
```

**一句话**：规格文档是产品，校验器是质量门，Spec_Runner 是留痕执行器；三者通过「真值源 → 机械重数 → 派生视图」的单一方向连接。

## 5. 约定

- **路径书写**：仓内路径使用 `/` 分隔；Windows 实际执行时 PowerShell 同样接受 `/`，文中示例多用 `\` 以贴合本机习惯。
- **证据分级**：`E1` 可重放命令 / `E2` 运行时取证 / `E3` 静态读码（须绑 commit） / `E4` 盲区扫描或判断 / `E5` 推测（禁止入审计结论）。跨仓读数须确认口径——`D:\RPC` 的 `E1-E4` 是**会话来源**分级，语义不同。
- **标识符写法**：本 wiki 中 `A-1`、`B9`、`C-4` 这类条目一律放在反引号内，表示**指针引用**而非结论；这也与 `degradation_gate` 的判据一致。
- **「实测」字样**：仅用于本次快照真实执行过的命令；其余标「仓内登记」并给出来源。

## 6. 维护本 wiki

- 代码改动导致职责/接口变化时，同步修改 `03-modules.md` 与 `04-key-api.md`。
- 新增门禁或命令时，同步 `07-running.md` 与 [CODE_WIKI.md](../../CODE_WIKI.md) 的 §11 索引。
- 本 wiki 文件**不带 front-matter**，因此不进入 DC 契约（`dc_validator` 会显示 `[skip] 不在 DC 契约范围`）；这是与 README/CODE_WIKI 相同的处理方式。
- 修改后至少运行：

```powershell
python scripts\dc_validator.py --check-all
python scripts\m7_stats.py
python scripts\repo_stats.py
python scripts\degradation_gate.py
python scripts\step_enforce.py
```
