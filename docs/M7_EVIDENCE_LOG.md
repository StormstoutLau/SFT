---
id: SFT-M7
type: process-spec
version: 1.0
status: active
date: 2026-11-11
depends: [SFT-PROGRESS]
upstream: "F:\\Spec_Workflow\\docs\\M7_EVIDENCE_LOG.md"
---

# M7 证据账本（对比臂数据累积）

> **权威载体**: 本文件为 M7 数据本仓唯一活载体。登记纪律 = 每轮审查/审计完成后追加一行样本，形态 II 分桶随样本同步追加。
> **上游**: 框架定义见 `F:\Spec_Workflow\docs\ASSERTION_EVIDENCE_FRAMEWORK.md`（本仓以指针沿用）；本仓骨架说明见 [M7_HITS_DESIGN](../spec/m7-hits-block/M7_HITS_DESIGN.md)。
> **建立**: 2026-11-11（骨架自举批 P-001）

## 1. 样本登记表

| # | 日期 | 载体 | 审查配置 | 发现 | 形态II复发 | 来源 |
|---|------|------|---------|------|-----------|------|
| 1 | 2026-11-11 | Spec_Runner 版本判定（本仓 P-001 取证轮） | 同基座自查（Claude Opus 5 既写又审）→ 被 `git log` 实测推翻 | 1（1P2） | 1（版本号——采信 `tools/spec_runner/README.md` 的「外仓冻结为历史存档」声明，未查外仓 git log；实测最后提交 2026-11-10，且 sessions 含 factorv3/finagent/oe/macrodata 四项目活跃事件流） | P-001 取证轮 |
| 2 | 2026-11-11 | sft-bootstrap CHECKLIST §8.2 发现 2（本仓，ADD Phase 3 自审） | 同基座自查（审计臂自身无第二视角，RULE-4） | 1（1P3） | 1（映射闭合——判 `spec_map.py`「无门禁消费」时只查了 `.pre-commit-config.yaml` 的 files 正则，未查 `console_gen.py` L47 `import spec_map`；证据全真、推理跳步 = 形态 III，删除后经 `import console_gen` 实测恢复） | 本文件 §8.2 更正记录 |
| 3 | 2026-11-12 | P-004 决策链锚点（本仓，verify-anchor 机检轮） | **机械核查异构于生成端**（verify-anchor 纯脚本，非 LLM 自任验证器） | 7（7P2） | 7（章节号 6 + 行号 1——锚点章节名按文档标题字面凭印象写：`§决策` / `§待办事项` / `§命令面` / `文件头差异节` / `DIS-100` 无定位符 / 裸路径无定位符；另 1 处行号类 = 中文文件名不被锚点正则接受） | P-004 实施轮 |
| 4 | 2026-11-12 | P-002 RESEARCH.md（本仓，**RULE-5 异构审查轮**） | ★ **异基座**：审查者 `nvidia/nemotron-3-ultra-550b-a55b:free` vs 实现者 A 站 halogen `qwen 3.8 flash next`（跨家族，本仓首个异构臂） | 10（3P1+5P2+2P3）；实现者判定 = 成立 5 / 部分 3 / **不成立 2** | 3（**审查者自身**形态 II：章节号 2——引论文 §3.2/§4.3 细节但 abstract 无从支撑，疑生成填充；数值常量 1——按 16 CU 推 gfx1151 得 11.5 TFLOPS，实为 40 CU，低估约 4×） | docs/reviews/p002-research.adjudication.md |
| 5 | 2026-11-12 | P-006 DESIGN.md（本仓，**RULE-5 异构审查轮 2**） | 异基座 `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode design`）vs 实现者 halogen `qwen 3.8 flash next` | 8（2P1+4P2+2P3）；判定 = 成立 6 / 部分 2 / **不成立 0** | 0（★ 与轮 1 对照：本轮审查者零事实错误——疑因提示词新增「不要凭印象给硬件规格」约束，亦可能因设计文档多为内部一致性命题，**两因不可分离**） | docs/reviews/p006-design.adjudication.md |
| 6 | 2026-11-12 | P-002 RESEARCH §3.4-1（本仓，P-008 回原文复核轮） | 同基座自查（WebFetch 通道恢复后回官方文档，非独立审查臂） | 1（1P2） | 1（转述引文——采信 `D:\RPC` 二手记录「加速数据多在 colab/A100 测得」，未回原文即加强写成「Unsloth 官方数据全在 A100/Colab/N 卡」并据此判「无参照系」；实测官方文档明列 gfx1151 支持 LoRA 训练 ⇒ 二手转述被当一手结论用，且推理跳了一步） | spec/a1-smoke-test/RESEARCH.md §3.3 |
| 7 | 2026-11-12 | P-010 RESEARCH.md（本仓，**RULE-5 主动 pass**） | 异基座 `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode research`），收口前主动做、非补审 | 8（4P1+2P2+2P3）；判定 = **成立 8 / 部分 0 / 不成立 0** | 0（★ 本仓首次零驳回——但**不可归因于审查变准**：本档问题密度可能确实高，六条规律全靠 abstract、主结论单源） | docs/reviews/p010-pipeline.adjudication.md |

