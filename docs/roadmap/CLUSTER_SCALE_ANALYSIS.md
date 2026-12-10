# 当前集群微调规模分析：内存可行性与时间可行性

> **日期**: 2026-12-04
> **对象**: `D:\RPC` 三机 Strix Halo（Ryzen AI Max+ 395 / Radeon 8060S / gfx1151 / 128 GB UMA）
> **目的**: 回答「当前集群能微调多大模型、多长序列、多少数据、几台一起训」，并给出**可证伪的边界**。
> **方法**: 先用第一性原理算内存上界，再用外部实测案例校验时间可行性；本仓未重测的部分明确标 `未证`。
> **配套**: [SFT 管线路线总纲](SFT_PIPELINE_ROADMAP.md) · [社区框架调研](FRAMEWORK_RESEARCH.md)

---

## 0. 结论摘要

### 0.1 一句话

**单站 128 GB UMA 的「内存可行」上限很高（QLoRA 可到 70B–90B），但「时间可行」上限低得多；在没有本集群 tokens/s 读数前，只能确认 1.7B/4B 级 LoRA 有外部实测锚点，7B–32B 属于「内存可行、时间未证」，70B QLoRA 只应作为后置探索。**

### 0.2 推荐规模阶梯

| 阶段 | 模型规模 | 方法 | 依据 | 状态 |
|---|---|---|---|---|
| S1 | 0.5B–1.7B | 全参或 LoRA | 7B 全参 112 GB 的反推 + 4B LoRA 外部案例 | 内存可行；1.7B/4B 有时间锚点 |
| S2 | 4B | bf16 LoRA | 外部 64 GB 案例：75 step / 2m16s–3m38s | **有外部实测锚点** |
| S3 | 7B–8B | LoRA / QLoRA | Unsloth 最低 19 GB / 5 GB | 内存可行；时间未证 |
| S4 | 14B | LoRA / QLoRA | Unsloth 最低 33 GB / 8.5 GB | 内存可行；时间未证 |
| S5 | 27B–32B | QLoRA（LoRA 76 GB 仅短序列） | Unsloth 最低 22–26 GB；第三方 27B QLoRA 慢 8× | 内存可行；时间仅弱锚点 |
| S6 | 70B | QLoRA | Unsloth 最低 41 GB；QLoRA 论文 65B <48 GB | 内存可行；**无训练时间锚点** |
| X | 7B 全参 | Full FT | 16 B/param → 112 GB + activations | **不推荐**（单站） |
| X | 70B bf16 LoRA | LoRA 16-bit | Unsloth 最低 164 GB > 128 GB | **内存不可行** |
| X | 405B QLoRA | QLoRA | Unsloth 最低 237 GB > 128 GB | **内存不可行** |

### 0.3 三条硬结论

1. **「能装下」≠「能训完」**：128 GB 能装 70B QLoRA（约 41 GB 最低），但没有 Strix Halo 上 70B 训练的时间读数；用 4B 的 step time 线性外推会得到 10 小时级/万级样本，误差可能很大。
2. **全参 7B 是单站的分水岭**：7B × 16 B/param = 112 GB，**在 activations 之前**就接近 128 GB；没有 offload/FSDP 时不应把「7B 全参」列为可行。
3. **多站不是「384 GB 单机」**：L0（各站独立训练 + 合并）是零跨机通信的可行形态；DDP/FSDP 受 USB4 ≈1.1 GB/s + 无 RDMA + RCCL 大包未测约束，不应作为第一形态。

### 0.4 MoE 与 Dense：直接回答

**需要区分，而且必须区分。** MoE 不是「全面更宽松」，而是**用内存换计算**：

| 比较口径 | 内存 | 计算/时间 | 结论 |
|---|---|---|---|
| 相同**总参数**（如 Dense 30B vs MoE 30B-A3B） | ≈ 相同（所有专家都要常驻） | MoE 只算激活参数（3.3B vs 30B），低约 9× | **MoE 时间更宽松，内存不更宽松** |
| 相同**激活参数**（如 Dense 3B vs MoE 30B-A3B） | MoE 高约 10×（30B vs 3B 权重） | ≈ 相同 | **MoE 内存更紧，时间不更优** |
| 相同**内存预算**（128 GB） | — | MoE 可装更大总容量、更低激活计算 | **在本集群上 MoE 可能更划算**，前提是框架/4-bit/ROCm 支持 |

**一句话**：**MoE 的规模上限由「总参数」决定，训练速度更接近「激活参数」；在 128 GB UMA 这种「内存相对宽、算力相对紧」的机器上，MoE 往往比同激活算力的 Dense 更合适，但比同总参数的 Dense 并不更省内存。**

例子：

- `Qwen3-30B-A3B`：30.5B 总参 / 3.3B 激活；bf16 LoRA 权重约 61 GB，计算接近 Dense 3B；128 GB 内存可装，理论 step time 远低于 Dense 30B。
- `gpt-oss-120b`：116.8B 总参 / 5.1B 激活；bf16 LoRA 权重约 234 GB（不可），QLoRA 4-bit 约 64 GB（内存可行），计算接近 Dense 5B；但 **4-bit MoE 在 gfx1151 上未证**。
- `DeepSeek-V3/R1`：671B 总参 / 37B 激活；QLoRA 4-bit 约 369 GB，**单站不可行**；即使 3×128 GB 也不能按 L0 每站独立装下，需要专家并行/分片，不是第一形态。
- `Mixtral 8x7B`：46.7B 总参 / 12.9B 激活；bf16 LoRA 约 93 GB（可但紧），QLoRA 约 26 GB；计算接近 Dense 13B。

⚠ **MoE 的新增风险**：路由/负载均衡、专家冷热不均、4-bit 专家量化支持、框架对 MoE 的 kernel 支持、AMD gfx1151 的 MoE 训练未证。不能把「MoE 激活参数小」直接当成「MoE 好训」。

