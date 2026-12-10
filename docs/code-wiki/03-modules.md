# 03 主要模块职责

## 1. 模块总表

| # | 模块 | 层 | 类型 | 一句话职责 | 退出码 |
|---|---|---|---|---|---|
| 1 | `scripts/dc_validator.py` | 门禁 | 只读 | 文档契约 DC1-DC5 + R7 计数对账 | 0/1/2 |
| 2 | `scripts/m7_stats.py` | 门禁 | 只读 + 受控写 | M7 账本表算术、跨表、hits 对账/重生成 | 0/1/2 |
| 3 | `scripts/repo_stats.py` | 门禁 | 只读 | 视图层声明 vs 机械重数 | 0/1/2 |
| 4 | `scripts/degradation_gate.py` | 门禁 | 只读 | 降级语境 → 结论语境的传播检查 | 0/1/2 |
| 5 | `scripts/step_enforce.py` | 门禁 | 只读 | 批次绑定、session 完整性、digest、evil merge | 0/1/2 |
| 6 | `scripts/console_gen.py` | 视图 | 生成 | 从真值源生成 `docs/CONSOLE.md` | 0/1/2 |
| 7 | `scripts/spec_map.py` | 共享库 | 纯函数 | feature ↔ P 映射唯一实现 | N/A |
| 8 | `scripts/spec_runner_adapter.py` | 执行器 | 编排壳 | 配 GATES 表、注入 sessions 目录、透传 runner | 透传 |
| 9 | `scripts/sft_decision.py` | 执行器 | 写入 | 补 runner CLI 的 decision 写入缺口 | 0/2 |
| 10 | `scripts/sft_review.py` | 审查 | 外部调用 | OpenRouter 异构基座对抗性审查 | 0/1 |
| 11 | `tools/spec_runner/spec_runner.py` | 执行器 | 读写 | 事件流 runner（gate/run/决策链/锚点/返工图） | 分命令 |
| 12 | `.pre-commit-config.yaml` | 门禁装配 | 配置 | 5 道 hook 的触发条件与 entry | N/A |

依赖方向：

```
sft_decision.py ──import──▶ spec_runner.py
step_enforce.py ──import──▶ spec_map.py
console_gen.py  ──import──▶ spec_map.py
spec_runner_adapter.py ──subprocess──▶ spec_runner.py
pre-commit hooks ──entry──▶ dc_validator / m7_stats / repo_stats /
                            degradation_gate / step_enforce
```

`spec_map.py` 是唯一被两个消费者 import 的共享库；这正是它被单列的原因（避免两处实现同错）。

---

## 2. `dc_validator.py` —— 文档契约校验器

**入口**：`python scripts/dc_validator.py [--check-all | --check-xxx | --selftest] [files...]`

**职责**：把文档契约变成机器可判的五组检查。

| 检查 | 契约 | 判据 | 违规级别 |
|---|---|---|---|
| M2 frontmatter | DC1 七字段 | `id/type/version/status/date/depends/upstream` 齐全；围栏结构可解析 | P1 |
| M2 vocabulary | DC2 词表 | `type` 在词表内；`status` 与该 type 匹配；`design` 且 id 含 `CHECKLIST` 段时走 CHECKLIST 副轴 | P1 |
| M3 namespace | DC4 id 唯一 | 全仓 `.md` 的 `id` 不得重复；重复方全部报告 | P1 |
| M4 counting ① | R7 断言统计 | §0 断言统计表声明的 A/B/H 条数 = 机械重数 | P1 |
| M4 counting ② | R7 验收统计 | CHECKLIST §10.1 八类行与总计的算术自洽 | P1 |
| M5 linkcheck | DC3 档 1 | 仓内相对链接可解析；排除围栏、引文行、`spec/templates/`、行内代码跨度 | P2 |
| M6 version-ref | DC5 | 头部声明行的 `vX.Y` = 目标文档 front-matter `version` | P2 |