| 8 | 2026-11-12 | P-011 degradation_gate（本仓，门禁自测轮） | 机械三重验证（fixture 先验红/绿 + 真实语料全量 + **历史错误形态注入**） | 2（2P2） | 1（计数——首版把 ⚠/◐ 等通用强调符当降级标记，真实仓跑出 27 条而真靶仅约 1/3；收紧后又因词表漏「未验」「复核」前缀短形再错 2 条） | ADR-0002 §验证 |
| 9 | 2026-11-12 | P-012 DESIGN.md（本仓，RULE-5 主动 pass 轮 3） | 异基座 Nemotron 550B（`--mode design`），首调返回非 JSON、同通道重试即通 | 10（3P1+5P2+2P3）；判定 = 成立 9 / 部分 1 / **不成立 0** | 0（★ 连续第二轮零驳回；但**不可归因审查变准**——本仓文档问题密度随批次上升） | docs/reviews/p012-pipeline-design.adjudication.md |
| 10 | 2026-12-10 | P-014 RESEARCH.md v1.0（本仓，**RULE-5 异构审查轮**） | 异基座 `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode research`）vs 实现者 MiniMax-M3-Pro；首调 `max_tokens=4000` 返回 `content=null` ⇒ 同通道 16000 重试 | 10（3P1+3P2+4P3）；判定 = 成立 9 / 部分 1 / **不成立 0** | 2（实现者侧：数值常量 1——「Windows 必须 `num_proc=1`」被本轮 `probe_num_proc` 实测 `num_proc=2` 推翻；映射闭合 1——三篇 arXiv 只核元数据、正文未读却列为权威来源 ⇒ 降为背景引用。★ 发现 4「三站旧取证已过期」属结论过强，不计形态 II；本轮审查文档自身的 2 条见样本 #14） | docs/reviews/p014-research.adjudication.md |
| 11 | 2026-12-10 | P-014 DESIGN.md v1.0（本仓，**RULE-5 异构审查轮 2**） | 异基座 Nemotron 550B（`--mode design`）vs 实现者 MiniMax-M3-Pro；首调返回非 JSON，同通道重试即通 | 15（4P1+6P2+5P3）；判定 = 成立 13 / 部分 3 / **不成立 0**（16 项 = 15 发现 + 总评） | 4（审查者侧 2：映射闭合 1——发现 5 判「manifest `pii` 与总纲 §5.4 不兼容」，实测总纲 §5.4 只规定字段名（L279）、未规定内部 schema；数值常量 1——发现 9「pandera 发布于 2023 年」本仓无核验来源。实现者侧 2：映射闭合 1——发现 2「顺序差异由 Step 9 测试覆盖」而测试不存在 = 把未来当现在；数值常量 1——§5.4 方案 D 写「证据成本从零」而实际需 `failure_cases` 提取 + `ids` 映射。★ 总评「机制方向写反」属推理错，不计；本轮审查文档自身的 2 条见样本 #14） | docs/reviews/p014-design.adjudication.md |
| 12 | 2026-12-10 | P-014 IMPLEMENTATION.md v1.0（本仓，**RULE-5 异构审查轮 3**） | 异基座 Nemotron 550B（`--mode design`）vs 实现者 MiniMax-M3-Pro；一次通过 | 15（5P1+7P2+3P3）；判定 = 成立 15 / 部分 1 / **不成立 0**（16 项） | 2（审查者侧 1：数值常量 1——发现 3 正文自撤「`len(dataset)` 不保证 ≥ 簇数」。实现者侧 1：计数 1——§11.4 写「copyleft 候选 4 个」，本轮探针 B 段实测强 5（含 `scipy` 内嵌 libgfortran 条款）/ 弱 5。★ 发现 4「置空漏其它模块绑定」审查者自读源码已得正确结论、仅要求补 grep，不计；发现 1 / 15「E1 标签无命令回显」属覆盖缺口，不计；本轮审查文档自身的 3 条见样本 #14） | docs/reviews/p014-implementation.adjudication.md |
| 13 | 2026-12-10 | P-014 IMPLEMENTATION.md v1.1（本仓，**RULE-5 异构审查轮 4**） | 异基座 Nemotron 550B（`--mode implement` 九维，本仓首次 implement 档）vs 实现者 MiniMax-M3-Pro | 15（5P1+7P2+3P3）；判定 = 成立 9 / 部分 5 / **不成立 2**（16 项） | 7（审查者侧 4：版本号 1——发现 2 称 numpy 2.5.5 `Requires-Python` 实为 `>=3.10`，两次独立读数实为 `>=3.12`；转述引文 2——发现 4 称源码「仅定义 `compute_stats`（批量）与 `_count_hits`」，实为 `compute_stats_single`（L294）且无 `compute_stats`、发现 3 称「`pandera.dtypes` 中有 List、Struct」实为空；映射闭合 1——发现 9 称 §11.4 未说明 MPL-2.0 合规义务，而 L556 已有该句。实现者侧 3：映射闭合 2——§3.2「pandera 无 List / Struct / Array 构造器」被引擎层 `ArrowList` / `ArrowStruct` / `PythonList` 推翻、§9.7 状态列预填 ✅/⚠ 属提前验收；版本号 1——§5.1「不使用 3.12 之后才引入的 API」而 `itertools.batched` 等为 3.12 新增。★ 发现 11 的 `L281-282` 行号经核正确、其风险为条件式假设，不计；本轮审查文档自身的 3 条见样本 #14） | docs/reviews/p014-implementation.adjudication2.md |
| 14 | 2026-12-13 | P-014 四份审查文档（`p014-*.review*.md`）对照被审版本（本仓，**形态 II 专项机械复核轮**） | 机械复核——逐条取审查文档「位置 / 依据 / 问题」行回被审版本与安装件源码逐字比对（grep / sed 行号定位）；同基座自查（MiniMax-M3-Pro），**非独立审查臂**；12-14 复验第 9 / 10 条 | 10（10P3——审查文档已冻结、判定已出，不需修） | 10（全审查者侧：章节号 5——轮 1「§3.4 事实 #10」、轮 1「总纲 §5.4 reject-log.jsonl 必填交付物」、轮 3「§4.3 白名单」、轮 4「§11.2 上游测试计数」、轮 4「§7 错误处理表」；版本号 2——轮 2「torch 2.5.1」、轮 2「未给总纲 commit hash」；转述引文 3——轮 3 白名单枚举与尾注、轮 3「A/E1+E3」、轮 4 虚构代码块。逐条位点与原文见本文件 §6） | 本文件 §6 |
| 15 | 2026-12-13 | P-014 四文档 Step 10 ADD 审计（本仓自查轮） | 同基座自查（MiniMax-M3-Pro，非独立臂；dc_validator `--check-all` + 逐行回原文） | 2（2P2——两处均已修） | 2（实现者侧：章节号 1——RESEARCH §3.1 十步表第 10 行「依据」列原写「总纲 §5.4 必填字段」，三件交付物实出自 §6.2 步骤 10 ⇒ v1.3 更正；版本号 1——DESIGN 头部「基于调研」仍写 RESEARCH v1.2，dc_validator DC5 判过期 ⇒ 改 v1.3 并在 §12 补「引用同步」行） | spec/data-layer/RESEARCH.md §修订历史 · spec/data-layer/DESIGN.md §12 |
| 16 | 2026-12-14 | P-014 IMPLEMENTATION.md v1.4（本仓，**RULE-5 异构审查轮 5**） | 异基座 Nemotron 550B（`--mode implement` 九维，`tokens=73657`）vs 实现者 MiniMax-M3-Pro；★ 本轮 `--context` **未含** `tools/probes/**` 与 `spec/data-layer/RESEARCH.md` ⇒ 8 条「不可复现 / 无法核对」按上下文缺口处置 | 18（4P1+10P2+4P3）；判定 = 成立 4 / 部分 11 / **不成立 4**（19 项 = 18 发现 + 总评） | 10（审查者侧 5：映射闭合 3 + 行号 1 + 章节号 1；实现者侧 5 全映射闭合——时序标签与承载事实错位。逐条位点见 adjudication3 §8；不计入项见同节末） | docs/reviews/p014-implementation.adjudication3.md |

