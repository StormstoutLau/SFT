# 社区开源框架调研：SFT 全生命周期管线

> **快照**: 2026-12-04
> **范围**: 数据质量与流程建设 → 进阶微调与模型对齐 → 自动化评测与误差分析 → 部署验收
> **目标硬件**: `D:\RPC` 三机 Strix Halo（Ryzen AI Max+ 395 / gfx1151 / 128 GB UMA / USB4）
> **用途**: 为 [SFT 管线路线总纲](SFT_PIPELINE_ROADMAP.md) 提供选型证据
> **来源分级**: `S1` 官方文档/官方仓库 · `S2` 官方发布说明/论文/PyPI 元数据 · `S3` 第三方社区 · `S4` 未取证。⚠ 这是**来源级**，不是本仓 `E1-E5` 的可重放性分级，两者不混用。

---

## 1. 调研问题与方法

### 1.1 四个问题

1. 每个管线段有哪些**仍活跃**的开源框架，许可证是什么？
2. 哪些能在 **AMD ROCm / gfx1151** 上跑，哪些是 NVIDIA-only？
3. 哪些适合**单人 + 三机小集群**，哪些是为千卡集群设计的重装配？
4. 如何组合成一条**可验收、可回滚、可复现**的管线，而不是工具堆栈？

### 1.2 方法

| 通道 | 用途 | 状态 |
|---|---|---|
| WebSearch | 官方文档、发布说明、许可证 | 可用 |
| WebFetch | 官方页面全文核对 | 可用（部分页面截断，已读关键段） |
| 本仓既有文档 | P-010/P-012 七段设计、P-002/P-006 集群约束 | 已读 |
| `D:\RPC` 既有读数 | gfx1151 / ROCm / RCCL / Lean 池 | 沿用仓内登记，未重测 |

**降级说明**：本轮未对每个框架做本地安装实测；所有「可用性」判断分三类：

- **官方声明可用**（S1/S2）——仍需本仓 A-1 冒烟复现；
- **官方声明目标硬件不含 gfx1151**（S1）——列为排除或条件使用；
- **框架层可运行但无官方 gfx1151 声明**（S3/S4）——列为候选，须本地 probe。

---

## 2. 结论摘要

1. **生态是分裂的**：数据治理与 RL 训练栈高度 NVIDIA/CUDA 化；AMD 可用路径集中在 Unsloth、PyTorch/TRL、llama.cpp，以及刚获得官方 gfx1151 条目的 vLLM。`NeMo Curator`、`OpenRLHF`、`LMDeploy` 不适合作为本集群主路径。
2. **数据质量段收益最高、硬件门槛最低**：`Data-Juicer` 已到 v1.6.3，含去重、PII 脱敏、**benchmark contamination filter**、Ray 扩展；配 `Pandera` 数据契约 + 领域验证器（exec / math_eq / Lean）+ `DVC` 版本化，可在离线/CPU 阶段完成大半。
3. **训练与对齐段应「Unsloth 主路径 + TRL 可复现脚本 + 一个对照框架」**：Unsloth 官方 AMD 页面明确列出 gfx1151 Full 支持（训练/推理/RL），核心包 Apache-2.0；TRL 提供 SFT/DPO/GRPO 的清晰 API；LLaMA-Factory/Axolotl 用作交叉验证，而非同时维护三套。
4. **评测段应「先建评测、再训模型」**：`lm-evaluation-harness`（MIT）覆盖标准基准，`OpenCompass`（Apache-2.0）补广度与中文，`Inspect AI`（MIT）补 agentic/trace，领域基准用 EvalPlus/SWE-bench/Lean。误差分析靠 trace + 分层切片，不靠单看总分。
5. **部署段在 Strix Halo 上应「llama.cpp/Ollama 主、vLLM 条件」**：llama.cpp HIP 有 AMD 官方 gfx1151 构建指引；vLLM 官方已列 gfx1151（ROCm 7.0.2+），但社区对 APU 稳定性有争议，必须本地压测；SGLang 的 AMD 文档面向 MI300/MI355，不作为 APU 主路径。
6. **流程上不要先上重编排**：用仓内 `spec/` + 事件流 + manifest + Python CLI 就够；`Prefect/Dagster/Kubeflow` 等到「多步骤定时 + 多实验并发」出现后再引入。
7. **企业近期开源项目多但本地可落地少**：Amazon 偏 AWS、Google 偏 TPU/JAX、Meta/Microsoft 多 CUDA 配方；能直接进 gfx1151 主路径的只有 Data-Juicer（CPU）与 ms-swift（AMD MI300 ROCm，gfx1151 需 probe），其余借配方与评测维度。

---

## 3. 分段 landscape

### 3.1 数据质量与治理

| 框架 | 角色 | 许可证 | 硬件/部署 | 关键能力 | 结论 |
|---|---|---|---|---|---|
| **Data-Juicer** | 数据清洗/过滤/去重/合成 | Apache-2.0 | Python ≥3.10；CPU/Ray；GPU OP 多为 CUDA 优化 | 50+ OP、YAML recipe、MinHash/SimHash 去重、PII 脱敏、**benchmark contamination filter**（v1.6.3）、Ray 扩展 | ★ **主路径**；优先用 CPU OP，GPU OP 逐项验证 |
| **datatrove** | 大规模文本过滤/去重 | Apache-2.0 | Python；平台无关；FineWeb 管线所用 | reader/filter/dedup/writer 管道块、MinHash、多进程/Slurm | 备选；若数据以网页文本为主 |
| **NeMo Curator** | NVIDIA 数据治理套件 | Apache-2.0 | **NVIDIA GPU + CUDA 12**（官方要求） | 文本/图像/视频/音频 curation、去重、分类 | ❌ **排除**（AMD 不可用） |
| **Pandera** | DataFrame 数据契约 | MIT | 纯 Python | schema、类型、约束、CI 校验 | ★ 主路径；定义 SFT 样本契约 |
| **Great Expectations** | 数据质量断言/报告 | Apache-2.0 | 纯 Python | Expectation suite、Data Docs | 备选；偏仓库/表，JSONL 场景偏重 |
| **Argilla** | 人工标注/数据 curation | Apache-2.0 | 服务端 + Python SDK | 标注 UI、反馈数据集、HITL | 可选；有人工审核需求时接入 |
| **cleanlab** | 标签噪声检测 | 历史上 AGPL-3.0；PyPI 现标 Apache-2.0 | 纯 Python | confident learning、label issue 检测 | ⚠ 许可证需法务复核后再用 |
| **DVC** | 数据/模型版本化 | Apache-2.0 | 纯 Python + 远端存储 | 数据指针、版本、复现 | ★ 主路径；与 manifest 互补 |
| **lakeFS** | 数据湖版本化 | v1.87+ 转 **BSL**（旧版 Apache-2.0） | 服务端 | 类 Git 分支/提交 | ⚠ 新版本 BSL，不作为默认；DVC 足够 |
| **text-dedup** | 文本去重库 | Apache-2.0 | 纯 Python | MinHash/SimHash 等 | 备选；Data-Juicer 已覆盖 |

