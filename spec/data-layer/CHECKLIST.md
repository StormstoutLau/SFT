# 审查验收 Checklist：data-layer（P1 数据层最小闭环）

---
id: data-layer-CHECKLIST
type: design
version: 1.3
status: accepting
date: 2026-12-13
depends: [data-layer-IMPLEMENTATION, data-layer-DESIGN]
upstream: null
---

> **Feature**: data-layer · **批次**: P-014 · **档位**: T1（新增 `pipeline/` + `tests/` ⇒ Layer-1，非 T3）
> **创建日期**: 2026-12-11 · **状态**: 验收中（§1 已由 Step 8 勾选） · **Spec 步骤**: Step 7-8, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md) v1.5
> **基于设计**: [DESIGN.md](./DESIGN.md) v1.2
> **基于调研**: [RESEARCH.md](./RESEARCH.md) v1.3
> **流程权威源**: `F:\Spec_Workflow\SPEC_PROCESS.md` v1.8.1 —— Step 7 硬约束 = 「每项写 DoR / DoD；禁止无证据的 ✅」。本仓 `spec/templates/CHECKLIST_TEMPLATE.md` §2 只有「测试方法 / 通过条件」两列（通过条件 ≈ DoD，**缺 DoR**）⇒ 本文件按权威源补 DoR 列，见 §2 表头说明。
> **预填纪律（RULE-1）**: 本文件创建时**全部条目未勾选**，无任何预填结论。§1 由 Step 8 独立 pass 勾选（2026-12-11 已执行，见 §1.5 机械读数）；§2-§7 由 Step 9（红→绿）与 Step 10（实测）回填；§8 由 Step 10 ADD 审计填写。
> **计数声明**: §10.1 的每一格均由 `tools/probes/p014_checklist_counts.py` 按章节机械重数得出，不手工填；**状态字形（U+2610 待办 / U+2611 通过 / U+2717 失败）在全文只出现在状态单元格内**，散文一律改写为「未勾选」，以保证「出现次数 = 验收项数」这条口径可机检。
> **RULE-4 标注**: Step 8 由**同一 agent** 执行（写四份文档与执行一致性 pass 是同一主体）⇒ §1 全部结论标 **自查（单视角）**；异构独立 pass 计划在 Step 10（IMPLEMENTATION §9.8 第三轮），**本文件不声称已获异构覆盖**。

---

## 1. 文档一致性验收（Step 8）

> **RULE-1 时序**：本节全部条目只能在**四份文档完稿之后的独立 pass** 勾选；本文件创建时一律未勾选。**Step 8 已于 2026-12-11 执行**（四文档完稿后、Step 9 开工前），本节 18 项全部勾选。
> **判据来源**：权威源 v1.8.1「Step 8 Review（文档一致性）」九条 + 「Step 工具与提示词契约」Step 8 行（硬约束 = 三对文档对齐 · 机械结果必须贴读数 · 证据出口 = §一致性表）。
> **RULE-4 标注**：本节结论为 **自查（单视角）**——写四份文档与执行本 pass 是同一 agent；异构独立 pass 计划在 Step 10，**未执行**。
> **判定依据**：机械读数见 §1.5 下方「机械读数」块（探针 `tools/probes/p014_step8_consistency.py`，一条命令可重放）。

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| DESIGN.md 的设计决策可追溯到 RESEARCH.md | ☑ | 判定：DESIGN §2.1「调研结论（等级如实）」逐条引 RESEARCH §3/§4；RESEARCH §6.2 的 18 条约束在 DESIGN §10.1 有 18 条关键约束承接（探针 I 段术语重数 + §2.1 人工对读） |
| RESEARCH.md 的关键发现被 DESIGN.md 使用 | ☑ | 判定：RESEARCH §4.1 关键发现 → DESIGN §2.1 等级表 + §2.4 四条实测；未使用的发现（Lean 三判据 / PII）已写进 DESIGN §2.2「不管」 |
| 无文档间矛盾 | ☑ | 判定：探针全 11 段 **0 项**发现（修复后）。★ 唯一时点差 = RESEARCH §6.4 `U-6` / `U-10` 保留调研时点读数（11 成员 / 6 行），已被 DESIGN §2.4 推进（24 成员 / 10 行 × 两种顺序）⇒ 判为**时间序推进**，RESEARCH v1.2 §6.4 已加时点注指向 DESIGN §11 |
| RESEARCH 的 B 类断言状态在 DESIGN 引用处按最新词表标注（断言延续） | ☑ | 判定 = **不适用（N/A）**：探针 K 段读数 —— RESEARCH 的 B 类 ID 0 个 / H 类条目 0 个 / 【A】标记 0 处 / 无「断言统计表」章节 ⇒ 本批无断言分级 ID 体系；等价承继载体 = RESEARCH §6.4 `U-1`~`U-10` → DESIGN §11（探针 G 段：10 条全部在 DESIGN 出现，DESIGN 另新增 `U-11`~`U-15`） |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| DESIGN.md 的模块在 IMPLEMENTATION.md 中有对应实施 | ☑ | 判定：探针 B 段 —— DESIGN §3.3 模块 13 个 ↔ IMPLEMENTATION §3.0 模块 13 个，落点逐条一致 13/13 |
| IMPLEMENTATION.md 的接口签名与 DESIGN.md 一致 | ☑ | 判定：探针 C 段 —— 两侧各 15 条签名，差集 0（Step 8 已把 `strip_internal_columns` 与 `project_text` 回写 DESIGN v1.2 §4.2）；CLI 参数集 6 个两侧相同；DESIGN §4.4 已补 `--only` 剥离语义（DR-3） |
| DESIGN.md 的不变式在 IMPLEMENTATION.md 中有实施 | ☑ | 判定：探针 D 段 —— I-1~I-14 两侧各 14 条，差集 0；I-6 / I-8 措辞已由 DESIGN v1.2 回写（口径对齐 + n-gram 集合交叉验证 + 索引非空；约定级守卫 + 已知绕过清单） |
| 无设计未覆盖的实施 | ☑ | 判定：探针 C/F 段 —— DESIGN 未定义签名 0 条；IMPLEMENTATION §3.0 的 13 个模块在 §8.1 全部有测试行（归一后 13/13） |
| 实施中产生的派生需求已单独登记并单独验收 | ☑ | 判定：探针 H 段 —— DR-1~DR-9 编号连续 9 条；四条曾标「回 DESIGN」的（DR-1 / DR-2 / DR-3 / DR-8）落点关键词在 DESIGN v1.2 全部命中，IMPLEMENTATION v1.3 已把该列改为「已回 DESIGN v1.2」 |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| IMPLEMENTATION.md 的功能点在本 checklist 有验收项 | ☑ | 判定：探针 F 段 —— IMPLEMENTATION §8.1 模块行 13 条 ↔ 本文件 §2 小节 13 个，差集 0；§6 错误处理 15 行 ↔ §5 15 行；§7 不变式 14 行 ↔ §4 14 行；§8.2 用例 A-F ↔ §2.13 用例 A-F |
| 本 checklist 的验收项可追溯到 IMPLEMENTATION.md | ☑ | 判定：探针 F 段 —— 本文件 §2 引用的 13 个测试文件与 IMPLEMENTATION §8.1 ∪ §10 声明的 13 个**完全相同**（Step 8 已补 §8.1 三行并把 §10 步骤 7 / 8 的测试文件补成 `test_cli.py` / `test_integration.py`） |
| 双向引用完整（四文档 + 相关 ADR 正反向互引成立） | ☑ | 判定：探针 J 段 —— 正向相对链接 RESEARCH 6 / DESIGN 7 / IMPLEMENTATION 21 / CHECKLIST 3 条，**解析失败 0 条**；反向提及行数 CHECKLIST→RESEARCH 6 · →DESIGN 10 · →IMPLEMENTATION 10。★ **相关 ADR 子项 N/A**：仓内 `adr/` 仅 ADR-0001（规范载体）与 ADR-0002（降级门禁），对 `data-layer` 提及 0 处 ⇒ 本批无相关 ADR 需反向互引 |