## 2. 形态 II 复发分桶（载体 × 字段类型）

> 字段类型 = 形态 II 偏好的"精确-looking 低语义载荷"字段。

| 载体 \ 字段类型 | 版本号 | 章节号 | 数值常量 | 行号 | 计数 | 转述引文 | 映射闭合 | 小计 |
|---|---|---|---|---|---|---|---|---|
| Spec_Runner 版本判定（本仓 P-001 取证轮） | 1 | — | — | — | — | — | — | 1 |
| sft-bootstrap CHECKLIST 发现 2（本仓，ADD Phase 3 自审） | — | — | — | — | — | — | 1 | 1 |
| P-004 决策链锚点（本仓，verify-anchor 机检轮） | — | 6 | — | 1 | — | — | — | 7 |
| P-002 RESEARCH 异构审查轮（本仓，审查者侧形态 II） | — | 2 | 1 | — | — | — | — | 3 |
| P-002 §3.4-1 回原文复核（本仓，转述当一手） | — | — | — | — | — | 1 | — | 1 |
| P-011 门禁自测轮（本仓，判据宽严双向失准） | — | — | — | — | 1 | — | — | 1 |
| P-014 RESEARCH 异构审查轮（本仓） | — | — | 1 | — | — | — | 1 | 2 |
| P-014 DESIGN 异构审查轮（本仓） | — | — | 2 | — | — | — | 2 | 4 |
| P-014 IMPLEMENTATION 异构审查轮 1（本仓） | — | — | 1 | — | 1 | — | — | 2 |
| P-014 IMPLEMENTATION 异构审查轮 2（本仓） | 2 | — | — | — | — | 2 | 3 | 7 |
| P-014 审查文档形态 II 专项机械复核轮（本仓） | 2 | 5 | — | — | — | 3 | — | 10 |
| P-014 Step 10 ADD 审计轮（本仓自查） | 1 | 1 | — | — | — | — | — | 2 |
| P-014 IMPLEMENTATION 异构审查轮 3（本仓） | — | 1 | — | 1 | — | — | 8 | 10 |
| 合计 | 6 | 15 | 5 | 2 | 2 | 6 | 15 | 51 |