**关键判断**：

- 数据段不需要 GPU 也能完成 80%：schema、去重、PII、license、contamination、格式统一都是 CPU 任务；领域验证器（exec/math/Lean）才是算力点。
- **benchmark contamination filter 是评测可信度的前置**：Data-Juicer v1.6.3 提供 n-gram 重叠过滤，应在训练前对评测集做反向检查。
- `NeMo Curator` 的能力很强，但官方要求 NVIDIA GPU + CUDA 12，直接排除，避免「装了跑不动」。

### 3.2 微调与模型对齐

| 框架 | 角色 | 许可证 | ROCm/gfx1151 | 关键能力 | 结论 |
|---|---|---|---|---|---|
| **Unsloth** | LoRA/QLoRA/全参/RL | 核心 **Apache-2.0**；Studio UI **AGPL-3.0** | 官方 AMD 页面列 **gfx1151 Full**（Windows/WSL/Linux）；含 llama.cpp ROCm 预编译 | 2x 速度/70% 显存、SFT/DPO/GRPO、GGUF 导出 | ★ **主路径**（库/脚本）；Studio 可选，注意 AGPL |
| **TRL** | SFT/DPO/GRPO 训练库 | Apache-2.0 | PyTorch 层；无官方 gfx1151 声明 | `SFTTrainer`/`DPOTrainer`/`GRPOTrainer`、与 PEFT/Transformers 集成 | ★ **主路径**（可复现脚本/对照） |
| **LLaMA-Factory** | 统一微调/对齐 CLI+WebUI | Apache-2.0 | AMD ROCm 教程以 **MI300X** 为例；APU 未官方验证 | DPO/KTO/ORPO/SimPO/PPO、100+ 模型、LoRA/全参 | 对照框架；不在 APU 上同时维护 |
| **Axolotl** | YAML 驱动微调 | Apache-2.0 | 官方 ROCm 6.0+；AMD HPC 文档 | LoRA/QLoRA、配置化、Triton 优化 | 对照框架；APU 需 probe |
| **verl** | RL/RLHF 编排 | Apache-2.0 | ROCm 文档面向 **AMD Instinct**（MI300 等） | PPO/GRPO、FSDP、vLLM/SGLang、3D-HybridEngine | 条件使用；多机/Instinct 时再评估 |
| **OpenRLHF** | RLHF 框架 | Apache-2.0 | PyPI 分类器标 **NVIDIA CUDA**；无官方 ROCm | PPO/GRPO、Ray/vLLM | ❌ 不作为主路径 |
| **torchtune** | PyTorch 原生微调 | BSD-3-Clause | PyTorch 层；ROCm 取决于 torch | LoRA/全参、配方化 | 备选；生态小于 TRL |
| **ms-swift** | ModelScope 微调 | Apache-2.0 | 主要 NVIDIA/Ascend；ROCm 未核 | SFT/DPO/GRPO、多模态 | 备选；本集群不优先 |

**关键判断**：

- **Unsloth 的官方 gfx1151 声明是重要变化**：官方 AMD 页面把 RDNA 3.5 / gfx1150-1152 列为 Full，并说明 Strix Halo 在 Linux/WSL/Windows 优化。但「官方声明」仍需本仓 A-1 冒烟复现（尤其 MoE + bf16）。
- **TRL 是「可复现基线」的好载体**：代码短、配置透明、便于把数据/seed/超参写进 manifest；Unsloth 作为性能路径，TRL 作为对照路径，二者同数据同配置跑一次即可判断差异。
- **对齐方法顺序**：SFT → DPO/ORPO/KTO → （可选）GRPO。GRPO 需要可验证 reward（单测/Lean/符号判等），在评测与验证器未稳定前不启动。
- **LLaMA-Factory/Axolotl 只在需要交叉验证时启用**，避免三套训练栈同时维护。

### 3.3 自动化评测与误差分析

| 框架 | 角色 | 许可证 | 硬件 | 关键能力 | 结论 |
|---|---|---|---|---|---|
| **lm-evaluation-harness** | 标准基准评测 | MIT | HF/vLLM/API 后端；ROCm 取决于后端 | 数百任务、YAML/Jinja、few-shot、vLLM 加速 | ★ **主路径**（标准基准） |
| **OpenCompass** | 广覆盖评测平台 | Apache-2.0 | HF/vLLM/LMDeploy；Local/Slurm/云 runner | 100+ 数据集、中文/多模态、榜单式 | ★ **主路径**（广度/中文） |
| **Inspect AI** | Agentic/前沿评测 | MIT | API/本地模型；trace + sandbox | 200+ evals、agent 轨迹、Docker/K8s sandbox、View UI | ★ **主路径**（agentic/误差分析） |
| **promptfoo** | Prompt/模型回归 + 红队 | MIT | API/本地；CI 友好 | 断言、对比、50+ 漏洞扫描、CI | ★ **主路径**（回归/红队） |
| **DeepEval** | pytest 风格 LLM 评测 | Apache-2.0 | API/本地 | 50+ 指标、CI、单元测试化 | 备选/补充（应用层指标） |
| **MLflow** | 实验追踪 + GenAI eval/trace | Apache-2.0 | 自托管 | 参数/指标/artifact、trace、50+ 指标 | ★ **主路径**（追踪） |
| **Arize Phoenix** | LLM trace/评估 UI | **Elastic License 2.0** | 自托管 | OpenTelemetry、span、eval、UI | 可选；ELv2 非 OSI，内部用可，对外托管需复核 |
| **W&B Weave** | trace/eval | Apache-2.0（SDK） | SaaS/自托管 | trace、scorer、datasets | 可选；与 MLflow 二选一 |
| **EvalPlus** | 代码正确性 | Apache-2.0 | 执行环境 | HumanEval+/MBPP+ 扩展测试 | ★ 领域基准 |
| **SWE-bench** | 真实仓库修 issue | MIT（仓库） | Docker 环境 | FAIL_TO_PASS/PASS_TO_PASS | ★ 领域基准（重） |
| **Lean 验证池** | 证明正确性 | 本仓/`D:\RPC` 自有 | CPU/Lean | 编译 + sorry-free + axiom 审计 | ★ 领域基准（既有优势） |

**关键判断**：

