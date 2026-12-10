# 02 整体架构

## 1. 分层视图

本仓的架构可以按「事实从哪里来、谁校验、谁消费」分成五层。

| 层 | 职责 | 代表文件 | 可变性 |
|---|---|---|---|
| L1 权威层（仓外） | 流程宪法、算力底座、密钥 | `F:\Spec_Workflow\SPEC_PROCESS.md`、`D:\RPC` | 本仓只读/指针 |
| L2 真值源层（仓内） | 记录事实：待办、证据、发现、决策、规格 | `docs/PROGRESS.md`、`docs/M7_EVIDENCE_LOG.md`、`docs/discoveries/README.md`、`spec/`、`sessions/*.jsonl` | 人工或执行器写入 |
| L3 门禁层 | 把事实与声明对齐，阻断不一致 | `scripts/dc_validator.py`、`m7_stats.py`、`repo_stats.py`、`degradation_gate.py`、`step_enforce.py` | 只读（`m7_stats --write` 例外） |
| L4 执行器层 | 执行流程动作并留下可重放事件 | `tools/spec_runner/spec_runner.py`、`scripts/spec_runner_adapter.py`、`scripts/sft_decision.py`、`scripts/sft_review.py` | 追加写事件流 / 写审查报告 |
| L5 派生视图层 | 从真值源机械生成，不承载事实 | `docs/CONSOLE.md`、`CODE_WIKI.md` 的 §9/§10、README 门面 | 可重新生成 |

关键约束：**依赖方向只能从 L5 → L2，不能反向**。视图可以引用真值源，真值源不得把视图当作依据。

## 2. 目录结构与职责

```
D:\SFT\
├── AGENTS.md                      流程摘要桥（指针 + 最小摘要，不含规则全文）
├── CODE_WIKI.md                   知识库索引 + §10 stats 机读块（视图声明登记处）
├── README.md                      门面（快速开始、目录、已知边界）
├── .pre-commit-config.yaml        5 道 hook 的装配
│
├── adr/                           架构决策记录（ASCII 文件名，避开锚点限制）
│   ├── ADR-0001-...md             规范载体三分：宪法指针 / 可执行件副本 / 差异就地登记
│   └── ADR-0002-...md             新增降级传播门禁
│
├── docs/
│   ├── PROGRESS.md                待办台账（真值源；12 个 P 行）
│   ├── M7_EVIDENCE_LOG.md         证据账本（真值源；样本表 + 分桶 + hits）
│   ├── discoveries/README.md      发现日志（真值源；DIS-100 起）
│   ├── CONSOLE.md                 控制台（派生视图；按需生成，当前仓内未落盘）
│   ├── dev-log/                   开发日志（4 篇）
│   ├── reviews/                   RULE-5 审查原文 + 判定（10 份）
│   └── code-wiki/                 本 Code Wiki
│
├── scripts/                       治理工具链（10 个 .py）
│   ├── dc_validator.py            文档契约校验（DC1-DC5 + R7）
│   ├── m7_stats.py                M7 账本校验 / hits 重生成
│   ├── repo_stats.py              视图层声明 vs 机械重数（只读）
│   ├── degradation_gate.py        降级传播门禁
│   ├── step_enforce.py            批次绑定 / 决策链完整性 / digest / evil merge
│   ├── console_gen.py             控制台生成器（纯派生）
│   ├── spec_map.py                feature ↔ P 映射唯一实现（纯函数库）
│   ├── spec_runner_adapter.py     Spec_Runner 接入壳（GATES 表 + sessions 注入）
│   ├── sft_decision.py            decision 事件写入器
│   └── sft_review.py              RULE-5 异构审查器（OpenRouter）
│
├── spec/                          规格文档（7 个 feature + 模板）
│   ├── templates/                 6 份模板（RESEARCH/DESIGN/IMPLEMENTATION/CHECKLIST/
│   │                              ADR/DECISION_MATRIX）
│   ├── sft-bootstrap/             P-001 骨架自举（四文档 + 决策 JSON）
│   ├── distributed-sft/           P-002 调研 + P-006 L0 设计
│   ├── a1-smoke-test/             P-008 A-1 冒烟测试设计
│   ├── domain-sft-pipeline/       P-010 分析 + P-012 七段设计
│   ├── runner-upgrade/            P-004 runner 升级决策
│   ├── degradation-gate/          P-011 降级门禁决策链
│   └── m7-hits-block/             M7 hits 块本仓差异说明
│
├── tests/                         当前为空（无被测新代码）
├── tmp/                           当前为空（临时区）
├── local/                         本地专属台账与代理调研（已 gitignore，不推送）
│
└── tools/spec_runner/
    ├── spec_runner.py             Spec_Runner v1.11.0（stdlib only）
    ├── README.md                  runner 命令面与约束
    └── sessions/                  16 个 append-only JSONL 事件流
```

