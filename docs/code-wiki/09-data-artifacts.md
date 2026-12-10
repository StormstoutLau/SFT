# 09 数据与制品契约

本文件描述仓内各类「有结构」的文件：谁写、谁读、字段是什么、如何保持一致。

## 1. 真值源清单

| 制品 | 路径 | 写入方 | 读取方 | 是否机器生成 |
|---|---|---|---|---|
| 待办台账 | `docs/PROGRESS.md` | 人 | `console_gen`、`step_enforce`、`repo_stats` | 否 |
| 证据账本 | `docs/M7_EVIDENCE_LOG.md` | 人（§1/§2）+ `m7_stats --write`（§5） | `m7_stats`、`repo_stats` | 部分 |
| 发现日志 | `docs/discoveries/README.md` | 人 | `repo_stats` | 否 |
| 规格四文档 | `spec/<feature>/*.md` | 人 | `dc_validator`、`degradation_gate`、`step_enforce` | 否 |
| 决策输入 | `spec/<feature>/decisions.json` | 人 | `sft_decision` | 否 |
| 事件流 | `tools/spec_runner/sessions/*.jsonl` | `EventWriter` | runner、`step_enforce`、`console_gen` | 是 |
| 审查原文 | `docs/reviews/*.review.md` | `sft_review` | 人 | 是 |
| 审查判定 | `docs/reviews/*.adjudication.md` | 人 | 人、M7 | 否 |
| 视图声明 | `CODE_WIKI.md` §10 `stats` 块 | 人 | `repo_stats` | 否（但被机械对账） |
| 控制台 | `docs/CONSOLE.md` | `console_gen` | 人 | 是 |

## 2. `docs/PROGRESS.md`

### 2.1 front-matter

```yaml
---
id: SFT-PROGRESS
type: process-spec
version: 1.0
status: active
date: 2026-11-11
depends: [ADR-0001]
upstream: null
---
```

### 2.2 表格结构

六列：

```
| ID | 事项 | 依据 | 状态 | 优先级 | 验收标准 |
```

- `ID`：`P-\d{3}`；
- `依据`：常含 `spec/<feature>/` 链接——这也是 `spec_map` 的**兜底映射来源**；
- `状态`：`pending` / `in-progress` / `blocked` / `done`（词表固定）；
- `优先级`：`P0` / `P1` / `P2`；
- `验收标准`：逐项可判的读数或链接。

### 2.3 当前规模

12 行：`P-001` ~ `P-012`。`repo_stats` 的 `declared.progress_tasks` 必须等于 12。

### 2.4 状态语义

| 状态 | 含义 |
|---|---|
| `pending` | 已登记未开工 |
| `in-progress` | 正在做 |
| `blocked` | 被外部条件阻塞（如三站离线） |
| `done` | 已完成；**只覆盖它真正完成的范围** |

## 3. `docs/M7_EVIDENCE_LOG.md`

### 3.1 front-matter

```yaml
---
id: SFT-M7
type: process-spec
version: 1.0
status: active
date: 2026-11-11
depends: [SFT-PROGRESS]
upstream: "F:\\Spec_Workflow\\docs\\M7_EVIDENCE_LOG.md"
---
```

### 3.2 §1 样本登记表（7 列）

```
| # | 日期 | 载体 | 审查配置 | 发现 | 形态II复发 | 来源 |
```

- `发现` 字段支持 `10（3P1+5P2+2P3）` 这种复合写法；
- `形态II复发` 字段支持 `2（计数/行号）`；
- 每轮审查/审计追加一行。

### 3.3 §2 形态 II 分桶（9 列）

```
| 载体 \ 字段类型 | 版本号 | 章节号 | 数值常量 | 行号 | 计数 | 转述引文 | 映射闭合 | 小计 |
```

七类字段 + 小计；末行 `合计` 必须等于各列之和。

### 3.4 §5 hits 块

```json
{
  "samples": 9,
  "form2_by_field": {
    "version": 1, "section": 8, "constant": 1, "line": 1,
    "count": 1, "quote": 1, "mapping": 1
  },
  "form2_total": 14,
  "form2_pre_ledger": 0,
  "form2_from_samples": 14,
  "findings": {"p1": 12, "p2": 27, "p3": 9, "unlabeled": 0, "cells_nonstandard": 0}
}
```