- **评测要分三层**：标准基准（lm-eval/OpenCompass）、领域基准（EvalPlus/SWE-bench/Lean）、回归/agentic（promptfoo/DeepEval/Inspect）。只看一层会被 Goodhart。
- **误差分析必须有 trace**：Inspect 的 trajectory、MLflow/Phoenix 的 span、promptfoo 的逐条结果，才能把「错」定位到数据/模型/提示/服务。
- **LLM-as-judge 要校准**：先用人工标注子集校准 judge，报告一致性；能用确定性验证器（单测/符号/Lean）就不用 judge。
- **评测集先去污染**：Data-Juicer 的 contamination filter + 精确 hash 双查；否则提升可能来自泄漏。

### 3.4 部署与验收

| 框架/工具 | 角色 | 许可证 | gfx1151/ROCm | 关键能力 | 结论 |
|---|---|---|---|---|---|
| **llama.cpp** | 本地推理/服务 | MIT | AMD 官方 playbook 给出 `-DGGML_HIP=ON -DAMDGPU_TARGETS="gfx1151"` | GGUF、`llama-server` OpenAI 兼容、CPU/GPU 混合 | ★ **主路径** |
| **Ollama** | 本地模型运行 | MIT | ROCm 后端；APU 需版本核对 | 模型管理、OpenAI 兼容子集 | ★ 开发/便捷路径 |
| **vLLM** | 高吞吐服务 | Apache-2.0 | 官方列 gfx1151（ROCm 7.0.2+）；Windows 不支持 | PagedAttention、continuous batching、OpenAI API | 条件使用；APU 稳定性须本地压测 |
| **SGLang** | 高吞吐服务 | Apache-2.0 | AMD 文档面向 MI300/MI355 | RadixAttention、结构化生成 | ❌ APU 不作主路径 |
| **LMDeploy** | 推理服务 | Apache-2.0 | 主要 NVIDIA | TurboMind、量化 | ❌ 排除 |
| **genai-perf** | 推理压测 | NVIDIA 工具（Apache-2.0 系） | 客户端，OpenAI API，硬件无关 | TTFT/ITL/吞吐/p95 | ★ **主路径**（压测） |
| **locust / k6** | 并发压测 | MIT/Apache-2.0 | 客户端 | 并发、错误率、SLA | 补充 |
| **garak** | LLM 漏洞扫描 | Apache-2.0 | API/本地 | 幻觉、泄漏、注入、越狱、毒性 | ★ **主路径**（安全） |
| **promptfoo** | 红队/回归 | MIT | API/本地 | 50+ 漏洞、CI | ★ 补充（安全+回归） |
| **Prometheus/Grafana** | 监控 | Apache-2.0 | 服务端 | 指标、告警、看板 | 运营期接入 |

**关键判断**：

- **Strix Halo 的部署主路径是 llama.cpp/Ollama，不是 vLLM/SGLang**：官方/社区证据都指向 GGUF + HIP 更稳；vLLM 虽官方列 gfx1151，但 APU 稳定性有争议，必须压测后再决定。
- **验收不是「能启动」**：要同时过质量回归、性能、安全、回滚四类门；量化模型是新模型，必须重跑评测。
- **genai-perf 是客户端工具**，通过 OpenAI API 压测，不依赖 NVIDIA GPU；适合本集群。

### 3.5 编排、追踪与版本

| 工具 | 角色 | 许可证 | 结论 |
|---|---|---|---|
| **MLflow** | 实验追踪 + eval + trace | Apache-2.0 | ★ 主路径；自托管、与训练脚本解耦 |
| **Prefect** | 工作流编排 | Apache-2.0 | 条件使用；多步骤定时后再引入 |
| **Dagster** | 数据资产编排 | Apache-2.0 | 条件使用；数据资产血缘复杂时 |
| **Ray** | 分布式执行 | Apache-2.0 | Data-Juicer 已用；不自建 |
| **Kubeflow/Argo** | K8s 编排 | Apache-2.0 | ❌ 第一阶段不引入 |
| **DVC** | 数据/模型版本 | Apache-2.0 | ★ 主路径 |
| **lakeFS** | 数据湖版本 | BSL（v1.87+） | 不默认；DVC 足够 |

**关键判断**：本仓是「单人 + 三机」，编排复杂度应低于工具复杂度。先用 Python CLI + manifest + systemd/cron；只有当「多实验并发 + 定时重跑 + 依赖图」真实出现时，才引入 Prefect/Dagster。

---

## 3.6 企业开源项目补充（2025-2026）

> 这一节只回答「哪些知名企业的近期开源项目值得看、在本集群能用到什么程度」。结论按**本地可用性**排序，不按公司知名度排序。

### 3.6.1 总表

