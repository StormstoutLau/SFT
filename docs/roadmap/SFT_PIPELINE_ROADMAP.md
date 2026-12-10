# SFT 全生命周期管线路线总纲

> **版本**: v1.0（草案）
> **日期**: 2026-12-04
> **范围**: 数据质量与流程建设 → 进阶微调与模型对齐 → 自动化评测与误差分析 → 部署验收
> **适用底座**: `D:\RPC` 三机 Strix Halo（gfx1151 / 128 GB UMA / USB4）+ `D:\SFT` 规格与证据体系
> **配套调研**: [社区开源框架调研](FRAMEWORK_RESEARCH.md)
> **定位**: 这是**路线总纲**，不是实施文档；阶段 0 通过后才拆成 `spec/<feature>/` 四文档。

---

## 0. 摘要

### 0.1 推荐路线（一句话）

**以 `Data-Juicer` + `Pandera` + 领域验证器建立数据质量层，以 `Unsloth`（性能）/`TRL`（可复现）建立 SFT 与偏好对齐层，以 `lm-eval` + `OpenCompass` + `Inspect AI` + 领域基准建立评测与误差分析层，以 `llama.cpp/Ollama` + `genai-perf` + `garak` 建立部署验收层；用仓内 manifest/事件流/M7 串起证据链，不自建训练引擎，不先上重编排。**

### 0.2 五个关键判断

1. **数据段是最高杠杆，且可以离线做**：schema、去重、PII、license、benchmark 去污染、格式统一都是 CPU 任务；领域验证器是算力点，但不需要训练。
2. **训练段不要同时维护三套框架**：Unsloth 作主路径（官方列 gfx1151），TRL 作可复现对照；LLaMA-Factory/Axolotl 只在需要交叉验证时启用。
3. **评测必须先行**：没有冻结的评测集、去污染检查、置信区间与分片报告，训练指标不可解释；评测基线可以在训练前用基座模型建立。
4. **对齐按「SFT → DPO/ORPO/KTO → 可选 GRPO」递进**：GRPO 依赖可靠的可验证 reward，在验证器与评测未稳定前不启动。
5. **部署在 Strix Halo 上以 llama.cpp/Ollama 为主**：vLLM 官方虽列 gfx1151，但 APU 稳定性需本地压测；SGLang/LMDeploy 不作为 APU 主路径。
6. **企业近期开源项目很多，但能落到 gfx1151 主路径的很少**：Amazon 偏 AWS、Google 偏 TPU/JAX、Meta/Microsoft 多 CUDA 配方；可直接用的只有 Data-Juicer（CPU）与 ms-swift（AMD MI300 ROCm，gfx1151 需 probe），其余借配方与评测维度。

### 0.3 三不做

| 不做 | 理由 |
|---|---|
| 不自建训练引擎 | 训练器已商品化；价值在数据、评测与验收 |
| 不引入 NVIDIA-only 组件作为主路径 | `NeMo Curator`、`OpenRLHF`、`LMDeploy` 与 gfx1151 不匹配 |
| 不在第一阶段上 Kubeflow/Airflow/K8s | 单人 + 三机，编排复杂度应低于工具复杂度 |

### 0.4 目标终态

一条命令能从「原始数据 + 基座模型」走到「可验收的 release 目录」：

```
dataset-manifest.json → training-manifest.json → eval-manifest.json → release-manifest.json
```

每个 manifest 都能被独立复核；每个阶段失败都能回到上一个稳定版本。

---

## 1. 目标、范围与非目标

### 1.1 目标

| # | 目标 | 可判形式 |
|---|---|---|
| G-1 | 数据可追溯 | 每条样本有 source/license/hash/verifier 结果 |
| G-2 | 训练可复现 | 同数据摘要 + 同 seed + 同配置 ⇒ 可复现 adapter（或给出不确定性区间） |
| G-3 | 评测可信 | 冻结评测集、去污染、置信区间、分片报告、judge 校准 |
| G-4 | 误差可定位 | 失败样本可归因到数据/模型/提示/服务四类之一 |
| G-5 | 部署可验收 | 质量、性能、安全、回滚四类门禁全过 |
| G-6 | 证据可重放 | 每个 gate 有命令、读数、artifact hash，接 M7/事件流 |

### 1.2 范围

- 单站/三站的 **LoRA/QLoRA SFT** 与 **偏好对齐**；
- 数理、代码、形式化证明三类**可验证任务**；
- 本地推理（GGUF/llama.cpp/Ollama）与条件性的 vLLM；
- 数据治理、评测、部署验收的**流程与工具链**。

### 1.3 非目标

- 预训练 / 继续预训练；
- 千卡级 RL 训练平台；
- 多租户 SaaS 服务；
- 大规模人类 RLHF（reward model + PPO 全流程）；
- 追求公开榜单 SOTA；
- 自研推理引擎或训练框架。

### 1.4 与现有七段设计的关系

本路线沿用 P-010/P-012 的七段骨架，但把它重排成**四个可验收阶段**：

| P-010 七段 | 本路线阶段 | 变化 |
|---|---|---|
| [1] 数据获取 | P1 数据质量 | 增加 license/PII/去污染/契约 |
| [2] 可验证性过滤 | P1 数据质量 | 保留 exec/math_eq/lean 三验证器 |
| [3] 分片 | P2/P3 | 单站先行；分片在合并实验时才需要 |
| [4] 训练 | P2 SFT / P3 对齐 | 增加 Unsloth/TRL 双路径 |
| [5] 合并 | P3 可选 | 仅在单站 SFT 成立后评估 |
| [6] 评估 | P1 基线 / P4 闭环 | 评测前移，不等训练完 |
| [7] 导出 | P5 部署验收 | 增加性能/安全/回滚门禁 |

---

## 2. 现状与约束

### 2.1 现有资产

| 资产 | 位置 | 对本路线的作用 |
|---|---|---|
| 规格流程与门禁 | `AGENTS.md`、`scripts/` | 每个阶段用四文档 + 门禁收口 |
| 领域调研 | `spec/domain-sft-pipeline/RESEARCH.md` | 七段骨架、L1-L6 规律、验证器思路 |
| L0 设计 | `spec/distributed-sft/DESIGN.md` | 单站训练→合并的接口与不变式 |
| A-1 冒烟设计 | `spec/a1-smoke-test/DESIGN.md` | 训练可行性准入闸（G0-G5） |
| Lean 验证池 | `D:\RPC` | 证明类数据的可验证过滤器 |
| 事件流/决策链 | `tools/spec_runner/sessions/` | 每阶段决策留痕 |
| 证据账本 | `docs/M7_EVIDENCE_LOG.md` | 审查/审计样本与形态 II 记账 |

