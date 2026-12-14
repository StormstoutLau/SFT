# CODE_WIKI —— D:\SFT 知识库索引

> **仓库性质**: 分布式微调工作区（算力底座 = `D:\RPC` 三机集群）
> **规范权威源**: `F:\Spec_Workflow\SPEC_PROCESS.md`（本仓以指针沿用，见 [ADR-0001](./adr/ADR-0001-spec-carrier-pointer-not-copy.md)）
> **建立**: 2026-11-11

## 1. 项目概览

### 1.1 定位

在 `D:\RPC` 三机集群（AMD Ryzen AI Max+ 395 ×3 / 128 GB UMA / USB4 三角环）上做分布式微调的**调研—设计—实施**工作区。本仓自身不含训练引擎，产出是 spec 文档 + 实测脚本 + 证据账本。

### 1.2 解决的问题

`D:\RPC` 是推理集群、零训练代码，但其 RCCL 跨机 `all_reduce` 已实测跑通（182 µs）。本仓回答：这套底座能支撑哪种形态的分布式训练，代价是什么。

## 2. 物理目录结构

```
D:\SFT\
├── AGENTS.md              规范摘要桥（指针）
├── CODE_WIKI.md           本文件
├── README.md              门面
├── .pre-commit-config.yaml 门禁
├── adr/                   架构决策记录
├── docs/
│   ├── PROGRESS.md        待办台账（真值源）
│   ├── M7_EVIDENCE_LOG.md 证据账本（真值源）
│   ├── CONSOLE.md         派生视图（机器生成）
│   ├── discoveries/       发现日志（三态索引）
│   ├── dev-log/           开发日志
│   └── code-wiki/         结构化 Code Wiki（架构/模块/API/运行/依赖）
├── scripts/               校验器（副本，见 ADR-0001 决策 2）
├── spec/
    ├── degradation-gate/  P-011 降级传播门禁
    ├── m7-hits-block/     M7 hits 块本仓差异说明
    ├── sft-bootstrap/     P-001 四文档管道
    ├── distributed-sft/   P-002 分布式微调调研
    ├── a1-smoke-test/     P-008 A-1 冒烟测试设计
    ├── domain-sft-pipeline/ P-010 数理/编程全流程方案分析
    ├── runner-upgrade/    P-004 runner 升级与 decision 写入器
    ├── data-layer/        P-014 数据层最小闭环（规范化→契约→去重→去污染→验证器→交付）
    └── templates/         四文档模板（副本）
├── tests/
└── tools/spec_runner/sessions/   Spec_Runner 事件流（runner 本体在 F:\Spec_Runner）
```

## 3. 关键约束（本仓特有）

| 约束 | 内容 | 证据 |
|---|---|---|
| 算力前置 | 三站 2026-11-11 全部离线（ping 不通），训练实测须等上线 | E1 |
| 互联硬顶 | USB4 实测 9.0~9.46 Gb/s ≈ 1.1 GB/s，无 RDMA | E2（`D:\RPC` 留档） |
| runner 已升级 | 本仓 `tools/spec_runner/` = **v1.11.0**（P-004），`decision`/`step-gate`/`verify-anchor` 可用 ⇒ RULE-1 补取证**可完整出具** | E1：`--version` 读数 |
| 锚点语法边界 | `verify-anchor` 不接受非 ASCII 文件名 ⇒ 中文命名文档无法作机检锚点 | E3：`spec_runner.py` L391/L395；DIS-102 |

## 9. 文档索引

| 文档 | 版本 | 状态 | 说明 |
|---|---|---|---|
| [ADR-0001](./adr/ADR-0001-spec-carrier-pointer-not-copy.md) | v1.0 | accepted | 规范载体三分：宪法指针 / 可执行件副本 / 差异就地登记 |
| [ADR-0002](./adr/ADR-0002-degradation-gate.md) | v1.0 | accepted | 新增第 5 道门禁：降级传播检查（治六次复发） |
| [m7-hits-block](./spec/m7-hits-block/) | v1.0 | draft | M7 hits 块本仓差异说明 |
| [sft-bootstrap](./spec/sft-bootstrap/) | v1.0 | accepting | P-001 骨架自举四文档 |