| 企业 | 项目 | 管线段 | 许可证 | 本地 gfx1151 适配 | 定位 |
|---|---|---|---|---|---|
| **Amazon** | **fmeval** | 评测 | Apache-2.0 | 评测库，HF/API 可跑；AWS 生态为主 | 评测备选（不是训练） |
| **Amazon** | **UAEF** | Agent 评测 | Apache-2.0 | Python + AWS CDK；本地可读代码，部署偏 AWS | Agent 闭环评测参考 |
| **Amazon** | **awsome-distributed-ai** | 训练/集群配方 | MIT-0 | AWS HyperPod/ParallelCluster/EKS；非本地 | 集群配方与流程参考，不落地 |
| **DeepSeek** | **DeepSeek-V3.2 / V3.2-Exp** | 模型 | 代码 MIT；权重 DeepSeek License | 模型可在本地推理/微调；无通用训练框架 | 模型来源，不是框架 |
| **DeepSeek** | **DeepSeek-Prover-V1.5 / V2** | 证明 RL/数据 | 代码 MIT；权重 DeepSeek License | Lean 4 证明任务；算力需求高 | 领域参考（证明数据/RL） |
| **Google** | **Tunix** | 后训练（SFT/DPO/ORPO/PPO/GRPO） | Apache-2.0 | JAX；TPU 优先，GPU/CPU 可装；无 ROCm 声明 | 参考架构，不作本地主路径 |
| **Google** | **MaxText** | 预训练/SFT/GRPO/GSPO | Apache-2.0 | JAX；TPU/GPU；无 ROCm 声明 | 大规模训练参考 |
| **Google** | **Gemma 4 配方** | 模型/微调 | Gemma 许可 | 通过 MaxText/Tunix 支持；本地需另验 | 模型与配方参考 |
| **Meta** | **torchtune** | SFT/LoRA/全参 | BSD-3-Clause | PyTorch 原生；无 gfx1151 官方声明 | 可 probe 的对照框架 |
| **Meta** | **Llama Recipes / Cookbook** | 微调配方 | 仓库许可 + Llama 模型许可 | PyTorch；无 ROCm 官方声明 | 配方参考；许可需逐项核 |
| **Meta** | **Lingua** | 预训练研究 | BSD | PyTorch；研究代码 | 预训练参考，不落地 |
| **Microsoft** | **PhiCookBook** | 微调配方 | 仓库许可 + 模型许可另计 | TRL/PEFT 配方；无特殊 AMD 支持 | 小模型配方参考 |
| **Microsoft** | **BitNet** | 1.58-bit 推理/量化 | 代码 MIT（需核）/模型许可另计 | CPU/推理为主；训练代码有限 | 量化/推理参考，不是微调框架 |
| **Alibaba** | **ms-swift** | SFT/对齐/部署 | Apache-2.0 | 官方支持 AMD MI300 ROCm；gfx1151 未列 | ★ 条件主路径（Qwen/DeepSeek 模型） |
| **Alibaba** | **ROLL** | RL（PPO/GRPO） | Apache-2.0 | Ray 分布式；ROCm 未列 | 条件使用（多机 RL） |
| **Alibaba** | **Data-Juicer** | 数据治理 | Apache-2.0 | CPU/Ray；GPU OP 需逐项验 | ★ 主路径（已在 §3.1） |
| **ByteDance** | **verl** | RL/RLHF | Apache-2.0 | ROCm 面向 Instinct | 条件使用（多机/Instinct） |
| **ByteDance** | **Laminar** | 异步 RL | Apache-2.0 | 2026-11 开源；面向大规模 RL | 观察，不落地 |
| **AI2** | **open-instruct** | SFT/DPO/RLVR | Apache-2.0 | PyTorch；无 ROCm 官方声明 | 配方参考（Olmo 3/Tülu 3） |
| **AI2** | **OLMo-core / Dolma** | 训练/数据 | Apache-2.0 | PyTorch/JAX；无 ROCm 官方声明 | 全开放配方参考 |
| **Mistral** | **mistral-finetune** | LoRA 微调 | Apache-2.0 | PyTorch；无 gfx1151 声明 | 轻量对照框架 |
| **OpenPipe** | **ART** | Agent RL（GRPO） | Apache-2.0 | 构建在 Unsloth GRPO 上 | 条件使用（多轮 Agent） |
| **Berkeley** | **SkyRL** | Agent RL | Apache-2.0 | 基于 verl/OpenHands；多机 GPU | 观察，不落地 |
| **Stanford** | **HELM** | 评测 | Apache-2.0 | API/HF；据第三方 2026-06 进维护模式 | 参考，不作主路径 |
| **HuggingFace** | **LightEval** | 评测 | MIT | HF/API；轻量、逐样本结果 | 评测备选（已在 §3.3） |

### 3.6.2 重点项目的实际含义

**Amazon**

- `fmeval` 是 Amazon 的 Foundation Model Evaluations 库，Apache-2.0，覆盖开放式生成、摘要、分类、QA、毒性等；适合作为「第二评测臂」，但生态偏 SageMaker/Bedrock。
- `awsome-distributed-ai`（原 awsome-distributed-training）是 MIT-0 的 AWS 参考架构，覆盖 HyperPod/ParallelCluster/EKS、Slurm/K8s、PyTorch/JAX。**流程与配方可读，硬件不可迁移**。
- `UAEF` 是 agent 闭环评测（Apache-2.0），对「多轮工具调用」的评测设计有参考价值，但部署依赖 AWS CDK。

**DeepSeek**

- DeepSeek 开源的是**模型与部分领域流水线**，不是通用 SFT 框架：V3.2/V3.2-Exp 提供权重与推理代码；Prover V1.5/V2 提供 Lean 4 证明模型与 RL/数据管线。
- 代码多为 MIT，**权重是自定义 DeepSeek License**（允许商用但有条件），与 Apache-2.0 代码要分开看。
- 对本集群：DeepSeek 模型可用 Unsloth/TRL/ms-swift 微调；Prover V2 的 Lean 数据/RL 思路可借鉴，但算力需求高，不作为第一阶段主路径。

**Google**

- `Tunix` 是 JAX 后训练库，覆盖 SFT（全参/PEFT）、DPO、ORPO、PPO、GRPO、agentic RL；Apache-2.0，但**TPU 优先**，GPU/CPU 可装，**ROCm 未列**。
- `MaxText` 是 JAX 大规模训练参考实现，支持 SFT、GRPO、GSPO，已支持 Gemma 4；**TPU/GPU，不是 ROCm**。
- 对本集群：作为**配方与架构参考**，不作为落地主路径；如果未来换 Instinct/TPU，再评估。

**Meta**

- `torchtune` 是 PyTorch 原生、可 hack 的微调库（BSD-3），支持全参/LoRA/FSDP；无 gfx1151 官方声明，但 PyTorch 层可 probe。
- `Llama Recipes/Cookbook` 是配方集合，代码许可与 Llama 模型许可分离；不能把「配方可跑」当成「模型可商用」。
- `Lingua` 是预训练研究代码（BSD），与本路线的 SFT 关系弱。

**Microsoft**

- `PhiCookBook` 是 Phi 系列微调配方（多用 TRL/PEFT），不是框架；适合作为小模型 SFT 的配方参考。
- `BitNet` 是 1.58-bit 推理/量化路线，官方仓库以 CPU 推理为主；**不是通用微调框架**，但可作为「量化后质量/性能」的参考。

**Alibaba**

- `ms-swift` 是 ModelScope 的训练/部署框架，Apache-2.0，支持 500+ 文本模型、LoRA/QLoRA/DoRA、SFT/DPO/GRPO 等；**官方支持 AMD MI300 ROCm**，但 **gfx1151 未列**。
- `ROLL` 是 Ray 分布式 RL 框架（PPO/GRPO），Apache-2.0；面向大规模 RL，APU 未列。
- `Data-Juicer` 已在主路径；三者可形成「Qwen/DeepSeek 模型 + ms-swift + ROLL」的条件组合。

**ByteDance**

- `verl` 是 RL 训练库，ROCm 文档面向 AMD Instinct；`Laminar` 是 2026-11 开源的异步 RL，面向大规模。两者都不适合作为 APU 单机主路径。

**AI2**

- `open-instruct` 是 Olmo 3/Tülu 3 的后训练代码（SFT/DPO/RLVR），Apache-2.0；**配方透明度最高**，适合作为「如何组织后训练数据与阶段」的参考。
- `OLMo-core`/`Dolma` 提供训练与数据工具；同样无 ROCm 官方声明。

**Mistral**