不变量：

```
form2_total = form2_pre_ledger + form2_from_samples
form2_total = Σ form2_by_field
samples     = §1 行数
各字段      = §2 机械重数
```

`form2_pre_ledger` 是**声明量**（建账前遗留），不参与逐项比对，只受跨表约束。

## 4. `docs/discoveries/README.md`

### 4.1 front-matter

```yaml
---
id: SFT-DISCOVERIES
type: process-spec
version: 1.0
status: active
date: 2026-11-11
depends: []
upstream: "F:\\Spec_Workflow\\docs\\discoveries\\README.md"
---
```

### 4.2 条目格式（五列）

```
| id | 状态 | 一句话 | 证据锚点 | 潜在论文? |
```

| 状态 | 含义 |
|---|---|
| `open` | 已识别裂缝，未解决 |
| `resolved` | 已有反例 + 理论解释 |
| `toolized` | 方法论已落地为可执行工具 |

**编号空间**：本仓从 `DIS-100` 起。当前 3 条：

| id | 状态 | 主题 |
|---|---|---|
| DIS-100 | open | 跨仓状态声明漂移（README 声明 ≠ git 活动状态） |
| DIS-101 | open | 上游门禁件的隐式自举假设（前缀/事件硬编码） |
| DIS-102 | resolved | 锚点语法不接受非 ASCII 文件名（策略层规避） |

## 5. `spec/<feature>/` 四文档

### 5.1 front-matter 七字段

```yaml
---
id: <feature>-RESEARCH        # 或 -DESIGN / -IMPLEMENTATION / -CHECKLIST
type: design
version: 1.0
status: draft
date: 2026-11-12
depends: [<上游文档 id>]
upstream: null
---
```

### 5.2 文档类型与命名

| 步骤 | 文件 | id 后缀 |
|---|---|---|
| Step 1-2 | `RESEARCH.md` | `-RESEARCH` |
| Step 3-4 | `DESIGN.md` | `-DESIGN` |
| Step 5-6 | `IMPLEMENTATION.md` | `-IMPLEMENTATION` |
| Step 7-8 | `CHECKLIST.md` | `-CHECKLIST`（或 `-CHECKLIST-FUNC` 等变体） |

### 5.3 状态词表

| 类型 | 允许 status |
|---|---|
| `design`（一般） | draft / in-review / verified / superseded |
| `design` + id 含 `CHECKLIST` 段 | pending / accepting / accepted |

### 5.4 当前 feature 目录

| feature | 内容 | 批次 |
|---|---|---|
| `sft-bootstrap/` | 骨架自举四文档 + 决策 JSON | P-001 |
| `distributed-sft/` | 调研 + L0 设计 + 决策 JSON | P-002 / P-006 |
| `a1-smoke-test/` | A-1 冒烟测试设计 | P-008 |
| `domain-sft-pipeline/` | 全流程分析 + 七段设计 | P-010 / P-012 |
| `runner-upgrade/` | runner 升级决策 | P-004 |
| `degradation-gate/` | 降级门禁决策链 | P-011 |
| `m7-hits-block/` | M7 hits 本仓差异说明 | P-001 |

## 6. 事件流（`sessions/*.jsonl`）

### 6.1 行 schema

```json
{
  "ts": "2026-11-12T14:01:38+08:00",
  "seq": 1,
  "session": "sft-p001-bootstrap-20261112",
  "source": "assistant",
  "model": null,
  "provider": null,
  "event": "decision",
  "input": { "...": "..." },
  "output": null,
  "gate": null
}
```

### 6.2 decision 事件的 `input`

```json
{
  "category": "progress_ruling",
  "scenario": "用户令……而 D:\\SFT 是空目录……",
  "reasoning": "三处发现均经实测……",
  "outcome": "确立三条裁决前提……",
  "confidence": 0.9,
  "entities": ["F:\\Spec_Workflow", "D:\\SFT"],
  "decision_maker": "Claude Opus 5 + Scott",
  "metadata": {
    "step_id": "research",
    "step_seq": 1,
    "evidence": [
      {"grade": "E1", "anchor": "spec/sft-bootstrap/RESEARCH.md §3.1"},
      {"grade": "E3", "anchor": "spec/sft-bootstrap/RESEARCH.md §3.2"}
    ]
  }
}
```