## 3. 组件关系图

```
                    ┌────────────────────────────┐
                    │ F:\Spec_Workflow（权威源）  │
                    │ SPEC_PROCESS / 断言框架 /   │
                    │ 决策记录契约 / 模板          │
                    └─────────────┬──────────────┘
                                  │ 指针（不复制）
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
        ▼                         ▼                         ▼
┌───────────────┐        ┌────────────────┐        ┌────────────────┐
│ AGENTS.md     │        │ spec/templates/│        │ scripts/ 副本   │
│ 摘要桥         │        │ 6 份模板        │        │ 校验器语义      │
└───────────────┘        └────────────────┘        └────────────────┘

  真值源                              执行器                        派生视图
┌──────────────────┐          ┌─────────────────────┐        ┌─────────────────┐
│ PROGRESS.md      │──读──────▶│ console_gen.py      │───────▶│ CONSOLE.md      │
│ sessions/*.jsonl │──读──────▶│ (feature 视图/状态机)│        │ (按需生成)       │
│ spec/<f>/ 四文档  │──读──────▶│                     │        └─────────────────┘
│ CODE_WIKI §9     │──读──────▶│ spec_map.py（映射）  │
└──────────────────┘          └─────────────────────┘
        │                              ▲
        │                              │ 复用
        │                     ┌────────┴─────────┐
        │                     │ step_enforce.py  │
        │                     └────────┬─────────┘
        │                              │ 调 step-gate
        ▼                              ▼
┌──────────────────────────────────────────────────┐
│ tools/spec_runner/spec_runner.py v1.11.0         │
│  gate / run / status / replay / fork /           │
│  step-gate / step-enforce / verify-anchor /      │
│  anchor-audit / backflow-audit                   │
└──────────────────────────────────────────────────┘
        ▲                              │
        │ 写 decision                   │ gate 事件
┌───────┴────────┐          ┌──────────▼─────────────┐
│ sft_decision.py│          │ spec_runner_adapter.py │
│ 决策写入器      │          │ GATES 表 + 环境注入      │
└────────────────┘          └────────────────────────┘
```

## 4. 提交时数据流（pre-commit）

一次 `git commit` 实际发生的事：

```
git add <files>
   │
   ▼
pre-commit（5 道，按配置顺序）
   │
   ├─ 1. dc-validator      files: *.md（排除 .arc/）
   │     └→ 读 staged .md + 全仓 .md（namespace/version-ref 强制全仓）
   │        exit 0 才继续
   │
   ├─ 2. m7-stats          files: docs/M7_EVIDENCE_LOG.md
   │     └→ 解析 §1/§2/§5，算术 + 跨表 + hits 对账
   │
   ├─ 3. repo-stats        files: CODE_WIKI/README/hooks/docs/spec/adr/scripts
   │     └→ 读 CODE_WIKI §10 stats 块，机械重数七通道，对账 declared/patterns/lists
   │
   ├─ 4. degradation-gate  files: spec/ 与 docs/reviews/
   │     └→ 标识符降级语境 vs 结论语境
   │
   └─ 5. step-enforce      files: 四文档 + sessions/*.jsonl + PROGRESS.md
         └→ 解析本次变更属于哪个 P；校验 session 完整性；
            P≥137 时校验 finalize 的 per-file sha256 digest
```

任一 hook 非 0，提交被阻断。`pre-commit run --all-files` 会把全量匹配文件作为参数传入，因此 `step_enforce` 会再用 `git diff` 求交，避免把全量误判为本次变更（见 [03 §step_enforce](03-modules.md)）。

## 5. 运行期数据流（一次规格批次）

以新增一个 `P-0xx` 批次为例：

```
1. 登记批次
   docs/PROGRESS.md 增加 P 行（状态 pending，依据列链到 spec/<feature>/）

2. 建 session
   spec_runner.py gate/run 或 sft_decision.py
        └→ tools/spec_runner/sessions/sft-p0xx-<topic>-<yyyymmdd>.jsonl

3. 写四文档
   spec/<feature>/RESEARCH.md → DESIGN.md → IMPLEMENTATION.md → CHECKLIST.md
   每份带 front-matter 七字段

4. Review 门禁
   sft_review.py --target ... --mode research|design|consult
        └→ docs/reviews/<name>.review.md（审查原文）
        └→ docs/reviews/<name>.adjudication.md（逐条判定：成立/部分/不成立）

5. 写决策链
   sft_decision.py --session ... --file <decisions.json>
        └→ 每个 step 一条 decision 事件（research/design/implement/verify/finalize）

6. 校验
   step-gate --session ... --expect research design implement verify finalize
   verify-anchor --session ...          # 锚点真实存在
   step_enforce                         # 批次绑定 + session 完整性

7. 收口
   PROGRESS 状态改 done；M7 追加样本；discoveries 登记（如有）
   console_gen 刷新派生视图（可选）
```