| [runner-upgrade](./spec/runner-upgrade/) | v1.0 | accepted | P-004 runner v1.11.0 升级 + 前缀修复 + decision 写入器 |
| [a1-smoke-test](./spec/a1-smoke-test/) | v1.1 | draft | P-008 A-1 冒烟测试（六闸门 G0-G5），P-009 补审后 v1.1 |
| [domain-sft-pipeline](./spec/domain-sft-pipeline/) | v1.1 | draft | P-010 分析 v1.1 + P-012 七段定形 DESIGN v1.1（均经 RULE-5） |
| [degradation-gate](./spec/degradation-gate/) | v1.0 | draft | P-011 降级传播门禁（ADR-0002 + 检查器决策链） |
| [data-layer-IMPLEMENTATION](./spec/data-layer/IMPLEMENTATION.md) | v1.5 | draft | P-014 数据层实施文档 v1.5（13 模块 + §11 外部复用五节 + DR-1~DR-9；两轮 RULE-5 已落实，第三轮收口 RULE-5 的 4 成立/11 部分/4 不成立已裁决并回写；v1.5 = 收口第三轮回写） |
| [data-layer-CHECKLIST](./spec/data-layer/CHECKLIST.md) | v1.3 | accepting | P-014 数据层验收清单 v1.3（147 项：§10.1 = 147/147/0/0；§10.2 有条件通过；DoR / DoD 按权威源补列；机械重数由 `tools/probes/p014_checklist_counts.py` 核验） |
| [data-layer](./spec/data-layer/) | v1.3 | draft | P-014 数据层最小闭环 RESEARCH v1.3 + DESIGN v1.2（均经 RULE-5；RESEARCH v1.3 = Step 10 章节号更正，结论未变；DESIGN v1.2 = Step 8 一致性回写：投影冻结 / `error_code` 列 / 两个新签名；规范化→契约→去重→去污染→验证器→交付） |
| [distributed-sft](./spec/distributed-sft/) | v1.3 | draft | P-002 调研 v1.3 + P-006 L0 设计 v1.3（均经 RULE-5 修订） |
| [p002-research.adjudication](./docs/reviews/p002-research.adjudication.md) | v1.0 | in-review | P-005 RULE-5 异构审查判定（5 成立/3 部分/2 不成立） |
| [p006-design.adjudication](./docs/reviews/p006-design.adjudication.md) | v1.0 | in-review | P-006 DESIGN 的 RULE-5 独立 pass 判定（6 成立/2 部分/0 不成立） |
| [p008-smoke.adjudication](./docs/reviews/p008-smoke.adjudication.md) | v1.0 | in-review | P-009 A-1 冒烟设计的 RULE-5 补审判定（8 成立/2 部分/0 不成立） |
| [p010-pipeline.adjudication](./docs/reviews/p010-pipeline.adjudication.md) | v1.0 | in-review | P-010 全流程分析的 RULE-5 主动 pass 判定（8 成立/0 驳回） |
| [p012-pipeline-design.adjudication](./docs/reviews/p012-pipeline-design.adjudication.md) | v1.0 | in-review | P-012 七段设计的 RULE-5 独立 pass 判定（9 成立/1 部分/0 驳回） |
| [p014-research.adjudication](./docs/reviews/p014-research.adjudication.md) | v1.0 | in-review | P-014 数据层 RESEARCH 的 RULE-5 独立 pass 判定（9 成立/1 部分/0 不成立） |
| [p014-design.adjudication](./docs/reviews/p014-design.adjudication.md) | v1.0 | in-review | P-014 数据层 DESIGN 的 RULE-5 独立 pass 判定（13 成立/3 部分/0 不成立） |
| [p014-implementation.adjudication](./docs/reviews/p014-implementation.adjudication.md) | v1.0 | in-review | P-014 数据层 IMPLEMENTATION 的 RULE-5 独立 pass 判定（15 成立/1 部分/0 不成立） |
| [p014-implementation.adjudication2](./docs/reviews/p014-implementation.adjudication2.md) | v1.0 | in-review | P-014 数据层 IMPLEMENTATION 的第二轮 RULE-5 判定（`--mode implement`，9 成立/5 部分/2 不成立） |
| [PROGRESS](./docs/PROGRESS.md) | v1.0 | active | 待办台账 |
| [M7](./docs/M7_EVIDENCE_LOG.md) | v1.0 | active | 证据账本 |
| [discoveries](./docs/discoveries/README.md) | v1.0 | active | 发现日志（DIS-100 起） |

## 10. 机读统计块（stats）

> 视图层声明的唯一登记处（R7 同构：声明 = 机械重数）。对账器 = `scripts/repo_stats.py`（只读，无 `--write`）。