### 1.4 术语一致性

> 单元格内容 = **2026-12-11 Step 8 重跑**后的机械重数（`str.count`，探针 I 段）；v1.0 的快照已作废（文档在 Step 8 被修改）。

| 术语 | RESEARCH.md | DESIGN.md | IMPLEMENTATION.md | 一致 |
|------|------------|-----------|-------------------|------|
| 归因 | 44 处 | 45 处 | 24 处 | ☑ |
| 投影 | 1 处 | 9 处 | 16 处 | ☑ |
| 交付集 | 未出现（用「交付数据」1 处 · 「交付物」3 处） | 15 处 | 5 处 | ☑ |
| 未做项词表 | 未出现 | `not-run` 7 · `not-computable` 7 · `not-computed` 8 | `not-run` 1 · `not-computable` 1 · `not-computed` 2 | ☑ |

★ **判定依据（逐行）**：① 归因 —— 三档同指「顺序单点归因 + 每条 dropped 恰一条 reject」，DESIGN §3.1 定义、IMPLEMENTATION §3.4/§3.8 沿用，无第二种含义；② 投影 —— Step 8 前 DESIGN 仅 2 处且 IMPLEMENTATION 写 `provisional-v0`，现已由 DESIGN v1.2 §4.2 **冻结**为 `role-content-newline-v1`（含换行消歧 + role 白名单），两档同指同一规则；③ 交付集 —— RESEARCH 用「交付数据 / 交付物」表达同一概念，判为**同义并存**而非冲突（RESEARCH 是调研档，不产出交付物字段）；④ 未做项词表 —— 三档凡出现处均用同一组三个 token，RESEARCH 不涉及 manifest 字段故为 0 处。

### 1.5 Step 8 执行前置

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 本 review 在全部四份文档完稿后执行（禁止实现前预填结论） | ☑ | 判定：四文档（RESEARCH v1.2 / DESIGN v1.2 / IMPLEMENTATION v1.3 / CHECKLIST v1.1）均已完稿；Step 8 于 2026-12-11 执行，早于 Step 9 开工；本文件创建时 147 项全未勾选，§1 的 18 项为本次独立 pass 后勾选 |
| 机械校验器读数已贴（Step 8 契约硬约束） | ☑ | 判定：下方「机械读数」块贴出 9 行实跑读数（探针 ⑥⑦⑧ + 五道门禁中的四道 + runner 接入自检），并如实登记 step_enforce 的预期红与其根因；无一项为预填 |

**机械读数（2026-12-11 实跑，命令可重放）**：

| 读数来源 | 命令 | 读数 |
|---------|------|------|
| 探针 ⑥ 文档一致性 | `python tools/probes/p014_step8_consistency.py` | 首轮 **15 项发现** → 逐项回写三份文档 → 复跑 **机械发现 0 项**（读数存 `tools/probes/p014_step8_consistency.readings.txt`） |
| 探针 ⑦ §10.1 重数 | `python tools/probes/p014_checklist_counts.py` | PASS：全文件 待办 129 / 通过 18 / 失败 0 / 合计 147，与 §10.1 逐类一致；§head · §8.2 · §10 · §11 状态字形 0 |
| 探针 ⑧ 表格列数 | `python tools/probes/p014_table_columns.py` | 四文档表块 13 / 11 / 21 / 35，列数不一致行 **0** |
| dc_validator | `python scripts/dc_validator.py --check-all` | 71 文件 / 37 契约 / **0 违规** |
| degradation_gate | `python scripts/degradation_gate.py` | 71 文件 / **0 违规** |
| m7_stats | `python scripts/m7_stats.py` | **0 违规** |
| repo_stats | `python scripts/repo_stats.py` | **0 违规**（P3 提示 0） |
| spec_runner_adapter | `python scripts/spec_runner_adapter.py probe` | `gate[probe] verdict=pass exit=0` |
| step_enforce | `python scripts/step_enforce.py` | **exit 1（预期红）** —— 根因见下 |

★ **step_enforce 预期红的根因（两层，均非文档缺陷）**：① 本地模式读 **INDEX** 的 `docs/PROGRESS.md`（`scripts/step_enforce.py` L536），本批四文档与 PROGRESS 行均未 staged ⇒ 报 `P-014 不在 PROGRESS`，而工作树 PROGRESS 第 34 行确有 P-014 行（`parse_progress_rows` 实测 13 个 P 行含 P-014）；② 若把 PROGRESS 一并 staged，判定转为 `无 5/5 完整 session` —— session `sft-p014-data-layer-20261210` 现有 `research` / `design` / `implement` 三条决策，`verify` 由本次 Step 8 写入，`finalize` 属 Step 10 收口。**结论：本批四文档在链达 5/5 前不可提交**（`--no-verify` 被 AGENTS.md 禁止），收口提交统一落在 Step 10。

## 2. 功能验收

> **表头说明（与本仓模板的差异）**：权威源 v1.8.1 Step 7 硬约束要求「每项写 DoR / DoD」；本仓 `spec/templates/CHECKLIST_TEMPLATE.md` §2 只有「测试方法 / 通过条件」（通过条件 ≈ DoD，缺 DoR）⇒ 本文件按权威源补 **DoR** 列。
> **DoR（Definition of Ready）** = 该项可被验收的前置条件；**DoD（Definition of Done）** = 通过条件。
> **状态列**：已由 Step 9（红→绿）与 Step 10（实测）回填，50 项全通过。**证据列** = 选择器命中数（读数 `tools/probes/p014_checklist_selectors.readings.txt`）+ 绿（读数 `tools/probes/p014_step9_redgreen.readings.txt` 末块「Step 10 最终全量回归」）；本文件创建时留空，未预填。
> **§3-§7 的 DoR 为节级**（写在各节首行），不逐项重复。

### 2.1 normalize（`pipeline/stages/normalize.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 不可解析行 reject | fixture 含 1 条非法 JSON 行 | `pytest tests/test_normalize.py -k unparsable` | 该行被 reject，`reason=unparsable`，evidence 含异常类型 + 原始片段前 200 字符 | ☑ | 命中 2 · 绿 |
| 缺 `id` reject | fixture 含 1 条无 `id` 行 | `pytest tests/test_normalize.py -k missing_id` | reject `reason=missing_id`；保留行不含该行 | ☑ | 命中 1 · 绿 |
| `id` 重复 reject | fixture 含 2 条同 `id` 行 | `pytest tests/test_normalize.py -k duplicate_id` | 首次出现被保留，其后 reject `reason=duplicate_id` | ☑ | 命中 1 · 绿 |
| BOM 剥离与首尾空白 | fixture 首行含 BOM 与首尾空格 | `pytest tests/test_normalize.py -k bom` | BOM 被剥离（否则 `json.loads` 抛错 ⇒ `unparsable`）；**内部空白不折叠**（断言内部双空格仍在）。★ 首尾空白剥离与 `json.loads` 的空白容忍不可区分 ⇒ 本行不判，见 §11 | ☑ | 命中 1 · 绿 |
| 角色序列校验 | fixture 含 role 非法 / content 非 str / messages 空 三条 | `pytest tests/test_normalize.py -k bad_role_sequence` | 三条均 reject `reason=bad_role_sequence` | ☑ | 命中 1 · 绿 |