### 2.2 硬约束

| 约束 | 影响 |
|---|---|
| gfx1151 / ROCm | 排除 NVIDIA-only 数据/训练/推理组件 |
| 三站曾离线（2026-11-11 登记） | P0/P1 必须能在离线/CPU 完成 |
| USB4 ≈ 1.1 GB/s，无 RDMA | 不做频繁跨机梯度同步；优先单站/合并 |
| 128 GB UMA / 站 | 可装较大模型，但算力与带宽有限；先小模型闭环 |
| 单人 + 三机 | 工具数量必须收敛；编排从简 |
| 许可证 | AGPL/BSL/ELv2 组件标注使用边界 |

### 2.3 当前未决项（沿用仓内登记）

| 项 | 状态 | 本路线的处理 |
|---|---|---|
| Unsloth 在 gfx1151 的 MoE/bf16 训练 | 官方声明支持，本仓未实测 | P2 的 A-1 准入闸 |
| vLLM 在 APU 的稳定性 | 官方列支持，社区有争议 | P5 压测后决定 |
| Lean 池离线批量吞吐 | 未测 | P1 的前置实测 |
| 模型规模 | 未定 | P0 用评测基线 + 吞吐实测决定 |
| 等算力协议 | 未定义 | P4 前必须定义预算单位 |

> 模型规模的严格论证（内存/时间/多站、外部案例 A1–A10）见 [集群微调规模分析](CLUSTER_SCALE_ANALYSIS.md)；本路线 P0/D-2 以该文为准。

---

## 3. 选型原则

### 3.1 硬过滤（不满足即排除）

| # | 原则 | 判据 |
|---|---|---|
| H-1 | ROCm/gfx1151 可用 | 官方声明或本地 probe 通过 |
| H-2 | 许可证可接受 | 主路径不用 AGPL/BSL/ELv2；例外需标注边界 |
| H-3 | 可离线/自托管 | 不依赖 SaaS 控制面 |
| H-4 | 可脚本化/可 CI | CLI 或 Python API，能产出机器可读结果 |
| H-5 | 不锁定 artifact | adapter/GGUF/JSONL 可被其他工具消费 |
| H-6 | 有维护迹象 | 2026 年仍有发布/文档更新 |

### 3.2 软评分（同分时比较）

成熟度、文档质量、社区规模、集成成本、可观测性、复现性、失败可诊断性。

### 3.3 组合原则

1. **一段一件主工具 + 至多一件对照**；
2. **先脚本后编排**；
3. **先可验证后自动化**；
4. **每个工具必须有 gate 或 artifact，否则不引入**；
5. **不为「未来可能的多租户」预建平台**。

---

## 4. 推荐技术栈

### 4.1 主路径

| 段 | 主路径 | 对照/备选 | 排除 | 关键理由 |
|---|---|---|---|---|
| 数据契约 | **Pandera** | Great Expectations | — | MIT、轻、适合 JSONL/DataFrame |
| 数据清洗 | **Data-Juicer** | datatrove / text-dedup | NeMo Curator | Apache-2.0、CPU 可跑、含去污染/PII/去重 |
| 数据版本 | **DVC** | 内容 hash manifest | lakeFS 新版 | Apache-2.0；lakeFS v1.87+ BSL |
| 人工标注 | **Argilla**（按需） | 自建审阅表 | — | Apache-2.0、HITL |
| SFT | **Unsloth**（性能）/ **TRL**（可复现） | ms-swift（Qwen/DeepSeek，条件）/ torchtune / mistral-finetune / LLaMA-Factory / Axolotl | — | 官方列 gfx1151；核心 Apache-2.0 |
| 偏好对齐 | **TRL DPO/ORPO** + Unsloth | ms-swift / open-instruct（参考）/ Tunix（参考） | — | 方法成熟、脚本透明 |
| 可验证 RL | verl（条件） | ROLL / ART（Agent）/ SkyRL（Agent） | OpenRLHF | verl ROCm 面向 Instinct；OpenRLHF CUDA |
| 标准评测 | **lm-eval** | OpenCompass / LightEval / fmeval | — | MIT；HF/vLLM/API 后端 |
| 广度/中文 | **OpenCompass** | — | — | Apache-2.0；100+ 数据集 |
| Agentic/误差 | **Inspect AI** | Phoenix/MLflow trace / UAEF（参考） | — | MIT；trace + sandbox + 200+ evals |
| 回归/红队 | **promptfoo** | DeepEval | — | MIT；CI + 50+ 漏洞 |
| 追踪 | **MLflow** | W&B Weave | — | Apache-2.0；自托管；eval/trace |
| 服务 | **llama.cpp / Ollama** | vLLM（条件） | SGLang / LMDeploy | gfx1151 HIP 主路径 |
| 压测 | **genai-perf** | locust / k6 | — | OpenAI API、TTFT/ITL/吞吐 |
| 安全 | **garak** | promptfoo red team | — | Apache-2.0；LLM 漏洞扫描 |
| 参考架构（不落地） | — | open-instruct / Tunix / MaxText / torchtune | awsome-distributed-ai | 无 ROCm 或云绑定；只借配方 |

### 4.2 选型矩阵（按风险）

| 选择 | 风险 | 缓解 |
|---|---|---|
| Unsloth 主路径 | 官方支持 ≠ 本集群已证 | A-1 六闸门；TRL 对照 |
| vLLM 条件使用 | APU 稳定性争议 | llama.cpp 先上线；vLLM 仅压测通过后 |
| Data-Juicer GPU OP | CUDA 优化为主 | 主路径只用 CPU OP；GPU OP 逐项 probe |
| MLflow 追踪 | 增加一个服务 | 先用文件 manifest；实验 >2 并发再上 |
| Argilla 标注 | 增加服务与流程 | 先用程序化验证器；人工只审抽样 |
| Phoenix | ELv2 | 内部自托管；不对外托管 |
| ms-swift 条件路径 | 官方只列 AMD MI300；gfx1151 未证 | 按 §7.6 probe；通过后才用于 Qwen/DeepSeek |
| Tunix/MaxText 参考架构 | TPU/GPU、无 ROCm | 只借配方，不落地 |
| ART/SkyRL/ROLL | 多机/Agent RL，APU 未列 | 观察；A-1/评测稳定后再评估 |
| awsome-distributed-ai | AWS-only | 只读流程与配方，不迁移 |

### 4.3 企业开源项目的位置