### 0.5 多站与参数上限：直接回答

**不全是。** 多站能否提高单模型参数上限，取决于并行形态：

| 多站形态 | 能否提高单模型参数上限 | 主要收益 | 本集群判定 |
|---|---|---|---|
| **L0 各站独立训练 + 合并** | **不能**：每站仍装完整模型 | 吞吐 ×3、数据覆盖、实验并行 | ★ 第一形态 |
| **DDP（含 LoRA DDP）** | **不能**：每站一份完整副本，只同步梯度 | 单次训练加速、有效 batch 增大 | 条件；LoRA 梯度小，但每站仍装 base |
| **FSDP / ZeRO-3** | **能**：参数/梯度/优化器状态分片 | 参数上限提高；内存/站下降 | 通信受限；本集群未证 |
| **TP / PP** | **能**：层内/层间切分 | 参数上限提高 | 延迟/带宽受限；不优先 |
| **MoE EP（专家并行）** | **能**：专家分布到多站 | 总专家数/总参数提高 | all-to-all 昂贵；不优先 |

**一句话**：**L0/DDP 只能提高「计算效率/吞吐/数据覆盖」，不能提高参数上限；只有分片式并行（FSDP/ZeRO-3/TP/PP/EP）才可能提高参数上限，但在 USB4 ≈1.1 GB/s + 无 RDMA 的本集群上，这个「可能」会被通信成本吃掉，必须实测。**

---

## 1. 问题定义与判据

### 1.1 规模维度

| 维度 | 符号 | 本分析中的取值 |
|---|---|---|
| 架构 | `A` | Dense / MoE（`P_total` + `P_active` + top-k） |
| 模型总参数 | `P_total` | 0.5B / 1.7B / 4B / 7B / 14B / 32B / 70B / 90B / 405B（Dense） |
| 模型激活参数 | `P_active` | MoE：3.3B / 3.6B / 5.1B / 12.9B / 22B / 37B |
| 微调方法 | `M` | Full FT / LoRA bf16 / QLoRA 4-bit |
| 序列长度 | `S` | 512 / 2K / 4K / 8K / 16K（外部案例未给长序列读数） |
| 每步样本数 | `B` | 1–16（外部 4B 案例等效约 16） |
| 站数 | `N` | 1 / 3（L0）/ 3（DDP/FSDP，条件） |

### 1.2 三级判据（不要混用）

| 标签 | 含义 | 需要什么证据 |
|---|---|---|
| **M：内存可行** | 权重 + 状态 + 最低 activations 能放进可用内存 | 公式/官方最低值/本机实测 |
| **T：时间有锚点** | 有同量级模型的外部实测 step time 或 tokens/s | 外部案例或本机实测 |
| **P：本集群已证** | 本集群同一模型/方法/序列跑通并记录 | 本机 A-1/规模 probe |

⚠ 本仓当前 **没有任何 `P` 级规模结论**：三站离线、A-1 未跑、无 tokens/s/MFU 读数。下文所有「可行」若无特别说明，均指 `M`，不是 `P`。

---

## 2. 当前集群事实（本仓登记，未重测）

| 项 | 读数/事实 | 来源/等级 |
|---|---|---|
| 平台 | Ryzen AI Max+ 395 ×3 / Radeon 8060S / gfx1151 | `AGENTS.md`（E1/E3） |
| 内存 | 128 GB UMA / 站；LPDDR5X，256-bit | `AGENTS.md` / `spec/distributed-sft/RESEARCH.md` |
| 带宽 | 仓内登记 ~256 GB/s；外部规格 256–273 GB/s | 仓内 E3 + 外部 S1 |
| 互联 | USB4 实测 9.0–9.46 Gb/s ≈ 1.1 GB/s；无 RDMA | `spec/distributed-sft/RESEARCH.md`（E2） |
| RCCL | 跨机 all_reduce 64 KiB 实测 182 µs；**≥100 MB 大包吞吐未测** | 同上（E3 绑 blob） |
| 站间状态 | 2026-11-11 ping 全不通；A 站未装 RCCL | `AGENTS.md` / `RESEARCH.md` |
| 训练栈 | B 站 torch 2.12.0+rocm7.15.0a / ROCm 10.0；A 站 HIP 7.13 线 | `spec/a1-smoke-test/DESIGN.md` 站点矩阵 |
| 训练实测 | **无** tokens/s、无 MFU、无显存峰值 | `AGENTS.md` 已知缺口 |
| A-1 | 只有设计（G0–G5），未实跑 | `spec/a1-smoke-test/DESIGN.md` |

**外部新栈提示**：AMD PyTorch playbook 给出 gfx1151 的 `torch 2.14.0+rocm10` 安装线；本集群 B 站仍是 2.12 线。升级与否是独立决策，不能在规模分析里假设「升级即更快」。

---

## 3. 外部案例锚点

> 只列**能支撑或反驳规模判断**的案例；每个案例都写「证明了什么/没证明什么」。