### 2.2 contract（`pipeline/stages/contract.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| object 列 + 自定义 Check 生效 | schema 用 `import pandera.pandas as pa` 构造 | `pytest tests/test_contract.py -k object_check` | 嵌套字段（`messages` / `tools` / `source` / `verifier`）违规样本被 Check 捕获；顶层 `import pandera` 路径不出现 | ☑ | 命中 2 · 绿 |
| `failure_cases.index` → `ids` 映射 | 构造 1 条契约失败行 | `pytest tests/test_contract.py -k "ids_map or ids_length"` | reject 的 `id` = 原始 id（不是位置索引）；ids 与 DataFrame 行数失配 ⇒ fail-closed `E_CONTRACT_INDEX` | ☑ | 命中 2 · 绿 |
| 索引越界 | 人为把 `failure_cases.index` 置为越界值 | `pytest tests/test_contract.py -k index_oob` | 退出码 2 + `error_code=E_CONTRACT_INDEX` | ☑ | 命中 1 · 绿 |

### 2.3 clean（`pipeline/stages/clean.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 区间双闭边界 | `min_len` 已配置；fixture 含两侧各一条 | `pytest tests/test_clean.py -k boundary` | `min_len - 1` 被删、`min_len` 被留 | ☑ | 命中 1 · 绿 |
| `text_len` 口径 | 投影文本由 `lib.dj.project_text` 生成 | `pytest tests/test_clean.py -k text_len` | evidence 的 `text_len` = 投影文本字符数，**不是** `messages` 总长 | ☑ | 命中 1 · 绿 |
| stats 复用与剥离 | fixture 行内预置陈旧 `__dj__stats__.text_len` | `pytest tests/test_clean.py -k stats_reuse` | 陈旧值生效（样本被保留）；剥离 `__dj__*` 后重算（样本被删除） | ☑ | 命中 1 · 绿 |

### 2.4 dedup（`pipeline/stages/dedup.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 精确去重归因 | fixture 含 2 条内容相同的行 | `pytest tests/test_dedup.py -k "exact_hash or dup_pairs"` | 归因由 `__dj__hash` 等值自建，dropped id 与 kept id 正确；**不读** `dup_pairs`（对抗性测试：污染 `dup_pairs` 后 `kept_id` 不变）。★ 仅精确去重成立；MinHash 侧**读** `dup_pairs`，见下一行 | ☑ | 命中 2 · 绿 |
| MinHash 簇归因 | fixture 含 ≥24 成员簇 | `pytest tests/test_dedup.py -k "minhash_cluster or show_num"` | `show_num=len(dataset)` 时漏记 id 列表为空；`show_num=1` 的对照读数显示漏记 | ☑ | 命中 2 · 绿 |
| 簇外溢 | fixture 含 >32 成员簇 | `pytest tests/test_dedup.py -k overflow` | `cluster` 只存代表 id；evidence 含 `cluster_size` + `overflow_ref`；完整成员写入 `reject-log.overflow/` | ☑ | 命中 1 · 绿 |
| 归因先于剔除 | 归因与剔除在同一阶段内 | `pytest tests/test_dedup.py -k attribution_before_strip` | reject evidence 仍含内部列值（`__dj__hash`）而保留行已剥离 `__dj__*` ⇒ 归因先于剥离 | ☑ | 命中 1 · 绿 |

### 2.5 decontam（`pipeline/stages/decontam.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| canary fail-closed | bench 文件存在且含 ≥1 条长度 ≥13 的文本 | `pytest tests/test_decontam.py -k canary` + `pytest tests/test_cli.py -k decontam_index` | 正常 bench ⇒ canary `ratio > 0`；全短 bench ⇒ 退出码 1 + `E_DECONTAM_INDEX_EMPTY` 且不写交付物 | ☑ | 命中 5 · 绿 |
| 阈值与 stats 键 | `ngram_size=13` · `threshold=0.0` | `pytest tests/test_decontam.py -k threshold` | 命中样本被 reject（evidence 含 `ngram_size=13` · `threshold=0.0` · `recheck=hit`）；阶段**不**剥离陈旧 `__dj__stats__` ⇒ 预置 `contamination_ratio=0.0` 的脏行会被静默放行，剥离责任在 cli `--only` 路径（§2.12 第 3 行） | ☑ | 命中 2 · 绿 |
| 交付前独立复核 | `lib.recheck.contamination_hits` 可用 | `pytest tests/test_decontam.py -k recheck` + `pytest tests/test_deliver.py -k contamination_leak` | 交付集独立复核命中 > 0 ⇒ 退出码 1 + `E_CONTAM_LEAK`；recheck 与 DJ 的 13-gram 集合或判定不一致 ⇒ 退出码 1 + `E_RECHECK_NGRAM_MISMATCH` | ☑ | 命中 3 · 绿 |

### 2.6 verify_math（`pipeline/stages/verify_math.py`）

> **测试文件名口径（已消，Step 8）**：IMPLEMENTATION v1.3 已把 §8.1 的 verify_math 行改指 `tests/test_verify_math.py`，`lib/safe_math` 另起 `tests/test_safe_math.py` 行 ⇒ 两名不再冲突（§11 第 3 行 done）。

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 白名单正反例 | DESIGN §4.3 白名单全量枚举已实现 | `pytest tests/test_verify_math.py -k whitelist` | 白名单内表达式判 `symbolic`；`floor` / `ceil` / `round` / `min` / `max` / `sum` 判 `parse-error` | ☑ | 命中 8 · 绿 |
| parse-error 点名 | fixture 含 1 条非法 token | `pytest tests/test_verify_math.py -k parse_error` | evidence 含 token 与 AST 节点类型 | ☑ | 命中 2 · 绿 |
| 注入对抗 | fixture 含可执行注入串 | `pytest tests/test_verify_math.py -k "injection or sympify"` | 注入代码不被执行；静态断言源码内无 `sympify` 调用 | ☑ | 命中 3 · 绿 |

### 2.7 verify_exec（`pipeline/stages/verify_exec.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 超时 reject | fixture 含死循环样本 | `pytest tests/test_verify_exec.py -k timeout` | 样本 reject `reason=timeout`，evidence 含判定参数；全流程不阻塞 | ☑ | 命中 2 · 绿 |
| 隔离 cwd 与最小 env | 每样本新建空临时目录 | `pytest tests/test_verify_exec.py -k "isolation or env_values"` | cwd 为新建空目录且跑完即删；env 只含 `PYTHONHASHSEED=0` + `PYTHONIOENCODING=utf-8`（值也断言），不继承代理变量 | ☑ | 命中 2 · 绿 |
| socket 守卫 | 守卫代码注入子进程最前面 | `pytest tests/test_verify_exec.py -k socket_guard` | 子进程内 `socket.create_connection` 必抛 `RuntimeError`；父进程不受影响 | ☑ | 命中 3 · 绿 |
| 已知绕过如实登记 | 绕过清单已写入交付说明 | `pytest tests/test_verify_exec.py -k bypass_doc` | 文档与 quality-report 均不声称「网络已隔离」，并列出四条绕过路径 | ☑ | 命中 1 · 绿 |

### 2.8 deliver（`pipeline/stages/deliver.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 六条交付前断言 | 六条断言已实现（I-1 / I-2 / I-3 / I-5 / I-6 / I-13） | `pytest tests/test_deliver.py -k preconditions` | 任一断言失败 ⇒ 退出码 1 且**不写交付物** | ☑ | 命中 4 · 绿 |
| manifest 13 键与 sha256 复算 | manifest schema 已定义 | `pytest tests/test_deliver.py -k manifest` | DESIGN §6.3 的 12 字段 + `projection` 共 13 键齐；由交付物重算的 sha256 与 manifest 一致 | ☑ | 命中 1 · 绿 |
| quality-report 9 指标口径 | 指标口径已定义 | `pytest tests/test_deliver.py -k quality_report` | `duplicate_rate` = 去重阶段删除数 / 去重阶段输入数；未做项写 `not-run` / `not-computable` / `not-computed`，不得写 0 | ☑ | 命中 2 · 绿 |
| 内部列断言 | `assert_no_internal_columns` 可用 | `pytest tests/test_deliver.py -k internal_cols` | 写盘前调用；交付数据不含 `__dj__*` | ☑ | 命中 1 · 绿 |
| evidence 上界与外溢 | 单条 evidence 序列化后测字节数 | `pytest tests/test_deliver.py -k evidence_oversize` + `pytest tests/test_dedup.py -k overflow` | 超 64 KiB 且未外溢 ⇒ 退出码 1 + `E_EVIDENCE_OVERSIZE`（deliver 只判上界）；外溢文件由 dedup 写（见 §2.4 第 3 行） | ☑ | 命中 2 · 绿 |