| 企业 | 代表项目 | 对本路线的作用 | 结论 |
|---|---|---|---|
| **Amazon** | fmeval / UAEF / awsome-distributed-ai | 评测维度、Agent 闭环、集群配方 | fmeval 可作第二评测臂；其余参考 |
| **DeepSeek** | V3.2 / Prover V1.5/V2 | 模型与 Lean 证明数据/RL | 模型可用；Prover 作领域参考 |
| **Google** | Tunix / MaxText / Gemma 4 | JAX 后训练与大规模训练架构 | 参考，不落地（无 ROCm） |
| **Meta** | torchtune / Llama Recipes / Lingua | PyTorch 原生微调与配方 | torchtune 可 probe；其余参考 |
| **Microsoft** | PhiCookBook / BitNet | 小模型配方、1.58-bit 量化 | 配方/量化参考，不是框架 |
| **Alibaba** | ms-swift / ROLL / Data-Juicer | Qwen/DeepSeek 训练、RL、数据 | Data-Juicer 主路径；ms-swift 条件 |
| **ByteDance** | verl / Laminar | 多机 RL | 条件/观察 |
| **AI2** | open-instruct / OLMo-core / Dolma | 全开放后训练配方 | 配方参考 |
| **Mistral** | mistral-finetune | 轻量 LoRA 对照 | 可 probe |
| **OpenPipe / Berkeley** | ART / SkyRL | Agent RL | 条件/观察 |

**一句话**：企业项目里，**能直接落到 gfx1151 主路径的只有 Data-Juicer（CPU）和 ms-swift（条件）**；其余要么是 TPU/CUDA/AWS 绑定，要么只能借配方与评测维度。详见 [调研文档 §3.6](FRAMEWORK_RESEARCH.md)。

---

## 5. 目标架构

### 5.1 总图

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 数据层                                                                        │
│  来源清单 → 采集/导入 → 规范化 → Data-Juicer 清洗/去重/PII/去污染              │
│       → Pandera 契约 → 领域验证器（exec / math_eq / Lean）→ 数据集冻结          │
│       → dataset-manifest.json + dataset card + DVC 指针                      │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ 训练/对齐层                                                                    │
│  A-1 冒烟 → SFT 基线（Unsloth / TRL）→ 超参小步搜索 → DPO/ORPO/KTO             │
│       → （可选）GRPO → （可选）L0 合并                                        │
│       → training-manifest.json + adapter + loss/metrics + 复现报告             │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ 评测/误差层                                                                    │
│  lm-eval（标准） + OpenCompass（广度） + Inspect（agentic/trace）              │
│       + EvalPlus/SWE-bench/Lean（领域） + promptfoo/DeepEval（回归）            │
│       → eval-manifest.json + 分片报告 + 失败样本 + 置信区间 + 根因分类          │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────────────┐
│ 部署/验收层                                                                    │
│  导出 GGUF → 量化 → llama.cpp/Ollama 服务 → genai-perf 压测                   │
│       → 质量回归 + garak/promptfoo 安全 → canary/shadow → 回滚演练             │
│       → release-manifest.json + model card + 验收报告                         │
└──────────────────────────────────────────────────────────────────────────────┘

横切：spec/<feature>/ 四文档 · decisions 事件流 · M7 证据账本 · CODE_WIKI 索引
```

### 5.2 环境分工

| 环境 | 用途 | 说明 |
|---|---|---|
| 主控（Windows） | 文档、manifest、评测编排、报告 | 不跑训练；可跑 CPU 数据任务 |
| B/C 站（Linux） | 数据清洗、验证器、训练、推理 | gfx1151 + ROCm；优先 B 站 |
| A 站 | 推理/agent 会话 | 训练时避开，防止踢掉本会话 |
| 评测环境 | 冻结模型 + 冻结评测集 | 不与训练环境混用 |

### 5.3 建议目录（实施时创建）

```
pipeline/
├── data/                 原始/清洗/冻结数据（DVC 指针）
├── manifests/            dataset/training/eval/release 四类 manifest
├── training/             训练配置与输出
├── adapters/             LoRA/合并产物
├── evals/                评测配置、结果、失败样本
├── releases/             GGUF/服务配置/验收报告
└── ops/                  压测/安全/监控脚本
```

⚠ 目录是**建议**，不是本路线要立即创建的空壳；实施批次再落。

### 5.4 四类 manifest（核心契约）

| Manifest | 必填字段（最小集） |
|---|---|
| `dataset-manifest.json` | dataset_id、version、source、license、records、sha256、schema_version、dedup、pii、contamination、verifier、split |
| `training-manifest.json` | base_model、tokenizer、dataset_hash、method、hyperparams、seed、environment、adapter_hash、metrics、duration |
| `eval-manifest.json` | model_hash、eval_sets、versions、decontam_status、metrics、CIs、seeds、judge、slices、failures |
| `release-manifest.json` | model_hash、quantization、serving_config、perf、quality_regression、safety、known_limits、rollback |

**原则**：manifest 只记**可复核事实**，不写叙事；叙事进 `docs/` 或 `spec/`。

---

## 6. 阶段一：数据质量与流程建设

### 6.1 目标

把「原始数据」变成「可训练、可评测、可追溯」的冻结数据集。

### 6.2 流程

```
1. 来源登记
   source-manifest：来源、license、抓取日、用途、允许/禁止

2. 规范化
   统一 JSONL schema（messages/tools/metadata）；去 BOM/空白/重复键

3. 契约校验（Pandera）
   必填字段、类型、长度、角色序列、tool schema、verifier 字段

4. 清洗/过滤（Data-Juicer）
   语言、长度、重复、模板化、乱码、低信息量、PII 脱敏

5. 去重
   精确 hash + MinHash/SimHash；记录 before/after 计数

6. 去污染
   对冻结评测集做 n-gram/精确匹配；命中样本删除或标记

7. 领域验证
   exec：单测/执行结果
   math_eq：sympy 符号等价
   lean：编译 + sorry-free + axiom 审计

8. 人工抽样
   分层抽样；双人标注/仲裁；记录一致性

9. 冻结
   shard + sha256 + DVC 指针 + dataset card

10. 交付
   dataset-manifest.json + quality-report.json + reject-log.jsonl