- `mistral-finetune` 是轻量 LoRA 微调代码（Apache-2.0），适合作为「最小可读训练脚本」的对照；无 gfx1151 声明。

**OpenPipe / Berkeley**

- `ART` 构建在 Unsloth GRPO 上，专注多轮 Agent RL；如果 Unsloth 在 gfx1151 跑通，ART 是 Agent 场景的候选。
- `SkyRL` 基于 verl/OpenHands，面向长程 Agent RL；多机 GPU 场景，APU 不优先。

**Stanford / HuggingFace**

- `HELM` 是 Holistic Evaluation 框架（Apache-2.0），但 2026-06 进入维护模式；作为评测维度参考，不作为主路径。
- `LightEval` 是 HF 的轻量评测库（MIT），逐样本结果友好；可作为 `lm-eval` 的补充。

### 3.6.3 企业项目对主路径的影响

1. **主路径不变**：`Data-Juicer + Pandera + DVC + Unsloth/TRL + lm-eval/OpenCompass/Inspect + llama.cpp`。
2. **新增一条条件路径**：Qwen/DeepSeek 模型可用 `ms-swift`（Apache-2.0，AMD MI300 ROCm；gfx1151 需 probe）。
3. **新增两条可选路径**：Agent RL 用 `ART`（依赖 Unsloth GRPO）；多机 RL 用 `verl/ROLL/SkyRL`（Instinct/GPU 场景）。
4. **新增三个参考源**：`open-instruct`（后训练组织）、`Tunix/MaxText`（JAX/TPU 架构）、`fmeval/LightEval/HELM`（评测维度）。
5. **明确不落地**：`awsome-distributed-ai`（AWS-only）、`Tunix/MaxText`（TPU/GPU，无 ROCm）、`Lingua`（预训练）、`BitNet`（推理/量化，不是微调框架）。

---

## 4. 对比矩阵（按管线段）

| 段 | 主路径 | 对照/备选 | 明确排除 | 排除理由 |
|---|---|---|---|---|
| 数据契约 | Pandera | Great Expectations | — | — |
| 数据清洗 | Data-Juicer | datatrove / Dolma / text-dedup | NeMo Curator | NVIDIA GPU + CUDA 12 硬要求 |
| 数据版本 | DVC | 内容 hash manifest | lakeFS（新版） | BSL 许可 |
| 人工标注 | Argilla | 自建 CSV/审阅表 | — | — |
| SFT | Unsloth（性能）/ TRL（可复现） | ms-swift（Qwen/DeepSeek）/ torchtune / mistral-finetune / LLaMA-Factory / Axolotl | — | — |
| 偏好对齐 | TRL DPO/ORPO；Unsloth | ms-swift / open-instruct（参考）/ Tunix（参考） | — | — |
| 可验证 RL | verl（条件） | ROLL / ART / SkyRL / Laminar（观察） | OpenRLHF | PyPI 分类器 CUDA；无 ROCm 声明 |
| 标准评测 | lm-eval | OpenCompass / LightEval / fmeval | — | — |
| Agentic/误差 | Inspect AI | Phoenix/MLflow trace / UAEF（参考） | — | — |
| 回归/红队 | promptfoo | DeepEval | — | — |
| 追踪 | MLflow | W&B Weave | — | 二选一，避免双写 |
| 服务 | llama.cpp/Ollama | vLLM（条件） | SGLang / LMDeploy | SGLang AMD 面向 MI300+；LMDeploy NVIDIA |
| 压测 | genai-perf | locust/k6 | — | — |
| 安全 | garak | promptfoo red team | — | — |

---

## 5. gfx1151 适配深挖

### 5.1 官方声明与实际风险

| 组件 | 官方声明 | 实际风险 | 结论 |
|---|---|---|---|
| Unsloth | 官方 AMD 页列 RDNA 3.5 / gfx1151 **Full**，支持训练/推理/RL | 本仓未实测；MoE + bf16 + 4-bit 组合仍需 A-1 复现 | 主路径，但 A-1 是准入闸 |
| vLLM | 官方安装页列 Ryzen AI MAX / AI 300（gfx1151/1150），要求 ROCm 7.0.2+ | Windows 不支持；APU 稳定性社区有争议；需 WSL/Linux + 压测 | 条件使用；先 llama.cpp |
| llama.cpp | AMD playbook 给出 gfx1151 HIP 构建；Unsloth 提供每日 ROCm 预编译 | 需处理 GTT/显存、内核参数、hipBLASLt 配置 | 主路径 |
| SGLang | AMD 文档面向 MI300/MI355 | APU 未列 | 排除 |
| verl | ROCm 文档面向 AMD Instinct | APU 未列；容器基线 ROCm 7.14/torch 2.12 | 条件使用（多机/Instinct） |
| LLaMA-Factory | ROCm 教程 MI300X | APU 未验证；AMD playbook 建议 fp16 | 对照框架，需 probe |
| Axolotl | ROCm 6.0+；AMD HPC 文档 | 主要 Instinct 场景 | 对照框架，需 probe |
| TRL | PyTorch 生态 | 无官方 gfx1151 声明；取决于 torch/ROCm | 主路径（脚本），需 probe |
| ms-swift | 官方支持 AMD MI300 ROCm | gfx1151 未列；APU 需 probe | 条件主路径（Qwen/DeepSeek） |
| torchtune | PyTorch 原生；无官方 gfx1151 | 取决于 torch/ROCm | 对照框架，可 probe |
| open-instruct | PyTorch；无 ROCm 官方声明 | 配方参考 | 参考，不落地 |
| Tunix / MaxText | JAX；TPU/GPU；无 ROCm | 不作本地主路径 | 参考架构 |
| DeepSeek-Prover V2 | Lean 4；代码 MIT/权重自定义 | 算力高；非通用微调 | 领域参考 |
| ART / SkyRL / ROLL | 构建在 Unsloth/verl；多机 GPU | APU 未列 | 观察/条件 |
| fmeval / LightEval / HELM | 评测库；硬件无关 | 可本地/API | 评测备选 |

### 5.2 关键含义

1. **「官方支持」≠「本集群已证」**：Unsloth/vLLM 的官方条目提升了先验，但本仓仍须用 A-1 六闸门复现，尤其是 MoE、bf16、4-bit、导出闭环。
2. **部署与训练要分开选型**：训练可用 Unsloth/TRL，部署优先 llama.cpp；不要因为 vLLM 官方支持就默认用它服务 APU。
3. **Windows 不是一等公民**：vLLM 明确不支持 Windows；本集群是 Linux，影响较小，但开发机是 Windows，需区分「开发/评测」与「站上运行」。

---

## 6. 许可证与合规