### 2.9 lib/dj（`pipeline/lib/dj.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| shims 幂等与断言 | `install_shims` / `assert_shims_installed` 已实现 | `pytest tests/test_dj.py -k shims` | 重复调用不报错；未装 shims 时 `assert_shims_installed` 抛 `RuntimeError` | ☑ | 命中 3 · 绿 |
| `explicit_num_proc` 取值域 | `os.cpu_count()` 可读 | `pytest tests/test_dj.py -k num_proc` | `1 <= n <= cpu_count` 通过；越界抛 `ValueError`；不传时也不落 DJ 默认 16 | ☑ | 命中 2 · 绿 |
| 内部列剔除与剥离 | 两个内部列函数已实现 | `pytest tests/test_dj.py -k internal` | 前缀 `__dj__` 列被识别；剥离后算子重算 stats | ☑ | 命中 1 · 绿 |
| shims 时序双判据 | `lib/dj.py` 顶层先调 `install_shims()` | `pytest tests/test_dj.py -k "shims_order or defensive_rescan"` | 静态：`install_shims()` 行号 < 首个 `import data_juicer` 行号；运行时：`"torch" not in sys.modules` 且 `"data_juicer.utils.unittest_utils" not in sys.modules`；预置该模块后 `install_shims()` 仍置空其 `free_models` | ☑ | 命中 2 · 绿 |
| 静态扫描门禁 | `pipeline/` 源码已落盘 | `pytest tests/test_dj.py -k static_scan` | `grep -rn "data_juicer" pipeline/stages/ pipeline/lib/recheck.py` 命中 = 0；`grep -rn "unittest_utils" pipeline/` 命中 = 0 | ☑ | 命中 1 · 绿 |

### 2.10 lib/recheck（`pipeline/lib/recheck.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 独立性静态断言 | `assert_recheck_independence()` 已实现 | `pytest tests/test_recheck.py -k independence` | 源码内无 `data_juicer` / `datasets` / `pipeline.lib.dj` 任何符号；归一化函数全部自写 | ☑ | 命中 2 · 绿 |
| 归一化口径对齐 | DJ 归一化口径已从源码读出 | `pytest tests/test_recheck.py -k normalize` | NFKC + lowercase + 空白折叠 + `strip()` + char tokenization + `ngram_size=13` 五项逐条断言 | ☑ | 命中 2 · 绿 |
| n-gram 集合交叉验证 | fixture 上可取两套索引 | `pytest tests/test_recheck.py -k ngram_cross` | 两个 13-gram 集合相等；不等 ⇒ 退出码 1 + `E_RECHECK_NGRAM_MISMATCH` | ☑ | 命中 2 · 绿 |

### 2.11 lib/safe_math（`pipeline/lib/safe_math.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| `safe_parse` 边界 | 白名单与字面量规则已实现 | `pytest tests/test_safe_math.py -k parse` | 名称正则 + 白名单通过；复数 / 字符串 / 字节 / bool 一律拒绝 | ☑ | 命中 4 · 绿 |
| `is_equivalent` 四路 | 数值兜底容差 `numeric_tol=1e-9` | `pytest tests/test_safe_math.py -k equivalent` | 返回 `(bool, path)`，`path` 取值落在四条判定路径之内 | ☑ | 命中 2 · 绿 |
| 白名单扩充流程 | reject-log 中 `reason=parse-error` 的 token 可聚合 | `pytest tests/test_safe_math.py -k expand_flow` | 同一 token ≥2 次且属数学函数 ⇒ 必须同时改 DESIGN §4.3；计数 <2 不扩充 | ☑ | 命中 1 · 绿 |

### 2.12 pipeline/cli（`pipeline/cli.py`）

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 入口守卫与阶段顺序 | `STAGE_ORDER` 为模块常量 | `pytest tests/test_cli.py -k entry` | 入口在 `if __name__ == "__main__":` 守卫内；阶段派发读模块常量（改 `models.STAGE_ORDER` 后调用顺序随之改变）。★「改 `STAGE_ORDER` 须重跑归因断言与用例 C」是流程约定、不可机检 ⇒ 移入 §11 | ☑ | 命中 1 · 绿 |
| 参数与退出码 | argparse 已实现 | `pytest tests/test_cli.py -k "exit_ or import_failure"` | 退出码 0 / 1 / 2 / 3 语义与 DESIGN §7 一致；失败时 stderr 含 `error_code=<值>` | ☑ | 命中 8 · 绿 |
| `--only <stage>` 剥离路径 | `lib.dj.strip_internal_columns` 可用 | `pytest tests/test_cli.py -k only_stage` | cli 在构造该阶段**之前**剥离 `__dj__*`；阶段内部不剥离；交付前再断言一次 | ☑ | 命中 2 · 绿 |

### 2.13 集成用例 A-F（`tests/test_integration.py`）

> **节级 DoR**：IMPLEMENTATION §8.2 六条用例的 fixture 已按 DESIGN §3.5「测试数据策略」构造（含故意违规样本与来源标注）。

| 验收项 | DoR（前置条件） | 测试方法 | DoD（通过条件） | 状态 | 证据 |
|--------|----------------|---------|----------------|------|------|
| 用例 A 三重命中 | fixture 含「短 + 精确重复 + 污染」的同一条样本 | `pytest tests/test_integration.py -k case_a` | 归因阶段 = `clean`；该 id 在 reject-log 只出现一次 | ☑ | 命中 1 · 绿 |
| 用例 B 重复 + 污染 | fixture 按设计顺序构造两条 | `pytest tests/test_integration.py -k case_b` | `dedup` 先命中；被吸收的污染样本不出现在 `decontam` reject；stage 计数 ≠ 输入集污染数 | ☑ | 命中 1 · 绿 |
| 用例 C 换 `STAGE_ORDER` | 探针顺序常量可用 | `pytest tests/test_integration.py -k case_c` | dropped 仍不相交；交付集相同；污染计数变化方向与 DESIGN §2.4 读数一致 | ☑ | 命中 1 · 绿 |
| 用例 D 大簇 | fixture 含 ≥24 成员簇与 >32 成员簇 | `pytest tests/test_integration.py -k case_d` | dropped 全覆盖；>32 走外溢；单条 evidence ≤ 64 KiB | ☑ | 命中 1 · 绿 |
| 用例 E 契约失败行 | normalize 剔除若干行后构造契约失败行 | `pytest tests/test_integration.py -k case_e` | reject 的 `id` 是原始 id；索引越界 → 退出码 2 | ☑ | 命中 2 · 绿 |
| 用例 F 人为漏记 | 注入一条漏记的 dropped | `pytest tests/test_integration.py -k case_f` | 覆盖率断言失败 ⇒ 退出码 1 ⇒ 不写交付物 | ☑ | 命中 2 · 绿 |

## 3. 接口验收

> **节级 DoR**：DESIGN §4.1-§4.5 条文存在，且 IMPLEMENTATION §4.1-§4.5 签名已落盘。

### 3.1 阶段统一签名 `run_stage`