```

⚠ **Lean 三判据是必要非充分**：编译通过、`sorry-free`、axiom 审计齐全，只说明「没过的一定有问题」，不说明「过了的一定没问题」。保留人工抽样与对抗样本，避免把「编译过」当成「证明对」。

### 6.3 数据契约（建议字段）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | string | 是 | 全局唯一 |
| `messages` | array | 是 | role/content 序列 |
| `tools` | array | 否 | 工具定义 |
| `source` | object | 是 | name/url/license/fetched_at |
| `task` | string | 是 | math/code/proof/general |
| `difficulty` | string | 否 | 用于分层 |
| `verifier` | object | 否 | type/result/evidence |
| `license` | string | 是 | SPDX 或内部标识 |
| `split` | string | 是 | train/val/test/holdout |
| `hash` | string | 是 | 内容 sha256 |

### 6.4 质量指标（阈值在 P0 用基线标定）

| 指标 | 定义 | 目标 |
|---|---|---|
| schema_pass_rate | 通过 Pandera 的比例 | 100% |
| duplicate_rate | 精确+近似去重后重复率 | 低于基线阈值 |
| pii_findings | 审计样本中的 PII 命中 | 0（红线） |
| license_coverage | 有明确 license 的记录比例 | 100% |
| contamination_hits | 与评测集重叠的样本数 | 0（红线） |
| verifier_pass_rate | 领域验证器通过率 | 按任务设定 |
| human_agreement | 人工抽样一致率 | 记录并设下限 |
| coverage | 任务/难度/来源覆盖 | 不低于基线 |

### 6.5 Gate G1（数据冻结）

- [ ] `dataset-manifest.json` 完整，hash 可复算
- [ ] schema 100% 通过
- [ ] PII 审计 0 命中（或全部脱敏并留痕）
- [ ] license 100% 覆盖
- [ ] 去污染报告 0 命中
- [ ] 验证器报告与 reject-log 可复核
- [ ] 人工抽样报告（样本量、一致率、争议项）
- [ ] dataset card 完成
- [ ] DVC 指针可拉取

---

## 7. 阶段二：进阶微调与模型对齐

### 7.1 目标

在单站上跑通 **SFT → 偏好对齐** 的最小闭环，并证明「改进不是噪声」。

### 7.2 训练阶梯

| 级别 | 内容 | 准入 | 退出 |
|---|---|---|---|
| T0 | A-1 冒烟（G0-G5） | 站上线 | 六闸门通过 |
| T1 | 小模型 SFT（0.6B/1.5B） | G1 数据冻结 | loss 正常、eval 有基线、可复现 |
| T2 | 目标模型 SFT（7B/更大） | T1 通过 | 领域指标提升 ≥ MDE |
| T3 | 偏好对齐（DPO/ORPO/KTO） | T2 + 偏好数据 | 对齐指标提升、无害回退 |
| T4 | 可验证 RL（GRPO，可选） | T3 + 可靠 reward + 评测稳定 | 稳定增益，否则回退 |
| T5 | L0 合并（可选） | 单站 SFT 成立 + 分片 | 合并优于单站，否则放弃 |

**训练栈选择**：Unsloth 主 + TRL 对照；Qwen/DeepSeek 模型若 `ms-swift` 在 gfx1151 probe 通过，可作为第三条路径（官方支持 AMD MI300 ROCm，但 gfx1151 未列）。Agent RL（ART/SkyRL/ROLL）不在 T0-T5，后置到 SFT + 偏好对齐稳定之后。

**MoE 模型**：单独按「总参装、激活算」评估；推荐 `gpt-oss-20b` / `Qwen3-30B-A3B` 作为 MoE 首跑（激活 3.3–3.6B，128 GB 内存宽裕），`gpt-oss-120b` 仅在 4-bit MoE 验证后考虑。详见 [集群微调规模分析 §8.2/§9](CLUSTER_SCALE_ANALYSIS.md)。

### 7.3 训练协议

1. **一次只改一个变量**：数据、模型、方法、超参四类分开；
2. **固定 seed + 记录环境**：torch/ROCm/驱动/内核/框架版本；
3. **小步搜索**：lr、rank、epoch、batch、grad accum 的粗网格；
4. **早停与回退**：loss 异常、显存溢出、eval 退化即停；
5. **双框架对照**：同一数据/配置跑 Unsloth 与 TRL，比较 loss/eval/吞吐/显存；
6. **偏好数据来源**：验证器判定（正确/错误）、人工排序、拒绝采样；记录来源与偏差；
7. **反 reward hacking**：保留独立 holdout 验证器与对抗样本；DPO 后必须重跑领域评测。

### 7.4 对齐方法选择

| 方法 | 数据形态 | 适用 | 风险 |
|---|---|---|---|
| SFT | 示范 | 冷启动 | 只会模仿 |
| DPO | chosen/rejected 成对 | 有偏好对 | 偏好数据偏差 |
| ORPO | 成对 | 无需 reference model | 新方法，需对照 |
| KTO | 单条好/坏 | 非成对反馈 | 信号弱 |
| GRPO | prompt + verifiable reward | 数学/代码/证明 | reward hacking、算力高 |

**建议**：先 SFT，再 DPO/ORPO；KTO 仅在非成对数据多时；GRPO 只在 T1-T3 稳定且有可靠验证器时。

### 7.5 Gate G2（训练/对齐）

- [ ] `training-manifest.json` 完整
- [ ] 同数据同 seed 复现（或给出不确定性区间）
- [ ] adapter 可加载、可合并、可导出
- [ ] 训练 loss 有限、无 NaN、无异常尖峰
- [ ] 与基座/上一版对比：主指标提升 ≥ MDE（95% CI）
- [ ] 守卫指标无显著回退
- [ ] 双框架对照报告（至少一次）
- [ ] 显存/吞吐读数记录

### 7.6 `ms-swift` 对 gfx1151 的 Probe 计划

> 目的：判断 `ms-swift` 能否作为 **Qwen / DeepSeek 模型的第三条训练路径**（主路径仍是 Unsloth + TRL）。
> 这不是 A-1 的替代：A-1 回答「gfx1151 能否训练」，本 probe 回答「ms-swift 能否在这块 APU 上完成 SFT/导出闭环」。

#### 7.6.1 先验与边界

| 项 | 已知 | 对 probe 的含义 |
|---|---|---|
| ms-swift 官方 AMD 支持 | 官方文档以 **AMD MI300 8 卡** ROCm 为例；镜像 `modelscope:...swift4.1.0` 基于 ROCm 7.2 / torch 2.10 | gfx1151 单 APU **未列**，不能假设官方镜像可直接用 |
| gfx1151 形态 | 单颗 8060S iGPU、128 GB UMA、无 XGMI | 单卡单进程；`rocm-smi` 拓扑读数与 8 卡示例不同 |
| 可选依赖 | `bitsandbytes`、`flash-attn`、`triton` 在 ROCm 上支持不一 | bf16 LoRA 与 QLoRA 分臂；任一可选依赖失败不阻塞另一臂 |
| 模型许可 | Qwen 系列多为 Apache-2.0；DeepSeek 权重为自定义许可 | probe 用 Qwen 小模型；DeepSeek 只做条件扩展 |
| 站上环境 | B 站已有 ROCm/torch（历史读数 torch 2.12 + ROCm 7.15 线） | 不覆盖站上已验证 torch；先记录再决定安装方式 |

#### 7.6.2 前置

- 站点：优先 **B 站**（Linux + ROCm；不占 A 站，避免踢掉 agent 会话）。
- 隔离：独立 venv 或容器；不改系统 Python，不升级站上已验证的 torch。
- 模型：`Qwen2.5-0.5B-Instruct` 或 `Qwen3-0.6B`（Apache-2.0、非 gated、可本地加载）。
- 数据：200-500 条 `messages` 格式 JSONL；自造算术/指令样本，避免 license 与网络依赖。
- 记录：`rocm-smi`、`python -c "import torch..."`、`pip freeze`、`swift --version`。
- 证据：每阶段用 `spec_runner gate` 记录命令与 exit code；跨站可用 SSH 包装。

#### 7.6.3 阶段 S0-S6

| 阶段 | 目标 | 关键动作 | 通过判据 | 产物 |
|---|---|---|---|---|
| **S0 环境** | 确认 APU 与 torch 可用 | `rocm-smi --showproductname --showmeminfo vram`；`torch.cuda.is_available()`、`torch.version.hip`、device name | GPU 可见；HIP 非空；显存读数合理 | `s0-env.json` |
| **S1 安装/导入** | ms-swift 可导入、CLI 可用 | 独立 venv；先记录 torch；`pip install "ms-swift[llm]"`（或 `--no-deps` 保护 torch）；`swift --version`；`swift sft --help` | 导入成功；`swift sft --help` exit 0；无强制 CUDA 依赖报错 | `pip-freeze.txt`、`s1-import.log` |
| **S2 最小 SFT** | dense 小模型 bf16 LoRA 跑通 | 见下方命令；50-100 step；batch=1 + grad accum | loss 有限且下降；adapter 落盘；无 OOM；exit 0 | `s2-train.log`、`s2-loss.jsonl`、`s2-adapter/` |
| **S3 QLoRA（可选）** | 4-bit 分支是否可用 | `--quant_method bnb --quant_bits 4`；先 `import bitsandbytes` | 4-bit 加载 + 一步训练 + adapter；显存低于 bf16 | `s3-qlora.log` |
| **S4 目标模型（可选）** | 1.5B/7B 或 DeepSeek 蒸馏模型 | 同数据换模型；检查 template/tokenizer/max_length | 能 step；显存/内存不越界；吞吐记录 | `s4-model.log` |
| **S5 导出闭环** | adapter 合并 + 可推理 | `swift export --adapters ... --merge_lora true`；transformers 加载合并模型跑 10 条 | 合并成功；加载成功；输出非空；与 base 有差异 | `s5-merge.log`、`s5-infer.jsonl` |
| **S6 复现/性能** | 同 seed 双跑 + 基线对照 | 重跑 S2；记录 tokens/s、峰值显存、step time；与 Unsloth/TRL 同模型同数据对比 | loss 曲线在容忍带内；性能有读数；差异可解释 | `s6-repeat.log`、`report.md` |

#### 7.6.4 S2 最小命令（示意）

```bash
export HIP_VISIBLE_DEVICES=0
export HSA_NO_SCRATCH_RECLAIM=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