**输入**：

- 无参数：`gather_md_files()` 全仓 `.md`（排除 `.git`、`__pycache__`、`.arc`）；
- 有参数：pre-commit 传入的 staged 文件列表；排除判定与遍历共用 `is_excluded()`。

**输出**：逐条 `CheckResult` 打印；汇总行。无文件写入。

**退出码**：`0` 全过 / `1` 有违规 / `2` 工具自身错误（异常、文件不可读等）。

**关键约束**：

- 只读、确定性、零新规则；
- namespace 与 version-ref 强制全仓扫描，不受 staged 子集限制；
- `spec/templates/` 的占位链接不判；
- 无 front-matter 的文件（README/CODE_WIKI/dev-log/本 wiki）显示 `[skip] 不在 DC 契约范围`。

**词表**（`TYPE_VOCAB`）：

| type | 允许 status |
|---|---|
| `adr` | proposed / accepted / superseded / deferred |
| `discovery` | open / resolved / toolized |
| `process-spec` | active / deprecated |
| `framework` | active / deprecated |
| `template` | draft / in-review / verified |
| `design` | draft / in-review / verified / superseded |
| `design` + id 含 `CHECKLIST` 段 | pending / accepting / accepted |

---

## 3. `m7_stats.py` —— M7 证据账本校验器

**入口**：`python scripts/m7_stats.py [--write] [--seed-pre-ledger N] [--selftest] [files...]`

**职责**：校验 `docs/M7_EVIDENCE_LOG.md` 的三块结构，并在 `--write` 时按机械重数重写 §5 hits 块。

**解析对象**：

| 区块 | 结构 | 校验 |
|---|---|---|
| §1 样本登记表 | 7 列：`#/日期/载体/审查配置/发现/形态II复发/来源` | 行数、日期形态、发现字段解析 |
| §2 形态 II 分桶 | 9 列：载体 + 7 字段 + 小计 | 各字段整数、小计 = 7 字段和、合计 = 各行和 |
| §5 hits 块 | JSON：samples / form2_by_field / form2_total / form2_pre_ledger / form2_from_samples / findings | 声明 = 机械重数；跨表 `total = pre_ledger + from_samples` |

**`--write` 的写守卫**：

1. 先跑完整校验；
2. 若账本失衡（表算术或跨表不一致）→ 拒绝写入，exit 1；
3. 若 §5 节存在但 hits 围栏缺失 → 拒绝，要求人工修复；
4. 若完全无 §5 节 → 需 `--seed-pre-ledger N` 才能 bootstrap；
5. 写成功后再复查一次，避免把写前失配带入结果。

**退出码**：`0` 通过 / `1` 违规或写拒绝 / `2` 工具错误。

**关键约束**：表头常量逐字符对应 M7 现行表头；改表必须先改 M7 + 设计文档，再改常量。

---

## 4. `repo_stats.py` —— 视图层机械枚举校验器

**入口**：`python scripts/repo_stats.py [--selftest] [files...]`

**职责**：把 `CODE_WIKI.md` §10 的 `stats` 块当作唯一声明源，对照七类机械重数与文本模式，检查视图层是否漂移。

**对账三段**：

| 段 | check_id | 内容 | 级别 |
|---|---|---|---|
| ① declared | `rs-decl` | `declared` 七键 vs 真值（spec 目录数、ADR 数、dev-log 数、scripts 数、模板数、hook 数、P 行数） | P1 |
| ② patterns | `rs-pattern` | 模式库逐载体扫描；living 载体命中值 ≠ 真值 → P2；facade 快照滞后 → P3 | P2/P3 |
| ③ lists | `rs-list` | §2.1 树中 `spec/` 子目录集 = 实际 LS；§9 索引链接集 = 实际；`doc_registry` 版本号 = front-matter | P2 |

**真值七通道**（`build_truth_set`）：