| 验收项 | DoR（前置条件） | 通过条件（DoD） | 状态 |
|--------|----------------|----------------|------|
| 签名与 DESIGN §4.1 一致 | DESIGN §4.1 条文存在 | 类型、参数名、返回类型完全一致 | ☑ |
| 正常输入返回正确结果 | 8 个阶段模块均实现统一签名（`STAGE_ORDER` 八项） | 返回 `(保留行, 拒绝条目)`；保留行保持输入顺序；不原地改输入行 | ☑ |
| 边界输入处理正确 | 空行列表可构造 | 空输入返回 `([], [])`，不抛异常 | ☑ |
| 异常输入抛出正确异常 | 阶段异常路径可构造 | 阶段异常由 cli 转退出码 2，不静默吞 | ☑ |

### 3.2 `lib/dj.py`

| 验收项 | DoR（前置条件） | 通过条件（DoD） | 状态 |
|--------|----------------|----------------|------|
| 签名与 DESIGN §4.2 一致 | DESIGN §4.2 条文存在 | 九个签名逐条一致；`project_text` / `strip_internal_columns` 为实施新增（DESIGN 未定义） | ☑ |
| 正常输入返回正确结果 | rows ↔ Dataset 互转可用 | `to_dataset` / `from_dataset` 往返一致 | ☑ |
| 边界输入处理正确 | 空 rows / 空 Dataset 可构造 | 空集合往返不报错 | ☑ |
| 异常输入抛出正确异常 | 依赖缺失可构造 | `install_shims` 抛 `DependencyMissingError`（退出码 2 + `E_DEP_MISSING`，不再抛裸 `ImportError`）；未装 shims 时 `assert_shims_installed` 抛 `RuntimeError` | ☑ |

### 3.3 `lib/safe_math.py`

| 验收项 | DoR（前置条件） | 通过条件（DoD） | 状态 |
|--------|----------------|----------------|------|
| 签名与 DESIGN §4.3 一致 | DESIGN §4.3 条文存在 | `safe_parse` / `is_equivalent` 两个签名逐条一致 | ☑ |
| 正常输入返回正确结果 | 白名单表达式可构造 | 等价表达式返回 `(True, "symbolic")` | ☑ |
| 边界输入处理正确 | 极小 / 极大数值可构造 | 数值兜底在 `numeric_tol=1e-9` 内判等价 | ☑ |
| 异常输入抛出正确异常 | 非法 token 可构造 | 返回 `(False, "parse-error")`；不抛未捕获异常、不执行注入 | ☑ |

### 3.4 `pipeline/cli.py`

| 验收项 | DoR（前置条件） | 通过条件（DoD） | 状态 |
|--------|----------------|----------------|------|
| 签名与 DESIGN §4.4 一致 | DESIGN §4.4 条文存在 | `main(argv=None) -> int` 一致 | ☑ |
| 正常输入返回正确结果 | fixture + bench 齐备 | 退出码 0 并写出三件交付物 | ☑ |
| 边界输入处理正确 | `--only <stage>` 可用 | 单阶段复跑产出一致（剥离路径生效） | ☑ |
| 异常输入抛出正确异常 | 缺 `--input` / `--bench` | argparse 报错，退出码 3 + `E_USAGE` | ☑ |

### 3.5 `lib/recheck.py`

| 验收项 | DoR（前置条件） | 通过条件（DoD） | 状态 |
|--------|----------------|----------------|------|
| 签名与 DESIGN §4.5 一致 | DESIGN §4.5 条文存在 | `contamination_hits` / `assert_recheck_independence` 两个签名逐条一致 | ☑ |
| 正常输入返回正确结果 | 交付集 + bench 可构造 | 返回命中 id 列表（无命中时为空列表） | ☑ |
| 边界输入处理正确 | 空交付集 / 空 bench 可构造 | 空集合返回 `[]`，不抛异常 | ☑ |
| 异常输入抛出正确异常 | bench 路径不存在 | 抛出明确异常，不静默返回 0 命中 | ☑ |

## 4. 不变式验收

> **节级 DoR**：DESIGN §8 的 I-1~I-14 条文存在，且 IMPLEMENTATION §7 已给出实施位置与验证方式。

| 不变式（来自 DESIGN §8） | 验证方法（来自 IMPLEMENTATION §7） | 状态 |
|---------------------------|----------------------------------|------|
| I-1 归因全覆盖 | 交付前断言 + 用例 F（人为漏记 ⇒ 退出码 1 且无交付物） | ☑ |
| I-2 单点归因 | 交付前断言 + 用例 A | ☑ |
| I-3 归因先于剔除 | `stages/dedup.py` 落盘顺序 + `lib/dj.py::assert_no_internal_columns` 交付前断言 | ☑ |
| I-4 证据非空 | `models.py` 的 `RejectEntry` 构造期校验 | ☑ |
| I-5 契约 100% | `stages/deliver.py::_assert_schema` 重跑 contract 校验，交付集有任一违规即 `E_SCHEMA_RECHECK`；`quality-report.schema_pass_rate` 是断言通过后的常量 1.0，**不是**独立复算 | ☑ |
| I-6 去污染红线 + 复核独立 | `assert_recheck_independence()`（禁 import · 归一化自写）+ n-gram 集合交叉验证 + 命中数断言 | ☑ |
| I-7 数学安全 | 静态断言无 `sympify` 调用 + 对抗性 fixture | ☑ |
| I-8 执行约束 | 参数断言（timeout=10 s · 独立空 cwd · 最小 env）+ socket 守卫单测 + 已知绕过清单 | ☑ |
| I-9 依赖确定性 | 入口守卫 + `explicit_num_proc` 取值域 + site-packages 快照差 | ☑ |
| I-10 manifest 可复算 | 由交付物重算 sha256 对账 | ☑ |
| I-11 未做项显式标注 | 字段值断言（不得为 0） | ☑ |
| I-12 假设带 ID | 本批缺口表 + DESIGN §11 + `degradation_gate` 扫描 | ☑ |
| I-13 证据上界 | 字节数断言 + 用例 D | ☑ |
| I-14 口径纪律 | 用例 B（断言 stage 计数 ≠ 输入集污染数） | ☑ |

## 5. 错误处理验收

> **节级 DoR**：IMPLEMENTATION §6 的十五行错误处理表已落盘（含 `error_code` 列），且 DESIGN §7 的退出码语义未被改动。

| 错误场景（来自 IMPLEMENTATION §6） | 触发方式 | 预期行为 | 状态 |
|-----------------------------------|---------|---------|------|
| 交付成功 | 全流程跑通 | 退出码 0 + 三件交付物 + 计数摘要 | ☑ |
| 覆盖率断言失败（dropped ⊄ 已归因） | 人为漏记一条 dropped（用例 F） | 退出码 1 + `E_ATTR_COVERAGE`，不写交付物 | ☑ |
| 同一 id 出现在两个阶段 reject | 构造跨阶段重复归因 | 退出码 1 + `E_ATTR_DUP_ID` | ☑ |
| 交付集 schema 复算 < 1.0 | 人为让交付集含违规行 | 退出码 1 + `E_SCHEMA_RECHECK` | ☑ |
| 交付集独立复核命中 > 0 | 让交付集含 bench 13-gram | 退出码 1 + `E_CONTAM_LEAK` | ☑ |
| recheck 与 DJ 的 13-gram 集合不一致 | 人为改动 recheck 归一化 | 退出码 1 + `E_RECHECK_NGRAM_MISMATCH` | ☑ |
| 单条 evidence 超 64 KiB 且未外溢 | 构造超大 evidence | 退出码 1 + `E_EVIDENCE_OVERSIZE` | ☑ |
| 去污染 canary 自检失败 | 全短 bench（无 ≥13 字符文本） | 退出码 1 + `E_DECONTAM_INDEX_EMPTY`，不写交付物 | ☑ |
| 依赖缺失 / 触发自动安装 | 移除 shims 后构造 op | 退出码 2 + `E_DEP_MISSING` | ☑ |
| 归因断言超时 | `--attribution-timeout` 置极小值 | 退出码 2 + `E_ATTR_TIMEOUT`，不写交付物。★ OOM 分支**无机制**（Windows 无 `resource`，只有阶段边界 wall 检查）⇒ 本行不判 OOM，见 §11 | ☑ |
| 契约 `failure_cases.index` 越界 | 人为越界 index | 退出码 2 + `E_CONTRACT_INDEX` | ☑ |
| 用法错误 | 缺 `--input` / `--bench` | 退出码 3 + `E_USAGE` | ☑ |
| exec 超时 / 子进程异常 | 死循环样本 | 退出码 0，样本 reject `reason=timeout` / `exec_error` | ☑ |
| math_eq 解析失败 | 非法 token 样本 | 退出码 0，样本 reject `reason=parse-error`，evidence 点名 token | ☑ |
| MinHash 簇 > 32 成员 | >32 成员簇 fixture | 退出码 0，写外溢文件，`cluster` 只存代表 + `overflow_ref` | ☑ |