| # | 案例 | 硬件/环境 | 模型/方法 | 读数 | 证明了什么 | 没证明什么 |
|---|---|---|---|---|---|---|
| A1 | Technosphere PoC（2026-10） | Ryzen AI MAX+ 395 / 8060S / **64 GB** / Windows 11 / ROCm 7.2.1 / PyTorch 2.9.1 | Qwen3-1.7B / 4B，**bf16 LoRA** r=16 α=32 all-linear | 400 train / 50 eval，3 epoch=75 step；1.7B **2m16s（~1.8 s/step）**，4B **3m38s（~2.9 s/step）**；准确率 68→100 / 86→100 | gfx1151 上 1.7B/4B LoRA 可跑；64 GB 足够；短合成任务可复现 | 峰值显存未测；QLoRA 未测；长序列/大 batch 未测；不是业务数据 |
| A2 | Unsloth 官方 VRAM 表 | 通用（CUDA/AMD 声明） | QLoRA 4-bit / LoRA 16-bit | 最低值：7B 5/19 GB；14B 8.5/33；27B 22/64；32B 26/76；40B 30/96；70B 41/164；90B 53/212 GB | 给出内存下界的**官方锚点** | 「最低值」不含长序列/大 batch；不是 gfx1151 实测 |
| A3 | QLoRA 论文（Dettmers 2023） | 单张 48 GB NVIDIA | 65B QLoRA | 65B <48 GB；batch=1、seq=512 时约 **45 GB**；33B 可在 24 GB 训 | QLoRA 把 65B 压到 48 GB 内 | 是 NVIDIA；不证明 AMD 速度；不证明长序列 |
| A4 | 全参内存公式（ZeRO 系列） | 通用 | Full FT + AdamW | **16 B/param**；7B ≈ **112 GB**（activations 之前） | 7B 全参单站不可行的下界 | 不含 activations；offload/FSDP 可改变结论 |
| A5 | Strix Halo Wiki | gfx1151 | 理论算力 | 40 CU × 2.9 GHz → **59.4 FP16/BF16 TFLOPS**（理论峰值） | 给出算力上界 | 理论峰值 ≠ 训练有效算力；另一来源给 8.9 TFLOPS，口径冲突 |
| A6 | SpecPicks（2026-05/11） | Ryzen AI Max+ 395 128 GB vs 双 3090 | 27B QLoRA | **约 8× 慢于双 3090**；10k 样本 LoRA 约 **6–8 h**（双 3090 <1 h） | 给出「27B QLoRA 在 395 上很慢」的弱锚点 | 二手评测，非严格 benchmark；未给 batch/seq |
| A7 | ACEMAGIC 指南 | Strix Halo | 训练定位 | 「LoRA/QLoRA 小模型可行；**Full FT 7B+ 需要远超单 APU 的算力**」 | 与 A4 互证 7B 全参不推荐 | 营销/指南，非实测 |
| A8 | Strix Halo 推理读数 | 128 GB | 70B Q4 推理 | 4–6 tok/s；30B MoE ~100 tok/s | 说明带宽限制与「推理 ≠ 训练」 | 不是训练 tokens/s |
| A9 | Strix Halo Wiki 微调 eval | gfx1151 + HF Trainer | eval 坑 | 每次 eval 把 32 逻辑核打满 5–10 min，GPU 30–40% | 训练循环可行，但 in-process eval 会拖垮长跑 | 不是模型规模结论 |
| A10 | RiskNodes（2026） | Ubuntu 26.04 / ROCm 7.2 / gfx1151 | Axolotl + bitsandbytes | 记录可工作的配置与修复 | 说明框架/4-bit 在 gfx1151 上「可配置成功」 | 未给大模型吞吐 |

### 3.1 关键校验：这些案例能不能支持 7B/14B/32B/70B？

| 模型 | 内存锚点 | 时间锚点 | 结论 |
|---|---|---|---|
| 1.7B / 4B | A1（64 GB 实跑） | A1（1.8/2.9 s/step） | **M + T**（外部） |
| 7B / 8B | A2（5/19、6/22 GB） | 无直接案例；只能按 4B 线性外推 | **M only** |
| 14B | A2（8.5/33 GB） | 无 | **M only** |
| 27B / 32B | A2（22/64、26/76 GB） | A6 弱锚点（27B QLoRA ~8× 双 3090） | **M only（弱 T）** |
| 70B | A2（41 GB QLoRA）；A3（65B 45 GB） | 无训练案例；A8 是推理 | **M only（无 T）** |
| 7B 全参 | A4（112 GB 状态） | 无 | **不推荐** |
| 70B bf16 LoRA | A2（164 GB） | — | **M 不可行** |

⚠ **A6 的 8× 不能直接外推到 70B**：它测的是 27B QLoRA、不同 batch/seq；70B 的显存更大、计算更重，且 QLoRA dequant 开销非线性。

---

## 4. 内存模型

### 4.1 公式

```
M_total ≈ M_weights + M_state + M_activations + M_temp
```

| 方法 | `M_weights` | `M_state` | 说明 |
|---|---|---|---|
| Full FT (bf16 + AdamW) | `2P` | `14P`（grad 2 + m 4 + v 4 + master 4） | 合计 **16 B/param**；不含 activations |
| LoRA bf16 | `2P` | `~0.1–1% P × 12` | 只训练 adapter；base 冻结 |
| QLoRA 4-bit | `~0.53–0.6P` | adapter 同 LoRA | NF4 + 双量化；dequant 临时内存另计 |

`P` 以「十亿参数」为单位时，`2P` 即 GB 数（bf16）；`16P` 即 Full FT 的状态 GB 数。

**MoE 的修正式**：

```
M_weights ≈ P_total × b_w          # 所有专家都要常驻，不能只算激活专家
FLOPs     ≈ 6 × P_active × T       # 每 token 只走 top-k 专家；router 开销小
M_state   ≈ Full FT: 16 × P_total  # 全参仍按总参数；LoRA 只训练 adapter
M_activations ≈ dense 同激活 + top-k dispatch/expert buffer  # 通常更高
```

- **内存看 `P_total`，时间看 `P_active`**；这是 MoE 与 Dense 最核心的区别。
- 但 `M_activations` 不是纯 `P_active`：top-k 路由、专家 buffer、all-to-all（专家并行时）会增加额外内存/通信；单卡上主要是专家 buffer 与路由临时量。
- 训练时一个 batch 内不同 token 会路由到不同专家，**所有被覆盖的专家权重都要读/写**；所以 step time 介于「纯激活」与「纯总参」之间，不能简单按 `P_active` 线性缩放。

### 4.2 单站 128 GB 的内存表（Dense）

> `M` 列 = 公式/官方最低值；`Unsloth min` 来自 A2（QLoRA/LoRA 的绝对最低值）。实际可用内存按 **100–115 GB** 估计（OS/共享显存/碎片），不是 128 GB 全可用。