| 通道 | 真值 | 来源 |
|---|---|---|
| T1 | `fs.spec_feature_dirs` | `spec/` 下除 `templates` 外的目录数 |
| T2 | `fs.adr_files` / `dev_logs` / `scripts` / `templates` | 四个目录的文件计数 |
| T3 | `fs.hooks` | `.pre-commit-config.yaml` 的 `- id:` 行数 |
| T4 | `fs.progress_tasks` | `docs/PROGRESS.md` 中以 `P-` 开头的表格行数 |
| T5 | `hits.samples` / `form2_total` | 直读 M7 的 hits 块 |
| T6 | `dis.range_min` / `dis.range_max` | 扫描 discoveries 的 DIS 编号 |
| T7 | `derived.view_layer_total` / `pct` | M7 §2 分桶表中视图载体行的小计求和 |

**输出**：逐条结果 + 通过/失败汇总；`pattern_lib_version ≥ 2` 时额外打印「意图→证据→缺口」报告。**无写通道**。

**退出码**：`0` 通过（含仅 P3）/ `1` P1/P2 / `2` 工具错误。

**关键约束**：

- 与 `m7_stats` 的本质差异：它是**对账器**，不是重生成器；
- 所有模式来自 stats 块，代码里零模式常量；
- `in_scope()` 让 pre-commit 在 staged 文件与作用域无交集时 skip。

---

## 5. `degradation_gate.py` —— 降级传播门禁

**入口**：`python scripts/degradation_gate.py [--selftest] [files...]`

**职责**：检测「同一文档内，某标识符在降级语境被标未验证，却在结论语境被裸引用且不带降级标记」。

**判定流程**：

1. 扫描全文，找出「条目位」上的标识符（表格首列 / 粗体项），且该行含降级强词 → 登记 `degraded_ids`；
2. 进入「结论区」（标题含 结论/关键发现/对设计的输入/对实施的输入/关键约束/综合分析/landscape/定位）；
3. 在结论区逐行找**裸写**标识符（反引号内的不算）；
4. 若该标识符已登记，且当前行不带降级词 → 报 P2。

**降级词表**（强词，刻意收窄）：`未验`、`未取证`、`未实测`、`未确认`、`待二核`、`复核`、`待核`、`依赖假设`、`E5`、`无实测`、`禁止入判据`、`未回原文`。

**噪声排除**：批次号 `P-`、ADR `ADR-`、发现 `DIS-`、契约 `DC`、证据等级 `E1-E5`、闸门 `G0-G5`、修订项 `R1-R9`、设计决策 `D1-D8`、不变式 `I-1~I-8`。

**退出码**：`0` 无违规 / `1` 有违规 / `2` 工具错误。

**设计取舍**：只认标识符，不认自然语言关键词；标识符空间由降级行决定，不做全文扫描；结论行已带降级标记则视为合规（降级已传播）。

---

## 6. `step_enforce.py` —— 批次绑定门禁

**入口**：`python scripts/step_enforce.py [files...] [--base REF] [--branch NAME] [--doc-digest FEATURE] [--check-merge COMMIT]`

**职责**：回答两个问题——「本次变更属于哪个批次」以及「该批次的决策链是否完整」。

### 6.1 模式判定（优先级从高到低）

| 模式 | 触发条件 | 行为 |
|---|---|---|
| `batch` | 本提交新增/变更了 PROGRESS 的 P 行 | 按新 P 行声明的 feature 校验覆盖与 session |
| `session` | 本提交变更了 `sft-pNNN-*.jsonl` | 从 session 名反推 P，校验链 |
| `branch` | 分支名含 `pNNN` 且该 P 存在于 PROGRESS | 以分支 P 为准 |
| `maintenance` | 仅 whitespace-only 文档改动 | 按 feature→P 映射校验；P≥129 要求完整链 |
| `session-progress` | 仅改 session + PROGRESS（无四文档） | 校验 session 内部一致性 |
| `batch-registration` | 仅新增 P 行（无四文档） | 校验 P 行可解析、P≥129 须声明 feature |
| `nothing` | 无相关变更 | 直接通过 |