## 6. 性能验收

> **节级 DoR**：本批无性能基准来源 ⇒ **不设阈值**（IMPLEMENTATION §8.1 已因无依据删除覆盖率目标）；验收项 = 实测值被记录且口径写清，不判「达标」。

| 性能指标 | 目标 | 实测 | 状态 |
|---------|------|------|------|
| 端到端 wall time（fixture 规模） | 记录实测值与 fixture 规模，不设阈值 | `raw.jsonl`（9 行 / 4338 B）全流程 8 阶段 wall=37.988 s · delivered=2 · rejects=7；`verifier_samples.jsonl`（6 行 / 2986 B，含 exec 死循环样本）wall=47.243 s · delivered=4 · rejects=2（口径 = 进程内 `cli.main`，不含解释器启动与 import；读数 `tools/probes/p014_perf.readings.txt` §B） | ☑ |
| MinHash `dup_pairs` 物化上界 | 记录 fixture 实测值与 `max_cluster_size`；真实规模不在本批判据面 | 26 行 fixture（2 簇）：`show_num=len(dataset)` 物化 24 行 · `dup_pairs` JSON 2387 B · dropped 22 · 漏记 0；对照 `show_num=1` → 物化 2 行 / 193 B / 漏记 21 条（读数 `p014_impl_checks.readings.txt` §E）；65 行 fixture `--only dedup`：`evidence.cluster_size` 最大值=40（>32 ⇒ 外溢，外溢文件 40 成员 / 580 B）· 单条 reject 序列化最大 330 B（读数 `p014_perf.readings.txt` §C） | ☑ |
| `verify_exec` 单样本 wall timeout | 10 s 生效，超时样本被 reject 且不阻塞全流程 | `verify_exec.EXEC_TIMEOUT_S`=10（模块常量读数）· `verifier_samples.jsonl` 的 `v3`（死循环）被 reject `reason=timeout` 且全流程不阻塞（同批 wall=47.243 s）· 单测 `test_timeout_rejects_without_blocking` / `test_timeout_does_not_block_following_rows` 绿 | ☑ |
| 归因断言超时 | `--attribution-timeout` 默认 300 s，超时 ⇒ 退出码 2 + `E_ATTR_TIMEOUT` | `--attribution-timeout` 默认=300（argparse 读数）· 超时路径以极小值实测 ⇒ 退出码 2 + `E_ATTR_TIMEOUT`（`tests/test_cli.py::test_exit_two_attribution_timeout` 绿）· 机制 = 阶段边界粗粒度 wall 检查（Windows 无信号中断） | ☑ |

## 7. 兼容性验收

> **节级 DoR**：IMPLEMENTATION §5.1-§5.3 的兼容性声明已落盘，且 §2.2 的依赖版本读数已贴。

| 环境 | 版本 | 状态 | 说明 |
|------|------|------|------|
| Python | 3.12.10 | ☑ | 本批 venv（`D:\SFT-env\data-layer`，实测环境） |
| Python | 3.12.x | ☑ | 声明支持；下限由 numpy 2.5.5 的 `Requires-Python >=3.12` 决定（两次 E1 读数，见 IMPLEMENTATION §2.2 ★ 原始读数） |
| Python | 3.11 | ☑ | 确认未声称可用：IMPLEMENTATION §5.1 写「❌ 不可声明」、3.11 预案「不预写可行」、`U-18` 登记；manifest 13 键不含 Python 版本字段 |
| OS | Windows | ☑ | 本批实测环境 |
| OS | Linux | ☑ | 确认未声称已验：`grep -n "Linux" spec/data-layer/*.md` 仅命中本表两行，四文档正文无「Linux 已验」表述 |

## 8. ADD 审计（Step 10）

### 8.1 Spec 质量门（Phase 0）

| 维度 | 得分（0-1） | 状态 | 说明 |
|------|-----------|------|------|
| 可测试约束 | 0.9 | ☑ | 147 项验收项全部有可执行命令或机械判据；3 项不可判 / 不可机检子句已移入 §11（§2.1 首尾空白 · §5 OOM · §2.12 流程约定） |
| 模块映射 | 1.0 | ☑ | 13 模块 ↔ 13 测试文件 ↔ IMPLEMENTATION §8.1 的 13 行逐行可回指（Step 8 探针 F 段 13/13，差集 0） |
| 接口契约 | 0.9 | ☑ | 签名三元组机械核验不一致项 0（`p014_signature_check.readings.txt`）；扣分 = `U-21` 剩余缺口（`make_op` 唯一入口无机械判据） |
| 修正项 | 0.9 | ☑ | §8.2 的 19 条发现全部处置 + RULE-5 异构轮判定；扣分 = DIS-103 工具侧未改（blocked） |
| 跨模块契约 | 0.9 | ☑ | §8.3 枚举 4 组跨文件交互，发现 0 项未覆盖 + 集成用例 A-F；扣分 = 真实数据分布未验（`U-10`） |
| **总分** | 4.6 / 5 | — | **档位**: 不判 —— A/B/C 阈值在本仓模板与权威源均未定义（grep 读数），登记 §11 |

### 8.2 ADD 审计发现

> 本表无状态列 ⇒ **不计入 §10.1**；发现逐条映射到 §11 后续行动。Step 10 填写，本文件创建时留空。

