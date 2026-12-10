# 04 关键类与函数参考

> 本文件按模块列出**公开或承担关键判据**的类/函数。行号基于 2026-12-03 快照；代码改动后请以实际文件为准。
> 链接格式：`文件#Lnn` 指向定义行。

## 1. 通用模式：`CheckResult` + `Summary`

三个门禁（`dc_validator` / `m7_stats` / `repo_stats`）共享同一种结果模型，但各自独立定义（未抽公共库）。

```python
@dataclass(frozen=True)
class CheckResult:
    check_id: str      # "dc1" | "dc2" | "dc4" | "r7" | "dc3" | ...
    file: str          # 相对路径
    severity: str      # "P1" | "P2" | "P3" | ""（空 = skip，非违规）
    message: str
    line: int | None = None
```

| 类 | 文件 | 违规口径 |
|---|---|---|
| `Summary`（dc） | [dc_validator.py#L61](../../scripts/dc_validator.py#L61) | `severity` 非空即违规（P1/P2 均阻断） |
| `Summary`（m7） | [m7_stats.py#L72](../../scripts/m7_stats.py#L72) | P1/P2 阻断；P3 为提示 |
| `Summary`（repo） | [repo_stats.py#L87](../../scripts/repo_stats.py#L87) | P1/P2 阻断；P3 为提示 |

**为什么没有公共抽象**：三份脚本是上游副本或独立件，抽公共库会引入跨件耦合与同步面；当前重复的三个小类（约 10 行）比一个共享包更可控。

---

## 2. `dc_validator.py`

### 2.1 `parse_frontmatter(text)` → `(dict | None | "UNPARSABLE", close_line | None)`

[dc_validator.py#L78](../../scripts/dc_validator.py#L78)

- 在前 10 行（`FM_WINDOW`）找第一行 `---` 作为开围栏；
- 围栏内必须是 `key: value` 形态；无任何键值 → 视为装饰性分隔线，返回 `None`；
- 出现无冒号行 → 返回 `UNPARSABLE`；
- 未闭合 → `UNPARSABLE`。

**设计要点**：区分「没有 front-matter」与「有但坏了」——前者 skip，后者 P1。README/CODE_WIKI 中的装饰性 `---` 不应被误判（回归用例 F10）。

### 2.2 `check_frontmatter(file, text)` → `list[CheckResult]`

[dc_validator.py#L112](../../scripts/dc_validator.py#L112)

- DC1：七字段齐全；
- DC2：`type` 在 `TYPE_VOCAB`；`status` 与该 type 匹配；
- `design` 且 `id.split("-")` 含 `CHECKLIST` 段 → 使用 `CHECKLIST_STATUS_VOCAB`（`pending/accepting/accepted`）。

### 2.3 `check_namespace(files, root=ROOT)` → `list[CheckResult]`

[dc_validator.py#L139](../../scripts/dc_validator.py#L139)

- 输入必须是**全仓** `.md` 列表（不是 staged 子集）；
- 解析每份 front-matter 的 `id`，重复时**双方各报一条** P1。

### 2.4 `check_counting(file, text)` → `list[CheckResult]`

[dc_validator.py#L292](../../scripts/dc_validator.py#L292)

两个分支：

1. `_counting_assertions`：若存在 `## 0. 断言统计表`，读取声明的 A/B/H 条数，与机械重数比对；
   - A = 行首或表格单元格内的 `【A】`；
   - B = `"id": "B\d+"`；
   - H = `[H\d+]`；
2. `_counting_checklist`：解析 CHECKLIST §10.1 的八类行与总计行；
   - 行内 `总数 = 通过 + 失败 + 待办`；
   - 总计四列 = 各类行求和；
   - 非规范形态（异形标题、非整数、缺行）→ skip，不追溯历史。

**围栏剥离**：`_strip_fences` 让文档自我演示规范形态时不触发校验。

### 2.5 `strip_inline_code(line)` → `str`

[dc_validator.py#L305](../../scripts/dc_validator.py#L305)

按 CommonMark 反引号配对语义剔除行内代码跨度：

- 起始反引号：反斜杠转义的标点先被消费为字面量，该位不能开跨度；
- 收尾：按原文找**等长游程**（跨度内反斜杠不转义）；
- 未配对游程视为普通字符；
- 配对成功的跨度整体替换为**单个空格**（防止两端拼合出新链接位点）。

**用途**：`check_links` 与 `check_version_refs` 都会先剥离行内代码，避免把示例当真实链接。

### 2.6 `check_links(file, text, root=ROOT)` → `list[CheckResult]`

[dc_validator.py#L352](../../scripts/dc_validator.py#L352)

排除上下文：

1. fenced code block；
2. 引文行（含 `引文:` 或 `"quote":`）；
3. `spec/templates/`（占位链接）；
4. 行内代码跨度（P-090）；
5. 链接文本以 `源项目·` / `外部·` / `本地工具·` 开头（跨仓引用不解析）。

其余相对链接若目标不存在 → P2。

### 2.7 `check_version_refs(files, root=ROOT)` → `list[CheckResult]`

[dc_validator.py#L395](../../scripts/dc_validator.py#L395)

- 只认头部声明行的六个标签：`基于实施` / `基于设计` / `基于调研` / `设计来源` / `设计依据` / `被验收物`；
- 版本写法：链接文本尾部 `vX.Y`，或链接右括号后紧邻 `vX.Y`；
- 目标须为仓内 `.md` 且有 front-matter `version`；
- 不一致 → P2；断链归 M5，不在此重复报。

### 2.8 入口与自测

| 函数 | 行 | 行为 |
|---|---|---|
| `gather_md_files(root)` | [#L466](../../scripts/dc_validator.py#L466) | os.walk 收集 `.md`，排除 `EXCLUDE_DIRS` |
| `is_excluded(rel)` | [#L460](../../scripts/dc_validator.py#L460) | 任一路径段命中 `.git/__pycache__/.arc` |
| `run_checks(files, checks, root)` | [#L481](../../scripts/dc_validator.py#L481) | 逐文件 M2/M4/M5；M3/M6 强制全仓 |
| `main(argv=None)` | [#L507](../../scripts/dc_validator.py#L507) | CLI；工具异常返回 2 |
| `run_selftest()` | [#L555](../../scripts/dc_validator.py#L555) | 39 项 fixture（F1-F33，实测 39/39 PASS） |

---

## 3. `m7_stats.py`

### 3.1 数据类

| 类 | 行 | 字段 |
|---|---|---|
| `CheckResult` | [#L63](../../scripts/m7_stats.py#L63) | check_id/file/severity/message/line |
| `Summary` | [#L72](../../scripts/m7_stats.py#L72) | `violations` = P1/P2；`p3s`；`passed` |
| `SampleRow` | [#L91](../../scripts/m7_stats.py#L91) | num/date/findings/form2_count |
| `BucketRow` | [#L99](../../scripts/m7_stats.py#L99) | label/vals(7)/sub/line |
| `Stats` | [#L107](../../scripts/m7_stats.py#L107) | samples/by_field/form2_total/form2_from_samples/findings |

### 3.2 解析函数

| 函数 | 行 | 说明 |
|---|---|---|
| `split_cells(line)` | [#L123](../../scripts/m7_stats.py#L123) | 按竖线切单元格并去除首尾空段 |
| `extract_section(text, header_re)` | [#L132](../../scripts/m7_stats.py#L132) | 截取某 `## N.` 节到下一个 `## ` |
| `parse_findings(cell)` | [#L172](../../scripts/m7_stats.py#L172) | 解析「10（3P1+5P2+2P3）」→ 计数字典/总数/前导数/是否非标准 |
| `parse_sample_table(file, text)` | [#L194](../../scripts/m7_stats.py#L194) | 校验表头 7 列、返回 `SampleRow` 列表 |
| `parse_bucket_table(file, text)` | [#L249](../../scripts/m7_stats.py#L249) | 校验表头 9 列、行和/合计 |
| `compute_stats(srows, totals)` | [#L320](../../scripts/m7_stats.py#L320) | 汇总为 `Stats` |
| `check_xtable(file, stats, pre_ledger)` | [#L337](../../scripts/m7_stats.py#L337) | `form2_total = pre_ledger + form2_from_samples` |

### 3.3 hits 块

| 函数 | 行 | 说明 |
|---|---|---|
| `extract_hits_spans(text)` | [#L347](../../scripts/m7_stats.py#L347) | 返回 `(spans, unclosed)`；spans 为 `(开行, 闭行, 内容)` |
| `compare_hits(file, declared, stats)` | [#L372](../../scripts/m7_stats.py#L372) | 检查契约外字段、缺字段、逐键值 |
| `serialize_hits(stats, pre_ledger)` | [#L427](../../scripts/m7_stats.py#L427) | 固定字段序的确定性 JSON |
| `analyze(file, text)` | [#L440](../../scripts/m7_stats.py#L440) | 全量校验，返回五元组 |
| `run_targets(targets, args)` | [#L510](../../scripts/m7_stats.py#L510) | 多目标校验；`--write` 只重写命中账本 |

**hits 块字段**：

```json
{
  "samples": 9,
  "form2_by_field": {"version": 1, "section": 8, "constant": 1, "line": 1,
                     "count": 1, "quote": 1, "mapping": 1},
  "form2_total": 14,
  "form2_pre_ledger": 0,
  "form2_from_samples": 14,
  "findings": {"p1": 12, "p2": 27, "p3": 9, "unlabeled": 0, "cells_nonstandard": 0}
}
```

### 3.4 入口

| 函数 | 行 | 说明 |
|---|---|---|
| `main(argv=None)` | [#L570](../../scripts/m7_stats.py#L570) | CLI；staged 不含 M7 时 `[skip]` |
| `run_selftest()` | [#L672](../../scripts/m7_stats.py#L672) | 44 项（实测 44/44 PASS） |

---

## 4. `repo_stats.py`

### 4.1 数据类

| 类 | 行 | 字段 |
|---|---|---|
| `CheckResult` | [#L77](../../scripts/repo_stats.py#L77) | 额外 `gap`（drift-gate 三元组） |
| `Summary` | [#L87](../../scripts/repo_stats.py#L87) | P1/P2 阻断，P3 提示 |
| `PatternSpec` | [#L106](../../scripts/repo_stats.py#L106) | pid/regex/truth/scope/group |
| `StatsSpec` | [#L115](../../scripts/repo_stats.py#L115) | stats 块的结构化表示 |
| `TruthSet` | [#L128](../../scripts/repo_stats.py#L128) | fs/hits/dis_range/spec_dirs/view_layer_total/view_layer_pct |

### 4.2 数字形态转换（纯函数）

| 函数 | 行 | 支持的形态 |
|---|---|---|
| `cn_to_int(s)` | [#L146](../../scripts/repo_stats.py#L146) | 零~九十九、十、双/两 |
| `circled_to_int(ch)` | [#L162](../../scripts/repo_stats.py#L162) | ①-⑳、㉑-㉟ |
| `to_int(s)` | [#L174](../../scripts/repo_stats.py#L174) | 阿拉伯 / 中文 / 带圈 / 英文 one-ten |

**为什么需要**：上游文档用「两条」「三份」「⑳轮」等形态写计数；对账器必须能读这些形态，否则会把合规文本判成漂移。

### 4.3 `parse_stats_block(text)` → `(StatsSpec | None, list[CheckResult])`

[repo_stats.py#L193](../../scripts/repo_stats.py#L193)

- `stats` 围栏必须恰一个；
- JSON 必须可解析；
- schema 校验：`pattern_lib_version`、`carriers`、`patterns`、`declared` 七键、`doc_registry` 等；
- 结构性错误一律 P1。

### 4.4 `build_truth_set(spec, root)` → `(TruthSet, list[CheckResult])`

[repo_stats.py#L351](../../scripts/repo_stats.py#L351)

七通道 T1-T7，见 [03 §4](03-modules.md)。任一真值目录缺失 → P1（声波式报告，不静默当 0）。

### 4.5 `reconcile(spec, truth, root)` → `list[CheckResult]`

[repo_stats.py#L630](../../scripts/repo_stats.py#L630)

三段：

1. `rs-decl`：`declared` 七键 vs `truth.fs`（P1）；
2. `rs-pattern`：living 载体逐行扫描（P2）；facade 用 baseline 快照（P3）；
3. `rs-list`：`_reconcile_lists`（树、§9、doc_registry 版本）。

### 4.6 `_reconcile_lists(spec, truth, root, wiki_text)`

[repo_stats.py#L673](../../scripts/repo_stats.py#L673)

- §2.1 树里的 `spec/` 子目录集 vs 实际 LS：缺登/幻影双向 P2；
- §9 索引链接集 vs 实际：缺行/幻影 P2；
- `doc_registry`：§9 行版本号 vs 目标 front-matter `version`，不匹配 P2。

### 4.7 入口

| 函数 | 行 | 说明 |
|---|---|---|
| `in_scope(files)` | [#L1292](../../scripts/repo_stats.py#L1292) | staged 与作用域无交集则 skip |
| `main(argv=None)` | [#L1303](../../scripts/repo_stats.py#L1303) | CLI；**无 `--write`** |
| `run_selftest()` | [#L962](../../scripts/repo_stats.py#L962) | 27 项（实测 27/27 PASS） |

---

## 5. `degradation_gate.py`

| 函数 | 行 | 说明 |
|---|---|---|
| `_entry_id(line)` | [#L67](../../scripts/degradation_gate.py#L67) | 仅当 ID 位于表格首列/粗体项时返回；黑名单前缀排除 |
| `_ids_of(line)` | [#L76](../../scripts/degradation_gate.py#L76) | 去掉行内代码后取所有 ID；反引号内视为指针引用 |
| `_is_degraded(line)` | [#L91](../../scripts/degradation_gate.py#L91) | 行内是否含任一降级强词 |
| `check_file(rel, text)` | [#L95](../../scripts/degradation_gate.py#L95) | 两遍扫描：先登记降级 ID，再在结论区找裸引用 |
| `gather_md(root)` | [#L131](../../scripts/degradation_gate.py#L131) | 全仓 `.md`，排除 `.git/__pycache__/.pytest_cache/tmp/node_modules` |
| `selftest()` | [#L167](../../scripts/degradation_gate.py#L167) | 7 个用例（先验红/绿/控误报/反引号） |
| `main()` | [#L197](../../scripts/degradation_gate.py#L197) | CLI；工具错误 exit 2 |

**状态机**：

```
进入结论标题 ──▶ in_conclusion = True
任意其他标题 ──▶ in_conclusion = False
结论区内、行内无降级词、出现已登记 ID ──▶ P2
```

---

## 6. `step_enforce.py`

### 6.1 `Decision` 数据类

[step_enforce.py#L62](../../scripts/step_enforce.py#L62)

```python
@dataclass
class Decision:
    mode: str = ""
    pids: list[str] = field(default_factory=list)
    sessions: list[str] = field(default_factory=list)
    features: set[str] = field(default_factory=set)
    source: str = ""
    errors: list[str] = field(default_factory=list)
```

### 6.2 解析与 git 辅助

| 函数 | 行 | 说明 |
|---|---|---|
| `_norm(path)` | [#L72](../../scripts/step_enforce.py#L72) | 反斜杠→斜杠；绝对路径→仓内相对 |
| `_git(args)` | [#L86](../../scripts/step_enforce.py#L86) | 统一 subprocess 封装 |
| `_read_progress(ref)` | [#L91](../../scripts/step_enforce.py#L91) | `WORKTREE` 读文件；`INDEX` 读 `:docs/PROGRESS.md`；其余走 `git show` |
| `_branch()` / `_branch_pid(branch)` | [#L112](../../scripts/step_enforce.py#L112) | 当前分支；从 `pNNN` 提取 P |
| `_pid_num(pid)` | [#L122](../../scripts/step_enforce.py#L122) | `P-012` → 12；失败 -1 |
| `_sessions_for_pid(pid)` | [#L127](../../scripts/step_enforce.py#L127) | **本仓差异**：glob `sft-{p}NNN-*.jsonl`，不是上游 `specwf-` |

### 6.3 digest 绑定

| 函数 | 行 | 说明 |
|---|---|---|
| `_norm_bytes(data)` | [#L135](../../scripts/step_enforce.py#L135) | CRLF → LF |
| `_read_doc_bytes(rel, base, worktree)` | [#L140](../../scripts/step_enforce.py#L140) | 门禁读 index；CI 读工作树；生成侧读工作树 |
| `_digest_scope(features)` | [#L155](../../scripts/step_enforce.py#L155) | feature 目录下四文档命名 |
| `doc_digest(features, base=None, worktree=False)` | [#L169](../../scripts/step_enforce.py#L169) | 返回 `{algorithm, files:{path: sha256}}`；唯一实现 |
| `_finalize_decisions(sid)` | [#L184](../../scripts/step_enforce.py#L184) | session 内 finalize 决策；坏行 fail-closed |
| `verify_digests(d, rows, base)` | [#L206](../../scripts/step_enforce.py#L206) | P≥137 的 per-batch digest 校验 |

### 6.4 session 完整性

| 函数 | 行 | 说明 |
|---|---|---|
| `_run_gate(sid, expect=None)` | [#L260](../../scripts/step_enforce.py#L260) | 调 runner `step-gate`；无 expect 时显式 `--legacy` |
| `_check_sessions(sids, require_complete)` | [#L271](../../scripts/step_enforce.py#L271) | 所有 session 内部一致；完整模式下至少一个 5/5 |

### 6.5 merge 检测

| 函数 | 行 | 说明 |
|---|---|---|
| `_parents(sha)` | [#L323](../../scripts/step_enforce.py#L323) | `git rev-list --parents -n 1` |
| `_same(ref_a, ref_b, path)` | [#L331](../../scripts/step_enforce.py#L331) | `git diff --quiet`；0 同 / 1 异 / None 错 |
| `check_merge(sha)` | [#L341](../../scripts/step_enforce.py#L341) | 非合并提交跳过；evil 内容 exit 1 |

### 6.6 模式解析

| 函数 | 行 | 说明 |
|---|---|---|
| `_resolve_declared(d, docs_features, rows)` | [#L381](../../scripts/step_enforce.py#L381) | 显式 P 声明：覆盖检查 + session 完整性 |
| `_resolve_maintenance(d, docs_features, new_progress)` | [#L409](../../scripts/step_enforce.py#L409) | 维护模式：feature→P 映射；P≥129 要完整链 |
| `resolve(...)` | [#L433](../../scripts/step_enforce.py#L433) | 总调度，按优先级返回模式 |
| `main(argv)` | [#L488](../../scripts/step_enforce.py#L488) | CLI；`--doc-digest` 与 `--check-merge` 早退分支 |

**关键常量**：

| 常量 | 值 | 含义 |
|---|---|---|
| `BATCH_BINDING_MIN_P` | 129 | 维护模式要求完整链的起始 P |
| `EVIDENCE_MIN_P` | 137 | digest 绑定起始 P |
| `FINALIZE_IMPACT_MIN_P` | 92 | runner 侧 finalize upstream_impact 起始 P（在 `spec_runner.py`） |

> 本仓当前只到 P-012，因此这些阈值在本仓均未触发；它们是为上游批次设计的机械边界。

---

## 7. `console_gen.py`

### 7.1 数据类

| 类 | 行 | 字段 |
|---|---|---|
| `Task` | [#L136](../../scripts/console_gen.py#L136) | pid/title/status/priority |
| `SessionInfo` | [#L144](../../scripts/console_gen.py#L144) | sid/last_step/soft/last_ts/steps/records |
| `Derived` | [#L155](../../scripts/console_gen.py#L155) | status/basis/tier |

### 7.2 读取与派生

| 函数 | 行 | 说明 |
|---|---|---|
| `parse_progress(text)` | [#L164](../../scripts/console_gen.py#L164) | P 行 → Task；列序 ID/事项/依据/状态/优先级/验收 |
| `read_sessions(sessions_dir)` | [#L177](../../scripts/console_gen.py#L177) | **只 glob `specwf-p*.jsonl`**；本仓 `sft-` 读不到 |
| `artifact_map(feature_dir)` | [#L230](../../scripts/console_gen.py#L230) | 四文档存在性 |
| `list_features(spec_dir)` | [#L239](../../scripts/console_gen.py#L239) | 排除 `templates` |
| `first_h1(path)` | [#L246](../../scripts/console_gen.py#L246) | 取文档 H1 作描述 |
| `feature_desc(...)` | [#L300](../../scripts/console_gen.py#L300) | 描述优先链：H1 → P 行事项 → 目录名 |
| `derive_state(task, sess, derived=False)` | [#L345](../../scripts/console_gen.py#L345) | 状态 + 依据 + 行动档 |
| `next_step(last_step)` | [#L380](../../scripts/console_gen.py#L380) | 下一步 |
| `dep_graph(paths, known)` | [#L397](../../scripts/console_gen.py#L397) | ast 提取 import 边 |
| `hook_chain(path)` | [#L438](../../scripts/console_gen.py#L438) | 解析 pre-commit 的 entry → script |
| `read_forks(root)` | [#L464](../../scripts/console_gen.py#L464) | 读 `docs/rework-graph.json` |

### 7.3 渲染与写盘

| 函数 | 行 | 说明 |
|---|---|---|
| `render(...)` | [#L903](../../scripts/console_gen.py#L903) | 10 个区块拼装 |
| `write_console(path, content)` | [#L945](../../scripts/console_gen.py#L945) | 内容未变不写（幂等） |
| `build(root=ROOT, derived=False)` | [#L980](../../scripts/console_gen.py#L980) | 读真值源 → 渲染 |
| `main(argv=None)` | [#L1367](../../scripts/console_gen.py#L1367) | `--stdout/--check/--stage/--derived` |

---

## 8. `spec_map.py`

| 函数 | 行 | 签名与行为 |
|---|---|---|
| `wiki_pid_map(text)` | [#L45](../../scripts/spec_map.py#L45) | §9 索引行 → `{feature: P}`；取正文首个 `P-\d{3}` |
| `progress_pid_map(text)` | [#L62](../../scripts/spec_map.py#L62) | PROGRESS P 行 → `{feature: P}`；行内首个 spec 链接；末行胜出 |
| `build_pid_map(progress_text, wiki_text="")` | [#L76](../../scripts/spec_map.py#L76) | 先 PROGRESS 兜底，再 §9 覆盖 |
| `is_historical_exempt(pid)` | [#L94](../../scripts/spec_map.py#L94) | P<20 为历史豁免；解析失败不豁免 |
| `parse_progress_rows(text)` | [#L112](../../scripts/spec_map.py#L112) | `P → {status, features}`；features 保序去重 |
| `changed_pids(old_text, new_text)` | [#L126](../../scripts/spec_map.py#L126) | 新增 P 行或 status 变化 |

**确定性**：纯函数、纯字符串输入、无 wall clock、无环境读取。

---

## 9. `spec_runner_adapter.py`

| 函数 | 行 | 说明 |
|---|---|---|
| `_runner_cmd()` | [#L61](../../scripts/spec_runner_adapter.py#L61) | `[sys.executable, RUNNER]` |
| `_session_for(name)` | [#L65](../../scripts/spec_runner_adapter.py#L65) | `sft-{name}-{yyyymmdd}` |
| `_build_gate_cmd(args, name)` | [#L69](../../scripts/spec_runner_adapter.py#L69) | 校验 name 在 GATES；装配 `gate --name --cmd --session --cwd` |
| `_build_run_cmd(args)` | [#L78](../../scripts/spec_runner_adapter.py#L78) | 装配 `run --task ...`；注入 endpoint/model/provider |
| `_exec(cmd)` | [#L96](../../scripts/spec_runner_adapter.py#L96) | 注入 `SR_SESSIONS_DIR`，mkdir，subprocess，透传 returncode |
| `_action_cmd(args)` | [#L109](../../scripts/spec_runner_adapter.py#L109) | 命令装配（dry-run 用） |
| `_run(argv_override=None)` | [#L129](../../scripts/spec_runner_adapter.py#L129) | 参数解析与分派 |
| `_exec_gate(args)` / `_exec_run(args)` | [#L191](../../scripts/spec_runner_adapter.py#L191) | 执行 |

**注意**：模块 docstring 仍写 `F:\Spec_Runner v1.0.0`，但 `RUNNER` 实际指向本仓 `tools/spec_runner/spec_runner.py`；以配置区为准。

---

## 10. `sft_decision.py`

| 函数 | 行 | 说明 |
|---|---|---|
| `build_input(item)` | [#L38](../../scripts/sft_decision.py#L38) | 校验必填字段与 evidence；补默认 `confidence=0.9`、`entities=[]`、`decision_maker=""`；组装 `metadata` |
| `main()` | [#L64](../../scripts/sft_decision.py#L64) | 读 JSON → 逐条构建 → `--dry-run` 或 `EventWriter.append` |

**必填字段**：`step_id`、`step_seq`、`category`、`scenario`、`reasoning`、`outcome`、`evidence`。

**复用写入端**：`from spec_runner import EventWriter, sessions_dir`，因此 schema、seq 单调、append-only 都由 runner 把守。

---

## 11. `sft_review.py`

| 对象 | 行 | 说明 |
|---|---|---|
| `SYSTEM` | [#L38](../../scripts/sft_review.py#L38) | 调研文档审查提示词 |
| `SYSTEM_DESIGN` | [#L60](../../scripts/sft_review.py#L60) | 设计文档审查提示词 |
| `SYSTEM_CONSULT` | [#L89](../../scripts/sft_review.py#L89) | 审查 + 细化方案 |
| `_system_for(mode)` | [#L85](../../scripts/sft_review.py#L85) | `design` / `consult` / 默认 research |
| `read_key(path)` | [#L124](../../scripts/sft_review.py#L124) | 读取首个非注释行；文件不存在即 SystemExit |
| `main()` | [#L135](../../scripts/sft_review.py#L135) | 组装 prompt → POST `/chat/completions` → 写 `--out` 或打印 |

**输出头**：`<!-- reviewer=<model> provider=openrouter mode=<mode> target=<target> tokens=<n> -->`，用于把审查者身份与用量固化在证据文件里。

---

## 12. `spec_runner.py`

### 12.1 常量与路径

| 名称 | 行 | 值/含义 |
|---|---|---|
| `VERSION` | [#L27](../../tools/spec_runner/spec_runner.py#L27) | `1.11.0` |
| `SOURCES` | [#L31](../../tools/spec_runner/spec_runner.py#L31) | system/user/assistant/tool/gate |
| `EVENTS` | [#L32](../../tools/spec_runner/spec_runner.py#L32) | session_start/prompt/llm_request/llm_response/tool/gate/decision/endpoint_unreachable/session_end |
| `LLM_EVENTS` | [#L34](../../tools/spec_runner/spec_runner.py#L34) | llm_request / llm_response（model/provider 必填） |
| `SID_RE` | [#L35](../../tools/spec_runner/spec_runner.py#L35) | `^[a-z0-9-]{1,64}$` |
| `EXIT_USAGE/GATE_MISSING/ENDPOINT` | [#L37](../../tools/spec_runner/spec_runner.py#L37) | 2 / 3 / 1 |
| `sessions_dir()` | [#L45](../../tools/spec_runner/spec_runner.py#L45) | `SR_SESSIONS_DIR` 可注入；默认 `<runner>/sessions` |
| `registry_path()` | [#L50](../../tools/spec_runner/spec_runner.py#L50) | `SR_REWORK_REGISTRY` 可注入；默认 `<repo>/docs/rework-graph.json` |
| `now_iso()` | [#L55](../../tools/spec_runner/spec_runner.py#L55) | 本地时区 ISO 秒级 |

### 12.2 `EventWriter`

[spec_runner.py#L69](../../tools/spec_runner/spec_runner.py#L69)

| 方法 | 行 | 行为 |
|---|---|---|
| `__init__(base)` | [#L70](../../tools/spec_runner/spec_runner.py#L70) | 会话目录 |
| `path(sid)` | [#L73](../../tools/spec_runner/spec_runner.py#L73) | `<base>/<sid>.jsonl` |
| `_validate(...)` | [#L76](../../tools/spec_runner/spec_runner.py#L76) | sid/source/event 合法；LLM 事件须 model+provider；gate 事件须 gate 载荷 |
| `_read_rows(path)` | [#L88](../../tools/spec_runner/spec_runner.py#L88) | 坏行抛 `SessionParseError(<路径>:<行号>)` |
| `next_seq(sid)` | [#L105](../../tools/spec_runner/spec_runner.py#L105) | 末行 seq + 1 |
| `append(...)` | [#L109](../../tools/spec_runner/spec_runner.py#L109) | 校验 → 取 seq → 单行 append + flush |
| `read(sid)` | [#L123](../../tools/spec_runner/spec_runner.py#L123) | 返回行列表 |

**事件行 schema**（10 字段）：

```json
{"ts": "...", "seq": 1, "session": "...", "source": "gate",
 "model": null, "provider": null, "event": "gate",
 "input": {"cmd": "...", "cwd": null},
 "output": {"stdout_tail": "...", "exit": 0},
 "gate": {"name": "...", "cmd": "...", "exit": 0, "verdict": "pass", "stdout_tail": "..."}}
```

### 12.3 git 持久化

| 函数 | 行 | 行为 |
|---|---|---|
| `_git_root()` | [#L128](../../tools/spec_runner/spec_runner.py#L128) | 从 sessions_dir 反查 git 根 |
| `git_snapshot(sid, message)` | [#L142](../../tools/spec_runner/spec_runner.py#L142) | 仅 `SR_GIT_AUTOCOMMIT=1` 时激活；只 add 本次 `<sid>.jsonl`；commit 带 `--no-verify` |

### 12.4 gate 与前置检查

| 函数 | 行 | 行为 |
|---|---|---|
| `cmd_gate(args)` | [#L169](../../tools/spec_runner/spec_runner.py#L169) | 执行命令；verdict = exit code == 0；事件入流；透传 exit |
| `gate_passed(w, sid, name)` | [#L186](../../tools/spec_runner/spec_runner.py#L186) | 流中是否存在该 gate 的 pass 事件 |

### 12.5 决策链

| 函数 | 行 | 行为 |
|---|---|---|
| `_decision_chain(decisions)` | [#L224](../../tools/spec_runner/spec_runner.py#L224) | 返回 `(hard, soft, seen, back)`；硬性 schema/位错/同位重复；受控回边受理；软性锚点形态 |
| `_finalize_impact_check(decisions, sid, registered, registry_ok)` | [#L267](../../tools/spec_runner/spec_runner.py#L267) | P≥92 的 finalize 必须有 `upstream_impact ∈ {none,partial,overturned}`；非 none 须已登记返工图 |
| `cmd_gate_step(args)` | [#L302](../../tools/spec_runner/spec_runner.py#L302) | 只读校验；`--expect` 完整链 / `--legacy` 内部一致性；exit 0/1/2 |

**硬性规则**：

1. 八字段 + `metadata.step_id/step_seq` + evidence 非空；
2. `step_id` 在序表、`step_seq` = 序表位；
3. 同位重复禁止；回退到上游步位 = 受控回边（受理并登记）；
4. `--expect` 时已登记链必须与期望完全一致。

### 12.6 锚点

| 函数 | 行 | 行为 |
|---|---|---|
| `_resolve_anchor(anchor)` | [#L384](../../tools/spec_runner/spec_runner.py#L384) | → `(kind, path, loc)`；kind ∈ section/line/url/unresolved |
| `_check_anchor(path, kind, loc)` | [#L402](../../tools/spec_runner/spec_runner.py#L402) | 文件存在；章节标题首 token 精确匹配；行号 ≤ 总行数；URL 为 soft |
| `cmd_verify_anchor(args)` | [#L427](../../tools/spec_runner/spec_runner.py#L427) | 只读；hard→1，soft→2，全真实→0 |
| `cmd_anchor_audit(args)` | [#L479](../../tools/spec_runner/spec_runner.py#L479) | J2 ⊆ J1 不变量；差集非空 exit 1 |

**锚点语法**（`ANCHOR_RE`，[#L218](../../tools/spec_runner/spec_runner.py#L218)）：

```
<path>[#L<n> | §<section>]     或     https?://...
path 字符类: [A-Za-z0-9_./-]+\.(md|py|jsonl)
section: 数字或「字母+可选数字」，点分隔（3.5 / B / B4 / D1 / B4.2）
```

⚠ 非 ASCII 文件名（如中文 ADR）不被接受；本仓因此采用 ASCII 文件名 + 中文标题在文内（DIS-102）。

### 12.7 返工图

| 函数 | 行 | 行为 |
|---|---|---|
| `_load_registry_raw()` | [#L536](../../tools/spec_runner/spec_runner.py#L536) | 读取原文；缺失/不可解析返回 err |
| `_registry_derive(reg)` | [#L551](../../tools/spec_runner/spec_runner.py#L551) | 派生 `(trigger_kinds, registered, err)`；触发枚举唯一来源 |
| `_load_rework_registry()` | [#L572](../../tools/spec_runner/spec_runner.py#L572) | 组合上述两者 |
| `cmd_backflow_audit(args)` | [#L584](../../tools/spec_runner/spec_runner.py#L584) | 待重入/待回写/非法 trigger；exit 1 或 2 |
| `_fork_reg_validate(reg, kinds, registered, args)` | [#L787](../../tools/spec_runner/spec_runner.py#L787) | 写入端 fail-fast 子集 |
| `cmd_fork(args)` | [#L823](../../tools/spec_runner/spec_runner.py#L823) | 复制前 N seq；可选 all-or-none 注册三件 |

### 12.8 LLM 适配器与 run

| 类/函数 | 行 | 行为 |
|---|---|---|
| `LLMAdapter` | [#L645](../../tools/spec_runner/spec_runner.py#L645) | 协议面：`chat` / `endpoint_ready` |
| `NativeHTTPAdapter` | [#L655](../../tools/spec_runner/spec_runner.py#L655) | stdlib urllib；`/v1/models` 预检；`/v1/chat/completions`；超时重试 2 次 |
| `make_adapter(args)` | [#L686](../../tools/spec_runner/spec_runner.py#L686) | 从参数或 `SR_*` 注入；缺失即 exit 2 |
| `cmd_run(args)` | [#L699](../../tools/spec_runner/spec_runner.py#L699) | 新 session 写 session_start；gate 前置；端点预检；prompt/llm_request/llm_response/session_end 入流 |

### 12.9 派生命令

| 函数 | 行 | 行为 |
|---|---|---|
| `cmd_status(args)` | [#L748](../../tools/spec_runner/spec_runner.py#L748) | 每个 session 的 seq_max/末事件/各 gate verdict |
| `cmd_replay(args)` | [#L765](../../tools/spec_runner/spec_runner.py#L765) | seq 从 1 单调、session 一致、llm_request 载荷完整 |

### 12.10 CLI 与自测

| 函数 | 行 | 行为 |
|---|---|---|
| `build_parser()` | [#L880](../../tools/spec_runner/spec_runner.py#L880) | 注册全部子命令 |
| `main(argv=None)` | [#L945](../../tools/spec_runner/spec_runner.py#L945) | 分派；`SessionParseError` 统一报错 exit 1 |
| `run_selftest()` | [#L986](../../tools/spec_runner/spec_runner.py#L986) | 83 项；本仓实测 79/83（4 项依赖上游文档） |

---

## 13. 调用关系速查

```
pre-commit
 ├─ dc_validator.main
 ├─ m7_stats.main
 ├─ repo_stats.main
 ├─ degradation_gate.main
 └─ step_enforce.main
      ├─ spec_map.build_pid_map / parse_progress_rows / changed_pids
      └─ subprocess: spec_runner.py step-gate

console_gen.main
 ├─ spec_map.build_pid_map
 └─ 读 PROGRESS / sessions / spec / CODE_WIKI / hooks / scripts AST

spec_runner_adapter._exec
 └─ subprocess: spec_runner.py <cmd>

sft_decision.main
 └─ spec_runner.EventWriter.append

sft_review.main
 └─ HTTPS: OpenRouter /chat/completions
```