swift sft \
  --model /models/Qwen2.5-0.5B-Instruct \
  --tuner_type lora \
  --dataset /data/probe_sft.jsonl \
  --torch_dtype bfloat16 \
  --num_train_epochs 1 \
  --per_device_train_batch_size 1 \
  --gradient_accumulation_steps 4 \
  --learning_rate 1e-4 \
  --max_length 1024 \
  --output_dir /out/ms-swift-s2 \
  --logging_steps 1 \
  --save_steps 20 \
  --seed 42
```

> `--seed` / `--max_length` / attention 后端等参数以站上 `swift sft --help` 为准；probe 报告必须记录实际使用的 flag 组合。

失败分支按顺序试，不要一次改多个变量：

1. bf16 报错 → 换 `--torch_dtype float16`（AMD playbook 曾建议 fp16 兼容）；
2. attention 报错 → 按 `swift sft --help` 选择 eager/SDPA 后端，不强行装 `flash-attn`；
3. OOM → 降 `--max_length`（1024 → 512）、保持 batch=1、提高 grad accum；
4. 模板/tokenizer 报错 → 换 Qwen2.5 或 Qwen3 的已支持模板，记录模型与模板组合。

#### 7.6.5 数据与模型

```jsonl
{"messages":[{"role":"system","content":"You are a math assistant."},{"role":"user","content":"What is 17 + 25?"},{"role":"assistant","content":"42"}]}
{"messages":[{"role":"user","content":"What is 9 * 7?"},{"role":"assistant","content":"63"}]}
```

- 数据只用 `messages` 标准格式；ms-swift 的 `AutoPreprocessor` 可直接吃 JSONL（官方文档确认 `--dataset <path>`）。
- 先 0.5B/0.6B；S2 通过后再 1.5B；7B/DeepSeek 只在 S2/S5 稳定后做。
- 不在 probe 阶段做 DPO/GRPO；先把 SFT + 导出闭环跑通，再谈对齐。

#### 7.6.6 失败归因

| 阶段失败 | 归因 | 处置 |
|---|---|---|
| S0 | 环境/ROCm/torch | 环境问题，不计入 ms-swift 结论；修环境后重跑 |
| S1 | 安装/依赖冲突 | 试官方 AMD 镜像作参照；用 `--no-deps` 保护 torch；仍失败则记「不可用」 |
| S2 | 框架/模型/模板 | 先换小模型/模板/精度；仍失败 → ms-swift 不作主路径 |
| S3 | bitsandbytes/ROCm | 记「QLoRA 不可用」，但 bf16 LoRA 仍可继续 |
| S4 | 模型规模/模板/内存 | 缩模型或换已支持模型；不把单模型失败外推为框架失败 |
| S5 | export/merge | 试 PEFT 手动合并；仍失败 → 训练可用但导出闭环不成立 |
| S6 | 复现/性能 | 记录区间与差异；不满足则仅作实验路径，不作生产路径 |

#### 7.6.7 通过/降级判据

| 结论 | 条件 | 对 D-9 的影响 |
|---|---|---|
| **PASS（条件主路径）** | S0+S1+S2+S5 通过；S3/S4 至少一项通过 | 允许 ms-swift 用于 Qwen/DeepSeek 的 bf16 LoRA；仍保留 Unsloth/TRL |
| **PARTIAL** | S0+S1+S2 通过；S3 失败或 S4 失败 | 仅用于 dense Qwen 小模型；QLoRA/MoE 不声称支持 |
| **FAIL** | S0/S1/S2 任一失败 | D-9 维持「Unsloth/TRL」；ms-swift 只留作观察 |

#### 7.6.8 产物与证据

```
probe/ms-swift-gfx1151/
├── s0-env.json            # rocm-smi / torch / device / 显存
├── pip-freeze.txt         # 依赖快照
├── s1-import.log          # import + swift --version + --help
├── s2-train.log           # 训练日志
├── s2-loss.jsonl          # step/loss/lr/显存
├── s2-adapter/            # LoRA 产物
├── s3-qlora.log           # 可选
├── s4-model.log           # 可选
├── s5-merge.log
├── s5-infer.jsonl
├── s6-repeat.log
└── report.md              # 结论 + 失败归因 + 是否进入 D-9
```

- 每个阶段用 `spec_runner gate` 包一层，session 建议 `sft-probe-msswift-<yyyymmdd>`，exit code 即 verdict。
- `report.md` 写清：站/ROCm/torch/ms-swift 版本、模型、数据 hash、命令、读数、失败归因、结论。
- 本 probe 是**工具可行性**取证，不是审查轮；M7 只在有审查/审计样本时登记。

---

## 8. 阶段三：自动化评测与误差分析

### 8.1 评测三层

| 层 | 工具 | 用途 | 频率 |
|---|---|---|---|
| L1 标准基准 | lm-eval / OpenCompass | 通用能力、回归 | 每次 release |
| L2 领域基准 | EvalPlus / SWE-bench / Lean 验证 | 代码/证明真实能力 | 每次 release + 关键迭代 |
| L3 回归/agentic | promptfoo / DeepEval / Inspect | 提示回归、工具调用、失败复现 | 每次 PR / nightly |

### 8.2 评测协议（先于训练冻结）

1. **评测集冻结**：版本、hash、来源、license、decontam 状态；
2. **去污染**：与训练集做 n-gram/精确匹配；命中即剔除或标记；
3. **多 seed**：至少 3 个 seed（或固定 seed + 多次采样），报告均值与 95% CI；
4. **配对比较**：同一题集上比较 base/adapter，用配对 bootstrap；
5. **等算力**：报告 token/step/GPU-sec 预算；不同预算的对比标「不可比」；
6. **分片报告**：任务、领域、难度、长度、语言、工具可用性；
7. **judge 校准**：人工标注子集，报告一致率/偏差；能用确定性验证器就不用 judge；
8. **失败样本留存**：每条失败保留输入/输出/评分/环境，供误差分析。

### 8.3 误差分析体系

#### 分类法

| 大类 | 子类 | 例子 |
|---|---|---|
| 数据 | 标签错、污染、重复、格式、截断、PII、license | 评测题在训练集里 |
| 模型 | 推理错、事实错、指令遵循、工具调用、代码执行、数学、证明、拒答、安全 | 证明编译过但有 sorry |
| 提示 | 模板、few-shot、系统提示、上下文长度 | 换模板后指标掉 |
| 服务 | 量化退化、tokenizer 不匹配、上下文截断、超时、OOM | Q4 后数学掉点 |

#### 切片维度

任务 / 领域 / 难度 / 输入长度 / 输出长度 / 语言 / 工具可用性 / 模型置信度 / 来源 / 模型规模。

#### 闭环

```
发现失败 → 分类 → 根因（数据/模型/提示/服务）
  → 修复（补数据/改配置/改提示/换量化）
  → 加回归用例 → 重跑评测 → 记录 M7