| 严重性 | 发现 | 证据 | 修复建议 |
|--------|------|------|---------|
| P1 | `E_DEP_MISSING` 生产路径零 raise：`lib/dj` 抛裸 `ImportError`，被 cli 兜底成 `UNCLASSIFIED`（审计判 §5 第 9 行不成立） | `pipeline/lib/dj.py` · `pipeline/cli.py` 读码；DoD 覆盖审计 agent 报告 | 已修：dj 新增 `_import()` 统一映射 `DependencyMissingError`；cli 顶层导入失败延后到 `main()` 映射；补 `tests/test_dj.py::test_dependency_missing_maps_to_pipeline_error` 与 `tests/test_cli.py::test_import_failure_maps_to_dependency_missing` |
| P1 | golden vector 12 条 self-authored 负例共用类别锚 `pipeline/lib/safe_math.py:53`，「锚点行内含 token」判据全失配 | `tools/probes/p014_golden_anchors.py` 首跑 FAIL（10 条行内无 token） | 已修：备份后逐条重锚到断言该拒绝的本仓测试行；复跑 62/62 PASS |
| P2 | CHECKLIST §2 六个选择器失配：两个命中 0（`evidence_size` / `exit_codes`），四个命中**另一条**测试（`order` / `minhash_cluster` / `shims_order` / `injection`） | `tools/probes/p014_checklist_selectors.py` 读数 | 已修：选择器改为 `attribution_before_strip` / `"minhash_cluster or show_num"` / `"shims_order or defensive_rescan"` / `"injection or sympify"` 等；探针同步扩为「多命令 + 引号布尔选择器」 |
| P2 | IMPLEMENTATION §3.1 把统一签名写成 `def run(...)`，实现与 DESIGN §4.1 均为 `run_stage` | `tools/probes/p014_signature_check.py`（不一致项 1 → 0） | 已修：§3.1 改为 `run_stage` |
| P2 | §2.5 第 2 行 DoD 语义写反：实现是「阶段不剥离陈旧 stats ⇒ 陈旧 `contamination_ratio` 静默放行」 | `pipeline/stages/decontam.py` · `tests/test_decontam.py::test_threshold_stats_key_reuse` | 已修：DoD 改为如实描述，剥离责任归 cli `--only` 路径 |
| P2 | IMPLEMENTATION §3.4 / §13 `U-19` 声称 quality-report 记 `max_cluster_size`，实现无该字段（DESIGN §6.4 钉死 9 指标） | `pipeline/stages/deliver.py::_quality` 读码 | 已修：改为「reject-log `evidence.cluster_size` 取最大值」，CHECKLIST §6 第 2 行同步 |
| P2 | 「五条交付前断言」实为六条（deliver 六个 `_assert_*`：I-1 / I-2 / I-3 / I-5 / I-6 / I-13） | `pipeline/stages/deliver.py` 读码 | 已修：IMPLEMENTATION §3.8 / §8.1 / §10 步骤 7 与 CHECKLIST §2.8 统一为六条 |
| P2 | manifest「12 字段」实写 13 键（多 `projection`） | `pipeline/stages/deliver.py::_manifest` 读码 | 已修：CHECKLIST §2.8 与 deliver 模块 docstring 改 13 键 |
| P2 | §4 I-5「复算 `schema_pass_rate == 1.0`」名不副实：真实机制是重跑 contract、有违规即 `E_SCHEMA_RECHECK`，`schema_pass_rate` 是硬编码常量 | `pipeline/stages/deliver.py::_assert_schema` · `_quality` | 已修：I-5 验证方法改为如实描述 |
| P2 | RESEARCH §3.1 第 10 行「依据」章节号错：§5.4 只给 `dataset-manifest.json` 必填字段，三件交付物出自 §6.2 步骤 10 | `docs/roadmap/SFT_PIPELINE_ROADMAP.md` §5.4 / §6.2 读码 | 已修：RESEARCH v1.3 改为「§6.2 步骤 10 + §5.4」 |
| P2 | 第二轮审查（review2）发现 6 的代码引文为虚构（真源 L385-386 为 `if len(dup_pairs) >= show_num:` 与 `break`），adjudication2 未标记 | `docs/reviews/p014-implementation.review2.md` · `p014-implementation.adjudication2.md` | 不改历史；登记为 M7 形态 II 样本，并在收口第三轮提示词加「代码引文须逐字回贴」约束 |
| P3 | §2.1「首尾空白被剥离」不可判（`json.loads` 容忍空白，仅 BOM 剥离可观测） | `tests/test_normalize.py::test_bom_and_outer_whitespace_stripped_internal_kept` | 已修：DoD 收窄为「BOM + 内部空白不折叠」；不可判部分登记 §11 |
| P3 | §5 第 10 行 OOM 分支无机制（Windows 无 `resource`，只有阶段边界 wall 检查） | `pipeline/cli.py::_check_timeout` | 已修：行文本去掉 OOM；登记 §11 |
| P3 | §2.12 第 1 行 DoD 含不可机检子句「改 `STAGE_ORDER` 须重跑归因断言与用例 C」 | 人工判读 | 已修：机检部分留在 DoD，流程约定移入 §11 |
| P3 | §2.6 节首注已过期（§11 第 3 行已 done） | §11 读数 | 已修：改为「已消（Step 8）」 |
| P3 | §2.8 第 5 行 DoD 混入 dedup 产物（外溢文件由 dedup 写，deliver 只判上界） | `pipeline/stages/dedup.py::_write_overflow` · `deliver.py::_assert_evidence_bound` | 已修：测试方法加 dedup 命令，DoD 拆分 |
| P3 | §3.1 DoR 写「13 个模块均实现统一签名」，实际是 8 个阶段模块 | `pipeline/models.py::STAGE_ORDER` | 已修 |
| P3 | §3.2 DoD 写「`install_shims` 抛 `ImportError`」，与修复后的 `DependencyMissingError` 不符 | `pipeline/lib/dj.py::_import` | 已修 |
| P3 | 九处测试断言缺口：stdout 计数摘要 · 白名单 symbolic 路径 · exec env 值与空 cwd · 精确去重不读 `dup_pairs` · contract ids 长度失配 · `--only` 后内部列断言 · decontam canary 不写交付物 · 集成用例 A 落盘 reject-log · 超时不阻塞后续行 | DoD 覆盖审计 agent「部分成立」清单 | 已修：补 9 条测试 + 9 处断言增强（读数见 `tools/probes/p014_step9_redgreen.readings.txt`） |
| P3 | §8.1 档位 A/B/C 无判据：本仓 `spec/templates/CHECKLIST_TEMPLATE.md` 与权威源均未给阈值，「总分 /5」可算但档位不可判 | `grep -rn "档位" spec/ docs/` 仅命中两处表头，无阈值定义 | 不判档位（写「不判」并登记 §11）；后续批次补阈值定义或删档位列 |

### 8.3 ADD Iron Law 检查

> 权威源「测试通过 ≠ 设计落地」的四类盲区，逐类核对。

| 盲区类别 | 检查方法 | 发现 | 状态 |
|---------|---------|------|------|
| 断言恒真式 | 逐条核对测试断言非恒真（可举反例使断言变红） | 机械扫描 `tests/` 全部 `assert`（`assert True` / `assert 1` / `assert not False` / 自比较形态）命中 **0 条**；DoD 覆盖审计另判 9 处断言缺口（§8.2 末行），已全部补断言并跑绿 | ☑ |
| 单文件检查盲区 | 跨文件契约逐条核对（单文件测试无法覆盖的交互） | 枚举 4 组跨文件交互逐组核对，发现 **0 项**未覆盖：① cli `--only` 剥离 ↔ 阶段不剥离 ② deliver `_assert_schema` 重跑 contract ③ decontam 的 DJ 索引 ↔ `lib/recheck` 后缀数组（n-gram 集合交叉验证）④ 八阶段串联归因（集成用例 A-F） | ☑ |
| 设计文档独有约束无测试 | DESIGN §8 条文 ↔ 测试映射表逐条核对 | 发现 **1 项**：DESIGN §6.3 的 12 字段与 §6.4 的 9 指标原先只被超集断言（`set(manifest) >= {...}`）与逐字段取值断言覆盖 ⇒ 字段增删不会被测试发现；已改为精确键集断言（`set(manifest) == {13 键}` · `set(quality) == {9 指标 + notes + exec_guard}`），IMPLEMENTATION §3.8 同步登记两个实现附加键 | ☑ |
| 修正阻断性项无测试 | 阻断性修正项逐条核对 | 阻断性修正项 3 条逐条核对，发现 **0 项**无判据：① `E_DEP_MISSING` 映射 → `tests/test_dj.py` 与 `tests/test_cli.py` 两条测试 ② golden vector 锚点 → `tools/probes/p014_golden_anchors.py`（62/62）③ CHECKLIST §2 选择器 → `tools/probes/p014_checklist_selectors.py` | ☑ |

## 9. 文档完整性

