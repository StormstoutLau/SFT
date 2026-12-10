# 06 工作流与治理规则

> 规则全文的权威源是 `F:\Spec_Workflow\SPEC_PROCESS.md` v1.7.2。本文只描述**本仓实际落地**的形态、命令与产物；冲突时以权威源为准（ADR-0001）。

## 1. 十步规格流程

本仓每个 feature 按十步推进，偶数步是 Review 门禁：

| 步 | 动作 | 产物 | 门禁 |
|---|---|---|---|
| 1 | 调研（多通道检索、取证） | `RESEARCH.md` | — |
| 2 | 调研 Review（排除幻觉） | Review 记录 / 判定 | ✅ |
| 3 | 基于调研写设计 | `DESIGN.md` | — |
| 4 | 设计 Review（含归因扭曲单列） | Review 记录 / 判定 | ✅ |
| 5 | 基于设计写实施文档（工程细节、版本、依赖、兼容、接口、签名） | `IMPLEMENTATION.md` | — |
| 6 | 实施文档 Review | Review 记录 / 判定 | ✅ |
| 7 | 编写审查验收 Checklist | `CHECKLIST.md` | — |
| 8 | 文档之间一致性对齐 Review | 一致性结论 | ✅ |
| 9 | TDD 实现（红→绿） | 代码 + 测试 | — |
| 10 | 审查验收 / ADD 审计 | 审计结论 + 台账收口 | ✅ |

### 1.1 与 Runner 五步决策链的对应

`spec_runner` 的 `STEP_SEQUENCE` 只有五步：

```
research → design → implement → verify → finalize
```

它是**流程留痕的五个检查点**，不是十步的替代：

| Runner step | 覆盖的规格步 |
|---|---|
| `research` | 步 1-2 |
| `design` | 步 3-4 |
| `implement` | 步 5-6（含步 9 的实现决策） |
| `verify` | 步 7-8 |
| `finalize` | 步 10（收口；P≥92 须带 `upstream_impact`） |

### 1.2 批次档位

| 档位 | 判定 | 管线 |
|---|---|---|
| **T1 完整管线** | 改动路径 ∩ {`scripts/`, `tests/`, `tools/`, `.pre-commit-config.yaml`} ≠ ∅ | 四文档 + Review + TDD + ADD |
| **T3 轻批（Layer-0）** | 上述交集为空 | 可裁剪文档；仍须台账与门禁 |

本仓的典型分布：

- 纯文档批次（如 P-002 调研、P-006 设计）→ T3 或轻 T1；
- 动 `scripts/` 的批次（P-001、P-004、P-011）→ T1；
- 只改文档但涉及门禁语义（P-011）→ T1。

## 2. 断言与证据分级

### 2.1 断言三类

| 类 | 含义 | 要求 |
|---|---|---|
| A 事实类 | 可核验的客观事实 | 必须有来源；外部读数须能回到原文 |
| B 推断类 | 由事实推出的结论 | 必须给出推理链；不得跳步 |
| C 判断类 | 设计选择、取舍 | 不必有外部来源，但须说明理由与代价 |

### 2.2 证据五级

| 级 | 含义 | 附加约束 |
|---|---|---|
| E1 | 可重放命令 | 给出命令与读数 |
| E2 | 运行时脚本取证 | 须附场景选择理由或对抗性场景 |
| E3 | 静态读码行号 | **强制绑 commit hash**（`L124@<hash>`） |
| E4 | 盲区扫描 / 判断 | 以「发现 N 项」语气，禁止裸 ✅ |
| E5 | 推测 | **禁止出现在审计结论**，只能进「未覆盖项」 |

⚠ **跨仓口径冲突**：`D:\RPC` 的 `E1-E4` 按**会话来源**分级（E1=本会话实测 / E3=外部文档），与本仓语义不同。读到别处的 `E3` 先确认是哪一套。

### 2.3 本仓的典型反例（已登记在 M7）

| 形态 | 例子 | 教训 |
|---|---|---|
| 形态 II | 版本号/章节号/数值/行号/计数/转述引文/映射闭合 写错 | 精确-looking 的低语义载荷最容易错 |
| 形态 III | 证据全真、推理跳步 | 证据真 ≠ 结论对 |
| 降级未传播 | 发现区标「未验证」，结论区裸引用 | 需要机械门禁，不能靠自觉 |
| 否决无资格 | 证据不足却写「不可行」 | 应写「未定」并给触发条件 |