```

#### 工具映射

| 需求 | 工具 |
|---|---|
| 标准指标 | lm-eval / OpenCompass |
| agent 轨迹 | Inspect AI |
| 逐条对比/回归 | promptfoo / DeepEval |
| trace/span | MLflow / Phoenix |
| 领域验证 | EvalPlus / SWE-bench / Lean |
| 失败样本聚类 | 自建脚本（embedding + 聚类） |

### 8.4 Gate G3（评测可信）

- [ ] `eval-manifest.json` 完整
- [ ] 评测集冻结且去污染
- [ ] 多 seed + 95% CI
- [ ] 分片报告
- [ ] judge 校准（若使用）
- [ ] 失败样本留存 ≥ 约定样本量
- [ ] 与基座/上一版配对比较
- [ ] 结论区分「提升/无差异/回退」，不把无差异写成提升

---

## 9. 阶段四：部署验收

### 9.1 流程

```
1. 导出
   adapter 合并/转换 → GGUF（f16/Q8/Q5/Q4_K_M）
   → tokenizer/chat template 核对

2. 服务
   llama.cpp llama-server 或 Ollama
   → OpenAI 兼容端点
   → 健康检查/日志/指标

3. 性能
   genai-perf：TTFT、ITL/TPOT、吞吐、p95/p99、并发、错误率
   locust/k6：长稳与并发

4. 质量回归
   量化模型重跑 L1/L2 评测
   → 与 bf16/fp16 基线比较，设容忍带

5. 安全
   garak：幻觉、泄漏、注入、越狱、毒性
   promptfoo red team：业务策略/合规

6. 发布
   canary 5-10% → shadow → 全量
   → 回滚演练（模型/配置/量化三件）

7. 验收
   release-manifest + model card + 验收报告