> 本表每行两列各计 1 项，归入 §10.1 的「文档一致性」类。
> ★ **ADR 行 = 不适用（N/A）**：仓内 `adr/` 仅 ADR-0001（规范载体）与 ADR-0002（降级门禁），对 `data-layer` 提及 0 处（§1.3 已判）⇒ 两格按「无相关 ADR 需核」计通过。**开发日志行** = `docs/dev-log/DEV-LOG-005-p014-data-layer.md`。

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md | ☑ | ☑ |
| DESIGN.md | ☑ | ☑ |
| IMPLEMENTATION.md | ☑ | ☑ |
| CHECKLIST.md（本文件） | ☑ | ☑ |
| ADR（如有） | ☑ | ☑ |
| 开发日志 | ☑ | ☑ |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 30 | 30 | 0 | 0 |
| 功能 | 50 | 50 | 0 | 0 |
| 接口 | 20 | 20 | 0 | 0 |
| 不变式 | 14 | 14 | 0 | 0 |
| 错误处理 | 15 | 15 | 0 | 0 |
| 性能 | 4 | 4 | 0 | 0 |
| 兼容性 | 5 | 5 | 0 | 0 |
| ADD 审计 | 9 | 9 | 0 | 0 |
| **总计** | 147 | 147 | 0 | 0 |

> **统计口径（RULE-2）**：上表来自本文件**逐项核对**（每一项均有独立标记），非事后汇总推算；不得由 pytest 通过总数反推分项。
>
> **机械计数规则**：① 计数对象 = 本文件中**三个状态字形的每一次出现** —— U+2610 待办 / U+2611 通过 / U+2717 失败（每个状态单元格计 1 项；散文不写任何状态字形，见页首「计数声明」）；② §10.2 的三个 `- [ ]` 是互斥裁决选项，用 `- [ ]` 而非状态字形，**不计入**；③ §8.2 发现表无状态列，**不计入**；④ §9 每行两列各计 1 项；⑤ 类别归属 —— §1 + §9 → 文档一致性；§2 → 功能；§3 → 接口；§4 → 不变式；§5 → 错误处理；§6 → 性能；§7 → 兼容性；§8.1 + §8.3 → ADD 审计。
>
> **核验命令**：`python tools/probes/p014_checklist_counts.py`（按章节切分重数三个状态字形，与 §10.1 逐类比对，并核对 §head · §8.2 · §10 · §11 必须为 0；不一致即 exit 1）。该探针已入 `tools/probes/`（**不在** gitignore 的 `tmp/`），收口后仍可重放。

### 10.2 验收决定

- [ ] **验收通过**：所有 P1 项通过，无阻塞性问题
- [x] **有条件通过**：147 项验收项全部通过（0 失败 / 0 待办），放行条件三条 —— ① `verify-anchor` 对 session seq3 的三条 `.readings.txt` 锚点仍判 HARD（DIS-103 open；本批不改 vendored runner、不改写 session 历史，该命令也不在 pre-commit 五道门禁内），不得声称锚点全绿；② §11 的 pending / blocked 行动（`U-17` · `U-20` · `U-21` · DIS-103 · 三站离线重测 · §8.1 档位判据）须在后续批次处置；③ 收口提交后须把 sha 追加到 `tools/probes/p014_step9_redgreen.readings.txt` 末块并单独提交。
- [ ] **验收失败**：<原因>

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | | |
| 审查者 | | |

## 11. 后续行动

> 本表无状态列 ⇒ 不计入 §10.1。状态词表沿用 `pending / in-progress / blocked / done`。

| 行动 | 责任人 | 期限 | 状态 |
|------|--------|------|------|
| Step 8 独立 pass（文档一致性 Review，RULE-1 时序 + 机械读数） | | Step 8 | done（2026-12-11 执行；**自查·单视角**（RULE-4）；RULE-5 异构独立 pass 未执行，仍在 Step 10） |
| DESIGN v1.2 回补：§7 增补去污染 canary 行与 `error_code` 列 · §8 I-6 / I-8 措辞对齐 · 冻结或改写投影规则 | | Step 8 | done（DESIGN v1.2 已回写：§7 15 行含 `error_code` 列 + `E_DECONTAM_INDEX_EMPTY` / `E_RECHECK_NGRAM_MISMATCH` 两行；§8 I-6 补三条、I-8 改「约定级守卫 + 已知绕过清单」；§4.2 投影冻结为 `role-content-newline-v1`） |
| 判定 IMPLEMENTATION §8.1 与 §10 对 verify_math 测试文件名的不一致（`test_safe_math.py` vs `test_verify_math.py`），回改其一 | | Step 8 | done（IMPLEMENTATION v1.3：§8.1 verify_math 行改 `tests/test_verify_math.py`；`lib/safe_math` 另起 `tests/test_safe_math.py` 行，两名不再冲突） |
| Step 9 TDD 实现（先红后绿，§8.4 五列记录表逐行回填） |  | Step 9 | done（13 个测试文件先红后绿，§8.4 五列记录表 13 行已回填；Step 10 另补 11 条测试 / 断言块） |
| IMPLEMENTATION §8.1 追加「实际断言数」与「红→绿日志路径」两列 |  | Step 9 | done（v1.4 已追加两列，13 行计数由 `p014_assert_counts.py` 机械重数） |
| sympy golden vector 筛选（≥20 正例 + ≥10 负例，记录 `文件:行号` 锚点） |  | Step 9 | done（62 条锚点核验 62/62 PASS，读数 `p014_golden_anchors.readings.txt`） |
| `tools/probes/` 八支探针与四份读数文件随收口提交（Step 8 新增 ⑦ `p014_checklist_counts.py` · ⑧ `p014_table_columns.py`，原 `tmp/` 版本已作废） |  | Step 10 | in-progress（实际 17 支探针 + 10 份读数，随收口提交一并入库） |
| 登记 DIS-103（`verify-anchor` 的锚点扩展名白名单只含 md / py / jsonl ⇒ 指向 `.readings.txt` 的锚点判 HARD）+ 处置 session seq3 的三条 `.readings.txt` 锚点（改指 `.py#L` 或改读数文件扩展名），使 `verify-anchor` 达 exit 0 |  | Step 10 | blocked（本批不改 vendored runner 白名单、不改写 session 历史；seq3 三条 `.readings.txt` 锚点仍判 HARD，`verify-anchor` exit 1 保持如实登记） |
| Step 10 ADD 审计 + 取证矩阵 + 开发日志 + PROGRESS 收口 |  | Step 10 | done（§8.1 得分 · §8.2 发现 · §8.3 四类盲区 · §10 结论已填） |
| 收口第三轮 RULE-5 独立 pass（IMPLEMENTATION §9.8 计划项） |  | Step 10 | done（`--mode implement` + 「代码引文须逐字回贴」附加约束，判定见 `docs/reviews/p014-implementation.adjudication3.md`） |
| 更新 PROGRESS.md |  | Step 10 | done（P-014 行 status 与版本引用已同步） |
| 记录开发日志 |  | Step 10 | done（`docs/dev-log/DEV-LOG-005-p014-data-layer.md`） |
| §2.1 第 4 行「首尾空白被剥离」不可判（`json.loads` 容忍空白，仅 BOM 剥离可观测） | — | 下一批 | pending |
| §5 第 10 行 OOM 分支无机制（Windows 无 `resource`，只有阶段边界 wall 检查） | — | 下一批 | pending |
| 改 `models.STAGE_ORDER` 后须重跑归因断言与集成用例 C（流程约定，不可机检） | — | 每次改 `STAGE_ORDER` | pending |
| `U-21` 剩余缺口：「`make_op` 是唯一 op 构造入口」仍无机械判据（现门禁只禁 `data_juicer` 出现在 `pipeline/stages/` 与 `lib/recheck.py`） | — | 下一批 | pending |
| `U-17` copyleft 候选（强 5 / 弱 5）的 import 闭包未实测 | — | 下一批 | pending |
| `U-20` recheck 候选库（datasketch / text-dedup / 后缀数组库）未安装未实测 | — | 下一批 | pending |
| §8.1 档位 A/B/C 无判据（阈值在本仓模板与权威源均未定义） | — | 下一批 | pending |
| `AGENTS.md` 指针漂移 G-2（写 v1.7.2，实读 v1.8.1）——不在本批范围 | — | 下一批 | pending |
| 三站离线重测（`D:\RPC` 集群，取证时点 2026-11-11） | — | 集群恢复后 | blocked |