```stats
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
    "spec_feature_dirs": 8,
    "adr_files": 2,
    "dev_logs": 5,
    "scripts": 10,
    "templates": 6,
    "hooks": 5,
    "progress_tasks": 13
  },
  "view_layer_samples": [],
  "doc_registry": [
    {"label": "ADR-0001", "path": "adr/ADR-0001-spec-carrier-pointer-not-copy.md"},
    {"label": "ADR-0002", "path": "adr/ADR-0002-degradation-gate.md"},
    {"label": "PROGRESS", "path": "docs/PROGRESS.md"},
    {"label": "M7", "path": "docs/M7_EVIDENCE_LOG.md"},
    {"label": "discoveries", "path": "docs/discoveries/README.md"},
    {"label": "m7-hits-block", "path": "spec/m7-hits-block/M7_HITS_DESIGN.md"},
    {"label": "p002-research.adjudication", "path": "docs/reviews/p002-research.adjudication.md"},
    {"label": "p006-design.adjudication", "path": "docs/reviews/p006-design.adjudication.md"},
    {"label": "p008-smoke.adjudication", "path": "docs/reviews/p008-smoke.adjudication.md"},
    {"label": "p010-pipeline.adjudication", "path": "docs/reviews/p010-pipeline.adjudication.md"},
    {"label": "p012-pipeline-design.adjudication", "path": "docs/reviews/p012-pipeline-design.adjudication.md"},
    {"label": "data-layer", "path": "spec/data-layer/RESEARCH.md"},
    {"label": "p014-research.adjudication", "path": "docs/reviews/p014-research.adjudication.md"},
    {"label": "p014-design.adjudication", "path": "docs/reviews/p014-design.adjudication.md"},
    {"label": "data-layer-IMPLEMENTATION", "path": "spec/data-layer/IMPLEMENTATION.md"},
    {"label": "data-layer-CHECKLIST", "path": "spec/data-layer/CHECKLIST.md"},
    {"label": "p014-implementation.adjudication", "path": "docs/reviews/p014-implementation.adjudication.md"},
{"label": "p014-implementation.adjudication2", "path": "docs/reviews/p014-implementation.adjudication2.md"}
  ]
}
```

## 11. Code Wiki（结构化文档集）

> 面向维护者的完整代码说明，覆盖整体架构、模块职责、关键类与函数、依赖关系与运行方式。
> 快照：2026-12-03；入口：[docs/code-wiki/README.md](./docs/code-wiki/README.md)。

| 文档 | 内容 |
|---|---|
| [总览](./docs/code-wiki/01-overview.md) | 项目定位、两个工作平面、当前实测状态、术语表、边界 |
| [架构](./docs/code-wiki/02-architecture.md) | 分层架构、数据流、目录契约、设计原则、架构缺口 |
| [模块](./docs/code-wiki/03-modules.md) | 12 个模块的职责、输入输出、退出码、依赖 |
| [关键类与函数](./docs/code-wiki/04-key-api.md) | 类/数据类/函数签名与行号索引 |
| [Spec_Runner](./docs/code-wiki/05-spec-runner.md) | 事件模型、命令面、决策链、锚点、返工图 |
| [工作流](./docs/code-wiki/06-workflow.md) | 十步流程、批次档位、断言/证据分级、RULE-5 |
| [运行手册](./docs/code-wiki/07-running.md) | 安装、健康检查、命令配方、批次清单、故障排查 |
| [依赖关系](./docs/code-wiki/08-dependencies.md) | 标准库依赖、跨仓依赖、版本矩阵、失效模式 |
| [数据与制品](./docs/code-wiki/09-data-artifacts.md) | 台账/事件/决策/stats/hits/四文档的数据契约 |

## 12. 路线总纲（SFT 全生命周期）

> 调研日期：2026-12-04。范围：数据质量与流程建设 → 进阶微调与模型对齐 → 自动化评测与误差分析 → 部署验收。

| 文档 | 内容 |
|---|---|
| [SFT 管线路线总纲](./docs/roadmap/SFT_PIPELINE_ROADMAP.md) | 四段路线、P0-P5 阶段、G0-G4 门禁、四类 manifest、风险与决策点 |
| [社区开源框架调研](./docs/roadmap/FRAMEWORK_RESEARCH.md) | 数据/训练/评测/部署四段框架对比、Amazon/DeepSeek/Google 等企业项目、gfx1151 适配、许可证与证据表 |
| [集群微调规模分析](./docs/roadmap/CLUSTER_SCALE_ANALYSIS.md) | 内存/时间/多站三维规模边界、MoE vs Dense、多站参数上限、外部案例 A1–A20、M/T/P 三级判据 |