| 模型 | bf16 权重 | QLoRA 权重（~0.55B） | Full FT 状态（16B） | Unsloth QLoRA min | Unsloth LoRA min | 单站 128 GB 判定 |
|---|---|---|---|---|---|---|
| 0.5B | 1 GB | 0.28 GB | 8 GB | 公式估算 | 公式估算 | Full/LoRA/QLoRA 都可 |
| 1.5B | 3 GB | 0.83 GB | 24 GB | 公式估算 | 公式估算 | Full 可（短序列） |
| 1.7B | 3.4 GB | 0.94 GB | 27 GB | ~2–4 GB | ~6–8 GB | **A1 已证**（LoRA/64 GB） |
| 4B | 8 GB | 2.2 GB | 64 GB | ~4–6 GB | ~10–12 GB | **A1 已证**（LoRA/64 GB）；Full 紧张 |
| 7B | 14 GB | 3.85 GB | **112 GB** | **5 GB** | **19 GB** | LoRA/QLoRA 可；**Full 不推荐** |
| 8B | 16 GB | 4.4 GB | 128 GB | **6 GB** | **22 GB** | 同上；Full 状态已打满 |
| 14B | 28 GB | 7.7 GB | 224 GB | **8.5 GB** | **33 GB** | LoRA/QLoRA 可；Full 不可 |
| 27B | 54 GB | 14.9 GB | 432 GB | **22 GB** | **64 GB** | LoRA/QLoRA 可；Full 不可 |
| 32B | 64 GB | 17.6 GB | 512 GB | **26 GB** | **76 GB** | LoRA/QLoRA 可；Full 不可 |
| 40B | 80 GB | 22 GB | 640 GB | **30 GB** | **96 GB** | LoRA 可但紧；Full 不可 |
| 70B | 140 GB | 38.5 GB | 1120 GB | **41 GB** | **164 GB** | QLoRA 可；**LoRA 不可**；Full 不可 |
| 90B | 180 GB | 49.5 GB | 1440 GB | **53 GB** | **212 GB** | QLoRA 可；LoRA/Full 不可 |
| 405B | 810 GB | 222.8 GB | 6480 GB | **237 GB** | **950 GB** | **全部不可** |

⚠ 表里的「可」是 **M（内存可行）**，不是「能按时训完」。`Unsloth min` 是绝对最低值；序列越长、batch 越大，activations 越高，可能把「可」推成「不可」。

### 4.2b 单站 128 GB 的内存表（MoE）

> MoE 的 `Unsloth min` 没有按每个模型单独公布；下表用「按总参数插值 + 4-bit/bf16 公式」估算，**只作下界**。真正的门槛是：4-bit 专家量化是否可用、框架是否有 MoE kernel、gfx1151 是否被支持。

| 模型 | 总参 / 激活 | bf16 权重 | QLoRA 权重（~0.55×总参） | LoRA 近似最低 | QLoRA 近似最低 | 单站 128 GB 判定 |
|---|---|---|---|---|---|---|
| gpt-oss-20b | 21B / 3.6B | ~42 GB | ~11.6 GB | ~45–50 GB | ~15–17 GB | LoRA/QLoRA 内存可行；QLoRA 需验 4-bit MoE |
| Qwen3-30B-A3B | 30.5B / 3.3B | ~61 GB | ~16.8 GB | ~65–70 GB | ~22–24 GB | LoRA/QLoRA 内存可行；计算接近 3B |
| Mixtral 8x7B | 46.7B / 12.9B | ~93 GB | ~25.7 GB | ~105–115 GB（紧） | ~30–34 GB | QLoRA 优先；LoRA 可能越界 |
| gpt-oss-120b | 116.8B / 5.1B | ~234 GB | ~64 GB | **不可** | ~65–70 GB | **仅 QLoRA**；4-bit MoE 未证 |
| Qwen3-235B-A22B | 235B / 22B | ~470 GB | ~129 GB | 不可 | ~130 GB | **单站不可**（权重已超可用内存） |
| DeepSeek-V3/R1 | 671B / 37B | ~1342 GB | ~369 GB | 不可 | ~370 GB | **单站不可**；需专家并行 |

⚠ MoE 表的「可」比 Dense 表更弱：它假设 4-bit 专家量化、MoE kernel、路由实现都能在 gfx1151 上工作。**在 A-1/ms-swift probe 证明 4-bit MoE 之前，只能把 MoE QLoRA 当「内存上界」而不是「可执行结论」。**

### 4.3 为什么 7B 全参是分水岭

- 7B × 16 B/param = **112 GB**，还没算 activations、CUDA/HIP context、碎片；
- 128 GB UMA 还要给 OS、推理进程、页缓存留空间；
- 即使勉强装下，7B 全参的 optimizer state 会让任何长序列/大 batch 直接 OOM；
- 因此本路线把 **7B 全参列为「不推荐」**，而不是「可行但慢」。若必须全参，需要 FSDP/ZeRO-3 + CPU offload，属于另一条工程路线。

---

## 5. 时间模型

### 5.1 不能用的算法

- **不能用峰值 TFLOPS 直接算时间**：A5 的 59.4 TFLOPS 与另一来源的 8.9 TFLOPS 口径冲突；且训练有效算力（MFU）未知。
- **不能用推理 tokens/s 代替训练**：A8 的 70B Q4 4–6 tok/s 是 decode，不是训练。
- **不能把 4B 的 2.9 s/step 直接乘参数量**：step time 还取决于 tokens/step、batch、序列、kernel 效率。

### 5.2 可用的只有「相对 step time」与「外部单点」

A1 的 4B：**2.9 s/step**（75 step / 3 epoch / 400 样本，等效 batch≈16；序列长度未给）。
A1 的 1.7B：**1.8 s/step**。

以 4B = 1.0 做**线性近似**（仅用于排序，不是承诺）：