```

### 9.2 验收指标

| 类别 | 指标 | 说明 |
|---|---|---|
| 质量 | 主指标、守卫指标、分片指标 | 量化后不得超出容忍带 |
| 性能 | TTFT p95、ITL p95、吞吐、错误率、OOM | 阈值由基线压测标定 |
| 稳定性 | 长稳 1h/8h、并发阶梯、恢复时间 | 记录环境与配置 |
| 安全 | 高危漏洞数、拒答率、泄漏 | 高危 0 容忍 |
| 运维 | 健康检查、日志、指标、告警 | 可观测性必备 |
| 回滚 | 回滚耗时、回滚后质量 | 必须演练 |

### 9.3 Gate G4（部署验收）

- [ ] `release-manifest.json` 完整
- [ ] 量化模型通过质量回归（容忍带内）
- [ ] 性能达标（TTFT/ITL/吞吐/错误率）
- [ ] 安全扫描无高危
- [ ] 健康检查/日志/指标可用
- [ ] canary/shadow 通过
- [ ] 回滚演练通过
- [ ] model card + known limitations 完成

---

## 10. 阶段计划 P0-P5

> 工作量级：S（天级）/ M（周级）/ L（月级）；不给时间承诺，按依赖推进。

| 阶段 | 目标 | 入口 | 主要交付物 | 退出判据 | 工作量 |
|---|---|---|---|---|---|
| **P0 基线与契约** | 冻结数据/评测/发布契约与基线 | 无 | manifest schema、评测集冻结、基座评测、阈值表、决策记录 | G0 签署 | S-M |
| **P1 数据质量 + 评测基线** | 数据可训练、评测可比较 | P0 | dataset v1、quality report、eval harness v1、去污染报告 | G1 + G3（基线部分） | M |
| **P2 A-1 + SFT 基线** | 单站跑通 SFT | 站上线 + G1 | A-1 报告、SFT adapter、training manifest、复现报告、ms-swift probe 报告（可选） | G2（SFT） | M |
| **P3 对齐与合并** | 偏好对齐；可选合并 | P2 + 偏好数据 | DPO/ORPO adapter、对照报告、（可选）合并报告 | G2（对齐） | M |
| **P4 评测/误差闭环** | 可信评测与误差定位 | P2/P3 | eval manifest、分片报告、失败库、回归用例 | G3 | M |
| **P5 部署验收与运营** | 可上线、可回滚、可监控 | P4 + 导出 | release manifest、GGUF、压测/安全报告、canary | G4 + 运营 | M-L |

### 10.1 阶段依赖

```
P0 ──▶ P1 ──▶ P2 ──▶ P3
        │      │      │
        └──────┴──────┴──▶ P4 ──▶ P5