### 6.2 完整性判据

- 每个 session 先跑 `step-gate --legacy`（内部一致性）；
- 要求完整时再跑 `step-gate --expect research design implement verify finalize`；
- 至少一个 session 达到 5/5，否则报「无 5/5 完整 session」。

### 6.3 内容 digest 绑定（P≥137）

- 只作用于 `batch`/`session`/`branch` 三种显式声明；
- 取该 P 最新 session 的**末次 finalize** 决策；
- `metadata.evidence_digest.files` 必须与即将提交的四文档逐文件 sha256 一致；
- 同一 session 多次 finalize（rebind）时，末次须带 `metadata.rebind_reason`；
- 生成侧入口：`--doc-digest <feature>`，输出可粘贴的 digest 块。

### 6.4 evil merge 检测

`--check-merge <sha>`：仅对合并提交、仅在 `spec/**`、`tools/spec_runner/sessions/**`、`docs/PROGRESS.md` 三条受判路径上，检测「同时不等于两个父提交」的内容；等于任一父的干净合并不判。

**退出码**：`0` 通过 / `1` 违规 / `2` git 或映射错误（fail-closed）。

---

## 7. `console_gen.py` —— 项目控制台生成器

**入口**：`python scripts/console_gen.py [--stdout|--check|--stage|--selftest] [--derived]`

**职责**：把 per-feature / per-P / 决策链 / 架构流程四类真值源压成一份只读控制台 `docs/CONSOLE.md`。

**输出区块**：

1. 当前状态（compact）
2. 需要你 / NEXT（三档行动队列）
3. feature 视图（分组键）
4. 事项视图（卡片键）
5. 决策链状态机
6. 架构与流程（hook→script→真值源→import 边）
7. per-feature 流程
8. 追溯覆盖
9. 已完成（最近 8 条）
10. fork / 支线

**数据来源**：`PROGRESS.md`、`sessions/`、`spec/`、`CODE_WIKI.md` §9、`.pre-commit-config.yaml`、`scripts/*.py` 的 import 图。

**关键约束**：

- 单写路径：只写 `docs/CONSOLE.md`；
- 确定性：禁 wall clock，同源双跑字节一致；
- 幂等：内容未变不写盘；
- 纯派生：覆盖无需备份；
- 词表对齐：状态只用 PROGRESS 原词（`--derived` 时执行态改采机器派生）。

**已知限制**：`read_sessions()` 只 glob `specwf-p*.jsonl`，本仓 `sft-p*.jsonl` 读不到；因此决策链/状态机视图在本仓为空。该模块也未接入 pre-commit。

**退出码**：`0` 正常 / `1` `--check` 失配 / `2` 工具错误。

---

## 8. `spec_map.py` —— feature ↔ P 映射唯一实现

**入口**：被 `step_enforce.py` 与 `console_gen.py` import；无 CLI。

**职责**：把 `spec/<feature>/` 映射到 `P-0xx`，并解析 PROGRESS 行结构。

**语义优先级**：

1. `CODE_WIKI.md` §9 索引行标注（人工维护，第一来源）；
2. `docs/PROGRESS.md` P 行内首个 `spec/<feature>/` 链接（兜底，末行胜出）；
3. 两者皆无 → 不入表（视图中显示 `—`，并计入缺口）。

**为什么反转优先级**：旧语义只认 PROGRESS，而 P 行的依据列常引用**上游 feature** 作为论证来源，导致 4 个 feature 永远拿不到正确的 P；两处实现曾同错。

**关键常量**：`DECISION_STREAM_MIN_P = 20`——决策流纪律自 P-020 起建立，之前的批次豁免。

---

## 9. `spec_runner_adapter.py` —— Spec_Runner 接入壳