| 模型 | 相对 step time | 若按 4B=2.9 s/step 的粗略外推 | 备注 |
|---|---|---|---|
| 1.7B | 0.43 | ~1.2 s | A1 实测 1.8 s（含固定开销） |
| 4B | 1.0 | 2.9 s | A1 实测 |
| 7B | 1.75 | ~5.1 s | 未测；可能受带宽/内核效率影响 |
| 8B | 2.0 | ~5.8 s | 未测 |
| 14B | 3.5 | ~10.2 s | 未测 |
| 27B | 6.75 | ~19.6 s | 弱锚点 A6：27B QLoRA 约 8× 双 3090 |
| 32B | 8.0 | ~23.2 s | 未测 |
| 70B | 17.5 | ~50.8 s | 未测；QLoRA dequant 可能更慢 |

⚠ **这张表是「排序工具」，不是时间承诺**。真实 step time 必须用本机 probe 测；同一模型在 2K 与 8K 序列下可能差数倍。

**MoE 的时间不能只按 `P_active` 外推**：一个 batch 内不同 token 会覆盖多个专家，被覆盖的专家权重都要读写；总参数越大，内存流量越高。下面只给「按 active 的乐观下界」与「按总参的保守上界」：

| MoE 模型 | 总参 / 激活 | 按 active 的相对 4B | 乐观 step time | 保守判断 | 证据 |
|---|---|---|---|---|---|
| gpt-oss-20b | 21B / 3.6B | 0.9× | ~2.6 s | 可能 2.5–5 s | 无本机/同构实测 |
| Qwen3-30B-A3B | 30.5B / 3.3B | 0.83× | ~2.4 s | 可能 2.5–6 s | 官方模型卡 + Unsloth MoE 文档 |
| Mixtral 8x7B | 46.7B / 12.9B | 3.2× | ~9.3 s | 可能 9–20 s | 模型卡/外部 VRAM 资料 |
| gpt-oss-120b | 116.8B / 5.1B | 1.3× | ~3.7 s | 可能 4–10 s | 模型卡；4-bit MoE 未证 |
| Qwen3-235B-A22B | 235B / 22B | 5.5× | ~16 s | 可能 16–40 s | 模型卡；单站内存不够 |
| DeepSeek-V3/R1 | 671B / 37B | 9.25× | ~27 s | 可能 27–80 s | 模型卡；单站不可行 |

⚠ 这些是**量级判断**，不是时间承诺。MoE 的 step time 可能被专家权重内存流量、路由开销、4-bit dequant、框架 kernel 显著拉高；必须实测。

### 5.3 数据量换算

A1 的等效 batch≈16（400×3/75）。若 10k 样本、1 epoch、batch 16 → 625 step：

| 模型 | 625 step 的粗略时间（按 4B=2.9 s/step 线性外推） | 证据级 |
|---|---|---|
| 4B | ~30 min | 外推（A1 单点） |
| 7B | ~53 min | 外推 |
| 14B | ~1.8 h | 外推 |
| 27B | ~3.4 h | 外推；A6 说 6–8 h（不同 batch/方法） |
| 32B | ~4.0 h | 外推 |
| 70B | ~8.8 h | 外推；无任何 70B 训练锚点 |

⚠ A6 的 27B QLoRA 10k 样本 6–8 h 与上表 3.4 h 不一致，说明**线性外推不可靠**；差异可能来自 QLoRA dequant、batch、序列、CPU eval、I/O。结论：**先用 7B/14B 校准，再谈 27B/32B/70B**。

---

## 6. 序列长度与 batch

| 序列 | 状态 | 影响 |
|---|---|---|
| 512 | 外部案例量级（QLoRA 论文用 512；A1 未给但任务短） | 内存最低，适合首跑 |
| 2K | 多数 SFT 的常用档 | 需实测 activations |
| 4K | 长指令/代码 | 需 gradient checkpointing；可能显著变慢 |
| 8K | 长代码/证明 | 单站 7B+ 可能 OOM；必须实测 |
| 16K | 长上下文 | 未证；不要预设可行 |

**已知坑（A9）**：Strix Halo 上 HF Trainer 的 in-process eval 会把 CPU 打满、GPU 只有 30–40%，每次 eval 5–10 分钟。训练脚本应 `evaluation_strategy="no"`，eval 走 out-of-process（如 llama-perplexity 或独立脚本）。这不是模型规模问题，但会让「看起来能训」的批次实际跑不完。

---

## 7. 多站规模

### 7.1 三种形态

| 形态 | 内存 | 通信 | 适用 | 本仓判定 |
|---|---|---|---|---|
| **L0 各站独立 + 合并** | 每站各自装一份 | **训练期零跨机通信**；只传数据/adapter | 7B–32B QLoRA/LoRA；70B QLoRA（每站） | ★ **第一形态**；合并有效性待验 |
| **LoRA DDP** | 每站一份 base | 只同步 adapter 梯度（几十 MB 级） | 同模型、数据并行 | 条件；A 站无 RCCL，仅 B↔C；RCCL 大包未测 |
| **Full FT FSDP/ZeRO-3** | 状态按 N 分片 | 每步 all-gather/reduce-scatter，通信量大 | 7B 全参想上 3 站 | 不推荐；USB4 1.1 GB/s 会成瓶颈 |

### 7.2 通信量级（粗算）

- Full FT 7B：每步至少搬 `2P` 字节（all-gather + reduce-scatter 量级）≈ **14 GB**；
- USB4 实测 1.1 GB/s → **≥12.7 s/step** 的通信下界，还没算计算；
- 这不是「3 台一起就快 3 倍」，而是「通信可能比计算更慢」；
- 因此 **FSDP/ZeRO-3 不应作为第一形态**，除非先测出 RCCL 大包吞吐与重叠效率。

### 7.3 L0 的规模含义