## 3. 规律锚点

（待样本累积后登记；本仓当前样本量不足以归纳规律。）

## 4. 候选登记

（无。）

## 5. 机读统计块（hits）

> 统计唯一声明处（R7 同构：声明 = 机械重数）。重生成：`python scripts/m7_stats.py --write`（校验先行 + 写守卫——失衡账本不可写入）；提交瞬间由 pre-commit hook `m7-stats` 自动校验。字段语义：[M7_HITS_DESIGN §4](../spec/m7-hits-block/M7_HITS_DESIGN.md)。

```hits
{
  "samples": 16,
  "form2_by_field": {
    "version": 6,
    "section": 15,
    "constant": 5,
    "line": 2,
    "count": 2,
    "quote": 6,
    "mapping": 15
  },
  "form2_total": 51,
  "form2_pre_ledger": 0,
  "form2_from_samples": 51,
  "findings": {
    "p1": 33,
    "p2": 62,
    "p3": 38,
    "unlabeled": 0,
    "cells_nonstandard": 0
  }
}
```

## 6. P-014 形态 II 专项机械复核明细（样本 #14 证据）

> **复核方式**：取四份审查文档（`docs/reviews/p014-*.review*.md`，已冻结）的「位置 / 依据 / 问题」行，回被审版本与安装件源码逐字比对（grep 命中计数 + sed 行号定位）。
> **证据载体声明**：被审版本备份（`tmp/RESEARCH.v1.0.bak.txt` · `tmp/DESIGN.v1.0.bak.txt` · `tmp/IMPLEMENTATION.v1.0.final.bak.txt` · `tmp/IMPLEMENTATION.v1.1.final.bak.txt`）位于 `tmp/`，已被 `.gitignore` 排除、不入版本库；下表「实测」列的读数时点为 2026-12-13，可重放命令形态为 `grep -c` / `sed -n`。
> **归属**：10 条全部为审查者侧。四轮 adjudication 已点名的审查者侧错误计入对应轮次样本（#10-#13），本表只收 adjudication 未察觉的部分，两侧不重叠。