### 6.3 不变量

- `seq` 从 1 单调递增；
- `session` 与文件名一致；
- `llm_request` / `llm_response` 的 `model` 和 `provider` 非空；
- `gate` 事件带 `{name, cmd, exit, verdict, stdout_tail}`；
- 文件只追加，不改写。

## 7. `decisions.json`（写入器的输入）

与事件流中的 `input` 同构，但更扁平：

```json
[
  {
    "step_id": "research",
    "step_seq": 1,
    "category": "progress_ruling",
    "decision_maker": "Claude Opus 5 + Scott",
    "entities": ["F:\\Spec_Workflow"],
    "scenario": "...",
    "reasoning": "...",
    "outcome": "...",
    "evidence": [
      {"grade": "E1", "anchor": "spec/x/RESEARCH.md §3.1"}
    ]
  }
]
```

`confidence` 可省略（默认 0.9）；`evidence` 必须非空，每项有 `grade` + `anchor`。

## 8. `CODE_WIKI.md` §10 `stats` 块

### 8.1 结构（节选，`doc_registry` 实际 11 条）

```json
{
  "pattern_lib_version": 1,
  "carriers": {
    "living": ["CODE_WIKI.md", "docs/discoveries/README.md", "docs/PROGRESS.md"],
    "facade": ["README.md"]
  },
  "patterns": [
    {"id": "PT-11", "regex": "P-(\\d{3})~P-(\\d{3})", "truth": "fs.progress_tasks", "group": 2},
    {"id": "PT-6B", "regex": "架构决策记录（([一二三四五六七八九十\\d]+)份", "truth": "fs.adr_files", "scope": ["CODE_WIKI.md"]}
  ],
  "declared": {
    "spec_feature_dirs": 7,
    "adr_files": 2,
    "dev_logs": 4,
    "scripts": 10,
    "templates": 6,
    "hooks": 5,
    "progress_tasks": 12
  },
  "view_layer_samples": [],
  "doc_registry": [
    {"label": "ADR-0001", "path": "adr/ADR-0001-spec-carrier-pointer-not-copy.md"},
    {"label": "PROGRESS", "path": "docs/PROGRESS.md"}
  ]
}
```

### 8.2 字段语义

| 字段 | 含义 |
|---|---|
| `pattern_lib_version` | 模式库版本；≥2 时启用 drift-gate 缺口报告 |
| `carriers.living` | 活载体：逐行扫描模式，命中值 ≠ 真值 → P2 |
| `carriers.facade` | 门面：用 baseline 快照比对，滞后 → P3 |
| `patterns[].truth` | 绑定的真值键；`key1` 与 `key2` 用竖线连接表示双键 |
| `patterns[].scope` | 限定载体；空 = 全载体 |
| `patterns[].group` | 捕获组索引 |
| `declared` | 七个人工声明，必须等于机械重数 |
| `view_layer_samples` | 视图层样本编号（用于百分比口径） |
| `doc_registry` | §9 行 label → 文档路径；用于版本对账 |

### 8.3 真值键（封闭枚举）

```
fs.spec_feature_dirs / fs.adr_files / fs.dev_logs / fs.scripts /
fs.templates / fs.hooks / fs.progress_tasks
hits.samples / hits.form2_total
dis.range_min / dis.range_max
derived.view_layer_total / derived.view_layer_pct
```

## 9. 审查制品

### 9.1 `*.review.md`（审查原文）

```markdown
<!-- reviewer=nvidia/nemotron-3-ultra-550b-a55b:free provider=openrouter mode=design target=... tokens=... -->

### 发现 1
- 位置：<章节号或原文片段>
- 级别：P1 / P2 / P3
- 问题：...
- 依据：...
```

首行注释由 `sft_review.py` 自动写入，记录审查者、模式、目标与用量。

### 9.2 `*.adjudication.md`（判定）