```

- P1 的评测基线可以与数据并行；
- P3 的合并是可选项，不阻塞 P5（单站 adapter 也可部署）；
- P5 的部署验收必须在 P4 之后，但压测脚本可在 P0/P1 先写好。

### 10.2 每阶段的「不做」

| 阶段 | 不做 |
|---|---|
| P0 | 不训练、不装重型框架 |
| P1 | 不追大模型、不做 RL |
| P2 | 不同时跑三套训练框架 |
| P3 | 不在评测未稳时上 GRPO |
| P4 | 不用单次 run 下结论 |
| P5 | 不在未压测时上 vLLM；不做无回滚发布 |

---

## 11. 验收与指标

### 11.1 四级门禁

| Gate | 名称 | 核心问题 | 失败处理 |
|---|---|---|---|
| G0 | 基线冻结 | 数据/评测/阈值是否可复核？ | 回到 P0 |
| G1 | 数据冻结 | 数据是否干净、可追溯、无污染？ | 回到清洗 |
| G2 | 训练/对齐 | 改进是否真实、可复现？ | 回退到上一 adapter |
| G3 | 评测可信 | 结论是否统计成立、可解释？ | 补 seed/样本/校准 |
| G4 | 部署验收 | 质量/性能/安全/回滚是否全过？ | 回退 release |

### 11.2 统计协议

- 报告均值 + 95% CI；
- 配对比较（同题集）；
- 至少 3 seeds 或明确说明单 seed 限制；
- 报告效应量，不只报 p 值；
- 多重比较时校正（BH 或预注册少量主指标）；
- 不把「无显著差异」写成「提升」；
- 不按结果删题/换题。

### 11.3 Release Checklist

- [ ] dataset/training/eval/release 四 manifest 齐全
- [ ] 所有 hash 可复算
- [ ] 评测集未污染
- [ ] 主指标/守卫指标/分片指标齐全
- [ ] 性能/安全/回滚报告齐全
- [ ] model card 与 known limitations
- [ ] 监控与告警配置
- [ ] 上一版可回滚

---

## 12. 数据与模型治理

### 12.1 版本与血缘

| 对象 | 版本方式 | 血缘 |
|---|---|---|
| 数据 | DVC 指针 + sha256 | source-manifest → dataset-manifest |
| 模型 | adapter hash + base model hash | training-manifest |
| 评测 | eval set hash + config hash | eval-manifest |
| 发布 | release manifest + GGUF hash | release-manifest |

### 12.2 卡片

- **Dataset card**：来源、license、规模、任务、验证器、已知偏差、PII 处理、去污染。
- **Model card**：基座、训练数据、方法、评测、限制、安全、推荐用途、禁止用途。

### 12.3 许可证与隐私

- 每条数据有 license；不允许的来源直接拒绝；
- PII 脱敏后才进入训练；审计样本 0 命中；
- 对外发布前复核 AGPL/BSL/ELv2 组件边界；
- 敏感数据不进入公开 manifest（只存 hash/统计）。

### 12.4 证据链

每个 gate 的决策写入 `decisions` 事件流；审查/审计样本写入 M7；长文档进 `spec/<feature>/`。这与本仓现有治理体系一致。

---

## 13. 风险登记

| # | 风险 | 概率 | 影响 | 缓解 | 触发条件 |
|---|---|---|---|---|---|
| R-1 | A-1 在 gfx1151 不通过 | 中 | 高 | 先冒烟；TRL/PyTorch 回退；缩小模型 | P2 入口 |
| R-2 | 框架 ROCm 支持漂移 | 中 | 中 | 锁版本；每季复测；保留 llama.cpp 路径 | 升级前 |
| R-3 | vLLM APU 不稳定 | 中 | 中 | llama.cpp 主路径；vLLM 仅压测后 | P5 |
| R-4 | 评测污染/过拟合 | 中 | 高 | 去污染；冻结集；holdout；预注册 | P0/P4 |
| R-5 | 数据质量不足 | 高 | 高 | 验证器+人工抽样；拒绝低质来源 | P1 |
| R-6 | 对齐 reward hacking | 中 | 高 | 独立 holdout 验证器；对抗样本 | P3 |
| R-7 | 许可证冲突 | 低 | 高 | 硬过滤；法务复核；内部/对外边界 | 选型 |
| R-8 | 工具堆栈过重 | 中 | 中 | 一段一件；manifest 优先；按需加工具 | 每阶段 |
| R-9 | 三站离线 | 高 | 高 | P0/P1 离线化；训练延后 | 当前 |
| R-10 | 复现失败 | 中 | 中 | 固定 seed/版本；记录环境；多次运行 | P2 |
| R-11 | 人工标注成本高 | 中 | 中 | 程序化验证器优先；抽样审计 | P1 |
| R-12 | 小模型能力上限 | 中 | 中 | 先小后大；以领域指标决策 | P2 |

---

## 14. 决策点与开放问题

| # | 决策 | 选项 | 建议 | 触发 |
|---|---|---|---|---|
| D-1 | 训练主路径 | Unsloth / TRL / LLaMA-Factory / Axolotl | Unsloth 主 + TRL 对照 | A-1 后 |
| D-2 | 模型规模 | 0.6B / 1.5B / 7B / 20B+ | 先 1.5B/4B 闭环；按 [规模分析](CLUSTER_SCALE_ANALYSIS.md) 的 V0–V6 阶梯升 | A-4 实测 |
| D-3 | 对齐方法 | DPO / ORPO / KTO / GRPO | SFT → DPO/ORPO；GRPO 后置 | 偏好数据 + 验证器 |
| D-4 | 合并 / 多站 | 不做 / L0 合并 / FSDP | 单站成立后再评估；L0/DDP 不提高参数上限，只提高吞吐/数据覆盖（见 [规模分析 §7.4](CLUSTER_SCALE_ANALYSIS.md)） | P3 |
| D-5 | 服务引擎 | llama.cpp / Ollama / vLLM | llama.cpp 主；vLLM 条件 | P5 压测 |
| D-6 | 追踪 | 文件 manifest / MLflow | 先 manifest；实验 >2 并发再 MLflow | P1 |
| D-7 | 人工标注 | 不做 / Argilla | 先程序化；抽样再人工 | 数据审计 |
| D-8 | 编排 | 脚本 / Prefect / Dagster | 先脚本；定时+依赖图再上 | P4/P5 |
| D-9 | Qwen/DeepSeek 训练栈 | Unsloth/TRL / ms-swift | 先 Unsloth/TRL；ms-swift 按 §7.6 probe，通过后作 Qwen/DeepSeek 路径 | P2 |
| D-10 | Agent RL | 不做 / ART / SkyRL / ROLL | 后置；SFT+偏好对齐稳定后再评估 | P3 之后 |

**开放问题**：

1. 目标模型规模与显存/吞吐的实测边界；
2. 数理/代码/证明三类数据的配比；
3. 偏好数据从验证器自动生成的比例与偏差；
4. GRPO 在本集群的投入产出比；
5. L0 合并是否优于单站全量数据训练；
6. 量化（Q4/Q5/Q8）对领域指标的容忍带；
7. 人工标注的最小可行规模；
8. 是否需要在三站之外增加一台评测机。

---

## 15. 与现有仓的接线

### 15.1 建议立项方式

- 本文件是**总纲**，不直接产生代码；
- 建议以新批次（如 `P-013`）立项，按十步流程拆成 `spec/<feature>/RESEARCH.md` / `DESIGN.md` / `IMPLEMENTATION.md` / `CHECKLIST.md`；
- 本文件可直接作为 RESEARCH 的「综合分析」与 DESIGN 的「路线输入」；
- 每个阶段结束时，按现有门禁跑 `dc_validator` / `m7_stats` / `repo_stats` / `degradation_gate` / `step_enforce`。

### 15.2 复用清单

| 现有件 | 复用方式 |
|---|---|
| `spec/domain-sft-pipeline/` | 七段骨架、L1-L6 规律、验证器设计 |
| `spec/distributed-sft/` | L0 合并、三臂评估、不变式 |
| `spec/a1-smoke-test/` | A-1 六闸门，作为 P2 准入 |
| `scripts/` 门禁 | 每阶段文档/台账一致性 |
| `tools/spec_runner/` | 决策链与事件流 |
| `docs/M7_EVIDENCE_LOG.md` | 审查/审计样本 |
| `docs/code-wiki/` | 工具链使用手册 |

### 15.3 不要重复的部分

- 不要重写 `spec/domain-sft-pipeline/DESIGN.md` 的七段接口；本路线只加「数据治理/评测统计/部署验收」三层。
- 不要把 `A-1` 冒烟设计再写一遍；直接引用并在 P2 执行。
- 不要把 `CODE_WIKI` 的工具说明复制进总纲；用链接。

---

## 16. 参考与证据

### 16.1 本仓文档

- [七段流程调研](../../spec/domain-sft-pipeline/RESEARCH.md)
- [七段流程设计](../../spec/domain-sft-pipeline/DESIGN.md)
- [分布式 SFT 设计](../../spec/distributed-sft/DESIGN.md)
- [A-1 冒烟设计](../../spec/a1-smoke-test/DESIGN.md)
- [集群微调规模分析](CLUSTER_SCALE_ANALYSIS.md)
- [Code Wiki：Spec_Runner](../code-wiki/05-spec-runner.md)
- [Code Wiki：运行手册](../code-wiki/07-running.md)

### 16.2 外部框架（详见 [调研文档](FRAMEWORK_RESEARCH.md)）

- [Data-Juicer](https://datajuicer.github.io/data-juicer/en/main/)
- [Unsloth AMD 文档](https://unsloth.ai/docs/get-started/install/amd/amd)
- [TRL](https://huggingface.co/docs/trl)
- [LLaMA-Factory](https://llamafactory.readthedocs.io/)
- [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness)
- [OpenCompass](https://opencompass.readthedocs.io/)
- [Inspect AI](https://inspect.aisi.org.uk/)
- [vLLM ROCm 安装](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/)
- [llama.cpp](https://github.com/ggml-org/llama.cpp)
- [garak](https://garak.ai/)
- [Amazon fmeval](https://pypi.org/project/fmeval/)
- [Google Tunix](https://pypi.org/project/google-tunix/)
- [Google MaxText](https://pypi.org/project/maxtext/)
- [Meta torchtune](https://pypi.org/project/torchtune/)
- [AI2 open-instruct](https://allenai.github.io/open-instruct/)
- [Alibaba ms-swift](https://pypi.org/project/ms-swift/)
- [DeepSeek-Prover-V2](https://arxiv.org/pdf/2504.21801)
- [OpenPipe ART](https://pypi.org/project/openpipe-art/)
- [SkyRL](https://sky.cs.berkeley.edu/project/skyrl/)

---

## 17. 修订历史

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-04 | v1.0 | 初版——四段路线、P0-P5 阶段、G0-G4 门禁、四类 manifest、选型矩阵与风险登记 |
| 2026-12-04 | v1.1 | 补充 Amazon/DeepSeek/Google/Meta/Microsoft/Alibaba/ByteDance/AI2/Mistral 等企业开源项目；新增 ms-swift 条件路径、ART/SkyRL/ROLL 观察项、企业项目定位表 |
| 2026-12-04 | v1.2 | 新增 §7.6 `ms-swift` 对 gfx1151 的 S0-S6 probe 计划（环境/导入/最小 SFT/QLoRA/目标模型/导出/复现），含失败归因与 D-9 判定 |