| # | 轮次 | 字段类型 | 审查文档位点（原文） | 被审版本 / 安装件实测 | 判定 |
|---|---|---|---|---|---|
| 1 | 轮 1 research | 章节号 | REV1 L22「位置：§3.4 事实 #10 / §4.2 landscape / §6.4 U-8」 | 被审 RESEARCH v1.0 L122 标题为「### 3.4 环境与依赖实测」；`grep -c '事实 #'` = 0，环境事实以「四个**会咬人**的环境事实」（L135）散文形态给出、无编号 | 审查者虚构定位符 |
| 2 | 轮 1 research | 章节号 | REV1 L13「依据：总纲 §5.4「reject-log.jsonl」为必填交付物」 | 总纲 L275 标题为「### 5.4 四类 manifest（核心契约）」；`reject-log` 全文仅 L327 / L367 两处命中，均不在 §5.4 的必填交付物清单内 | 审查者错配章节 |
| 3 | 轮 3 implementation | 章节号 | REV3 L34「位置：§4.3 `lib/safe_math.py` 白名单 / §11.2 无对应锚点」 | 被审 IMPLEMENTATION v1.0 §4.3（L254-259）只有两个函数签名、无白名单表；白名单枚举实出自 DESIGN §4.3 | 审查者错配章节 |
| 4 | 轮 4 implementation | 章节号 | REV4 L88「位置：§11.5 验证锚点 / §11.2 上游测试计数」 | 被审 IMPLEMENTATION v1.1 §11.2（L492-519）为「算法与源码级锚点」；sympy 1360 的计数锚点在 §11.5（L559 / L561） | 审查者错配章节 |
| 5 | 轮 4 implementation | 章节号 | REV4 L52「位置：§3.7 verify_exec 实施要点 / §7 错误处理表 / I-8」 | 被审 IMPLEMENTATION v1.1 L326 为 §6「错误处理实施」、L348 为 §7「不变式实施（I-8 行）」⇒ 错误处理表在 §6，§7 是不变式 | 审查者错配章节 |
| 6 | 轮 2 design | 版本号 | REV2 L54「`pandera 0.36.0` 发布于 2023 年…（RESEARCH 仅验证了 DJ 1.6.3 + torch 2.5.1）」 | 被审 RESEARCH v1.0 中 `grep -c '2\.5\.1'` = 0；torch 仅有「120.9 MiB」实测下载读数，无 2.5.1 版本断言 | 审查者虚构版本号 |
| 7 | 轮 2 design | 版本号 | REV2 L90「文档**未给出总纲的具体版本锚点（commit hash 或文件 hash）**」 | 被审 DESIGN v1.0 L16 已写「路线总纲 §6.2-§6.5（L294-370@d869ecb）」，含行号区间与 commit hash | 审查者称不存在而实存 |
| 8 | 轮 3 implementation | 转述引文 | REV3 L36「白名单枚举了「允许函数：sqrt abs exp log sin cos tan pow Rational」「允许符号：pi E」」及尾注 | 被审 IMPLEMENTATION v1.0 中 `grep -c 'sqrt'` = 0；该枚举逐字出自 DESIGN §4.3（L248 / L250），尾注亦出自 DESIGN L265 | 引文归属错位（同行两处，计 1 条） |
| 9 | 轮 3 implementation | 转述引文 | REV3 L88「位置：全文多处「E1」「A/E1+E3」「实测」「探针通过」」 | 被审 IMPLEMENTATION v1.0 中 `grep -c 'A/E1+E3'` = 0；该字面量出自 DESIGN v1.0 L28 十步可执行性表 | 引文归属错位 |
| 10 | 轮 4 implementation | 转述引文 | REV4 L37-41 代码块 `for cluster_id, members in clusters.items():` 与 `if len(dup_pairs) >= tracer.show_num: break` | 安装件 `data_juicer/ops/deduplicator/document_minhash_deduplicator.py` L374-386 实为 `for i in range(len(dataset)):` / `cluster_idx = union_find.find(i)` / `if len(dup_pairs) >= show_num: break`；`clusters.items` 全仓 0 命中 | 审查者虚构代码 |

> **未计入形态 II 的复核项（如实登记）**：轮 2 发现 9 同一行含两类错误——「2023 年」计为样本 #11 的数值常量，「torch 2.5.1」计为本表第 6 条；轮 3 发现 4 审查者自读源码已得正确结论、仅要求补 grep，不计；轮 4 发现 11 的 `L281-282` 行号经核正确、其风险为条件式假设，不计；轮 4 总评「唯一硬缺陷」与发现 4 属同一断言，不重复计。