| 组件 | 许可证 | 风险点 | 建议 |
|---|---|---|---|
| Unsloth 核心 | Apache-2.0 | 低 | 可用 |
| Unsloth Studio | AGPL-3.0 | 若对外提供修改版服务，需开源义务 | 内部用；不分发修改版 |
| TRL / LLaMA-Factory / Axolotl / verl | Apache-2.0 | 低 | 可用 |
| ms-swift / ROLL / Tunix / MaxText / open-instruct / mistral-finetune / ART / SkyRL | Apache-2.0 | 低 | 可用（硬件另判） |
| fmeval / UAEF | Apache-2.0 | 低 | 评测备选 |
| awsome-distributed-ai | MIT-0 | 低 | 仅参考（AWS 专用） |
| LightEval | MIT | 低 | 可用 |
| HELM | Apache-2.0 | 低 | 参考；维护模式 |
| torchtune / Lingua | BSD-3-Clause | 低 | 可用（硬件另判） |
| DeepSeek 代码 | MIT | 低 | 可用 |
| DeepSeek 权重 | DeepSeek License | 商用有条件 | 逐模型核 |
| Llama Recipes | 仓库许可 + Llama 模型许可 | 代码与权重分离 | 逐项核 |
| PhiCookBook | 仓库许可 + 模型许可另计 | 代码与权重分离 | 配方参考 |
| BitNet | 代码 MIT（需核）/模型许可另计 | 代码与权重分离 | 推理/量化参考 |
| Data-Juicer / datatrove / DVC / MLflow / OpenCompass | Apache-2.0 | 低 | 可用 |
| lm-eval / Inspect / promptfoo / Pandera | MIT | 低 | 可用 |
| DeepEval | Apache-2.0 | 低 | 可用 |
| Phoenix | Elastic License 2.0 | 非 OSI；限制「作为托管服务提供」 | 内部自托管；对外服务复核 |
| lakeFS | BSL（v1.87+） | 非 OSI；限制竞争性托管 | 不默认；用 DVC |
| cleanlab | 历史 AGPL-3.0；PyPI 现 Apache-2.0 | 版本/分发口径需核实 | 用前法务复核 |
| NeMo Curator | Apache-2.0 | 许可低，但硬件不兼容 | 排除（硬件） |
| OpenRLHF | Apache-2.0 | 许可低，但 CUDA-only 倾向 | 排除（硬件） |
| genai-perf | NVIDIA 工具（Apache-2.0 系） | 需核实具体版本 | 客户端用，风险低 |

**原则**：许可证硬过滤先于技术评估；任何 AGPL/BSL/ELv2 组件都要标注「内部用/对外用」边界。

---

## 7. 证据表