- 3 站各自 128 GB，不等于 384 GB 单机；每站独立装模型；
- 3× 7B LoRA / 3× 14B QLoRA 在内存上可行；3× 32B QLoRA 也可行（每站 26 GB min）；
- 但 L0 的价值主张是「合并是否优于单站」，不是「能装更大」；合并有效性需 A/B 评估，不能只看内存。

### 7.4 多站能否提高参数上限？分形态算

**L0 / DDP：不能。**

- L0：每站完整模型；3×128 GB 只是「3 个 128 GB 各自训练」，不是「一个 384 GB 模型」。
- DDP：PyTorch 文档明确「每个进程有自己的模型副本，只同步梯度」；每站仍要装完整 base。LoRA DDP 只同步 adapter 梯度（几十 MB 级），通信小，但**参数上限不变**。

**FSDP / ZeRO-3：能，但通信是硬约束。**

FSDP 把参数、梯度、优化器状态按 rank 分片；前向/反向 all-gather，反向 reduce-scatter。ZeRO-3 的通信量约为普通数据并行的 **1.5×**（约 `3P` 字节/step，而 DP 是 `2P`）。

以 `BW = 1.1 GB/s`（USB4 实测）做**通信下界**（不含计算、延迟、分层 all-gather）：

| 模型 | Full FT 状态/站（16P/3） | FSDP 通信下界（3P / 1.1GB/s） | 判断 |
|---|---|---|---|
| 7B | ~37 GB | ~19 s/step | 内存可；通信已很重 |
| 14B | ~75 GB | ~38 s/step | 内存紧；通信更重 |
| 32B | ~171 GB | ~87 s/step | 单站内存不够；通信不可接受 |
| 70B | ~373 GB | ~191 s/step | 单站内存不够；通信不可接受 |

**LoRA/QLoRA + FSDP** 只需 all-gather base（约 `2P` 字节/step；4-bit 约 `0.55P`），通信下界比 full FT 略低；但 4-bit 参数 all-gather/dequant 的框架支持复杂，且每步仍要多次集合通信。7B bf16 LoRA：`2P=14 GB` → ~12.7 s/step 下界；QLoRA 70B：`0.55P≈38.5 GB` → ~35 s/step 下界。**这些只是下界，实际会更慢。**

**TP / PP / MoE EP：能，但更不适合本集群。**

- TP 每层都要 all-reduce/通信，USB4 的小消息延迟（64 KiB all_reduce 实测 182 µs）会放大；
- PP 有 pipeline bubble，且激活点对点传输；
- MoE EP 需要 all-to-all 路由，跨机 1.1 GB/s 下更昂贵。

**结论**：

- **L0/DDP 只提高吞吐/数据覆盖/实验并行，不提高参数上限**；
- **FSDP/TP/PP/EP 理论上能提高参数上限**，但在本集群上通信下界已经很高，**不能把「3 站」当成「3× 参数上限」**；
- 真正要提高参数上限，优先顺序是：先做单站 QLoRA/LoRA 的更大总参，再考虑 FSDP 的 7B/14B full FT 实验；TP/PP/EP 不作为第一形态。

---

## 8. 单站规模矩阵（M/T/P 三级）

### 8.1 Dense

| 模型 | Full FT | LoRA bf16 | QLoRA 4-bit | 综合判定 |
|---|---|---|---|---|
| 0.5B | M（8 GB 状态） | M | M | 可做首跑；时间未测 |
| 1.5B | M（24 GB 状态） | M | M | 可做；时间未测 |
| 1.7B | M（27 GB 状态，短序列） | **M+T**（A1） | M | **推荐首跑**（LoRA） |
| 4B | M 但紧（64 GB 状态） | **M+T**（A1） | M | **推荐第二档**（LoRA） |
| 7B | **不推荐**（112 GB 状态） | M（19 GB min） | M（5 GB min） | 7B LoRA/QLoRA 可试；时间未证 |
| 8B | 不推荐（128 GB 状态） | M（22 GB） | M（6 GB） | 同上 |
| 14B | 不可 | M（33 GB） | M（8.5 GB） | 可试；时间未证 |
| 27B | 不可 | M（64 GB） | M（22 GB） | QLoRA 优先；弱时间锚点 |
| 32B | 不可 | M（76 GB，短序列） | M（26 GB） | QLoRA 优先 |
| 40B | 不可 | M（96 GB，紧） | M（30 GB） | 不优先 |
| 70B | 不可 | **不可**（164 GB） | M（41 GB） | 仅 QLoRA；无时间锚点 |
| 90B | 不可 | 不可（212 GB） | M（53 GB） | 后置探索 |
| 405B | 不可 | 不可 | **不可**（237 GB） | 排除 |

### 8.2 MoE

| 模型 | Full FT | LoRA bf16 | QLoRA 4-bit | 综合判定 |
|---|---|---|---|---|
| gpt-oss-20b（21B/3.6B） | 不可（~336 GB 状态） | M（~45–50 GB） | M（~15–17 GB） | **推荐 MoE 首跑**（QLoRA/LoRA） |
| Qwen3-30B-A3B（30.5B/3.3B） | 不可（~488 GB 状态） | M（~65–70 GB，短序列） | M（~22–24 GB） | **推荐 MoE 第二档**；计算接近 3B |
| Mixtral 8x7B（46.7B/12.9B） | 不可 | M 但紧（~105–115 GB） | M（~30–34 GB） | QLoRA 优先；老模型 |
| gpt-oss-120b（116.8B/5.1B） | 不可 | **不可**（~234 GB） | M（~65–70 GB） | 仅 QLoRA；4-bit MoE 未证 |
| Qwen3-235B-A22B（235B/22B） | 不可 | 不可 | **不可**（~130 GB > 可用） | 单站排除 |
| DeepSeek-V3/R1（671B/37B） | 不可 | 不可 | **不可**（~370 GB） | 单站排除 |