front-matter：`type: design`、`status: in-review`。正文典型结构：

1. 判定汇总（成立 / 部分成立 / 不成立 条数）；
2. 成立项逐条：发现编号、判定、处置、回写位置；
3. 部分成立项：哪部分成立、哪部分驳回；
4. 不成立项：审查者错在哪；
5. 总评与元教训。

**关键纪律**：review 原文不能当判定；判定必须逐条给理由。

## 10. 领域设计中的未来制品（尚未实现）

以下制品在 `spec/` 的设计文档中有契约，但仓内**没有对应代码**，属于未来实施对象：

| 制品 | 定义处 | 结构要点 |
|---|---|---|
| `split-manifest.json` | `distributed-sft/DESIGN.md` §6.1 | strategy / seeds / shards（n、sha256、domain_hist）/ iid_verified / chi2_p |
| `eval/verdict.json` | 同上 §6.2 | 三臂 × 指标 + 判据结论 |
| `source-manifest.json` | `domain-sft-pipeline/DESIGN.md` §4.1 | 每条记录 provenance + license + 抓取日 |
| `reject-log.jsonl` | 同上 §4.2 | 被过滤样本 + 拒绝原因 |
| `verify-report.json` | 同上 §3.2 | 验证器统计与判据读数 |
| `evidence/a1/<station>-g<N>-<date>/` | `a1-smoke-test/DESIGN.md` §7 | verdict.json / env-fingerprint.json / stdout.log / stderr.log / metrics.jsonl |
| `load-check.json` | `domain-sft-pipeline/DESIGN.md` §3.2 | 导出后加载检查 |

⚠ 这些不是「已存在但没找到」的文件；仓内确实没有。设计文档中的脚本名同理。

## 11. 制品生命周期

### 11.1 文档状态

```
draft ──▶ in-review ──▶ verified
  │            │
  └────────────┴──▶ superseded
```

CHECKLIST 用另一条轴：

```
pending ──▶ accepting ──▶ accepted
```

### 11.2 批次状态

```
pending ──▶ in-progress ──▶ done
                 │
                 └──▶ blocked（外部条件）
```

### 11.3 一轮审查的制品顺序

```
文档 vN
  → review.md（异构审查原文）
  → adjudication.md（逐条判定）
  → 文档 vN+1（按成立项修订）
  → M7 追加样本
  → PROGRESS 状态更新
```

## 12. 一致性规则（改一处要同步哪些）

| 你改了 | 必须同步 |
|---|---|
| `spec/<feature>/` 四文档 front-matter | `CODE_WIKI.md` §9 的版本号（若有登记）；`doc_registry` 对账 |
| 新增 `spec/<feature>/` 目录 | `CODE_WIKI.md` §2.1 树 + §9 索引行；`stats.declared.spec_feature_dirs` |
| 新增 `adr/*.md` | `stats.declared.adr_files` |
| 新增 `docs/dev-log/*.md` | `stats.declared.dev_logs` |
| 新增 `scripts/*.py` | `stats.declared.scripts` |
| 新增 hook | `stats.declared.hooks` |
| 新增 P 行 | `stats.declared.progress_tasks` |
| 改 M7 §1/§2 | `m7_stats --write` 重生成 §5 hits |
| 改 `discoveries` | `repo_stats` 的 DIS 范围读数 |
| 改 `CODE_WIKI.md` §9 | §2.1 树、`doc_registry`、§10 声明 |

## 13. 机器可读块的边界

| 块 | 位置 | 可否手改 | 生成器 |
|---|---|---|---|
| `stats` | `CODE_WIKI.md` §10 | 可以，但必须与机械重数一致 | 无（人工维护 + 机械对账） |
| `hits` | `docs/M7_EVIDENCE_LOG.md` §5 | **不可** | `m7_stats.py --write` |
| `front-matter` | 各 doc | 可以 | 无 |
| 事件流 | `sessions/*.jsonl` | **不可** | `EventWriter` |

**为什么 stats 可以手改而 hits 不行**：stats 是「视图声明」，人需要调整模式库与声明；hits 是纯统计，机械重生成即可，手改会引入不可追溯的偏差。