**入口**：

```powershell
python scripts\spec_runner_adapter.py gates
python scripts\spec_runner_adapter.py probe
python scripts\spec_runner_adapter.py gate dc-validator
python scripts\spec_runner_adapter.py run --task review --session ...
python scripts\spec_runner_adapter.py status --session ...
python scripts\spec_runner_adapter.py replay --session ...
python scripts\spec_runner_adapter.py fork --session ... --seq 42 --new ...
python scripts\spec_runner_adapter.py dry-run gate m7-stats
```

**配置区**（实际值）：

| 常量 | 值 |
|---|---|
| `RUNNER` | `D:\SFT\tools\spec_runner\spec_runner.py` |
| `PREFIX` | `sft` |
| `CWD` | `D:\SFT` |
| `SESSIONS` | `D:\SFT\tools\spec_runner\sessions` |

**GATES 表**：

| 名称 | 命令 |
|---|---|
| `probe` | `echo SFT-adapter OK` |
| `dc-validator` | `python scripts/dc_validator.py --check-all` |
| `m7-stats` | `python scripts/m7_stats.py` |
| `repo-stats` | `python scripts/repo_stats.py` |
| `degradation-gate` | `python scripts/degradation_gate.py` |
| `step-enforce` | `python scripts/step_enforce.py` |

**与上游模板的唯一差异**：`_exec()` 注入 `SR_SESSIONS_DIR=SESSIONS`，让事件流落在本仓，而不是 runner 自己仓内。

---

## 10. `sft_decision.py` —— decision 事件写入器

**入口**：

```powershell
python scripts\sft_decision.py --session sft-p001-bootstrap-20261112 --file decisions.json
python scripts\sft_decision.py --session ... --file ... --dry-run
```

**为什么存在**：runner v1.11.0 的 `run` 只写 prompt/llm_request/llm_response，没有 CLI 入口写 `decision`；而 `step_enforce` 要求至少一个完整 5/5 决策链。本脚本复用 runner 的 `EventWriter`，继承其 schema/seq/append-only 把守。

**输入 schema**（数组，每元素一步）：

```json
[
  {
    "step_id": "research",
    "step_seq": 1,
    "category": "...",
    "scenario": "...",
    "reasoning": "...",
    "outcome": "...",
    "evidence": [{"grade": "E1", "anchor": "spec/x/RESEARCH.md §3"}]
  }
]
```

**校验**：七个必填字段；`evidence` 非空数组，每项含 `grade` + `anchor`；缺失即 exit 2，零写入。

**退出码**：`0` 写入成功 / `2` 输入非法或读取失败。

---

## 11. `sft_review.py` —— RULE-5 异构审查器

**入口**：

```powershell
python scripts\sft_review.py --target spec/distributed-sft/RESEARCH.md
python scripts\sft_review.py --target spec/x/DESIGN.md --mode design
python scripts\sft_review.py --target spec/x/RESEARCH.md --mode consult --context spec/x/DESIGN.md
```

**职责**：调用 OpenRouter 的非本地模型家族，对文档做对抗性审查，输出可落盘的审查报告。

**三种模式**：

| `--mode` | 审查维度 | 输出要求 |
|---|---|---|
| `research`（默认） | 断言分级、结论支撑、降级掩盖、单源风险、替代解释 | 每条发现含位置/级别/问题/依据 |
| `design` | 决策资格、未验证前提、不变式可判、接口可实现、归因扭曲、职责越界 | 同上 |
| `consult` | 审查 + 细化方案 | 追加「具体配置 / 能失败的判据 / 补候选 / 排序修订」 |

**权限边界**：只收集 reviewer 标记，**不回写被审文档**；判定与修订由人（或实施者）在 adjudication 中完成。

**密钥**：运行时读 `D:\RPC\secrets\openrouter.key`；可用环境变量 `OR_KEY_FILE` / `OR_BASE` / `OR_MODEL` 覆盖。绝不写盘、不复制进仓。