| # | 断言 | 来源 | 级 | 日期 |
|---|---|---|---|---|
| 1 | Data-Juicer 是 Apache-2.0、Python ≥3.10、可组合数据系统 | [官方文档](https://datajuicer.github.io/data-juicer/en/main/) / [pyproject](http://raw.githubusercontent.com/datajuicer/data-juicer/main/pyproject.toml) | S1/S2 | 2026-12-04 |
| 2 | Data-Juicer v1.6.3 含 benchmark contamination filter、PII 脱敏、MinHash 去重 | [官方发布说明](https://datajuicer.github.io/data-juicer/en/main/) | S1 | 2026-11-24 |
| 3 | NeMo Curator 要求 NVIDIA GPU + CUDA 12 | [官方部署要求](https://docs.nvidia.com/nemo/curator/v26.09/admin/deployment/requirements.md) | S1 | 2026-12-04 |
| 4 | datatrove 是 HuggingFace 的过滤/去重管线库，Apache-2.0 | [PyPI](https://pypi.org/project/datatrove/) / [GitHub](https://github.com/huggingface/datatrove) | S1/S2 | 2026-12-04 |
| 5 | Unsloth 官方 AMD 页列 gfx1151 Full，支持训练/推理/RL | [Unsloth AMD 文档](https://unsloth.ai/docs/get-started/install/amd/amd) | S1 | 2026-12-04 |
| 6 | Unsloth 核心 Apache-2.0、Studio AGPL-3.0 双许可 | [Unsloth 文档](https://unsloth.ai/docs/zh/xin/studio) / [PyPI](https://pypi.org/project/unsloth/) | S1/S2 | 2026-12-04 |
| 7 | TRL 许可证 Apache-2.0，关键词含 SFT/DPO/GRPO | [TRL pyproject](http://raw.githubusercontent.com/huggingface/trl/main/pyproject.toml) / [PyPI](https://pypi.org/project/trl/) | S1/S2 | 2026-12-04 |
| 8 | LLaMA-Factory Apache-2.0，支持 DPO/KTO/ORPO/SimPO/PPO | [官方 trainers 文档](https://llamafactory.readthedocs.io/en/latest/advanced/trainers.html) / [论文](https://arxiv.org/pdf/2403.13372v3) | S1/S2 | 2026-12-04 |
| 9 | Axolotl Apache-2.0，ROCm 6.0+ | [官方文档](https://docs.axolotl.ai/) / [AMD HPC 文档](http://docs.axolotl.ai/docs/amd_hpc.html) | S1 | 2026-12-04 |
| 10 | verl Apache-2.0，ROCm 文档面向 AMD Instinct | [AMD ROCm verl 文档](https://rocm.docs.amd.com/projects/verl/en/docs-26.06/) | S1 | 2026-10-14 |
| 11 | OpenRLHF PyPI 分类器为 NVIDIA CUDA | [PyPI](https://pypi.org/project/openrlhf/0.7.1.post2/) | S2 | 2026-12-04 |
| 12 | lm-eval MIT，支持 HF/vLLM/API 后端 | [PyPI](https://pypi.org/project/lm-eval/) / [pyproject](http://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/pyproject.toml) | S1/S2 | 2026-12-04 |
| 13 | OpenCompass Apache-2.0，支持 vLLM/LMDeploy 与 Local/Slurm runner | [PyPI](https://pypi.org/project/opencompass/) / [文档](https://opencompass.readthedocs.io/en/doc_refactor/execution/tasks_and_runners.html) | S1/S2 | 2026-12-04 |
| 14 | Inspect AI MIT，200+ evals、agent trace、sandbox | [官方文档](https://inspect.aisi.org.uk/) / [PyPI](https://pypi.org/project/inspect-ai/) | S1/S2 | 2026-12-04 |
| 15 | promptfoo MIT，CI + 50+ 漏洞红队 | [官方文档](https://www.promptfoo.dev/docs/intro/) / [npm](https://www.npmjs.com/package/promptfoo) | S1/S2 | 2026-12-04 |
| 16 | DeepEval Apache-2.0，pytest 风格、50+ 指标 | [Confident AI](https://www.confident-ai.com/frameworks/deepeval) / [PyPI](https://pypi.org/project/deepeval/) | S1/S2 | 2026-12-04 |
| 17 | MLflow Apache-2.0，支持 tracing/eval、OpenTelemetry | [MLflow 文档](https://www.mlflow.org/docs/latest/genai/) | S1 | 2026-12-04 |
| 18 | Phoenix ELv2，自托管免费，OTel trace/eval | [Phoenix license](https://arize.com/docs/phoenix/self-hosting/license) | S1 | 2026-12-04 |
| 19 | DVC Apache-2.0；lakeFS v1.87+ 转 BSL | [DVC/lakeFS 公告](https://lakefs.io/blog/lakefs-business-source-license/) | S1 | 2026-12-04 |
| 20 | Argilla Apache-2.0，标注/HITL | [PyPI](https://pypi.org/project/argilla/) | S2 | 2026-12-04 |
| 21 | Pandera MIT；Great Expectations Apache-2.0 | [Pandera 文档](https://pandera.readthedocs.io/en/latest/index.html) / [PyPI GX](https://pypi.org/project/great-expectations/1.5.10/) | S1/S2 | 2026-12-04 |
| 22 | cleanlab 许可证口径不一致（AGPL 历史 vs PyPI Apache-2.0） | [cleanlab FAQ](https://docs.cleanlab.ai/v2.6.2/tutorials/faq.html) / [PyPI](https://pypi.org/project/cleanlab/) | S1/S2 | 2026-12-04 |
| 23 | vLLM 官方列 gfx1151/1150，要求 ROCm 7.0.2+；Windows 不支持 | [vLLM GPU 安装文档](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/) | S1 | 2026-12-04 |
| 24 | vLLM 在 Strix Halo 上有稳定性争议 | [Tokios 指南](https://docs.tokios.com/guides/vllm-strix-halo) | S3 | 2026-12-04 |
| 25 | llama.cpp 支持 gfx1151 HIP 构建 | [AMD 4 节点 RPC playbook](https://developer.amd.com/playbooks/clustering-rpc-server-4-node/) | S1 | 2026-12-04 |
| 26 | llama.cpp server / Ollama 提供 OpenAI 兼容 API | [llama-cpp-python server](https://llama-cpp-python.readthedocs.io/en/latest/server/) / [Ollama 文档](https://docs.ollama.com/api/openai-compatibility.md) | S1 | 2026-12-04 |
| 27 | SGLang AMD 文档面向 MI300/MI355 | [SGLang AMD 文档](https://sgl-project.github.io/platforms/amd_gpu.html) / [ROCm SGLang 文档](https://rocm.docs.amd.com/projects/ai-ecosystem/en/latest/inference/sglang.html) | S1 | 2026-12-04 |
| 28 | genai-perf 通过 OpenAI API 测 TTFT/ITL/吞吐 | [NVIDIA GenAI-Perf 文档](https://docs.nvidia.com/deeplearning/triton-inference-server/archives/triton-inference-server-2690/user-guide/docs/perf_analyzer/genai-perf/README.html) | S1 | 2026-12-04 |
| 29 | garak Apache-2.0，LLM 漏洞扫描 | [garak 官网](https://garak.ai/) / [论文](https://arxiv.org/pdf/2406.11036v1) | S1/S2 | 2026-12-04 |
| 30 | EvalPlus 提供扩展代码测试；SWE-bench 用真实 GitHub issue | [EvalPlus](https://evalplus.github.io/) / [SWE-bench](https://www.swebench.com/original.html) | S1 | 2026-12-04 |
| 31 | Amazon fmeval 是 Apache-2.0 的 LLM 评测库 | [PyPI](https://pypi.org/project/fmeval/1.2.3/) / [论文](https://arxiv.org/pdf/2407.12872) | S1/S2 | 2026-12-04 |
| 32 | Amazon awsome-distributed-ai 是 MIT-0 的 AWS 训练参考架构 | [官方文档](https://awslabs.github.io/awsome-distributed-ai/) / [Day1Training](https://www.day1training.com/) | S1/S3 | 2026-12-04 |
| 33 | Amazon UAEF 是 Apache-2.0 的 agent 闭环评测 | [AWS 博客](https://aws.amazon.com/blogs/machine-learning/uaef-a-framework-agnostic-system-for-closed-loop-evaluation-of-ai-agents/) | S1 | 2026-12-04 |
| 34 | DeepSeek-V3 仓库以推理代码为主；V3.2 于 2025-12 发布 | [DeepSeek-V3 仓库镜像](https://git.mhost.eu/deepseek-ai/DeepSeek-V3) / [V3.2 发布](https://api-docs.deepseek.com/news/news251201.md) | S1/S3 | 2026-12-04 |
| 35 | DeepSeek-Prover-V1.5/V2 面向 Lean 4；代码 MIT、权重自定义许可 | [V1.5 论文](https://arxiv.org/pdf/2408.08152) / [V2 论文](https://arxiv.org/pdf/2504.21801) / [许可说明](https://deepseeklicense.github.io/) | S1/S2 | 2026-12-04 |
| 36 | Google Tunix 是 Apache-2.0 的 JAX 后训练库，覆盖 SFT/DPO/ORPO/PPO/GRPO | [PyPI](https://pypi.org/project/google-tunix/) / [文档](https://tunix.readthedocs.io/en/stable/quickstart.html) | S1/S2 | 2026-12-04 |
| 37 | Google MaxText 是 Apache-2.0 的 JAX 训练库，支持 SFT/GRPO/GSPO 与 Gemma 4 | [PyPI](https://pypi.org/project/maxtext/) / [文档](https://maxtext.readthedocs.io/) | S1/S2 | 2026-12-04 |
| 38 | Meta torchtune 是 BSD-3 的 PyTorch 原生微调库 | [PyPI](https://pypi.org/project/torchtune/) | S2 | 2026-12-04 |
| 39 | Meta Lingua 是 BSD 的 LLM 研究代码库 | [仓库统计](https://repositorystats.com/facebookresearch/lingua) / [论文](https://arxiv.org/html/2506.14761) | S2/S3 | 2026-12-04 |
| 40 | AI2 open-instruct 是 Apache-2.0 的 SFT/DPO/RLVR 后训练代码 | [官方文档](https://allenai.github.io/open-instruct/) / [许可说明](https://hysenlabs.com/projects/allenai-open-instruct) | S1/S3 | 2026-12-04 |
| 41 | Mistral mistral-finetune 是 Apache-2.0 的轻量 LoRA 微调代码 | [PyPI/仓库](https://link.alphasignal.ai/7OzfCo) | S1/S3 | 2026-12-04 |
| 42 | Alibaba ms-swift 是 Apache-2.0，官方支持 AMD MI300 ROCm | [PyPI](https://pypi.org/project/ms-swift/) / [Quick Start](https://swift.readthedocs.io/en/latest/GetStarted/Quick-start.html) | S1/S2 | 2026-12-04 |
| 43 | Alibaba ROLL 是 Apache-2.0 的 Ray RL 框架（PPO/GRPO） | [官方文档](https://alibaba.github.io/ROLL/) | S1 | 2026-12-04 |
| 44 | OpenPipe ART 是 Apache-2.0 的 agent RL，构建在 Unsloth GRPO 上 | [PyPI](https://pypi.org/project/openpipe-art/) / [Unsloth 文档](https://unsloth.ai/docs/get-started/reinforcement-learning-rl-guide/training-ai-agents-with-rl) | S1/S2 | 2026-12-04 |
| 45 | SkyRL 是 Apache-2.0 的 agent RL，基于 verl/OpenHands | [官方项目页](https://sky.cs.berkeley.edu/project/skyrl/) / [PyPI](https://pypi.org/project/skyrl/0.1.0/) | S1/S2 | 2026-12-04 |
| 46 | HuggingFace LightEval 是 MIT 的轻量评测库 | [PyPI](https://pypi.org/project/lighteval/) | S2 | 2026-12-04 |
| 47 | Stanford HELM 是 Apache-2.0，2026-06 进入维护模式 | [PyPI](https://pypi.org/project/crfm-helm/0.5.9/) / [CheckOps](https://checkops.com/tools/stanford-helm) | S2/S3 | 2026-12-04 |
| 48 | Microsoft PhiCookBook 提供 Phi 微调配方；BitNet 以 1.58-bit 推理为主 | [Phi 文档](https://azure.microsoft.com/zh-cn/products/phi/) / [BitNet 仓库](https://github.com/microsoft/BitNet) | S1/S3 | 2026-12-04 |

---

## 8. 未取证与单源项

| # | 项 | 状态 | 处置 |
|---|---|---|---|
| U-1 | Unsloth 在 gfx1151 上训练 MoE + bf16 + 4-bit 的真实稳定性 | 官方声明有，本仓未实测 | A-1 六闸门复现 |
| U-2 | vLLM 在 gfx1151 APU 上的长上下文/并发稳定性 | 官方列支持，社区有争议 | 本地压测（genai-perf）后再选 |
| U-3 | LLaMA-Factory / Axolotl 在 gfx1151 上的可用性 | 官方 ROCm 文档以 Instinct 为例 | 本地 probe；不作主路径 |
| U-4 | TRL 在 gfx1151 的性能/显存 | 无官方声明 | 与 Unsloth 同数据 A/B |
| U-5 | Data-Juicer GPU OP 在 ROCm 的兼容性 | 文档提 CUDA 加速 | 主路径用 CPU OP；GPU OP 逐项验证 |
| U-6 | cleanlab 当前许可证 | 口径冲突 | 法务复核；不用则无风险 |
| U-7 | 各框架在 2026-12 的最新版本/兼容矩阵 | 部分只看到 PyPI/文档快照 | 落地前锁版本并记录 |
| U-8 | Lean 池离线批量过滤吞吐 | 本仓 P-010 已登记未测 | 数据段前置实测 |
| U-9 | ms-swift 在 gfx1151（非 MI300）上的可用性 | 官方只列 AMD MI300 ROCm | 本地 probe；通过则可作 Qwen/DeepSeek 路径 |
| U-10 | torchtune / mistral-finetune / open-instruct 在 gfx1151 的可用性 | 无 ROCm 官方声明 | 仅作对照/参考，不排主路径 |
| U-11 | ART 在 gfx1151 上的可用性 | 依赖 Unsloth GRPO | 随 A-1 一起 probe |
| U-12 | Tunix / MaxText 的 ROCm 支持 | JAX/TPU/GPU 为主 | 暂不评估；换 Instinct/TPU 再看 |
| U-13 | DeepSeek-Prover V2 的数据/RL 管线可复现性 | 代码 MIT，权重自定义；算力高 | 领域参考，不进第一阶段 |
| U-14 | fmeval / HELM 在本集群的本地兼容性 | fmeval 偏 AWS；HELM 维护模式 | 仅作第二评测臂，先 lm-eval |

---

## 9. 对路线总纲的输入

1. **主路径收敛为 8 件工具**：Data-Juicer + Pandera + DVC + Unsloth + TRL + lm-eval + Inspect + llama.cpp；其余按需。
2. **明确排除 5 件**：NeMo Curator（NVIDIA）、OpenRLHF（CUDA）、SGLang（APU 未列）、LMDeploy（NVIDIA）、lakeFS 新版（BSL）。
3. **条件使用 4 件**：vLLM（压测后）、verl（多机/Instinct）、LLaMA-Factory/Axolotl（对照）、Phoenix（内部 trace）。
4. **企业项目新增条件路径**：ms-swift（Qwen/DeepSeek，AMD MI300 ROCm；gfx1151 需 probe）；ART（Agent RL，依赖 Unsloth）；ROLL/SkyRL/Laminar（多机 RL，观察）。
5. **企业项目新增参考源**：open-instruct（后训练组织）、Tunix/MaxText（JAX/TPU 架构）、torchtune/mistral-finetune（轻量对照）、fmeval/LightEval/HELM（评测维度）。
6. **阶段顺序**：先数据契约与评测基线（离线可做），再 A-1/SFT，再对齐，再部署验收；评测不是最后一步。
7. **每条 gate 必须有机器可读产物**：dataset-manifest / training-manifest / eval-manifest / release-manifest，接本仓 M7 与事件流。

> 具体阶段、门禁、指标与风险见 [SFT 管线路线总纲](SFT_PIPELINE_ROADMAP.md)；ms-swift 的 gfx1151 分阶段 probe 计划见该文档 §7.6；模型/序列/多站规模边界见 [集群微调规模分析](CLUSTER_SCALE_ANALYSIS.md)。

---

## 10. 修订历史

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-04 | v1.0 | 初版——数据/训练/评测/部署四段 landscape + gfx1151 适配 + 许可证 + 证据表 |
| 2026-12-04 | v1.1 | 补充 §3.6 企业开源项目（Amazon/DeepSeek/Google/Meta/Microsoft/Alibaba/ByteDance/AI2/Mistral/OpenPipe/Berkeley/Stanford）；新增证据 31-48、未取证 U-9~U-14；更新对比矩阵与 gfx1151 适配表 |