**读法**：`M` = 内存可行；`T` = 有外部时间锚点；没有 `P` 列，因为本集群尚未实测。MoE 的 `M` 比 Dense 更弱：它额外依赖 4-bit 专家量化、MoE kernel、路由实现。

**MoE 的 `T` 现状**：没有任何 gfx1151 上的 MoE 训练 step time；Unsloth/Teaching 教程给出「24 GB 单卡 Qwen3-30B-A3B QLoRA」的可行性说法，但不是本集群实测，也没有 step time。因此 MoE 行一律只能标 `M`，不能标 `T`。

---

## 9. 推荐规模阶梯（按证据强度）

| 阶段 | 做什么 | 为什么现在做 | 退出条件 |
|---|---|---|---|
| **V0 环境** | B 站 A-1 G0–G3；记录 torch/ROCm/显存 | 没有环境读数，一切规模讨论都是纸面 | G0–G3 通过；显存/tokens/s 有读数 |
| **V1 小模型** | Qwen3-1.7B / 4B bf16 LoRA，短序列 512–2K | 有 A1 外部锚点；最容易复现 | loss 下降；adapter 可加载；step time 与 A1 同量级 |
| **V2 7B** | 7B LoRA（19 GB min）与 7B QLoRA（5 GB min）各一臂 | 7B 是「通用能力」与「单站可行」的交叉点 | 2K/4K 序列不 OOM；step time 可外推 |
| **V2b MoE 小** | gpt-oss-20b / Qwen3-30B-A3B：LoRA 与 QLoRA 各一臂 | 激活仅 3.3–3.6B，128 GB 内存宽裕；MoE 是「内存换时间」 | MoE 训练不崩；路由/专家无异常；step time 有读数 |
| **V3 14B** | 14B QLoRA 优先（8.5 GB min），LoRA 33 GB 备选 | 14B 是质量/成本的下一档 | 4K 序列可跑；评测有提升 |
| **V4 32B** | 32B QLoRA（26 GB min） | 128 GB 内存足够；A6 给弱时间锚点 | 10k 样本能在可接受窗口完成 |
| **V4b MoE 大** | gpt-oss-120b QLoRA（~64 GB） | 激活仅 5.1B，内存可行；但 4-bit MoE 未证 | 4-bit 专家量化成功；step time 可接受 |
| **V5 70B（可选）** | 70B QLoRA（41 GB min） | 只在 V4 证明时间可接受后 | 有本机 step time；否则不做 |
| **V5b MoE 超大** | Qwen3-235B-A22B / DeepSeek-V3/R1 | 单站内存不够；需专家并行 | 不作为单站项；留待多站评估 |
| **V6 多站** | 3× 7B/14B L0 独立训练 + 合并 | 零训练通信；利用三站 | 合并优于单站（A/B 评估） |

**不进入阶梯的项**：7B 全参、70B bf16 LoRA、405B QLoRA、FSDP 7B 全参（除非先测 RCCL 大包）、Qwen3-235B/DeepSeek-V3 单站（内存不够）。

---

## 10. 必须补的实测（把 M 变成 P）

| # | 实验 | 读数 | 判据 |
|---|---|---|---|
| E-1 | A-1 G0–G3 | HIP/torch/device；bf16 前向+反向；loss 有限 | 通过/失败归因 |
| E-2 | 显存 probe | `torch.cuda.max_memory_allocated`、`rocm-smi`、RSS | 每模型/方法/序列的峰值 |
| E-3 | step-time probe | 固定 batch/tokens，50–100 step | 1.7B/4B/7B/14B/32B 的 s/step |
| E-4 | 序列 probe | 512/2K/4K/8K | OOM 边界与 step time 曲线 |
| E-5 | 吞吐 probe | tokens/s、MFU 估算 | 与外部案例同量级或解释差异 |
| E-6 | L0 合并 | 3× 7B/14B 独立训练 → 合并 → 三臂评估 | 合并 ≥ 单站？ |
| E-7 | 通信 probe（可选） | B↔C RCCL 大包吞吐 | 是否足以支撑 FSDP/DDP |
| E-8 | ms-swift probe | 见路线总纲 §7.6 | 条件路径是否成立 |
| E-9 | MoE 小模型 probe | gpt-oss-20b / Qwen3-30B-A3B 的 LoRA/QLoRA；记录专家路由、显存、step time | MoE 不崩；路由负载可接受；4-bit 专家可用 |
| E-10 | MoE 大模型 probe（可选） | gpt-oss-120b QLoRA；记录 4-bit 专家、显存、step time | 内存与时间均可接受才进入 V4b |

**优先级**：E-1 → E-2/E-3（1.7B/4B）→ E-4 → V2 7B → E-9（MoE 小）→ E-6 → E-10（可选）。

---

## 11. 严格论证的边界（必须写进结论）

1. **没有本集群实测**：所有 `M` 结论来自公式/官方最低值/外部案例；`P` 级结论为 0。
2. **外部案例不同构**：A1 是 64 GB Windows、ROCm 7.2.1、PyTorch 2.9.1、短合成任务；本集群是 128 GB Linux、ROCm 10/7.15 线、真实任务。
3. **Unsloth 最低值不是长序列保证**：A2 明确是「absolute minimum」；4K/8K 会加 activations。
4. **QLoRA 内存公式来自 NVIDIA**：A3 是 48 GB NVIDIA；AMD dequant 开销/内核效率可能不同，内存下界可参考，速度不可迁移。
5. **TFLOPS 口径冲突**：A5 59.4 vs 另一来源 8.9；不要用峰值算时间。
6. **线性外推只是排序**：A6 的 27B 6–8 h 与线性外推 3.4 h 不一致，证明外推不可靠。
7. **多站不是单机扩容**：L0 是独立训练；FSDP 受 1.1 GB/s + 无 RDMA + RCCL 大包未测约束。
8. **推理读数不能当训练**：A8 的 70B 4–6 tok/s 是 decode；训练 step time 可能完全不同。
9. **MoE 内存看总参，时间看激活，但不能只看激活**：step time 还受专家权重内存流量、路由开销、4-bit dequant 影响；上表的 MoE 时间是量级判断，不是承诺。
10. **MoE 4-bit 在 gfx1151 未证**：Unsloth 支持 MoE 训练，但「AMD × MoE × 4-bit」官方未确认；本仓 P-010 已登记该空白。4-bit MoE 失败时，只能退回 bf16 MoE LoRA（更吃内存）。
11. **MoE 不是「更省内存」**：与同激活参数的 Dense 比，MoE 需要约 10× 内存；它的优势是「同总参数下更省计算」，不是「同计算下更省内存」。
12. **多站不是「参数上限 ×3」**：L0/DDP 每站完整副本，不提高单模型上限；FSDP/ZeRO-3 才分片参数/梯度/优化器，但通信量约 `3P` 字节/step（1.5× DP），本集群 1.1 GB/s 下 7B full FT 的通信下界已约 19 s/step。TP/PP/EP 更受延迟/all-to-all 限制。