## 3. Review 规则

### 3.1 本仓可见的 RULE 落地

| 规则 | 本仓落地 |
|---|---|
| **RULE-1 独立 pass** | Review 不能与正文同次写完就自称通过；须有时序独立的复核。设计文档的 Review 要与正文分开写，并标注 `[自查·并发]` 或 `[已复核]` |
| **RULE-4 自查标注** | 同基座自查只能标「自查（单视角）」；不能冒充独立审查 |
| **RULE-5 异构审查** | reviewer 与 implementer 用不同模型家族；用 `scripts/sft_review.py` 执行 |
| **RULE-6(c) 防 Goodhart** | 不要求「必须发现收益」；「合并劣于单站」是合法结果，如实记录 |

> RULE-2/3/6 的完整定义不在本仓复制；需要时回 `SPEC_PROCESS.md`。

### 3.2 RULE-5 的实际操作链

```
1. 写文档（RESEARCH/DESIGN/CONSULT 对象）
2. 跑异构审查
   python scripts\sft_review.py --target spec/x/DESIGN.md --mode design `
          --out docs/reviews/x.review.md
3. 逐条判定，写 adjudication
   docs/reviews/x.adjudication.md
   每条：成立 / 部分成立 / 不成立 + 处置 + 证据
4. 按成立项修订文档，升版本号
5. 把本轮样本登记进 M7（发现数、形态 II 分桶、来源）
6. 在文档 §9 或 §10.5 记录审查者、用量、判定汇总
```

**单向权限**：审查者只标记问题，不改写文档；修订由实施者完成，避免 answer corruption。

**判定口径**：不成立也要写明理由（例如审查者自报的硬件规格错误），不能因为「是审查者说的」就照单全收。

### 3.3 本仓已完成的异构审查轮

| 轮 | 对象 | 发现 | 判定 |
|---|---|---|---|
| P-005 | `distributed-sft/RESEARCH.md` | 10（3P1+5P2+2P3） | 5 成立 / 3 部分 / 2 不成立 |
| P-006 | `distributed-sft/DESIGN.md` | 8（2P1+4P2+2P3） | 6 成立 / 2 部分 / 0 不成立 |
| P-009 | `a1-smoke-test/DESIGN.md` | 10 | 8 成立 / 2 部分 / 0 不成立 |
| P-010 | `domain-sft-pipeline/RESEARCH.md` | 8（4P1+2P2+2P3） | 8 成立 / 0 部分 / 0 不成立 |
| P-012 | `domain-sft-pipeline/DESIGN.md` | 10（3P1+5P2+2P3） | 9 成立 / 1 部分 / 0 不成立 |

审查者默认 `nvidia/nemotron-3-ultra-550b-a55b:free`，实现者默认 A 站 halogen `qwen 3.8 flash next`——两者异家族。

## 4. 降级传播纪律

### 4.1 为什么有这条

「声明了未验证、结论却当已验证用」在本仓六次复发（P-005 的 `B9`、P-006 的容量结论、P-009 的容许带、P-010 的 Studio 主结论等）。每次文档都写了「要防这条」，每次都犯。结论：缺的不是自觉，是机械检查。

### 4.2 操作规则

1. **未验项必须带 ID**：`A-N`（假设）、`B-N`（调研断言）、`C-N`（设计假设）、`Q-N`（前置任务）。
2. **结论引用未验项必须带降级标记**：`[依赖假设 A-2]`、`[待 B9 回原文后复核]` 等。
3. **不要用括号注当免责**：`（可能吧）` 不算降级标记。
4. **反引号内是引用不是结论**：`` `B9` `` 表示指针引用，不触发门禁；裸写 `B9` 才是「拿它当依据」。

### 4.3 门禁如何判

`degradation_gate.py` 只认**条目位**上的 ID（表格首列/粗体项）+ 强降级词；进入结论区后，裸写该 ID 且本行无降级词 → P2。详见 [03 §5](03-modules.md)。

## 5. 台账更新纪律

每轮审查/审计完成后，三本台账同步：

| 台账 | 更新内容 | 校验 |
|---|---|---|
| `docs/PROGRESS.md` | P 行状态、验收标准、依据链接 | `repo_stats` 计 P 行数；`step_enforce` 读状态变化 |
| `docs/M7_EVIDENCE_LOG.md` | 追加样本行；更新分桶小计；重生成 hits | `m7_stats` |
| `docs/discoveries/README.md` | 新发现条目（DIS-1xx）；状态三态 | `repo_stats` 读 DIS 范围 |

**M7 样本的五个必填维度**：载体、审查配置、发现数（P1/P2/P3）、形态 II 复发（按字段分桶）、来源。

**DIS 编号空间**：本仓自 `DIS-100` 起，避开 Spec_Workflow（DIS-007~010）与 Cpp_Hub（DIS-001~006）。

## 6. 文档契约（dc_validator 的规则背景）

| 契约 | 要求 | 本仓落地 |
|---|---|---|
| DC1 | 七字段 front-matter | 所有 spec 四文档、ADR、评审判定 |
| DC2 | type/status 词表 | 见 [03 §2](03-modules.md) |
| DC3 | 相对链接可解析 | 全仓 .md |
| DC4 | id 全仓唯一 | 全仓 .md |
| DC5 | 版本引用一致 | 头部声明行 `**基于设计**: [DESIGN.md](./DESIGN.md) v1.0` |
| R7 | 声明 = 机械重数 | §0 断言统计表；CHECKLIST §10.1 验收统计；M7 hits；CODE_WIKI stats |

**不带 front-matter 的文件**（README、CODE_WIKI、dev-log、本 wiki）不进入 DC 契约，但**链接仍会被检查**。

## 7. 批次生命周期示例

以 P-011（降级传播门禁）为例，看十步如何压缩到一次真实批次：

```
1  调研：六次复发的形态归纳（RESEARCH 隐含在 ADR 背景中）
2  调研 Review：用户裁决「把那条门禁做出来」
3  设计：判据 = 标识符 + 条目位 + 结论区；替代方案 A/B/C
4  设计 Review：自查 + 历史错误注入（V3）
5  实施：degradation_gate.py + selftest 7 用例
6  实施 Review：首版 27 条误报 → 收紧；再 2 条误报 → 补前缀短形
7  Checklist：五道 hook 全 Passed
8  一致性 Review：接入 pre-commit；更新 AGENTS/CODE_WIKI
9  TDD：先验红/绿 + 真实语料 + 历史注入
10 ADD 审计：门禁自测轮入 M7 样本 8；ADR-0002 accepted
```

**关键点**：这是一个动 `scripts/` 的 T1 批次，所以走了完整管线；P-002 这类纯调研批次可以只到 Step 2。

## 8. 常见流程错误（本仓已发生）

| 错误 | 现场 | 正确做法 |
|---|---|---|
| 收口时标 done，但 Step 4 未做 | P-008 → P-009 补审 | `done` 只覆盖它真正完成的范围；未审就写「设计已写出」 |
| 自查抓到了却不处置 | P-012 §9.3 标「已改」而正文未改 | 自查发现必须同批转成待办或直接改正文 |
| 审查者的事实错误被照单全收 | P-005 审查者自报 CU 数错误 | 逐条判定，不成立要写明理由 |
| 把「如实标注未验证」当免责 | P-009 三处容许带 | 设计必须给出可执行判据；不能把判据推给实施 |
| 同一基座既写又审 | P-001~P-004 | 标「自查（单视角）」；关键设计补 RULE-5 |

## 9. 相关文档

- 流程宪法：`F:\Spec_Workflow\SPEC_PROCESS.md`
- 断言框架：`F:\Spec_Workflow\docs\ASSERTION_EVIDENCE_FRAMEWORK.md`
- 决策记录契约：`F:\Spec_Workflow\docs\DECISION_RECORD_CONTRACT.md`
- 本仓摘要桥：[AGENTS.md](../../AGENTS.md)
- 本仓台账：[PROGRESS.md](../PROGRESS.md)、[M7_EVIDENCE_LOG.md](../M7_EVIDENCE_LOG.md)、[discoveries](../discoveries/README.md)