## 6. 设计原则

| 原则 | 落地形态 | 反面教材（仓内已登记） |
|---|---|---|
| **单一真值源** | feature↔P 映射只有 `spec_map.py` 一份实现；M7 表头只有 M7 一处 | 两处实现同错（`spec_map` 旧语义被 PROGRESS 依据列劫持） |
| **声明 = 机械重数** | `repo_stats` 对账 `declared`；`m7_stats` 对账 `hits`；`dc_validator` 对账 §0/§10.1 | 手填数字与文件数漂移 |
| **只读优先** | 5 道门禁中 4 道纯只读；`m7_stats --write` 校验先行 + 写守卫 | 门禁改文件导致证据污染 |
| **失败关闭（fail-closed）** | git 失败 → exit 2；账本不可解析 → exit 2；digest 缺失 → 红线 | 坏行静默跳过 |
| **append-only 事件流** | `EventWriter` 只以 `mode="a"` 写；无 rewrite 路径 | 事件流被覆盖导致历史不可复现 |
| **异构审查** | `sft_review.py` 用非本地模型家族；审查者只标记不改写 | 同基座既写又审，盲区共享 |
| **差异就地登记** | 本仓与上游不同处写进 `spec/m7-hits-block/`、`AGENTS.md` 等 | 伪造「与上游一致」 |
| **显式缺口** | 派生不出就显示 `—`；未接的 hook 写进 README/AGENTS | 静默省略导致门禁恒绿 |

## 7. 真值源与派生视图的边界

### 真值源（可被引用，不可被机械覆盖）

- `docs/PROGRESS.md`：批次状态、依据、验收标准；
- `docs/M7_EVIDENCE_LOG.md` 的 §1/§2：样本与分桶（§5 hits 是机械生成，但契约上属于账本）；
- `docs/discoveries/README.md`：发现条目；
- `spec/<feature>/`：四文档与决策 JSON；
- `tools/spec_runner/sessions/*.jsonl`：执行轨迹与决策记录。

### 派生视图（可重新生成，不承载新事实）

- `docs/CONSOLE.md`：`console_gen.py` 的输出，纯派生、幂等写；
- `CODE_WIKI.md` §9：人工维护的文档索引（**映射第一来源**，但仍是索引而非事实）；
- `CODE_WIKI.md` §10：机器可读的视图声明（由 `repo_stats` 对账）；
- `README.md`：门面，允许滞后但不得声称已验证。

### 容易混淆的一处

`CODE_WIKI.md` 同时承担三种角色：人读索引（§9）、机读声明（§10）、仓库说明（§1-§3）。因此修改它时必须同时满足：

1. §9 的 `spec/<feature>/` 行与 `spec/` 实际目录一致；
2. §10 的 `declared` 七键与机械重数一致；
3. 正文里的计数措辞不触发 `repo_stats` 的模式库。

## 8. 已知架构缺口（如实登记）

| 缺口 | 影响 | 证据 |
|---|---|---|
| `console_gen.py` 的 session 读取硬编码 `specwf-p*.jsonl` | 本仓 `sft-p*.jsonl` 读不到 → 控制台的决策链/状态机视图为空 | `console_gen.py` L60 `SESSION_PID_RE`、L186 `glob("specwf-p*.jsonl")` |
| `console_gen.py` 未接入 pre-commit | 派生视图不会在提交时自动刷新；`docs/CONSOLE.md` 当前不存在 | `.pre-commit-config.yaml` 仅 5 道 hook |
| `tests/` 为空 | 治理脚本只有内嵌 selftest，没有独立 pytest 套件 | 目录实测为空 |
| Runner selftest 有 4 项依赖上游文档 | 在本仓跑得 79/83，4 项 verify-anchor 夹具指向不存在的上游文档 | 见 [05 §5.12](05-spec-runner.md) |
| README / AGENTS 门面滞后 | README 仍写 runner v1.0.0、4 道 hook；AGENTS 的缺口表仍写 hooks=4；实际为 v1.11.0、5 道 | 对比 `README.md`、`AGENTS.md` 与 `.pre-commit-config.yaml` |
| `docs/rework-graph.json` 不存在 | runner 的 fork 注册与 backflow-audit 会降级 exit 2 | `spec_runner.py` `registry_path()` 默认路径 |
| 锚点不接受非 ASCII 文件名 | 中文命名文档不能作为 evidence 锚点 | `spec_runner.py` L390/L394 字符类；DIS-102 |

这些缺口不是「待办清单的全部」，但都是读代码时最容易踩到的结构性事实。修复其中任何一项，需同步本 wiki 与 `CODE_WIKI.md`。