---

## 12. 外部锚点索引

| # | 来源 | 用途 | 级 |
|---|---|---|---|
| A1 | [Technosphere PoC](https://technosphere.co.jp/blog/llm-finetune-lora-ryzen-ai-max-poc) | 1.7B/4B LoRA 实测 step time | S1（厂商 PoC） |
| A2 | [Unsloth VRAM 表](https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements) | QLoRA/LoRA 最低显存 | S1 |
| A3 | [QLoRA 论文](https://arxiv.org/pdf/2305.14314) | 65B <48 GB；33B 24 GB | S1 |
| A4 | [Full FT 16 B/param](https://scalata.ai/resources/model-training/full-fine-tuning) | 7B 全参 112 GB | S2/S3 |
| A5 | [Strix Halo Wiki 算力](https://strixhalo.wiki/AI/AI_Capabilities_Overview) | 59.4 TFLOPS 理论峰值（口径冲突） | S3 |
| A6 | [SpecPicks 395 vs 双 3090](https://specpicks.com/reviews/amd-ryzen-ai-max-395-vs-dual-3090-local-llm-2026) | 27B QLoRA ~8× 慢；10k 样本 6–8 h | S3 |
| A7 | [ACEMAGIC Strix Halo 指南](https://acemagic.de/blogs/tips/amd-strix-halo-mini-pc-fur-lokale-ki) | Full FT 7B+ 不推荐 | S3 |
| A8 | [Strix Halo 70B 推理读数](https://hosn.om/blog/strix-halo-128gb-sovereign-workstation.html) | 70B Q4 4–6 tok/s（推理） | S3 |
| A9 | [Strix Halo 微调 eval 坑](https://strixhalo.wiki/AI/Fine-tuning-eval/) | in-process eval CPU 打满 | S3 |
| A10 | [Axolotl gfx1151 配置](https://www.risknodes.io/blog/posts/9/) | ROCm 7.2 + bitsandbytes 可工作 | S3 |
| A11 | [Qwen3-30B-A3B 模型卡](https://www.modelscope.cn/models/Qwen/Qwen3-30B-A3B-Instruct-2507/summary) | 30.5B 总参 / 3.3B 激活 | S1 |
| A12 | [gpt-oss 模型卡](https://www.52nlp.cn/wp-content/uploads/2025/08/openai-gpt-oss-120b-gpt-oss-20b%E6%A8%A1%E5%9E%8B%E5%8D%A1%E8%8B%B1%E4%B8%AD%E5%AF%B9%E7%85%A7%E7%89%88.pdf) | 116.8B/5.1B；21B/3.6B | S1 |
| A13 | [Mixtral 论文](https://arxiv.org/pdf/2401.04088) | 46.7B 总参 / 12.9B 激活 | S1 |
| A14 | [Qwen3 技术报告](https://arxiv.org/pdf/2505.09388) | 235B/22B | S1 |
| A15 | [DeepSeek-V3 技术报告](https://arxiv.org/pdf/2412.19437) | 671B/37B | S1 |
| A16 | [Unsloth MoE 训练](https://unsloth.ai/docs/new/faster-moe) | Qwen/gpt-oss/DeepSeek/GLM MoE 支持 | S1 |
| A17 | [Qwen3-30B MoE 单卡 24GB 教程](https://teachmeidea.com/fine-tune-qwen3-30b-unsloth/) | 30B-A3B QLoRA 的单卡可行性说法（无 step time） | S3 |
| A18 | [PyTorch DDP 文档](https://docs.pytorch.org/docs/main/generated/torch.nn.parallel.DistributedDataParallel.html) | 每个进程有模型副本，只同步梯度 | S1 |
| A19 | [PyTorch FSDP 文档](https://docs.pytorch.org/docs/2.12/distributed.fsdp.fully_shard.html) | 参数/梯度/优化器分片；all-gather + reduce-scatter | S1 |
| A20 | [ZeRO 论文](https://arxiv.org/html/1910.02054v2) | ZeRO-3 通信量约 1.5× 数据并行 | S1 |

> `S1` 官方/厂商一手；`S3` 第三方社区。S3 只用于「有这回事」的弱锚点，不用于精确阈值。

---

## 13. 修订历史

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-04 | v1.0 | 初版——当前集群规模分析；内存/时间/多站三维；外部案例 A1–A10；M/T/P 三级；推荐 V0–V6 阶梯 |
| 2026-12-04 | v1.1 | 补充 MoE vs Dense：新增 §0.4 直接回答、MoE 内存/时间修正式、MoE 单站表、MoE 矩阵与 V2b/V4b/V5b 阶梯；新增 A11–A17 |
| 2026-12-04 | v1.2 | 新增 §0.5/§7.4：多站形态与参数上限（L0/DDP 不提上限；FSDP/TP/PP/EP 才可能提，但通信受限）；新增 FSDP 通信下界表与 A18–A20 |