**退出码**：`0` 成功 / `1` HTTP 或网络失败。

---

## 12. `spec_runner.py` —— 事件流执行器

**入口**：`python tools/spec_runner/spec_runner.py <command> [options]`

**职责**：把规格流程的三个痛点物理化——门禁物理化、跨会话状态持久化、取证副产物化。

**命令面**：

| 命令 | 作用 | 是否写事件流 |
|---|---|---|
| `gate` | 执行外部命令，verdict = exit code，事件入流 | 是 |
| `run` | 装配 prompt → 端点预检 → LLM 请求/响应入流 | 是 |
| `status` | 派生视图：seq、末事件、各 gate 通过态 | 否 |
| `replay` | 重放校验：seq 单调、行可解析、llm_request 载荷完整 | 否 |
| `fork` | 复制前 N seq 行至新流；可选登记返工图 | 是（新流） |
| `step-gate` | 校验 decision 事件链（schema/step 序/锚点形态） | 否 |
| `step-enforce` | 按 P 编号定位本仓 session 并跑 step-gate | 否 |
| `verify-anchor` | 核查 decision 证据锚点是否真实存在 | 否 |
| `anchor-audit` | 检查 J2 ⊆ J1 锚点形态不变量 | 否 |
| `backflow-audit` | 检查受控回边/trigger 是否已登记返工图 | 否 |
| `selftest` | 内置 83 项自测（stdlib mock server） | 否 |

**关键约束**：Python ≥3.8、stdlib only、append-only、同 session 复用必须显式 `--resume`。详见 [05 Spec_Runner](05-spec-runner.md)。

---

## 13. `.pre-commit-config.yaml` —— 门禁装配

| 顺序 | hook id | entry | files 正则 | 作用域 |
|---|---|---|---|---|
| 1 | `dc-validator` | `python scripts/dc_validator.py` | `^(?!.*\.arc/).*\.md$` | 所有 Markdown |
| 2 | `m7-stats` | `python scripts/m7_stats.py` | `^docs/M7_EVIDENCE_LOG\.md$` | M7 账本 |
| 3 | `repo-stats` | `python scripts/repo_stats.py` | 多前缀匹配（见配置原文） | 视图载体 + 真值源 |
| 4 | `degradation-gate` | `python scripts/degradation_gate.py` | `spec/` 与 `docs/reviews/` | 规格与审查文档 |
| 5 | `step-enforce` | `python scripts/step_enforce.py` | 四文档 + sessions + PROGRESS | 批次绑定 |

**未接入**：`console_gen`（session 前缀硬编码，改前不能接）、`blackbox-tests`（`tests/` 为空）。

---

## 14. `spec/templates/` —— 六份模板

| 模板 | 用途 | 关键结构 |
|---|---|---|
| `RESEARCH_TEMPLATE.md` | Step 1-2 调研 | 调研目标/方法/发现/综合分析/假设区 |
| `DESIGN_TEMPLATE.md` | Step 3-4 设计 | 目标/依据/架构/接口/替代方案/不变式/Review |
| `IMPLEMENTATION_TEMPLATE.md` | Step 5-6 实施 | 环境核验/落地面/红绿记录/低效操作排除/已知缺口 |
| `CHECKLIST_TEMPLATE.md` | Step 7-8 验收 | 文档一致性/功能/接口/不变式/错误处理/性能/兼容性/ADD 审计 + §10.1 统计 |
| `ADR_TEMPLATE.md` | 架构决策 | 背景/决策/替代方案/后果/验证/修订历史 |
| `DECISION_MATRIX_TEMPLATE.md` | 决策矩阵 | 候选 × 判据 × 证据等级 |

模板是**副本**（ADR-0001 决策 2），允许本仓改动；`dc_validator` 的 M5 对 `spec/templates/` 的占位链接不判。
