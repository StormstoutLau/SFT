# 实施文档：data-layer（P1 数据层最小闭环）

---
id: data-layer-IMPLEMENTATION
type: design
version: 1.5
status: draft
date: 2026-12-14
depends: [data-layer-DESIGN, data-layer-RESEARCH]
upstream: null
---

> **Feature**: data-layer · **批次**: P-014 · **档位**: T1
> **创建日期**: 2026-12-10 · **状态**: 草稿 · **Spec 步骤**: Step 5-6（v1.3 = Step 8 回写 · v1.4 = Step 9/10 回写 · v1.5 = 收口第三轮 RULE-5 回写）
> **基于设计**: [DESIGN.md](./DESIGN.md) v1.2（8 阶段 · 13 模块 · I-1~I-14 · 18 条约束）
> **基于调研**: [RESEARCH.md](./RESEARCH.md) v1.3（E1 探针读数 + F4 引用表；v1.3 = Step 10 章节号更正，结论未变）
> **流程权威源**: `F:\Spec_Workflow\SPEC_PROCESS.md` **v1.8.1**（front-matter 实读）；`AGENTS.md` 指针写 v1.7.2 ⇒ **指针漂移**，登记 §13
> **外部复用**: 见 §11（五节完整 —— 本批引入 Data-Juicer / Pandera / sympy / datasets）
> **独立 pass**: 三轮均已执行——第一轮 `--mode design`（15 条发现，判定见 [p014-implementation.adjudication.md](../../docs/reviews/p014-implementation.adjudication.md)）· 第二轮 `--mode implement`（15 条发现 + 总评，判定见 [p014-implementation.adjudication2.md](../../docs/reviews/p014-implementation.adjudication2.md)）· 第三轮 `--mode implement`（收口 Step 10，18 条发现 + 总评，判定见 [p014-implementation.adjudication3.md](../../docs/reviews/p014-implementation.adjudication3.md)）；本档 v1.2 落实第二轮 R1-R16、v1.5 落实第三轮 R1-R13。

## 1. 实施概述

本档把 DESIGN v1.2 的 8 阶段、13 模块、5 组接口、15 条错误处理、14 条不变式、18 条约束落成可编码的实施说明，并按权威源 v1.8.1 的要求补 §11 外部复用五节。

★ **本档不含实现代码，但实现已落地**（v1.5 更正，处置第三轮发现 11）：本档正文只写实施说明；代码在 `pipeline/` 与 `tests/`，Step 9 已落地（8 个阶段模块 + 3 个 lib + 13 个测试文件，143 用例 / 收集 149）。因此正文中的「已跑通 / 实测」表述分两类：① 探针读数（[p014_dj_ops.py](../../tools/probes/p014_dj_ops.py) · [p014_contracts.py](../../tools/probes/p014_contracts.py) 等，独立实测件，不属于 pipeline）；② Step 9/10 的测试与回归读数（§8.1「实际断言数」列 · §8.4 红→绿表 · §8.4 ★ 注 4 全量回归）。★ v1.0-v1.4 此处写「Step 9 才写 `pipeline/` 与 `tests/`…不声称 pipeline 已存在」，Step 9 落地后未同步 ⇒ 本版订正。

★ 本档相对 DESIGN 的**唯一新增实质内容**是 §12 的 9 条派生需求（DR-1~DR-9），全部来自**安装件源码阅读**（§11.2 锚点）。其中四条曾标「需回 DESIGN」：DR-1（去污染 fail-open 路径）· DR-2（归一化口径对齐）· DR-3（`--only` 剥离语义）· DR-8（投影规则）。**Step 8 已全部回写 DESIGN v1.2**（§4.2 两个新签名 + 投影冻结 · §4.4 `--only` 语义 · §7 `error_code` 列与两行新场景 · §8 I-6 / I-8 措辞），本档 v1.3 同步把「回 DESIGN？」列改为「已回 DESIGN v1.2」。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本 | 验证状态 |
|------|------|------|---------|
| 语言 | Python | 3.12.10 | E1：探针 A 段首行 `python = 3.12.10`（§2.4） |
| 虚拟环境 | venv（仓外） | `D:\SFT-env\data-layer` | E1：探针首行 `exe = D:\SFT-env\data-layer\Scripts\python.exe`；仓外以避免污染 `dc_validator` 扫描（RESEARCH §6.2 约束 13） |
| 契约 | pandera | 0.36.0 | E1：import + `validate` + `failure_cases` 探针通过 |
| 清洗/去重/去污染 | py-data-juicer | 1.6.3 | E1：探针 `ALL PROBES PASS` |
| 数据容器 | datasets | 5.2.0 | E1：`Dataset.from_list` / `select` 探针通过 |
| 符号等价 | sympy | 1.14.0 | E1：import 通过；`sympify` 注入风险为 E2 |
| 数值 | pandas / numpy / pyarrow | 3.1.2 / 2.5.5 / 26.0.1 | E1：探针 A 段（§2.4） |
| 并行 | ray | 2.61.0 | E1：DJ 依赖；本批 `num_proc` 显式传值 |
| 测试 | pytest | 9.2.0 | E1：探针 A 段（§2.4；Step 9 使用） |
| 版本指针 | dvc | 3.67.1 | E1：仅 probe，**本批不接入**（G1 ⑨ 未覆盖） |

### 2.2 依赖版本验证

可重放命令（E1）：`D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_impl_checks.py A`，读数落盘 [p014_impl_checks.readings.txt](../../tools/probes/p014_impl_checks.readings.txt)，读取时点 **2026-12-10T10:26:33Z**。下表「索引 LATEST」列 = 该命令内 `pip index versions` 的首行回显（`py-data-juicer (1.6.4)` · `pandera (0.36.0)` · `sympy (1.14.0)` · `datasets (5.2.0)` · `dvc (3.67.1)`，rc 全 0）。

| 依赖 | 声明版本 | 索引 LATEST | 兼容性 | 验证方式 |
|------|---------|----------|--------|---------|
| py-data-juicer | 1.6.3 | **1.6.4** | ⚠ 本批钉 1.6.3，**1.6.4 未装未 probe**（`U-1`） | `pip index versions` |
| pandera | 0.36.0 | 0.36.0 | ✅ | 同上 |
| sympy | 1.14.0 | 1.14.0 | ✅ | 同上 |
| datasets | 5.2.0 | 5.2.0 | ✅ | 同上 |
| dvc | 3.67.1 | 3.67.1 | ✅（不接入） | 同上 |

★ **原始回显（v1.2 补，处置第二轮发现 1）**——命令未加 `--pre`（pip 默认排除 pre-release）；5 条命令 rc 全 0；下列为探针 ③ §A 的**首段逐字回显**（`Available versions` 尾部已截断，完整行见 [p014_impl_checks.readings.txt](../../tools/probes/p014_impl_checks.readings.txt) §A）：

```
pip index versions py-data-juicer: rc=0 | py-data-juicer (1.6.4) || Available versions: 1.6.4, 1.6.3, 1.6.2, 1.6.1, 1.6.0, 1.5.5, …
pip index versions pandera: rc=0 | pandera (0.36.0) || Available versions: 0.36.0, 0.35.0, 0.34.1, …
pip index versions sympy: rc=0 | sympy (1.14.0) || Available versions: 1.14.0, 1.13.3, 1.13.2, …
pip index versions datasets: rc=0 | datasets (5.2.0) || Available versions: 5.2.0, 5.1.0, 5.0.1, …
pip index versions dvc: rc=0 | dvc (3.67.1) || Available versions: 3.67.1, 3.67.0, 3.66.1, …
```

★ **已知边界（v1.2 补）**：① 未加 `--pre` ⇒ pre-release 不在比较范围；② `pip index versions` **不标注 yanked** ⇒ 本批**未核对** 1.6.4 / 0.36.0 等是否为 yanked；③ 索引读数是**时点快照**（2026-12-10T10:26:33Z），非永久事实。


`Requires-Python`（E1，同上探针 A 段读 `importlib.metadata` 的 `Requires-Python` 字段，回显见读数文件 §A）：

| 依赖 | Requires-Python | 对本批的影响 |
|------|----------------|--------------|
| numpy 2.5.5 | `>=3.12` | ★ **决定本批 Python 下限 = 3.12**（非 3.11） |
| pandas 3.1.2 / pyarrow 26.0.1 | `>=3.11` | 已被 numpy 覆盖 |
| py-data-juicer 1.6.3 / pandera 0.36.0 / datasets 5.2.0 / ray 2.61.0 / pytest 9.2.0 | `>=3.10`（DJ 为 `<4,>=3.10`） | 无额外约束 |
| sympy 1.14.0 / dvc 3.67.1 | `>=3.9` | 无额外约束 |

★ **原始读数（v1.2 补，处置第二轮发现 2）**：`importlib.metadata.distribution("numpy").metadata["Requires-Python"]` = **`>=3.12`**（numpy 2.5.5）——探针 ③ §A 回显 `numpy 2.5.5 Requires-Python='>=3.12'`，探针 ④ A 段独立复测 `{'version': '2.5.5', 'Requires-Python': '>=3.12'}`（2026-12-10T10:42:03Z）。第二轮审查称「实为 `>=3.10`」**未附任何读数或元数据出处**，两次 E1 复测**推翻该断言**；§5.1 的「3.11 ❌ 不可声明」与 `U-18` 预案**继续有效**。


### 2.3 文件结构

```
pipeline/
├── __init__.py · models.py · cli.py
├── stages/      normalize · contract · clean · dedup · decontam · verify_math · verify_exec · deliver
├── lib/         dj.py · recheck.py · safe_math.py
├── data/
│   ├── fixtures/   自造合成 fixture（带来源标注）
│   └── out/        本批 fixture 运行的交付物（可复算）
└── manifests/   dataset-manifest.json · quality-report.json
tests/           test_*.py（Step 9 创建）
```

★ 不创建 `training/` · `adapters/` · `evals/` · `releases/` · `ops/`（DESIGN §3.4，总纲 §5.3 明诫不建空壳）。

### 2.4 E1 读数复现清单（v1.1 新增 —— 处置审查发现 1 / 10 / 15）

★ v1.0 全文多处用「E1」标签代替可复现证据。本节把本档引用的**每一条**环境读数钉到「命令 + 产出 + 时点」，读者可自行重放；§9.1 / §9.7 / §11.4 / §11.5 的 E1 标签一律指向本表。

| 读数 | 命令 | 产出 | 时点 |
|---|---|---|---|
| 依赖版本 + `Requires-Python` + 索引 LATEST | `python tools/probes/p014_impl_checks.py A` | [p014_impl_checks.readings.txt](../../tools/probes/p014_impl_checks.readings.txt) §A | 2026-12-10T10:26:33Z |
| 许可证扫描（164 dists · 强/弱 copyleft 两桶 · 反向依赖） | `... p014_impl_checks.py B` | 同上 §B | 同上 |
| 上游测试分发（RECORD tests 段计数） | `... p014_impl_checks.py C` | 同上 §C | 同上 |
| 去污染 canary 自检（DR-1 判据） | `... p014_impl_checks.py D` | 同上 §D | 同上 |
| MinHash `show_num` 覆盖与物化上界（DR-4） | `... p014_impl_checks.py E` | 同上 §E | 同上 |
| stats 复用 vs 剥离重算（DR-3） | `... p014_impl_checks.py F` | 同上 §F | 同上 |
| DJ 算子行为 / 归因 / 顺序敏感性 | `python tools/probes/p014_dj_ops.py` | 探针 `READINGS` 行 | 2026-12-10（RESEARCH / DESIGN 轮） |
| pandera 契约形态（`failure_cases` 列 / 位置索引） | `python tools/probes/p014_contracts.py` | 探针读数 | 2026-12-10 |
| `free_models` 导入 / 调用点全集 | `grep -rn "free_models" <site-packages>/data_juicer` | §3.9 | 2026-12-10 |
| 第二轮审查取证（`Requires-Python` 原始值 / `compute_stats_single` 存在性 / pandera 嵌套 dtype 成员 / 模块顶层 `_install_package` / sympy 候选规模 / 3.12 新增 API） | `python tools/probes/p014_round2_checks.py` | [p014_round2_checks.readings.txt](../../tools/probes/p014_round2_checks.readings.txt) | 2026-12-10T10:42:03Z |
| pandera 引擎层嵌套 dtype 实况（`PythonList` / `ArrowList` / `ArrowStruct` / narwhals 的构造与 validate 行为 + 导入路径弃用警告） | `python tools/probes/p014_pandera_nested.py` | [p014_pandera_nested.readings.txt](../../tools/probes/p014_pandera_nested.readings.txt) | 2026-12-10T10:48:59Z |
| 未守卫导入窗口（shims 安装前导入 `data_juicer.utils.lazy_loader` 的副作用审计） | `python tools/probes/p014_shims_window.py` | [p014_shims_window.readings.txt](../../tools/probes/p014_shims_window.readings.txt) | 2026-12-14T03:19:34Z |

★ 全部命令的解释器 = `D:\SFT-env\data-layer\Scripts\python.exe`（探针首行自报）。本档不引用任何「只在会话里跑过、未落盘」的读数。

★ **v1.5 补（处置第三轮发现 1）**：本表全部读数文件均在 `tools/probes/` 内，随本批收口提交一并入库 ⇒ 收口提交后他人可在同解释器下重放（venv 与缓存路径见 §11.4 回退条）；在此之前「可重放」仅指本机可重放。

## 3. 模块实施

### 3.0 模块总表

| # | 模块 | 落点 | 依赖 | 本档小节 |
|---|------|------|------|---------|
| 1 | normalize | `pipeline/stages/normalize.py` | 标准库 | §3.1 |
| 2 | contract | `pipeline/stages/contract.py` | pandera | §3.2 |
| 3 | clean | `pipeline/stages/clean.py` | `lib.dj` | §3.3 |
| 4 | dedup | `pipeline/stages/dedup.py` | `lib.dj` | §3.4 |
| 5 | decontam | `pipeline/stages/decontam.py` | `lib.dj` · `lib.recheck` | §3.5 |
| 6 | verify_math | `pipeline/stages/verify_math.py` | `lib.safe_math` | §3.6 |
| 7 | verify_exec | `pipeline/stages/verify_exec.py` | 标准库 | §3.7 |
| 8 | deliver | `pipeline/stages/deliver.py` | 标准库 | §3.8 |
| 9 | dj | `pipeline/lib/dj.py` | data_juicer · datasets | §3.9 |
| 10 | recheck | `pipeline/lib/recheck.py` | 标准库 | §3.10 |
| 11 | safe_math | `pipeline/lib/safe_math.py` | sympy | §3.11 |
| 12 | cli | `pipeline/cli.py` | 全部 | §3.12 |
| 13 | tests | `tests/` | pytest | §3.13 |

### 3.1 normalize

- **职责**：BOM / 重复键 / 空白 / 角色序列规范化；不可解析行 reject。message 级自写（RESEARCH §6.2 约束 11：DJ mapper 不回写 `messages`、不折叠内部空白）。
- **签名**：`def run_stage(rows: list[dict], cfg: "StageConfig") -> tuple[list[dict], list["RejectEntry"]]`（与 DESIGN §4.1 统一签名同名且注解写法一致；★ v1.4 更正：v1.0-v1.3 此处误写 `def run(...)`，实现与 DESIGN 均为 `run_stage`，由 `tools/probes/p014_signature_check.py` 机械核出；★ v1.5 补（处置第三轮发现 16）：注解的前向引用引号与 DESIGN §4.1 对齐——机械核验口径 = 参数名 / 种类 / 默认值三元组（不含注解字面量），读数 [p014_signature_check.readings.txt](../../tools/probes/p014_signature_check.readings.txt) 的不一致项 = 0）
- **实施要点**：
  - 逐行 `json.loads`；失败 → reject `reason=unparsable`，evidence 含异常类型 + 原始片段前 200 字符；
  - 缺 `id` / `id` 重复 → reject `missing_id` / `duplicate_id`；重复键以**首次出现**为准（与 DJ 去重「保留首个」同向）；
  - 剥离 BOM（`\ufeff`）、行首尾 `strip()`；**不折叠内部空白**（折叠由 DJ 侧算子负责，避免语义叠加）;
  - `messages` 非空、每条含 `role` ∈ {system,user,assistant,tool}、`content` 为 `str`，否则 reject `bad_role_sequence`；
  - 返回新 dict，不原地修改（§4.1 约定）；
  - ★ **不做投影**：投影在 `lib/dj.py::project_text`（DR-8）。
- **低效操作排除**：`id` 去重用 dict（O(n)），不用 list 查重（O(n²)）。

### 3.2 contract

- **职责**：Pandera object 列 + 自定义 `Check`；`failure_cases` → `ids` 映射。
- **签名**：同 §4.1 统一签名。
- **实施要点**：
  - **必须 `import pandera.pandas as pa`**（顶层 `import pandera` 触发 FutureWarning；DESIGN §10.1 约束 11，E1）；
  - ★ **导入路径判据的读数（v1.2 补，探针 ⑤ G 段）**：子进程复现——顶层 `import pandera as pa` 后构造 `DataFrameSchema` ⇒ rc=0 且 stderr 含 `FutureWarning: Importing pandas-specific classes and functions from the top-level pandera module will be removed in a future version of pandera`；改用 `import pandera.pandas as pa` ⇒ rc=0 且**无**该警告 ⇒ 上一条的判据由「E1 标签」升级为可重放读数（2026-12-10T10:48:59Z）；
  - 嵌套字段（`messages` / `tools` / `source` / `verifier`）用 object 列 + 自定义 `Check`；★ **精确表述（v1.2 订正，处置第二轮发现 3）**：v1.1 写「pandera 0.36.0 无 List / Struct / Array 构造器」**不准确**——探针 ⑤（[p014_pandera_nested.py](../../tools/probes/p014_pandera_nested.py)，读数 [p014_pandera_nested.readings.txt](../../tools/probes/p014_pandera_nested.readings.txt)，2026-12-10T10:48:59Z）实测：`pandera.dtypes` **确实没有** List / Struct / Array（首字母大写名 40 个 · 全部非下划线名 62 个，两种口径命中均 = 空），但**引擎层有**——`pandas_engine` = `ArrowList` · `ArrowStruct` · `PythonList`，`narwhals_engine` = `List` · `Struct`，`polars_engine` 不可用（polars 未安装）。**为何仍不用**：`PythonList` 只判「是不是 list」（`list[dict]` 与 `list[int]` 均 validate 通过，`str` 才报 `SchemaError: expected series 'messages' to have type <class 'list'>, got str`）⇒ **元素 schema 完全不受检**；`ArrowList` 固定为 `list<item: string>` 的 pyarrow dtype（object 列报 `got object`；`list<item: struct<role: string, content: string>>` 的 ArrowDtype 列报 `got list<item: struct<role: string, content: string>>`）⇒ **无法表达 `messages` 的元素结构**；`ArrowStruct` 为空 struct（object 列报 `got object`）；narwhals 的 `List` / `Struct` 在**构造期**即抛 `TypeError: dtype '<class 'pandera.engines.narwhals_engine.List'>' not understood` ⇒ 三者都不可用，故仍用 object 列 + 自定义 `Check`；真嵌套 schema 需 ArrowDtype + 自写 engine，**本批未评估**，登记 `U-22`；
  - `failure_cases` 列 = `schema_context / column / check / check_number / failure_case / index`，`index` 为**位置索引**（E1）⇒ 自建 `ids = [r["id"] for r in rows]` 并断言 `len(ids) == len(df)`；越界 → 退出码 2；
  - evidence = `{column, check, failure_case, index, id}`，**不得**塞整行（I-13）。
- **低效操作排除**：一次 `validate` + 一次 `failure_cases` 提取，不逐行 validate。

### 3.3 clean

- **职责**：长度过滤。
- **实施要点**：
  - `make_op(TextLengthFilter, min_len=cfg.min_len)`（经 `lib.dj`，强制 shims + 显式 `num_proc`）；
  - 两遍：`op.run(ds, reduce=False)` 取 stats、`op.run(ds, reduce=True)` 取 kept（与探针 L337-345 同法）；
  - ★ **`text_len` 口径 = `text_key` 投影文本的字符数**（`text_length_filter.py` L45），**不是** `messages` 总长（DR-7）；
  - ★ 区间**双闭**（`base_op.py` L825-827 / L860-861 / L898-904）⇒ 边界 fixture 取 `min_len - 1`（删）与 `min_len`（留）；
  - evidence = `{"text_len": int, "min_len": int}`，从 `__dj__stats__` 取，不取整行；
  - ★ stats 复用：行内已有 `__dj__stats__.text_len` 时算子**不重算**（L42-43）⇒ `--only clean` 必须先剥离内部列（DR-3）。
- **低效操作排除**：两遍全量 pass 是 DJ 既定用法；不逐行调 op。

### 3.4 dedup

- **职责**：精确 + MinHash 去重、归因、簇外溢。
- **实施要点**：
  - 精确：`make_op(DocumentDeduplicator, lowercase=True, ignore_non_character=True)`；`hashed = op.run(ds, reduce=False)` 后**直接调** `op.process(hashed, show_num=0)`——`run(reduce=True)` 在无 tracer 时传 `show_num=0`，`dup_pairs` 必为空（`base_op.py` L1037-1040）；
  - 精确归因用 `__dj__hash` 等值自建：`dup_pairs` 每 hash **最多 2 成员**（`document_deduplicator.py` L101）且只取按簇大小排序的前 `show_num` 个簇（L89-93）⇒ 不可作归因源（与 DESIGN §2.1 一致，此处补源码锚点）；
  - MinHash：`make_op(DocumentMinhashDeduplicator, tokenization="character", window_size=5, num_permutations=64, ...)`（参数同探针 L398-400）；**必须传 `show_num=len(hashed)`**——`dup_pairs` 按**簇数** break（L385-386），`len(dataset) >= 簇数` 恒成立（DR-4）；★ **上界实测（v1.1 补，探针 E 段，26 行 / 2 簇）**：`show_num=len(dataset)` → 簇 2 · 物化 24 行 · `dup_pairs` JSON 2387 B · `dropped=22` · 漏记 `[]`；`show_num=1` → 簇 1 · 物化 2 行 · **漏记 21 条**（证 DR-4 必要）。物化上界 = O(dropped) 整行 dict（L379-384）⇒ 真实规模未验，登记 `U-19`；
  - 簇成员 ≤ 32 进 `cluster`；超限写 `reject-log.overflow/<stage>-<id>.json`，`cluster` 只存代表 id + `evidence.overflow_ref`（DESIGN §6.2）；
  - ★ **单簇大成员的内存尖峰（v1.2 补，处置第二轮发现 6；v1.4 更正）**：`dup_pairs` 存**整行 dict**（L379-384），`show_num` 是**簇数**上限（L385-386）⇒ 物化量 = O(Σ簇成员)，**单簇成员数无上界**；且该物化发生在 **DJ 内部**，**不受 I-13 约束**（I-13 只管我们写出的 evidence）。缓解三条：① **精确**去重归因不依赖 `dup_pairs`（`__dj__hash` 等值自建）⇒ 精确侧 `dup_pairs` 仅作诊断；★ **v1.4 更正**：MinHash 侧归因**确实读** `dup_pairs`（`pipeline/stages/dedup.py` 的簇成员列表即归因源）⇒ v1.2「归因不依赖 `dup_pairs`」只对精确去重成立；② evidence 侧由 DESIGN §6.2 簇外溢兜底（>32 成员只写代表 id + `cluster_size` + `overflow_ref`）；③ ★ **v1.4 更正**：`max_cluster_size` **不进** quality-report（DESIGN §6.4 钉死 9 指标，实现未写该字段）⇒ 改由 reject-log 的 `evidence.cluster_size` 取最大值，读数见 CHECKLIST §6。★ **上界仍未验**：本批 fixture 读数为 26 行 / 2 簇 / 物化 24 行 / 2387 B，**不代表真实规模** ⇒ `U-19` 细化，**不得声称已限**；
  - ★ evidence 只取 `id` / `cluster_size` / `kept_id` / 成员 id 列表——`dup_pairs` 存的是**整行 dict**（L379-384），整行入 evidence 会破 I-13 且内存 O(dropped)（DR-6）；
  - ★ **归因先于剔除**（I-3）：先落 reject 条目，再 `remove_columns`。
- **低效操作排除**：hash 列一次读取（DJ L84）；MinHash 聚类由 DJ 一次 UnionFind 完成，不自建 LSH。

### 3.5 decontam

- **职责**：DJ 污染过滤 + 独立复核。
- **实施要点**：
  - `make_op(BenchmarkContaminationFilter, benchmark_path=cfg.bench, ngram_size=13, tokenization="char", threshold=0.0)`（与探针 L347-348 一致）；
  - ★★ **fail-open 防护（DR-1，v1.1 改判据）**：构造后跑 **canary 自检**——取 bench 文件首条文本作 canary，构造 `{"text": canary, Fields.stats: {}}` 调**公开方法** `op.compute_stats_single(sample)`，断言 `stats[op.contamination_ratio_key] > 0`，否则 fail-closed（退出码 1 + `error_code=E_DECONTAM_INDEX_EMPTY`，不写交付物）。★ **判据不得读私有属性 `op._index`**（v1.0 写法已废：私有属性无稳定接口，上游重命名即碎）；`getattr(op, "_index", None).size` 仅作**诊断值**写日志。依据：benchmark_path 为空 / 无可用文本 / 全部文档短于 `ngram_size` 时算子**保留全部样本**（L131-138 / L147-151 / L153-163），且 `_count_hits` 在空索引时直接返回 0（L284），上游只发 WARNING（实测回显：`no 13-gram could be built ... will keep everything`）——静默「0 命中」会直接伪造 G1 ⑤。实测（探针 D 段）：正常 bench → canary `ratio=1.0 / hits=49`；全短 bench → `ratio=0.0 / hits=0`（诊断 `op._index.size` = 49 / 0，与判据一致）；
  - stats 键复用（L296-297）：同一 `contamination_ratio` 键不得被两个 filter 复用（DJ docstring L94-99）；本批只跑一个 benchmark；
  - ★ **`compute_stats_single` 源码锚点（v1.2 补，处置第二轮发现 4 / 总评）**：`data_juicer/ops/filter/benchmark_contamination_filter.py` **L294-L309**（16 行），签名 `(self, sample, context=False)`，**本类自定义**（`vars(cls)` 内 `compute_stats*` 仅 `compute_stats_single`），公开名（无前导下划线）；探针 ④ B 段（2026-12-10T10:42:03Z）与探针 ③ D 段两次实测调用成功（正常 bench `canary ratio=1.0 hits=49` · 空索引 `ratio=0.0 hits=0`）。★ 第二轮审查总评称「该方法不存在、必崩、唯一硬缺陷」**未附任何读数**，本轮 E1 复测**推翻该断言**；§11.2 已补具名锚点行。
  - evidence = `{contamination_ngram_count, contamination_ratio, ngram_size, threshold, recheck}`；
  - 交付前独立复核：`lib.recheck.contamination_hits(delivered, bench)` 必须为空（I-6）。
- **低效操作排除**：索引在 op 构造时一次构建（`np.unique` 排序数组），查询 O(k log N)（L287）。

### 3.6 verify_math

- **职责**：AST 白名单解析 + 符号/数值等价。
- **实施要点**：白名单按 DESIGN §4.3 **全量枚举**实现（节点 / 二元 / 一元 / 比较 / 字面量 / 函数 / 符号）；判定路径 `symbolic` / `numeric-fallback` / `not-numeric` / `parse-error`；parse-error 的 evidence **必须点名 token 与 AST 节点类型**（区分「白名单漏配」与「样本写错」）；
  - ★ **禁止 `sympify` 处理模型输出**（I-7；E2 实测可执行注入代码）。
- **低效操作排除**：白名单用 `frozenset` 查表；不做 `sympy.simplify` 全量化简，仅在 `equals` 失败时走数值兜底。

### 3.7 verify_exec

- **职责**：限时 / 隔离 cwd / socket 守卫的子进程执行。
- **实施要点**：`subprocess.run([sys.executable, "-c", code], timeout=10, cwd=新建空临时目录, env=最小 env)`；env 只留 `PYTHONHASHSEED=0` + `PYTHONIOENCODING=utf-8`，**不继承代理变量**；★ **socket 守卫（v1.1 可判化）**：守卫代码由 runner 注入**子进程** `-c` 脚本的**最前面**（`import socket` 之后、用户代码之前），把 `socket.socket` / `socket.create_connection` / `socket.getaddrinfo` 换成抛 `RuntimeError("network disabled")`；作用域 = **仅该子进程**（父进程与其它线程不受影响）；判据 = 单测「子进程内 `socket.create_connection(("example.com", 80))` 必抛 `RuntimeError`」；★ **已知绕过路径如实登记**（`os.system` · C 扩展 · 子进程再起 Python · 直接读写 socket fd）⇒ 守卫是**约定级**防护，**不是** OS 级沙箱，不得声称已隔离；
  - evidence = `{timeout_s, cwd_isolated, network_guard, exit_code, stdout_tail, stderr_tail}`，tail 各截断 ≤ 2 KiB（守 I-13）；
  - ★ **不得声称内存或 CPU 硬限**（`U-13`；Windows 无 `resource`，只靠 wall timeout 兜底）；
  - ★ socket 守卫**不是 OS 级沙箱**（DESIGN §7）。
  - ★ **已知限制显式登记（v1.2 补，处置第二轮发现 8）**：守卫**不拦截** ① 子进程再起 Python（`subprocess.run([sys.executable, "-c", "import socket; socket.create_connection(...)"])`）② `os.system` ③ C 扩展 ④ 直接读写 socket fd ⇒ I-8 的判据改写为「约定级守卫 + 已知绕过清单」，**不是**「网络已隔离」；缺口登记 `U-23`；真实隔离需 OS 级沙箱（Windows 无 `resource`），本批不做。
  - ★ **判据落点（v1.5 补，处置第三轮发现 6）**：守卫判据落在 `tests/test_verify_exec.py::test_socket_guard_blocks_and_parent_unaffected`（子进程被拦 · 父进程不受影响）· `::test_socket_guard_runs_before_user_code`（守卫先于用户代码）· `::test_socket_guard_raises_runtime_error`（抛 `RuntimeError`）；逐命令命中读数见 [p014_checklist_selectors.readings.txt](../../tools/probes/p014_checklist_selectors.readings.txt) §2.7（3 用例）。
- **低效操作排除**：不池化子进程（隔离语义优先）；输出截断避免大对象。

### 3.8 deliver

- **职责**：写三件交付物 + 交付前断言。
- **实施要点**：
  - **先断言后写盘**：I-1 / I-2 / I-3 / I-5 / I-6 / I-13 六条任一失败 → 退出码 1 且**不写交付物**；
  - manifest 13 键（DESIGN §6.3 的 12 字段 + `projection`）：`pii = {"status": "not-run", "reason": "P1 范围外，见 RESEARCH U-3"}`；`contamination = {"delivered_hits": 0, "recheck": "independent", "input_hits": "not-computed"}`；
  - quality-report 9 指标（DESIGN §6.4），口径按 I-14：`duplicate_rate` = 去重阶段删除数 / 去重阶段输入数；`input_contamination_hits = not-computed`；`pii_findings` / `human_agreement` = `not-computable`；另含 `notes`（各指标口径说明）与 `exec_guard`（守卫声明 + 已知绕过清单）两个**实现附加键**，不属 9 指标（★ v1.4 补记）；
  - `assert_no_internal_columns` 在写盘前调用（I-3）。
- **低效操作排除**：sha256 流式一次计算；交付物一次序列化。

### 3.9 `lib/dj.py`

- **职责**：shims、显式 `num_proc`、Dataset 互转、内部列剔除、投影。
- **实施要点**：
  - `install_shims()`：`ll.LazyLoader._install_package` 用 **`classmethod` 包装**抛 `ImportError`（`lazy_loader.py` L281-282 是 classmethod；探针 L34-38 同法）；`base_op.free_models = lambda *a, **k: None`——`base_op` 内 `free_models()` 共 **6 处调用点**（L810 / L975 / L1043 / L1085 / L1130 / L1193），全部走模块全局名（导入自 `model_utils` L2336）⇒ 置空覆盖全部；幂等（模块级标志）；★ **覆盖面实测（v1.1 补，处置审查发现 4）**：`grep -rn "free_models" <site-packages>/data_juicer` 全量命中 **10 行** = 定义 1（`utils/model_utils.py` L2336）+ import 2（`ops/base_op.py` L10 · `utils/unittest_utils.py` L14）+ 调用 6（**全部**在 `ops/base_op.py`）+ 上游测试内调用 2（`unittest_utils.py` L98 / L165）⇒ 运行时 6 处调用点**全部**被 `base_op.free_models` 置空覆盖；★ 边界：`utils/unittest_utils.py` 自带 `from ... import free_models` 绑定，**本批不 import 该模块**；若未来引入，须在 `install_shims()` 内另行置空 `unittest_utils.free_models`；
  - `assert_shims_installed()`：未装即 `RuntimeError`；
  - ★ **防御式二次置空（v1.2 补，处置第二轮发现 5）**：`install_shims()` 末尾遍历 `sys.modules`，若 `data_juicer.utils.unittest_utils` **已被 import**，一并把该模块的 `free_models` 置空（该模块 L14 是 `from ... import free_models`，导入时绑定原函数对象，事后置 `base_op.free_models` 对它**无效**）；判据 = 运行时断言 `"data_juicer.utils.unittest_utils" not in sys.modules`（本批应恒成立）+ 静态扫描 `grep -rn "unittest_utils" pipeline/` 命中 = 0；
  - ★ **shims 时序的静态保证（v1.2 补，处置第二轮发现 11）**：探针 ④ D 段对 `data_juicer` 全量 ast 扫描——`_install_package` 与 `LazyLoader(` 共 **267 处出现**，其中**模块顶层调用点 = 0**（全部位于函数 / 类体内）⇒ 「`lib/dj.py` 顶层先 `install_shims()` 再 import」确实足以阻断 import 期自动安装；该静态读数**取代** v1.1 仅靠运行时 `"torch" not in sys.modules` 的事后验证；
  - `explicit_num_proc(n)`：`1 <= n <= os.cpu_count()`，否则 `ValueError`（不传时 DJ 自动取 16 ⇒ 读数不可复现）；
  - `make_op(factory, **kwargs)`：**唯一** op 构造入口，先 `assert_shims_installed()` 再注入 `explicit_num_proc()`；★ **「唯一性」的机械判据（v1.1 补，处置审查总评 3）**：Python 无私有强制，`make_op` 唯一性靠自觉 ⇒ 补**静态扫描门禁**（Step 9 落地，命令见 §8.1）：`grep -rn "data_juicer" pipeline/stages/ pipeline/lib/recheck.py` 命中数必须为 **0**（唯一允许 import `data_juicer` 的位置是 `pipeline/lib/dj.py`）；命中 > 0 即门禁失败；
  - ★ **shims 时序（v1.1 补，处置审查总评 2；v1.5 按第三轮发现 7 / 15 / 总评定正为实测口径）**：`install_shims()` 的守卫**不是**「先于任何 `data_juicer` 子模块被导入」——`_guard_lazy_loader()` 自身第一行就 `_import("data_juicer.utils.lazy_loader")`（`pipeline/lib/dj.py` L56-57），即存在一个**确定的未守卫导入窗口**，窗口内只含 `data_juicer` 包与 `data_juicer.utils.*` 共 11 个模块。窗口无安装副作用的读数两条：① **E1 静态**——`data_juicer` 全量 ast 扫描：`_install_package` 与 `LazyLoader(` 共 267 处出现，**模块顶层调用点 = 0**（探针 ④ D 段）；② **E2 运行时**——裸解释器（**不装 shims**）导入该模块并挂审计钩子监视 `subprocess.Popen` / `os.system` / `os.exec` / `os.posix_spawn` / `socket.connect` / `socket.getaddrinfo` / `socket.gethostbyname` / `urllib.Request` / `http.client.connect` ⇒ **事件数 = 0** 且 `torch in sys.modules = False`（探针 ⑥，2026-12-14T03:19:34Z，读数见 §2.4）。★ 守卫仍然必要：`_install_package` 一旦被调用确会下载（探针观测 120.9 MiB），但触发点在**使用期**（构造并使用 LazyLoader 实例）而非 import 期。实施约束：`pipeline/lib/dj.py` **模块顶层第一件事**就是 `install_shims()`，其后才 `import data_juicer...`；判据二条：① **静态**——`ast` 解析 `lib/dj.py`，断言 `install_shims()` 调用行号 < 首个 `import data_juicer` 语句行号；★ **盲区如实登记**——该判据只匹配 `ast.Import` / `ast.ImportFrom`，**看不见** `importlib.import_module`，因此它证明的是「顶层 import 语句排在守卫之后」，**不是**「守卫先于任何 data_juicer 导入」；② **运行时**——全流程跑完 `assert "torch" not in sys.modules`（探针已实测 `torch in sys.modules: False`）。★ **不写「先 import 再 install」的负向测试**（会真实触发下载污染环境）；
  - `to_dataset` / `from_dataset`；`project_text(record)`（DR-8，★ v1.1 给**临时默认**见下）；`strip_internal_columns(ds)`（DR-3，v1.1 新增）；`assert_no_internal_columns(rows)` 按前缀 `__dj__`（`constant.py` L13 `DEFAULT_PREFIX`）。
  - ★ **投影规则（v1.3：已由 DESIGN v1.2 §4.2 冻结为 `role-content-newline-v1`，不再是 provisional）**：`project_text(record)` = 按 `messages` 顺序取每条 `f"{role}: {content}"`，以 `\n` 连接；**不含** `tools` / `source` / `verifier` 字段（`content` 非 `str` 的行已在 normalize 阶段 reject）。manifest 记 `projection: "role-content-newline-v1"`，quality-report 同步该串；★ 冻结依据见 [DESIGN §4.2](./DESIGN.md)，本档不得再写 `provisional`。
  - ★ **投影消歧（v1.2 补，处置第二轮发现 12；v1.3 升为冻结规则的一部分）**：为使换行符**只可能出现在消息边界**，`project_text` 先把每条 `content` 内的反斜杠与换行转义为字面量（`content.replace("\\", "\\\\").replace("\n", "\\n")`），再以换行符连接各条 `f"{role}: {content}"`；`role` 只取白名单（`system` / `user` / `assistant` / `tool`），非法 role 在 normalize 阶段 reject。判据 = 单测「含换行的 `content` 投影后，文本中的换行符个数 == 消息条数 − 1」；该判据写入 §8.1 的 `lib/dj` 断言点。
- **低效操作排除**：`to_dataset` 一次 `Dataset.from_list`，不逐行 append。

### 3.10 `lib/recheck.py`

- **职责**：交付集独立去污染复核。
- **实施要点**：
  - **不得** import `data_juicer` / `datasets` / `pipeline.lib.dj`（I-6）；
  - 算法 = 后缀数组 n-gram 匹配（与 DJ 的 blake2b hash 索引 + `searchsorted` 不同算法）；
  - ★ **归一化必须与 DJ 对齐**（DR-2）：NFKC + lowercase + `\s+`→单空格 + `strip()` + char tokenization + `ngram_size=13`（`benchmark_contamination_filter.py` L241-256）；算法不同但**口径必须相同**，否则「0 命中」不可比；
  - `assert_recheck_independence()`：静态读本模块源码，断言 (a) 无 `data_juicer` / `datasets` import (b) 无 `pipeline.lib.dj` (c) 存在后缀数组实现；交付前由 cli 调用。
  - ★ **归一化必须自写 + 交叉验证（v1.2 补，处置第二轮发现 7）**：口径对齐（DR-2）**不等于**代码共享——`lib/recheck.py` 的 NFKC / lowercase / 空白折叠 / `strip()` / char tokenization **全部自写**，**不得** import DJ 的任何归一化函数（`assert_recheck_independence()` 增加该条静态断言：源码内不得出现 `data_juicer` / `datasets` / `pipeline.lib.dj` 的任何符号）。★ **交叉验证判据**（防「同构算法复现同一 bug」）：在 fixture 上分别取 DJ 索引与 recheck 索引的 13-gram 集合，断言**集合相等**；不等即 fail-closed（退出码 1 + `error_code=E_RECHECK_NGRAM_MISMATCH`）。⇒ I-6 第 3 条「算法不同」的可判形式 = 「不共享代码 + n-gram 集合交叉验证通过」，而非「后缀数组 vs hash 索引」这一实现差异；
  - ★ **判据落点（v1.5 补，处置第三轮发现 8 / 10）**：交叉验证两条判据落在 `tests/test_recheck.py::test_ngram_cross_validation_sets_equal`（DJ 索引与 recheck 索引的 13-gram 集合相等）· `::test_ngram_cross_validation_detects_drift`（人为漂移必被检出）；归一化口径对齐落在 `::test_normalize_five_items_alignment` · `::test_normalize_ngram_hashes_match_dj`；独立性静态断言落在 `::test_independence_static_gate` · `::test_independence_negative_control`。逐命令命中读数见 [p014_checklist_selectors.readings.txt](../../tools/probes/p014_checklist_selectors.readings.txt) §2.10（6 用例）。
- **低效操作排除**：bench n-gram 一次构建；查询用二分而非逐 n-gram `in`。

### 3.11 `lib/safe_math.py`

- **职责**：AST 白名单解析 + 符号等价 + 数值兜底。
- **实施要点**：名称正则 `^[A-Za-z_][A-Za-z0-9_]*$` 且须在白名单内；字面量只收 `type(value) is int` 或 `is float`（`1_000` / `1e-9` 在 AST 层即 int/float Constant，无需特判；复数 / 字符串 / 字节 / bool 一律拒绝）；`is_equivalent(a, b, *, numeric_tol=1e-9) -> (bool, path)`。
- ★ **白名单边界（v1.1 补，处置审查发现 6）**：显式**拒绝** `floor` / `ceil` / `round` / `min` / `max` / `sum`（DESIGN §4.3 白名单内不含）。理由三条：① 整数截断类（floor / ceil / round）引入「符号等价但数值不等」的双解，破坏 `symbolic` 与 `numeric-fallback` 两路可比性；② 聚合类（min / max / sum）语义随参数个数变化，AST 层无法静态定型；③ 本批 fixture 不含这些函数，判 `parse-error` 并**点名 token** 比放宽白名单更安全。
- ★ **扩充流程（口径钉死）**：以 reject-log 中 `reason=parse-error` 的 `evidence.token` **字符串聚合计数**，**同一 token ≥ 2 次**且属数学函数 ⇒ 改 DESIGN §4.3 白名单（**必须同时改文档**，禁止只改代码）并重跑 `tests/test_safe_math.py`；计数 < 2 的 token 视为样本写错，**不扩充**。
- **低效操作排除**：同 §3.6。

### 3.12 `pipeline/cli.py`

- **职责**：参数、阶段编排、断言、退出码。
- **实施要点**：入口置于 `if __name__ == "__main__":` 守卫内（I-9）；阶段顺序读模块常量 `STAGE_ORDER`（改它必须重跑 I-1 / I-2 与用例 C）；参数 `--input / --bench / --out / --num-proc / --attribution-timeout（默认 300 s）/ --only <stage>`；退出码 0 / 1 / 2 / 3（DESIGN §7）；
  - ★ `--only <stage>` 复跑**剥离路径（v1.1 补，处置审查发现 13）**：由 **cli 在构造该阶段之前**调用 `lib.dj.strip_internal_columns(ds)`（剔除全部 `__dj__*` 列）；阶段内部**不**剥离；剥离后 stats 缺失由算子重算（四个算子均**仅在键已存在时复用**：`text_length_filter.py` L42-43 · `benchmark_contamination_filter.py` L296-297 · `document_minhash_deduplicator.py` L294-295 · `document_deduplicator.py` L54-55）；归因仍读**阶段产出后**的 `__dj__hash`（DR-5），交付前再调一次 `assert_no_internal_columns`（I-3）。实测（探针 F 段）：陈旧 `text_len=999`（真实 2 字符）⇒ 样本**被保留**；剥离 `__dj__stats__` 后 ⇒ **被删除**；
  - 归因断言超时 / OOM → 退出码 2 且不写交付物（DESIGN §7）。
- **低效操作排除**：阶段间只传行列表，不重复序列化。

### 3.13 `tests/`

- **职责**：红→绿、fixture、I-1 / I-2 / I-13 / I-14 断言。
- ★ **本档不预写测试代码，但测试代码已落地**（v1.5 更正，处置第三轮发现 11）：测试设计见 §8；代码在 Step 9 落地 = `tests/` 下 13 个文件（143 用例 / 收集 149，机械重数见 §8.1，实际红→绿读数见 §8.4）。v1.0-v1.4 此处写「代码在 Step 9 落地」，Step 9 完成后未同步 ⇒ 本版订正。

## 4. 接口实施

### 4.1 阶段统一签名

```python
StageFn = Callable[[list[dict], "StageConfig"], tuple[list[dict], list["RejectEntry"]]]

def run_stage(rows: list[dict], cfg: "StageConfig") -> tuple[list[dict], list["RejectEntry"]]:
    """单阶段：输入行 → (保留行, 拒绝条目)。"""
```

实施注意（与 DESIGN §4.1 一致）：不得原地改输入行；保留行保持输入顺序；每条 `RejectEntry.evidence` 非空且序列化 ≤ 64 KiB；依赖位置索引的阶段必须自建 `ids` 并断言长度；阶段异常由 cli 转退出码 2，不静默吞。

### 4.2 `lib/dj.py`

```python
def install_shims() -> None: ...
def assert_shims_installed() -> None: ...
def explicit_num_proc(n: int = 1) -> dict[str, int]: ...
def make_op(factory, **kwargs): ...
def to_dataset(rows: list[dict], text_key: str) -> "Dataset": ...
def from_dataset(ds: "Dataset") -> list[dict]: ...
def assert_no_internal_columns(rows: list[dict]) -> None: ...
def strip_internal_columns(ds: "Dataset") -> "Dataset": ...   # DR-3 新增（v1.1）；DESIGN v1.2 §4.2 已回写
def project_text(record: dict) -> str: ...          # DR-8 新增；DESIGN v1.2 §4.2 已冻结为 role-content-newline-v1
```

### 4.3 `lib/safe_math.py`

```python
def safe_parse(expr: str) -> "sp.Expr": ...
def is_equivalent(a: str, b: str, *, numeric_tol: float = 1e-9) -> tuple[bool, str]: ...
```

### 4.4 `pipeline/cli.py`

```python
def main(argv: list[str] | None = None) -> int: ...
```

### 4.5 `lib/recheck.py`

```python
def contamination_hits(rows: list[dict], bench_path: str, *, ngram_size: int = 13) -> list[str]: ...
def assert_recheck_independence() -> None: ...
```

**签名一致性**：§4.1-§4.5 与 DESIGN **v1.2** §4.1-§4.5 逐条一致（含 v1.2 回写的 `strip_internal_columns` 与 `project_text`）⇒ 本档不再有 DESIGN 未定义的签名。DJ 侧被调签名已读源码确认：`process(dataset, show_num=0)`、`compute_stats_single(sample, context=False)`、`get_keep_boolean(val, min_val=None, max_val=None)`。

## 5. 兼容性

### 5.1 Python 版本

| Python | 支持 | 说明 |
|--------|------|------|
| 3.12.10 | ✅ 实测 | 本批 venv（E1） |
| 3.12.x | ✅ 声明 | **下限由 numpy 2.5.5 `Requires-Python >=3.12` 决定**（E1 METADATA） |
| 3.11 | ❌ 不可声明 | numpy 2.5.5 不支持；须换 numpy 版本（`U-18`） |

★ **3.11 预案（v1.1 补，处置审查发现 14）**：若出现「必须跑 3.11」的硬约束，唯一路径 = 降 numpy（如 `numpy<2.5` 候选）并**重跑**探针 A 段（`Requires-Python` 全表）+ `p014_dj_ops.py` + `p014_contracts.py`；本批**未评估**该组合，**不预写「可行」**（并入 `U-18`）。

**stdlib API 下限检查**（Step 6 第 2 条，M6 `Decimal.ulp` 教训同类）：本批使用的标准库 = `ast` · `dataclasses` · `hashlib` · `json` · `os` · `pathlib` · `re` · `socket` · `subprocess` · `sys` · `tempfile` · `unicodedata` · `importlib.metadata`，全部在 3.12 可用；**不使用 3.13+ 才引入的 API**。★ **订正（v1.2，处置第二轮发现 15）**：v1.1 把 `itertools.batched` · `pathlib.Path.walk` · `typing.override` 列为「3.12 之后才引入」**有误**——三者均为 **3.12 新增**，本解释器（3.12.10）实测**全部可用**（探针 ④ F 段）；本批**主动不用**属自限制（避免在 3.12.x 边界上踩行为差异），**不是**必要性限制。⚠ 未在 3.12 以外的解释器实测。

### 5.2 依赖兼容

| 组合 | 兼容性 | 验证 |
|------|--------|------|
| py-data-juicer 1.6.3 + datasets 5.2.0 + pandas 3.1.2 | ✅ | `python tools/probes/p014_dj_ops.py` → `ALL PROBES PASS`（E1，2026-12-10）+ `python tools/probes/p014_impl_checks.py A`（版本 / `Requires-Python` 读数，§2.4） |
| pandera 0.36.0 + pandas 3.1.2 | ✅ | `python tools/probes/p014_contracts.py`（契约形态）+ `python tools/probes/p014_pandera_nested.py`（引擎层嵌套 dtype + 导入路径警告，§2.4） |
| sympy 1.14.0（仅构造器，不用 `sympify` 解析模型输出） | ✅ | import + E2 注入哨兵：`tests/test_verify_math.py::test_injection_not_executed`（2 参数）· `::test_static_no_sympify_in_pipeline`（§2.6 逐命令命中 3 用例） |
| py-data-juicer 1.6.4 | **未验** | `U-1` |

★ **v1.5 补（处置第三轮发现 17）**：本表「验证」列原只写结论标签（`ALL PROBES PASS` / 契约探针通过 / E2 注入哨兵），未给脚本名与时点 ⇒ 本版补命令与读数锚点，全部回指 §2.4 或 §8.1。

### 5.3 向后兼容

本批无既有 pipeline ⇒ **无向后兼容面**。破坏性变更面两条：(a) `STAGE_ORDER` 变更（须重跑 I-1 / I-2 + 用例 C）；(b) DJ 1.6.3 → 1.6.4 升级（须重跑两探针 + 全部用例）。

## 6. 错误处理实施

| 场景（DESIGN §7） | 实施位置 | 退出码 | `error_code`（v1.1 新增） |
|---|---|---|---|
| 交付成功 | `stages/deliver.py` | 0 | — |
| 覆盖率断言失败（dropped ⊄ 已归因） | `stages/deliver.py`（fail-closed，不写交付物） | 1 | `E_ATTR_COVERAGE` |
| 同一 id 出现在两个阶段 reject | `stages/deliver.py` | 1 | `E_ATTR_DUP_ID` |
| 交付集 schema 复算 < 1.0 | `stages/deliver.py` | 1 | `E_SCHEMA_RECHECK` |
| 交付集独立复核命中 > 0 | `stages/deliver.py` + `lib/recheck.py` | 1 | `E_CONTAM_LEAK` |
| recheck 与 DJ 的 13-gram 集合交叉验证不一致（v1.2 新增） | `stages/decontam.py` + `lib/recheck.py` | 1 | `E_RECHECK_NGRAM_MISMATCH` |
| 单条 evidence 超 64 KiB 且未外溢 | `stages/deliver.py` | 1 | `E_EVIDENCE_OVERSIZE` |
| **去污染 canary 自检失败（索引为空 / fail-open 路径）** | `stages/decontam.py`（DR-1，v1.1 改判据） | 1 | `E_DECONTAM_INDEX_EMPTY` |
| 依赖缺失 / 触发自动安装 | `lib/dj.py::install_shims`（抛 ImportError） | 2 | `E_DEP_MISSING` |
| 归因断言超时 / OOM | `cli.py`（`--attribution-timeout`） | 2 | `E_ATTR_TIMEOUT` |
| 契约 `failure_cases.index` 越界 | `stages/contract.py` | 2 | `E_CONTRACT_INDEX` |
| 用法错误 | `cli.py`（argparse） | 3 | `E_USAGE` |
| exec 超时 / 子进程异常 | `stages/verify_exec.py`（reject，evidence 含判定参数） | 0 | —（reject，非失败） |
| math_eq 解析失败 | `stages/verify_math.py`（reject，evidence 点名 token） | 0 | —（reject，非失败） |
| MinHash 簇 > 32 成员 | `stages/dedup.py`（写外溢文件） | 0 | —（外溢，非失败） |

★ 本表两行是本档新增（DR-1 的 `E_DECONTAM_INDEX_EMPTY` · v1.2 的 `E_RECHECK_NGRAM_MISMATCH`），**Step 8 已回写 DESIGN v1.2 §7**（两行 + `error_code` 列）。
★ **`error_code` 列（v1.1 新增，处置审查发现 7）**：多个失败原因共用退出码 1 时，用户可见信息必须可区分 ⇒ 每个失败行给唯一 `error_code`，由 cli 以 `error_code=<值>` 打到 stderr 并写入 `quality-report.failure`。★ **不改 DESIGN 的退出码数值**（0 / 1 / 2 / 3 语义不变），只加区分字段；**DESIGN v1.2 §7 已回补该列**。

## 7. 不变式实施

| 不变式 | 实施位置 | 验证方式 |
|---|---|---|
| I-1 归因全覆盖 | `stages/deliver.py` | 断言 + 用例 F（人为漏记 ⇒ 退出码 1 且无交付物） |
| I-2 单点归因 | `stages/deliver.py` | 断言 + 用例 A |
| I-3 归因先于剔除 | `stages/dedup.py` + `lib/dj.py::assert_no_internal_columns` | 交付前断言 |
| I-4 证据非空 | `models.py`（`RejectEntry` 构造校验） | 构造期校验 |
| I-5 契约 100% | `stages/deliver.py`（复算） | 断言 |
| I-6 去污染红线 + 复核独立 | `lib/recheck.py` + `stages/decontam.py` | `assert_recheck_independence()`（禁 import `data_juicer` / `datasets` / `pipeline.lib.dj` · 归一化自写 · 后缀数组实现存在）+ **n-gram 集合交叉验证**（DJ 索引 vs recheck 索引在 fixture 上集合相等，不等 ⇒ `E_RECHECK_NGRAM_MISMATCH`）+ 命中数断言 |
| I-7 数学安全 | `lib/safe_math.py` | 静态断言无 `sympify` 调用 + 对抗性 fixture |
| I-8 执行约束 | `stages/verify_exec.py` | 参数断言（timeout=10 s · 独立空 cwd · 最小 env）+ **socket 守卫单测**（子进程内 `create_connection` 必抛 `RuntimeError`）+ 超时样本 fixture；★ 判据 = 该单测绿 + §3.7 已知绕过清单（子进程再起 Python / `os.system` / C 扩展 / socket fd **均不拦截**，`U-23`）⇒ **约定级守卫，不声称网络已隔离** |
| I-9 依赖确定性 | `cli.py` + `lib/dj.py::make_op` | 入口守卫 + `explicit_num_proc` 取值域 + site-packages 快照差 |
| I-10 manifest 可复算 | `stages/deliver.py` | 由交付物重算 sha256 对账 |
| I-11 未做项显式标注 | `stages/deliver.py` | 字段值断言（不得为 0） |
| I-12 假设带 ID | 本档 §13 + DESIGN §11 | `degradation_gate` 扫描 |
| I-13 证据上界 | `stages/deliver.py` + 簇外溢 | 字节数断言 + 用例 D |
| I-14 口径纪律 | `stages/deliver.py` | 用例 B（断言 stage 计数 ≠ 输入集污染数） |

## 8. 测试策略

### 8.1 单元测试（计划断言点 + Step 9 实测两列）

| 模块 | 测试文件 | 计划断言点 | 实际断言数（Step 9 机械计数） | 红→绿日志路径（标签） |
|------|---------|-----------|------------------------------|----------------------|
| normalize | `tests/test_normalize.py` | 不可解析 / 缺 id / 重复 id / BOM / 角色序列 | 10 用例 / 33 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤4 红/绿） |
| contract | `tests/test_contract.py` | object 列 Check / `index`→`ids` 映射 / 越界 / 输入行不被原地改 | 11 用例 / 38 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤4 红/绿） |
| clean | `tests/test_clean.py` | `min_len-1` 删 / `min_len` 留 / stats 复用 | 5 用例 / 18 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤5 红/绿） |
| dedup | `tests/test_dedup.py` | hash 归因 / 簇归因 / 外溢 / `show_num` | 8 用例 / 36 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤5 红/绿） |
| decontam | `tests/test_decontam.py` | canary fail-closed / 阈值 / 复核命中 | 10 用例 / 28 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤5 红/绿） |
| verify_math | `tests/test_verify_math.py` | 白名单正反例 / parse-error 点名 / 注入对抗 | 13 用例 / 35 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤6 红/绿） |
| verify_exec | `tests/test_verify_exec.py` | 超时 / 隔离 cwd / socket 守卫单测 | 14 用例 / 43 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤6 红/绿） |
| deliver | `tests/test_deliver.py` | 六条断言 / manifest 复算 / 口径 / 输入行不被原地改 | 19 用例 / 60 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤1 红/绿 = I-4 构造期校验；步骤7 红/绿 = deliver 断言） |
| lib/dj | `tests/test_dj.py` | shims 幂等 / `num_proc` 取值域 / 内部列剔除与剥离 / shims 时序（ast 静态：`install_shims()` 行号 < 首个 `import data_juicer` 行号）/ `"torch" not in sys.modules` / `"data_juicer.utils.unittest_utils" not in sys.modules` / **防御式二次置空**（预置 `sys.modules['data_juicer.utils.unittest_utils']` 后 `install_shims()` 仍置空）/ 静态扫描门禁（`grep -rn "data_juicer" pipeline/stages/ pipeline/lib/recheck.py` 命中 = 0 · `grep -rn "unittest_utils" pipeline/` 命中 = 0）/ ★ **未覆盖（v1.5 补，处置第三轮发现 14）**：copyleft import 闭包比对（`U-17` 未消，见 §13） | 11 用例 / 26 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤2 红 → 绿三次：缺 lazy_loader → 2 failed → 修正后 10 passed） |
| lib/recheck | `tests/test_recheck.py` | 独立性静态断言 / 归一化对齐 / 命中 / n-gram 集合交叉验证 | 13 用例 / 23 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤3 红 → 绿两次：期望值写错 1 failed → 修正后 13 passed） |
| lib/safe_math | `tests/test_safe_math.py` | `safe_parse` 白名单与字面量边界 / `is_equivalent` 四条判定路径 / 白名单扩充流程 | 9 用例 / 28 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤3 红/绿） |
| pipeline/cli | `tests/test_cli.py` | 入口 `__main__` 守卫 / 参数与退出码 0-3 / stderr 含 `error_code=` / `--only` 剥离路径 | 12 用例 / 47 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤7 红/绿） |
| 集成用例 A-F | `tests/test_integration.py` | §8.2 六用例（归因单点 / 吸收 / 顺序 / 大簇外溢 / 契约失败行 / 人为漏记） | 8 用例 / 51 assert | `tools/probes/p014_step9_redgreen.readings.txt`（步骤8 首跑即绿，**无红读数**，理由见 §8.4） |

★ **v1.4 追加两列（Step 9 回填）**：「实际断言数」= `python tools/probes/p014_assert_counts.py` 的 ast 机械重数（`用例` = `test_` 函数数，**不含**参数化展开；`assert` = `ast.Assert` 语句数，含 helper 内断言）；参数化展开后的收集总数见 §8.4 的全量回归读数。「红→绿日志路径」= 机械追加的读数文件（E1 可重放：`python tools/probes/p014_step9_redgreen.py "<标签>" -- -m pytest ...`）。★ 本表 13 行 = **143 用例 / 466 assert**（`pytest.raises` 另有 29 处，不计入 assert；Step 10 补断言与补测后重数，E1：`python tools/probes/p014_assert_counts.py`）。★ **口径差（非重数矛盾）**：`pytest tests --collect-only -q` 收集 **149** 项 = 143 个 `test_` 函数 + **6 个参数化净增**（均在 `tests/test_verify_math.py`：`test_whitelist_rejects_non_whitelisted_functions` 6 参数 → +5 · `test_injection_not_executed` 2 参数 → +1）；`p014_assert_counts.py` 按 ast 计函数、不展开参数化，故两数不等。★ **Step 10 增补 2 条用例**：补 CHECKLIST §3.1 第 2 行 DoD「不原地改输入行」在 contract / deliver 两阶段的判据缺口（其余六阶段已有 `test_kept_order_and_input_not_mutated` / `test_input_rows_not_mutated`）⇒ 新增 `tests/test_contract.py::test_input_rows_not_mutated` · `tests/test_deliver.py::test_input_rows_not_mutated`，各 +3 assert，用 `copy.deepcopy` 快照比对（含嵌套字段 `messages` / `source` / `verifier`）。

★ **v1.3 补三行（Step 8 对齐）**：v1.2 的 §8.1 只有 10 行，缺 `lib/safe_math` · `cli` · 集成用例 A-F —— 而 CHECKLIST §2.11 / §2.12 / §2.13 已为这三处写了验收项，且引用了 `tests/test_cli.py` / `tests/test_integration.py` 两个本档从未声明的测试文件。同时 `verify_math` 行的测试文件由 `tests/test_safe_math.py` 改为 `tests/test_verify_math.py`，与 §10 步骤 6 一致（`test_safe_math.py` 归 `lib/safe_math`）。

★ **v1.1 删除「覆盖率目标」列（处置审查发现 9）**：85% / 90% 无依据，会造成「已达标」印象。**验收判据 = §8.2 用例 A-F 全绿 + I-1 / I-2 / I-13 / I-14 断言成立**；覆盖率只记录 Step 9 实测值，**不设阈值、不作门禁**（RULE-2：禁止从 pytest 总数推算分项）。

### 8.2 集成测试（DESIGN §3.5 用例 A-F）

| 用例 | 断言落点 |
|---|---|
| A 三重命中（短 + 精确重复 + 污染） | 归因阶段 = `clean`；该 id 在 reject-log 只出现一次 |
| B 重复 + 污染（设计顺序） | `dedup` 先命中；被吸收的污染样本不出现在 `decontam` reject；stage 计数 ≠ 输入集污染数（I-14） |
| C `STAGE_ORDER` 换成探针顺序 | dropped 仍不相交；交付集相同；污染计数变化方向与 DESIGN §2.4 读数一致 |
| D MinHash ≥24 成员簇 | dropped 全覆盖；>32 走外溢；单条 evidence ≤ 64 KiB（I-13） |
| E normalize 剔除后构造契约失败行 | reject 的 `id` 是原始 id；索引越界 → 退出码 2 |
| F 人为漏记一条 dropped | I-1 失败 ⇒ 退出码 1 ⇒ 不写交付物 |

★ 测试通过**只证 fixture 级**（DESIGN §3.5 / `U-10`），不得据此声称真实数据分布已验。

### 8.3 属性测试

对 I-1 / I-2 / I-13 / I-14 用随机生成的多拒因组合（短 / 重复 / 污染 / 簇大小随机）做性质断言：dropped ⊆ 已归因、id 唯一、evidence ≤ 64 KiB、阶段计数不得跨阶段外推。随机种子固定，保证可复现。

### 8.4 红→绿记录（Step 9 回填）

**已由 Step 9 回填**（v1.5 更正，处置第三轮发现 11）：下表 13 行 = §8.1 的 13 个模块，逐行可回指；红 / 绿读数由 `tools/probes/p014_step9_redgreen.py` 机械追加到读数文件，可重放。★ v1.2-v1.4 此处写「**当前为空 —— 不得预填**（RULE-1）」，Step 9 回填后未同步，与紧随其后的已填表自相矛盾 ⇒ 本版订正。★ **记录模板（v1.2 补，处置第二轮发现 13）**——Step 9 每个测试须填一行，缺任一字段即视为未记录：

| 测试文件 | 断言点 | 红读数（命令 + 失败输出摘录 + 时点） | 绿读数（命令 + 通过输出摘录 + 时点） | commit |
|---|---|---|---|---|
| `tests/test_normalize.py` | 不可解析 / 缺 id / 重复 id / BOM / 角色序列 | `python -m pytest tests/test_normalize.py tests/test_contract.py -q` → exit 2 · `ModuleNotFoundError: No module named 'pipeline.stages'` · `2 errors in 0.60s` @ 2026-12-11T03:47:42Z | 同命令 → exit 0 · `18 passed in 0.85s` @ 2026-12-11T03:48:16Z（与 `test_contract.py` 合并跑） | 收口提交（见 ★ 注 3） |
| `tests/test_contract.py` | object 列 Check / `index`→`ids` 映射 / 越界 | 同上命令 → exit 2 · `ImportError: cannot import name 'ContractIndexError' from 'pipeline.models'` · `2 errors in 0.60s` @ 2026-12-11T03:47:42Z | 同上命令 → exit 0 · `18 passed in 0.85s` @ 2026-12-11T03:48:16Z（与 `test_normalize.py` 合并跑） | 收口提交（见 ★ 注 3） |
| `tests/test_clean.py` | `min_len-1` 删 / `min_len` 留 / stats 复用 | `python -m pytest tests/test_clean.py tests/test_dedup.py tests/test_decontam.py -q` → exit 2 · `ImportError: cannot import name 'clean' from 'pipeline.stages'` · `3 errors in 1.71s` @ 2026-12-11T03:53:04Z | 同命令 → exit 0 · `21 passed in 179.70s` @ 2026-12-11T04:03:21Z（三文件合并跑） | 收口提交（见 ★ 注 3） |
| `tests/test_dedup.py` | hash 归因 / 簇归因 / 外溢 / `show_num` | 同上命令 → exit 2 · `ImportError: cannot import name 'dedup' from 'pipeline.stages'` · `3 errors in 1.71s` @ 2026-12-11T03:53:04Z | 同上命令 → exit 0 · `21 passed in 179.70s` @ 2026-12-11T04:03:21Z | 收口提交（见 ★ 注 3） |
| `tests/test_decontam.py` | canary fail-closed / 阈值 / 复核命中 | 同上命令 → exit 2 · `ImportError: cannot import name 'decontam' from 'pipeline.stages'` · `3 errors in 1.71s` @ 2026-12-11T03:53:04Z | 同上命令 → exit 0 · `21 passed in 179.70s` @ 2026-12-11T04:03:21Z | 收口提交（见 ★ 注 3） |
| `tests/test_verify_math.py` | 白名单正反例 / parse-error 点名 / 注入对抗 | `python -m pytest tests/test_verify_math.py tests/test_verify_exec.py -q` → exit 2 · `ImportError: cannot import name 'verify_math' from 'pipeline.stages'` · `2 errors in 0.14s` @ 2026-12-11T04:09:37Z | 同命令 → exit 0 · `28 passed in 10.92s` @ 2026-12-12T04:13:01Z（与 `test_verify_exec.py` 合并跑） | 收口提交（见 ★ 注 3） |
| `tests/test_verify_exec.py` | 超时 / 隔离 cwd / socket 守卫单测 | 同上命令 → exit 2 · `ImportError: cannot import name 'verify_exec' from 'pipeline.stages'` · `2 errors in 0.14s` @ 2026-12-11T04:09:37Z | 同上命令 → exit 0 · `28 passed in 10.92s` @ 2026-12-12T04:13:01Z | 收口提交（见 ★ 注 3） |
| `tests/test_deliver.py` | 六条断言 / manifest 复算 / 口径（步骤 1 先以本文件承载 I-4 构造期校验） | ① 步骤 1：`python -m pytest tests/test_deliver.py -q` → exit 2 · `ModuleNotFoundError: No module named 'pipeline.models'` · `1 error in 0.13s` @ 2026-12-11T03:31:48Z ② 步骤 7：`python -m pytest tests/test_deliver.py tests/test_cli.py -q` → exit 2 · `ImportError: cannot import name 'deliver' from 'pipeline.stages'` + `cannot import name 'cli' from 'pipeline'` · `2 errors in 7.54s` @ 2026-12-12T04:18:54Z | ① 步骤 1：同命令 → exit 0 · `8 passed in 0.02s` @ 2026-12-11T03:32:00Z ② 步骤 7：同命令 → exit 0 · `25 passed in 81.59s` @ 2026-12-12T04:21:18Z（与 `test_cli.py` 合并跑） | 收口提交（见 ★ 注 3） |
| `tests/test_cli.py` | 入口 `__main__` 守卫 / 参数与退出码 0-3 / `--only` 剥离路径 | `python -m pytest tests/test_deliver.py tests/test_cli.py -q` → exit 2 · `ImportError: cannot import name 'cli' from 'pipeline'` · `2 errors in 7.54s` @ 2026-12-12T04:18:54Z | 同命令 → exit 0 · `25 passed in 81.59s` @ 2026-12-12T04:21:18Z（与 `test_deliver.py` 合并跑） | 收口提交（见 ★ 注 3） |
| `tests/test_dj.py` | shims 幂等 / `num_proc` 取值域 / 内部列 / shims 时序双判据 / 静态扫描门禁 | `python -m pytest tests/test_dj.py -q` → exit 2 · `ModuleNotFoundError: No module named 'pipeline.lib'` · `1 error in 0.10s` @ 2026-12-11T03:32:34Z | **三次才绿**：① exit 2 · `ModuleNotFoundError: No module named 'lazy_loader'` @ 2026-12-11T03:33:12Z ② exit 1 · `2 failed, 8 passed in 1.67s`（`project_text` 投影输入不符 + 静态扫描命中 `pipeline/lib/dj.py`）@ 2026-12-11T03:33:20Z ③ exit 0 · `10 passed in 1.56s` @ 2026-12-11T03:33:35Z | 收口提交（见 ★ 注 3） |
| `tests/test_recheck.py` | 独立性静态断言 / 归一化对齐 / 命中 / n-gram 交叉验证 | `python -m pytest tests/test_recheck.py -q` → exit 2 · `ImportError: cannot import name 'recheck' from 'pipeline.lib'` · `1 error in 2.07s` @ 2026-12-11T03:41:55Z | **两次才绿**：① exit 1 · `1 failed, 12 passed in 2.44s`（`test_normalize_five_items_alignment` 期望值写错：char 13-gram 应有 4 项）@ 2026-12-11T03:42:28Z ② exit 0 · `13 passed in 2.31s` @ 2026-12-11T03:42:37Z | 收口提交（见 ★ 注 3） |
| `tests/test_safe_math.py` | `safe_parse` 边界 / `is_equivalent` 四路 / 白名单扩充流程 | `python -m pytest tests/test_safe_math.py -q` → exit 2 · `ImportError: cannot import name 'safe_math' from 'pipeline.lib'` · `1 error in 0.68s` @ 2026-12-11T03:34:05Z | 同命令 → exit 0 · `9 passed in 0.43s` @ 2026-12-11T03:36:54Z | 收口提交（见 ★ 注 3） |
| `tests/test_integration.py` | §8.2 用例 A-F（归因单点 / 吸收 / 顺序 / 大簇外溢 / 契约失败行 / 人为漏记） | **无红读数**（理由见 ★ 注 2）：本步交付物 = fixture + 集成用例，其依赖实现已在步骤 1-7 转绿，不存在「模块缺失」型红 | `python -m pytest tests/test_integration.py -q` → exit 0 · `8 passed in 209.93s` @ 2026-12-12T04:40:06Z（首跑即绿） | 收口提交（见 ★ 注 3） |

★ **注 1（读数出处）**：全部红/绿读数由 `tools/probes/p014_step9_redgreen.py` 机械追加到 `tools/probes/p014_step9_redgreen.readings.txt`（含 `utc` / `cmd` / `exit` / 末 60 行输出摘录）；解释器 = `D:\SFT-env\data-layer\Scripts\python.exe`，表中命令省略解释器前缀。

★ **注 2（步骤 8 无红读数的口径）**：TDD 的「红」在本批步骤 1-7 形态 = 「被测模块尚不存在 ⇒ collection error」。步骤 8 不新增实现模块，只新增 fixture 与集成用例 ⇒ 该形态的红不存在；本档**不补造红读数**（伪造一次「先删实现再跑红」会污染证据链）。替代证据 = 两条**对抗性用例内嵌在套件里**（用例 E 索引越界 → 退出码 2；用例 F 人为漏记 → 退出码 1 且不写交付物），它们在同一次运行中真实走红分支。★ **fixture 构造脚本（v1.5 补，处置第三轮发现 18）** = `tools/probes/p014_make_fixtures.py`，落点 `pipeline/data/fixtures/`；用例 A-F 的样本构造细节以该脚本为准。

★ **注 3（commit 列口径）**：`step_enforce` 要求四文档 / PROGRESS / session 变更必须绑定 5/5 决策链（`finalize` = Step 10 事件）⇒ 本批**收口前不可提交**，而本表随收口提交落盘 ⇒ sha 无法自指。处置：收口提交后把 sha 追加到 `tools/probes/p014_step9_redgreen.readings.txt` 末块（该文件不在 `step_enforce` 受判路径内，可单独提交）。

★ **注 4（全量回归读数）**：Step 10 最终全量回归 `python -m pytest tests -q` → **exit 0 · `149 passed in 514.69s (0:08:34)` @ 2026-12-13T02:57:00Z**（E1，块标题「Step 10 最终全量回归（143 用例，含 2 条「输入行不被原地改」新增用例）」，读数 `tools/probes/p014_step9_redgreen.readings.txt`）。149 = §8.1 的 143 个 `test_` 函数 + 6 个参数化展开（口径差见 §8.1 ★ v1.4 注）；步骤 8 后的历史读数（`132 passed in 483.82s` @ 2026-12-12T04:43:51Z）保留在同一读数文件中。★ 该读数覆盖 `tests/` 目录下**全部**测试文件，不只本表 13 行；本表 13 行与 §8.1 的 13 个模块逐行对应。

★ 机械核验判据 = CHECKLIST §10.1 逐项核对表的每一行都能回指本表的一行；本表行数 < §8.1 模块数即判未完成。★ §8.1 的「计划断言点」列本身是**计划值**；「实际断言数」与「红→绿日志路径」两列**已于 v1.4 追加**（本表 13 行 = §8.1 的 13 个模块，逐行可回指）。

## 9. 幻觉抑制审查（Step 6 Review）

> **RULE-1 状态（v1.2 更新）**：§9.1-§9.7 与正文同次写入时为并发自查标记；**第二轮独立 pass（`--mode implement`，2026-12-10）已执行**，按 RULE-1「独立 pass 复核后升级为 `[已复核]` 或记录发现」——七条**均被第二轮触及**（发现 1 / 2 / 3 / 4 / 6 / 7 / 9 / 11 / 14 / 15），故标签统一升级为 `[已复核·第二轮]`，§9.7 状态列改写为**第二轮裁决 + 读数出处**。★ 权威源 v1.8.1 Step 6 七条「须在实施文档完稿后执行并贴读数，禁止预填『通过』」⇒ v1.1 的并发结论已按此订正；逐条判定见 [p014-implementation.adjudication2.md](../../docs/reviews/p014-implementation.adjudication2.md)。

### 9.1 所有依赖版本真实存在 `[已复核·第二轮]`

`pip index versions` 读数见 §2.2 与 §2.4（可重放探针 A 段，2026-12-10T10:26:33Z，rc 全 0）：pandera / sympy / datasets / dvc 均等于 LATEST；py-data-juicer 装 1.6.3、索引 LATEST 1.6.4（**1.6.4 存在但本批未装未 probe**，`U-1`）。★ v1.1：命令与回显已入档，不再用裸「E1」标签。

### 9.2 stdlib API 下限检查 `[已复核·第二轮]`

下限 = **3.12**（numpy 2.5.5 `Requires-Python >=3.12`，E1）；stdlib 清单与「不用 3.12+ API」声明见 §5.1。⚠ 未在 3.12 以外解释器实测。

### 9.3 所有 API 签名可实现 `[已复核·第二轮]`

DESIGN §4 的 5 组签名在 §4 逐条落实施；DJ 侧被调签名已读源码确认（`process(dataset, show_num=0)` · `compute_stats_single(sample, context=False)` · `get_keep_boolean(val, min_val, max_val)`）。新增 `project_text` 属 DR-8。

### 9.4 无虚构的库或函数 `[已复核·第二轮]`

本档引用的每个外部符号都绑**安装件文件 + 行号 + 文件 sha256**（§11.2）；无任何未经读码的 API 断言。

### 9.5 兼容性声明已验证 `[已复核·第二轮]`

`Requires-Python` 逐包读 METADATA（§2.2）；索引版本读数同 §2.2；stdlib 见 §5.1。

### 9.6 低效操作已排除 `[已复核·第二轮]`

每个模块的「低效操作排除」见 §3.1-§3.13；复杂度声明见 §11.2。

### 9.7 外部复用七条 `[已复核·第二轮]`

| # | 条 | 本档落点 | 第二轮裁决（v1.2） | 读数出处 |
|---|---|---|---|---|
| 1 | 外部锚点 URL + commit/tag + 路径/行号可解析 | §11.2（安装件文件 + 行 + sha256）+ RESEARCH §7 第 8 条（tag v1.6.3 commit `b5fb99b8…`） | **保留 ⚠**（第二轮未质疑）：tag 源码 ↔ 安装件等价**未验**（`U-2`）⇒ 锚点绑安装件，**不声称绑 commit** | 探针 ④ B 段补 `compute_stats_single` 具名锚点 |
| 2 | 依赖版本真实存在（贴命令 + 日期） | §2.2 + §2.4 | **部分成立**（发现 1）：命令 / 时点齐备，但原始回显未贴入文档 ⇒ v1.2 已补 `pip index versions` 首段逐字回显；发现 2 的反断言（numpy `>=3.10`）被两次 E1 读数推翻 | 探针 ③ §A（2026-12-10T10:26:33Z）+ 探针 ④ A 段（10:42:03Z） |
| 3 | ≥3 条外部引用已建 F4 表 | RESEARCH §5.1（10 行）+ §7（15 条） | **保留**（第二轮未质疑）：引用不复制 | — |
| 4 | 每个 Build 决策有「为何不用成熟方案」+ 代价 | §11.3 | **成立**（发现 7）：Build 理由「算法不同」论证不足（同阶复杂度 + 同为精确 n-gram 匹配）⇒ v1.2 改为「归一化自写 + n-gram 集合交叉验证」 | §3.10 / §7 I-6 |
| 5 | 许可证兼容（含传递依赖） | §11.4 | **不成立**（发现 9）：v1.1 §11.4 已写「MPL-2.0 按原样分发不触发源码披露」；`tqdm` 双许可（`MPL-2.0 AND MIT`）**本轮未复核** ⇒ 登记为读数边界 | 探针 ③ §B（TOTAL_DISTS=164 · 强 5 · 弱 5） |
| 6 | 算法声明与上游源码一致（T1 锚点） | §11.2 | **部分成立**（发现 4）：方法**存在**（E1 推翻「不存在」），但锚点表只写 `294-309（stats）` 未点名 ⇒ v1.2 已补具名锚点行 | 探针 ④ B 段（`inspect.getsourcelines` → L294-L309） |
| 7 | 上游测试 / golden vector、回退点、升级路径 | §11.5 | **成立**（发现 14）：计数可重放，但缺筛选标准与数量目标 ⇒ v1.2 已补（≥20 正例 + ≥10 负例 + 锚点记录位置）· ★ **v1.5 补落地读数**（处置第三轮发现 18）：Step 9 已落盘 fixture `pipeline/data/fixtures/sympy_golden.jsonl`（62 向量 = 正 30 / 负 32，门槛 ≥20 / ≥10 均满足） | 探针 ③ §C + 探针 ④ E 段（612 文件 / core 40 / 4547 `assert ==` 行）+ [p014_golden_anchors.readings.txt](../../tools/probes/p014_golden_anchors.readings.txt)（锚点可解析 62/62 · 文件不存在 0 · 行号越界 0） |

### 9.8 独立 pass（RULE-5）—— 三轮已执行

**第一轮（v1.0，`--mode design`）**：**已执行**。产出 [p014-implementation.review.md](../../docs/reviews/p014-implementation.review.md)（15 条发现：P1×5 / P2×7 / P3×3）；判定见 [p014-implementation.adjudication.md](../../docs/reviews/p014-implementation.adjudication.md)（15 成立 / 1 部分 / 0 不成立）；本档 v1.1 落实 R1-R20。

**第二轮（v1.1，`--mode implement`）**：**已执行**（2026-12-10，`tokens=46149`，审查者 `nvidia/nemotron-3-ultra-550b-a55b:free`）。产出 [p014-implementation.review2.md](../../docs/reviews/p014-implementation.review2.md)（15 条发现 + 总评）；判定见 [p014-implementation.adjudication2.md](../../docs/reviews/p014-implementation.adjudication2.md)（**9 成立 / 5 部分成立 / 2 不成立**）；本档 v1.2 落实 R1-R16。★ 第二轮**推翻了本档 v1.1 的一条事实断言**（§3.2 pandera 嵌套 dtype），同时**三条审查断言被本轮 E1 读数推翻**（numpy `Requires-Python` · `compute_stats_single` 不存在 · 模块顶层 `_install_package` 调用点）。

**第三轮（收口 Step 10，被审 = 本档 v1.4）**：**已执行**（2026-12-14，`tokens=73657`，审查者 `nvidia/nemotron-3-ultra-550b-a55b:free`）。产出 [p014-implementation.review3.md](../../docs/reviews/p014-implementation.review3.md)（**18 条发现 + 总评**）；判定见 [p014-implementation.adjudication3.md](../../docs/reviews/p014-implementation.adjudication3.md)（**4 成立 / 11 部分成立 / 4 不成立 = 19 项**）；本档 v1.5 落实 R1-R13。★ 本轮 `--context` **未含** `tools/probes/**` 与 `spec/data-layer/RESEARCH.md` ⇒ 审查者 8 条「不可复现 / 无法核对」按**上下文缺口**处置（adjudication3 §6 元结论 2；该处置**不等于**这些读数已被异构臂核对过）。★ 第三轮**推翻了本档 v1.4 的 5 处时序标签**（§1 · §3.13 · §8.4 · §11.5 · §12 的「Step 9 才写 / 当前为空」陈旧措辞），并新增探针 ⑥ 实测「未守卫导入窗口无安装副作用」，驳回审查总评的「必现下载 torch」主张。

命令（第一 / 二轮已执行，逐字记录）：

```
python scripts/sft_review.py --target spec/data-layer/IMPLEMENTATION.md --mode implement \
  --context spec/data-layer/DESIGN.md --max-tokens 16000 \
  --out docs/reviews/p014-implementation.review2.md
```

★ 第三轮的**逐字命令行未留存**；可核事实 = review3 文件头的 `reviewer` / `provider` / `mode` / `target` / `tokens=73657` + adjudication3 §1 的「本轮未提供的背景」行。**不得**据上块反推第三轮参数。

## 10. 实施步骤

| Step | 文件 | 内容 | 测试 |
|---|---|---|---|
| 1 | `pipeline/models.py` · `pipeline/__init__.py` | `Record` / `RejectEntry` / `StageConfig` / `STAGE_ORDER` | 构造期校验（I-4） |
| 2 | `pipeline/lib/dj.py` | shims · `explicit_num_proc` · `make_op` · 互转 · `project_text` · 内部列断言 | `tests/test_dj.py` |
| 3 | `pipeline/lib/safe_math.py` · `pipeline/lib/recheck.py` | 白名单解析 + 等价；后缀数组复核 + 独立性断言 | `tests/test_safe_math.py` · `tests/test_recheck.py` |
| 4 | `pipeline/stages/normalize.py` · `contract.py` | 规范化 + Pandera 契约 + `ids` 映射 | `tests/test_normalize.py` · `tests/test_contract.py` |
| 5 | `pipeline/stages/clean.py` · `dedup.py` · `decontam.py` | 三段 DJ 阶段 + 归因 + 簇外溢 + fail-open 防护 | `tests/test_clean.py` · `test_dedup.py` · `test_decontam.py` |
| 6 | `pipeline/stages/verify_math.py` · `verify_exec.py` | 两验证器 | `tests/test_verify_math.py` · `test_verify_exec.py` |
| 7 | `pipeline/stages/deliver.py` · `pipeline/cli.py` | 交付物 + 六条断言 + 编排 + 退出码 | `tests/test_deliver.py` · `tests/test_cli.py` |
| 8 | `pipeline/data/fixtures/` | 自造合成 fixture（带来源标注，含故意违规样本） | `tests/test_integration.py`（用例 A-F） |

★ 顺序理由：lib 先于 stages（stages 依赖 lib）；`deliver` 最后（它聚合全部断言）。每步完成后跑该步测试，**先红后绿**（§8.4）。

## 11. 外部复用与上游锚点

> 触发依据：权威源 v1.8.1「实施阶段：外部复用与上游锚点」——本批引入外部依赖（DJ / Pandera / sympy / datasets）并做 Adapter ⇒ 必须写完整五节。
> ★ 本仓 `scripts/dc_validator.py` **无 DC6**（实读：仅 DC1-DC5 + R7）⇒ §11 的形态**无机械门禁**，只能靠 Step 6 人工复核 + Step 8 独立复核。

### 11.1 外部方案扫描

| 候选 | 版本 / commit | 许可证 | 维护状态（E1/T1） | 成熟度证据 | 适配度 |
|---|---|---|---|---|---|
| py-data-juicer | 1.6.3（tag commit `b5fb99b8b4b7cc34a49e79e7f7cf0f48ddb7d26c`） | Apache-2.0 | PyPI 上传 2026-11-24；1.6.4 于 2026-12-10T06:50Z 发布 | 索引可见 40+ 版本 | ✅ 清洗/去重/去污染三段现成 |
| pandera | 0.36.0 | MIT | 上传 2026-11-10 | 索引可见 60+ 版本 | ✅ 契约 + `failure_cases` |
| datasets | 5.2.0 | Apache-2.0 | 上传 2026-11-09 | 索引可见 100+ 版本 | ✅ Dataset 容器 |
| sympy | 1.14.0 | BSD | 上传 2025-04-27 | 索引可见 60+ 版本 | ⚠ 只用构造器，**不用 `sympify` 解析模型输出** |
| great_expectations 1.25.0 · text-dedup 0.4.1 · datasketch 2.0.0 · jsonschema 4.26.0 · pydantic 2.14.4 · presidio-analyzer 2.2.366 | 见 RESEARCH §7 第 7 条 | 未逐个取 | 仅存在性已验证 | — | **本批不采用（适配未评估）**——不得写成「劣于已选库」（DESIGN §10.1 约束 12） |
| dvc | 3.67.1 | Apache-2.0 | 上传 2026-03-31 | 索引可见 200+ 版本 | **本批不接入**（G1 ⑨ 未覆盖，DESIGN §2.2 不管） |

### 11.2 算法与源码级锚点

★ 锚点规则（承 DESIGN §10.1 约束 10 / `U-2`）：**绑安装件文件 + 行号 + 文件 sha256，不声称绑 commit**。安装件路径根 = `D:\SFT-env\data-layer\Lib\site-packages\data_juicer\`。文件 sha256 与行数读取时点 2026-12-10（E1）。

★ **收录范围声明（v1.5 补，处置第三轮发现 13）**：本节锚点表**只收 `data_juicer` 上游符号**（本档的 Adapter / Build 决策对象）；**不含** pandera / sympy / datasets 的上游符号——三者的判据锚点分别在 §3.2（pandera 嵌套 dtype 引擎层实况 → [p014_pandera_nested.readings.txt](../../tools/probes/p014_pandera_nested.readings.txt)）· §3.11（sympy 白名单解析与 golden vector → §11.5）· §2.4（datasets 容器 / 版本读数）。★ 缺这三类锚点**不是**遗漏，是本表的收录口径；凡要引用 pandera / sympy / datasets 的上游行为，不得回指本表。

| 符号 | 文件 | 行 | 文件 sha256 |
|---|---|---|---|
| `TextLengthFilter` | `ops/filter/text_length_filter.py` | 9（类）· 18（`_batched_op`）· 20（默认 `min_len=10`）· 37-47（stats）· 49-54（keep） | `210dc2c9…46f4bb`（54 行） |
| `BenchmarkContaminationFilter` | `ops/filter/benchmark_contamination_filter.py` | 21（类）· 41-123（`__init__`）· 128-167（建索引）· 241-256（归一化/分词）· 258-269（n-gram）· 271-280（hash）· 282-289（命中计数）· 294-309（stats）· 311-312（keep） | `cd3f21ba…4f7125`（312 行） |
| `DocumentDeduplicator` | `ops/deduplicator/document_deduplicator.py` | 18（类）· 30-44（`__init__`）· 46-67（md5）· 69-108（`process`） | `82a87d02…e97731`（108 行） |
| `DocumentMinhashDeduplicator` | `ops/deduplicator/document_minhash_deduplicator.py` | 115（类）· 134（`__init__`）· 286-320（minhash）· 328-393（`process`） | `60de4e0a…072c1d`（484 行） |
| `free_models` | `utils/model_utils.py` | 2336（定义） | `934bfa6e…1fb2633`（2348 行） |
| `free_models` 调用点 | `ops/base_op.py` | 10（import）· 810 / 975 / 1043 / 1085 / 1130 / 1193（调用） | `0e05da93…635bcc9`（1226 行） |
| `free_models` 另一 import 点（v1.1 补） | `utils/unittest_utils.py` | 14（import）· 98 / 165（上游测试内调用） | `60f0efa2…f63f4c0`（282 行）· **本批不 import** |
| `compute_stats_single`（v1.2 补 · DR-1 canary 判据） | `ops/filter/benchmark_contamination_filter.py` | L294-L309（16 行）· 签名 `(self, sample, context=False)` · 本类自定义 · 公开名 | 同上（`cd3f21ba…`）· 探针 ④ B 段 `inspect.getsourcelines` 实测 |
| `Filter` 区间语义 | `ops/base_op.py` | 822-828（`_BASE_PARAMS`）· 860-865（实例默认）· 898-904（`get_keep_boolean`） | 同上 |
| `Deduplicator.run` | `ops/base_op.py` | 1037-1040（`show_num = tracer.show_num if tracer else 0`） | 同上 |
| 内部列前缀 | `utils/constant.py` | 13（`DEFAULT_PREFIX="__dj__"`）· 22（`Fields.stats`）· 343-344 / 354（stats 键）· 434-437（`HashKeys`） | `6c4550af…8b228`（494 行） |
| `_install_package` | `utils/lazy_loader.py` | 281-282（classmethod）· 283（uv/pip）· 295-319（git clone 分支） | `5157713a…3d112d5`（487 行） |

行为声明（全部由上表行号读出，非博客）：

| 符号 | 输入 → 输出 | 复杂度 | 边界 / 错误处理 | 并发 / 平台 |
|---|---|---|---|---|
| `TextLengthFilter` | 批样本 → keep bool | O(总字符数) | `text_len` 已存在则**复用不重算**（L42-43）；区间双闭 | `_batched_op=True` |
| `BenchmarkContaminationFilter` | 样本 + 索引 → `ratio` / keep | 建索引 O(B·n) + 查询 O(k log N)（L287） | 空路径 / 无可用文本 / 全短于 ngram_size ⇒ **保留全部**（L131-138 / L147-151 / L153-163）；路径不存在 ⇒ `ValueError`（L139-140）；格式不支持 ⇒ `ValueError`（L216-219）；缺字段 ⇒ `ValueError`（L228-232）；stats 键**复用**（L296-297） | 索引为 `np.uint64` 排序数组 + blake2b（进程无关，L279） |
| `DocumentDeduplicator` | dataset → (kept, dup_pairs) | O(n) | `len<=1` 早退返回 `{}`（L79-80）；`dup_pairs` 每 hash **≤2 成员**（L101）+ 只取前 `show_num` 簇（L89-93） | 读 hash 列一次（L84） |
| `DocumentMinhashDeduplicator` | dataset → (kept, dup_pairs) | O(n·bands) 聚类 | `len<=1` 早退（L340-345）；先删 `__dj__minhash` 列（L347-350）；`dup_pairs` 存**整行 dict**（L379-384）且按**簇数** break（L385-386）；保留 root = 最小索引（L389-390） | UnionFind 单进程；`num_proc` 由我们显式传 |
| `Deduplicator.run` | — | — | 无 tracer ⇒ `show_num=0` ⇒ `dup_pairs={}`（L1037-1040） | — |

### 11.3 复用决策

**决策: Adopt** —— Data-Juicer 1.6.3（清洗 / 去重 / 去污染）、Pandera 0.36.0（契约）、datasets 5.2.0（容器）、sympy 1.14.0（**仅符号构造器**）。
理由：三段算子现成且探针实测通过；代价 = 版本钉死 + 1.6.4 升级须重跑探针（`U-1`）+ 安装件 ↔ tag 源码等价未验（`U-2`）。

**决策: Adapter** —— `pipeline/lib/dj.py`（shims / 显式 `num_proc` / 内部列剔除 / 投影）与 `pipeline/lib/safe_math.py`（AST 白名单 + sympy 构造器）。
理由：`sympify` 处理模型输出可执行注入代码（E2 实测）⇒ 必须自建解析入口；DJ 的自动安装与自动 `num_proc=16` 破坏可复现性 ⇒ 必须适配。代价 = 两层适配代码需自测 + 白名单误杀需按 token 频次扩充（DESIGN §4.3）。

**决策: Build** —— `pipeline/lib/recheck.py`（独立去污染复核，后缀数组）。
为何不用成熟方案：I-6 要求复核实现**不 import `data_juicer` / `datasets`** 且**算法不同**——任何复用 DJ 或其同源 n-gram 计数库的方案直接违反红线；「0 命中」不得由同一实现自证（RESEARCH §6.2 约束 12）。
六条件映射：取「核心差异化且无法上游化」——复核独立性是本仓 G1 ⑤ 的判据前提，通用库不提供「与主检测器异构」的保证。

候选评估（v1.1 补，处置审查发现 5；★ **全部候选均未安装、未实测，下表为 T2 级判断，不是 E1**）：

| 候选 | 形态 | 为何不采用 | 若采用的代价 |
|---|---|---|---|
| `datasketch` 2.0.0 | MinHash / LSH 相似度 | 近似相似度**不是 n-gram 命中计数** ⇒ 答不了「交付集是否含评测集 13-gram」，G1 ⑤ 判据不成立 | 仍须另写精确 n-gram 计数，等于照样自写后缀数组 |
| `text-dedup` 0.4.1 | 去重流水线（精确 hash / MinHash） | 目标是**去重**而非污染复核；其 n-gram 路径与 DJ 同源（hash 索引）⇒ 违反 I-6「算法不同」 | 引入与主检测器同源的实现，「0 命中」自证失效 |
| 纯 stdlib 后缀数组（**本档方案**） | 自写排序后缀数组 + 二分 | —（采用） | O(n log n) 建 + O(m log n) 查，需自测；真实规模未验（`U-7`） |
| 后缀数组 C 扩展（如 `pydivsufsort` 类） | 编译扩展 | 未安装未评估；引入 C 扩展会**削弱 I-6 的可判性**（须额外证明其与 DJ 无关） | 新增依赖 + 许可证 / 平台面扩大 |

★ **诚实标注（v1.1 更新）**：上表把「为何不用成熟方案 + 代价」补齐，但候选库**未安装、未跑任何实测** ⇒ 集成成本对比仍属**未评估**，登记 `U-20`；本条 Build 仍标为「证据不足的 Build」，**不得**声称已评估。

**不接入** —— dvc 3.67.1：范围外（DESIGN §2.2 不管 DVC 指针，G1 ⑨ 未覆盖）；代价 = venv 内共存其依赖闭包（见 §11.4）。

### 11.4 集成与回退

- **版本 pin**：`py-data-juicer==1.6.3` · `pandera==0.36.0` · `datasets==5.2.0` · `sympy==1.14.0` · `pandas==3.1.2` · `numpy==2.5.5` · `pyarrow==26.0.1` · `ray==2.61.0` · `pytest==9.2.0`；Python 3.12.10。wheel sha256（PyPI JSON，RESEARCH §7）：DJ 1.6.3 `0c198867bb846b4b86015dcf17b4589e9e5b9e46e665b23a62f0e3208181bb9d` · pandera 0.36.0 `f9ed1191fde25467813cde0ab3f279707c6e05fbb6c61649cfc5b646d1b2a783`。
- **API 映射**：`TextLengthFilter` → `clean`；`DocumentDeduplicator` + `DocumentMinhashDeduplicator` → `dedup`；`BenchmarkContaminationFilter` → `decontam`；`pandera.DataFrameSchema.validate` + `failure_cases` → `contract`；`sympy` 构造器 → `safe_math`。
- **适配层边界**：`lib/dj.py` 是**唯一**允许 import `data_juicer` 的模块；`lib/recheck.py` 禁 import `data_juicer` / `datasets` / `lib.dj`（由 `assert_recheck_independence()` 静态断言）。
- **失败回退**：删 `pipeline/` 即回到「无数据层」状态，无残留状态（交付物在 `pipeline/data/out/`，可删）；★ **venv 与缓存不在「删 pipeline」覆盖范围内（v1.1 补，处置审查总评 4）**：回退须显式包含 ① venv 目录 `D:\SFT-env\data-layer`（删目录即回退）② HF / DJ 缓存（`HF_HOME` / `~/.cache/huggingface` · DJ 的 `~/.cache/data_juicer`）——缓存残留会让「重跑」读到旧 artifacts ⇒ **回退判据 = 「重跑探针 A 段读数与本档 §2.2 表逐行一致」**，不是「删了 pipeline」。
- **升级路径**：DJ 1.6.3 → 1.6.4 须先重跑探针 A / D / E / F + `p014_dj_ops.py` + `p014_contracts.py` + §8.2 全部用例，再改 pin（`U-1`）；★ 1.6.4 **本批未装未 probe**，升级失败时回退 = **重新 pin 1.6.3 并重装**（版本 pin 是唯一回退锚点，不得「就地改代码绕过」）。
- **安全 / 许可证检查**（E1，可重放：`p014_impl_checks.py B`，2026-12-10T10:26:33Z，读数见 §2.4）：venv 内 **164 个 distribution** 全量扫 `License` / `License-Expression` / `License ::` 分类器（词边界 + 版本后缀，避免 `I-mpl-ementation` 式子串误命中）。
  - **强 copyleft 5 个**：`asyncssh 2.24.2`（EPL-2.0 OR GPL-2.0-or-later）· `dulwich 1.2.22`（Apache-2.0 OR GPL-2.0-or-later）· `grandalf 0.8`（GPLv2 | EPLv1）· `pygit2 1.21.0`（GPLv2 with linking exception）· **`scipy 1.18.1`**（命中原因 = wheel 内嵌 libgfortran 的 `GPL-3.0-or-later WITH GCC-exception-3.1` 条款；scipy 本体为 BSD-3-Clause）。
  - **弱 copyleft（MPL-2.0）5 个**：`certifi 2026.11.20` · `orjson 3.13.0`（MPL-2.0 AND Apache-2.0 OR MIT）· `pathspec 1.1.1` · `shtab 1.14.1` · `tqdm 4.70.1`（MPL-2.0 AND MIT）。
  - **反向依赖**：`asyncssh ← scmrepo`（硬）· `dulwich ← dvc / dvc-studio-client / scmrepo`（硬）· `grandalf ← dvc`（硬）· `pygit2 ← scmrepo`（硬）+ `fsspec`（`full` / `git` / `test-full`）+ `gto`（`tests`）· `scipy ← altair[dev] / networkx[default] / pandas[computation] / pandera[all|hypotheses] / py-data-juicer[all|vision] / ray[all|all-cpp|rllib]`（**全为 extras**）· `certifi ← httpcore / httpx / requests`（硬）· `tqdm ← datasets / huggingface_hub / py-data-juicer`（**硬**）· `orjson` / `pathspec` / `shtab ← dvc 系`。
  - ★ **结论修正（v1.1）**：v1.0 写「风险集中在 dvc 工具链」**过强**——`tqdm`（MPL-2.0 AND MIT）与 `certifi`（MPL-2.0）是 `py-data-juicer` / `datasets` / `huggingface_hub` / `requests` 的**硬依赖**，即 **MPL-2.0 在本批运行时链上**。MPL-2.0 为 file-level copyleft：**未修改其源码、按原样分发**时不触发源码披露义务；`tqdm` 另可取 MIT。强 copyleft 5 个均**不在** `datasets` / `py-data-juicer` 的 requires 内（`scipy` 仅 extras）。
  - ⚠ **未做 import 闭包实测**（`U-17`）：可重放判据 = 跑完 pipeline 后比对 `sys.modules` 与 site-packages 快照差。

### 11.5 验证锚点

- **上游测试**（E1，可重放：`p014_impl_checks.py C`；口径 = dist-info `RECORD` 中路径含 `tests` 段的条目数）：`py-data-juicer` RECORD 958 条 / tests 段 **0** · `pandera` 576 / **0** · `datasets` 322 / **0** · `sympy` 3106 / **1360**（样例 `sympy/algebras/tests/__init__.py`）⇒ 七条第 (7) 的「复用上游测试」对 DJ / pandera / datasets **不可用**；sympy 的 1360 条**可作 golden vector 来源**，★ 本档正文**不逐条转录** sympy 测试内容（不复制上游代码）；具体向量已在 Step 9 选取并落盘，落地读数见下方「落地读数」条。
- **替代 golden vector**：本批探针读数（顺序敏感性 / 归因分布 / 24 成员簇 / pandera `failure_cases` 形态）+ §8.2 用例 A-F。
- ★ **sympy golden vector 筛选标准（v1.2 补，处置第二轮发现 14）**：本轮读数（探针 ④ E 段）：sympy 共 **612** 个 `tests/test_*.py`，其中 `sympy/core/tests/` **40** 个、内含 `assert … == …` 行 **4547** 条。筛选判据（Step 9 执行并记录）：① 只取 `sympy/core/tests/` 与 `sympy/functions/` 下**单行 `assert expr == expected`** 形态；② `expr` 必须能被 `safe_parse` 的白名单解析（否则不能作为 `safe_math` 的 golden vector）；③ 期望值为 `int` / `float` / 符号表达式三类各取样；④ 目标数量 **≥ 20 正例 + ≥ 10 负例**（负例 = 解析失败或数值不等）；⑤ 每条向量记录 `文件:行号` 锚点，写入 fixture 的 `source` 字段（v1.7.3 fixture 来源标注）。★ Step 9 已按 ①-⑤ 执行并落盘，落地读数见下条；
- ★ **落地读数（v1.5 回填，处置第三轮发现 18）**：fixture = `pipeline/data/fixtures/sympy_golden.jsonl`，可重放命令 `D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_golden_anchors.py`，读数 [p014_golden_anchors.readings.txt](../../tools/probes/p014_golden_anchors.readings.txt)。**向量总数 62 = 正例 30 + 负例 32**；锚点可解析且行内含表达式 token = **62/62**（文件不存在 0 · 行号越界 0 · 行内无 token 0）⇒ 判定 PASS。来源分布：`sympy-test` 正 24 · `derived-float-expected` 正 6 · `sympy-parse-error` 负 14 · `derived-unequal` 负 6 · `self-authored` 负 12。★ **门槛口径须注明来源**：`≥20 正例 + ≥10 负例` 的判定只计 `sympy-*` / `derived-*` 来源（正 30 / 负 20），`self-authored` 的 12 条负例**不计入**门槛——引用「正 30 / 负 32」时须同时说明该口径差异。
- **回退点**：见 §11.4。
- **升级路径**：见 §11.4（`U-1`）。

## 12. 派生需求登记

★ 派生需求 = 实施过程中产生、DESIGN 未显式声明的需求（Step 8 强制单独登记与验收）。本表全部来自 §11.2 的源码阅读。

| ID | 派生需求 | 源码依据 | 处置 | 回 DESIGN？ |
|---|---|---|---|---|
| DR-1 | 去污染阶段必须做 **canary 自检**（bench 首条文本 → `compute_stats_single` → `ratio > 0`），否则 fail-closed；★ **判据不读私有属性 `op._index`**（v1.1 改） | `benchmark_contamination_filter.py` L131-138 / L147-151 / L153-163（三种情形均**保留全部样本**）· L284（空索引 ⇒ `_count_hits` 直接返回 0）· 探针 D 段实测（canary 1.0 / 0.0） | §3.5 + §6 新增一行（退出码 1 + `E_DECONTAM_INDEX_EMPTY`） | **已回 DESIGN v1.2** —— §7 增该行（`E_DECONTAM_INDEX_EMPTY`）· §8 I-6 补「索引非空」条件 |
| DR-2 | `lib/recheck.py` 归一化与 n-gram 参数必须与 DJ 对齐（NFKC + lowercase + 空白折叠 + char + 13） | 同上 L241-256 | §3.10 | **已回 DESIGN v1.2** —— §8 I-6 补「归一化口径对齐」+ n-gram 集合交叉验证 |
| DR-3 | `--only <stage>` 复跑前必须剥离 `__dj__*`；★ **剥离由 cli 在阶段构造前调 `lib.dj.strip_internal_columns`**，阶段内不剥离，剥离后 stats 由算子重算（v1.1 补路径） | `text_length_filter.py` L42-43 · `benchmark_contamination_filter.py` L296-297 · `document_minhash_deduplicator.py` L294-295 · `document_deduplicator.py` L54-55 · 探针 F 段实测（陈旧 999 ⇒ 保留；剥离 ⇒ 删除） | §3.12 + §4.2 新增签名 | **已回 DESIGN v1.2** —— §4.2 增 `strip_internal_columns` 签名 · §4.4 补 `--only` 复跑前剥离语义 |
| DR-4 | MinHash 归因必须传 `show_num >= 簇数`（传 `len(dataset)` 恒成立）；★ 物化上界 = O(dropped) 整行 dict（v1.1 补上界与实测） | `document_minhash_deduplicator.py` L385-386（按簇数 break）· L379-384（存整行）· 探针 E 段（26 行 / 2 簇 / 物化 24 行 / 2387 B / 漏记 `[]`；`show_num=1` 漏记 21 条） | §3.4 | 否（DESIGN §3.2 归因要求已覆盖，此处补参数与上界） |
| DR-5 | 精确去重归因必须自建 `__dj__hash` 等值（`dup_pairs` 不可作归因源） | `document_deduplicator.py` L101（≤2 成员）+ L89-93（前 `show_num` 簇）+ `base_op.py` L1037-1040（无 tracer ⇒ 空） | §3.4 | 否（DESIGN §2.1 已有结论，此处补锚点） |
| DR-6 | evidence 不得装整行；MinHash `dup_pairs` 存的是整行 dict | `document_minhash_deduplicator.py` L379-384 | §3.4 | 否（I-13 已覆盖） |
| DR-7 | `text_len` 口径 = 投影文本字符数；区间双闭 ⇒ 边界 fixture 取 `min_len-1` / `min_len` | `text_length_filter.py` L45 · `base_op.py` L825-827 / L898-904 | §3.3 + §8.1 | 否 |
| DR-8 | 必须定义 `project_text(record)`（role/content 拼接顺序、分隔符、是否含 system / tools）并写入 manifest / quality-report；★ **v1.1 给出 provisional 默认**（`f"{role}: {content}"` 以 `\n` 连接，不含 `tools` / `source` / `verifier`；manifest 记 `projection: "provisional-v0"`）；★ **v1.3：DESIGN v1.2 §4.2 已冻结为 `role-content-newline-v1`**（含换行消歧 + role 白名单），manifest 串随之改写 | 探针用扁平 `{"id","text"}`（`p014_dj_ops.py` L53-60），真实 Record 是 `messages` 序列；`text_len` / 去重 hash / 污染 n-gram 三者都基于投影文本 | §3.9 + §4.2 新增签名 | **已回 DESIGN v1.2** —— §4.2 冻结投影规则；本档不得再写 `provisional` |
| DR-9 | shims 覆盖面：`free_models` 置空覆盖 `base_op` 全部 6 处调用点；`_install_package` 必须用 `classmethod` 包装 | `base_op.py` L10 / L810 / L975 / L1043 / L1085 / L1130 / L1193 · `lazy_loader.py` L281-282 | §3.9 | 否（DESIGN §4.2 语义已一致，此处补锚点） |

★ 本表**不是**「已实现」清单（v1.5 更正，处置第三轮发现 11）：DR-1~DR-9 的代码**已在 Step 9 落地**——`E_DECONTAM_INDEX_EMPTY`（DR-1）· `compute_stats_single` canary（DR-1）· `strip_internal_columns`（DR-3）· `project_text` + `role-content-newline-v1`（DR-8）· `show_num` 显式传参（DR-4）· recheck 归一化对齐用例（DR-2）均可在 `pipeline/` 与 `tests/` 中定位；实现状态以 §8.1「实际断言数」列与 §8.4 红→绿表为准，验收在 CHECKLIST。★ v1.0-v1.4 此处写「DR-1~DR-9 的代码在 Step 9 落地」（未来时），Step 9 完成后未同步 ⇒ 本版订正。

## 13. 已知缺口与未决项

| # | 缺口 | 影响 | 处置 |
|---|---|---|---|
| G-1 | ~~`scripts/sft_review.py` 无 `implement` 档~~ **v1.1 已补档**（九维，含依赖版本真实性与外部复用七条） | v1.0 的 Step 6 两维度无异构覆盖 | **已消**：三轮独立 pass 均已执行（§9.8）——第一 / 二轮判定见 [p014-implementation.adjudication.md](../../docs/reviews/p014-implementation.adjudication.md) · [p014-implementation.adjudication2.md](../../docs/reviews/p014-implementation.adjudication2.md)；**第三轮（收口 Step 10，2026-12-14）已执行**（被审 v1.4，18 条发现 + 总评，判定见 [p014-implementation.adjudication3.md](../../docs/reviews/p014-implementation.adjudication3.md)）⇒ v1.4 已被异构覆盖，v1.5 为第三轮回写 |
| G-2 | `AGENTS.md` 指针写权威源 v1.7.2，实读为 **v1.8.1** | 指针漂移；v1.8.0 起强制的 §11 五节可能被漏读 | 本档按 v1.8.1 执行；建议另行更新 `AGENTS.md` 指针（不在本批范围） |
| G-3 | 本仓 `spec/templates/IMPLEMENTATION_TEMPLATE.md` 无 §11 | 后续批次照模板写会漏 §11 | 本档已写 §11；模板更新不在本批范围 |
| G-4 | 本仓 `dc_validator` 无 DC6 | §11 形态无机械门禁 | 靠 Step 6 / Step 8 人工与异构复核 |
| U-1 | DJ 1.6.4 能否装成且探针全绿 | 升级路径未验 | 钉 1.6.3；下一批或复现性问题时验 |
| U-2 | 安装件 ↔ tag 源码逐文件等价 | E3 锚点不能绑 commit | 锚点绑安装件文件 sha256（§11.2） |
| U-16 | 镜像安装件 ↔ PyPI wheel sha256 等价 | 锚点链断一环 | 可核命令：`pip download --no-deps py-data-juicer==1.6.3` 后比对 sha256；本批未做 |
| U-17 | copyleft 候选（强 5 / 弱 5）的 import 闭包未实测 | 许可证结论只到「requires 层面」 | ★ v1.4 更新：Step 9 **未落**该项断言（`tests/test_dj.py` 只断言 `torch` 与 `unittest_utils` 未加载，不是 copyleft 闭包比对）⇒ **仍未消**，收口如实登记 |
| U-19 | MinHash `show_num=len(dataset)` 的物化上界（O(dropped) 整行）真实规模未验；★ v1.2 细化：**单簇成员数无上界**，且 DJ 内部 `dup_pairs` 物化**不受 I-13 约束** | 大数据集 / 单簇大成员下 `dup_pairs` 内存可能线性膨胀 | 本批 fixture（26 行 / 2 簇 / 物化 24 行 / 2387 B）已测；★ v1.4 更正：quality-report **不记** `max_cluster_size`（DESIGN §6.4 钉死 9 指标，实现未写该字段）⇒ 改由 reject-log 的 `evidence.cluster_size` 取最大值（读数见 CHECKLIST §6）；真实数据批再定上界，**本批不得声称已限** |
| U-20 | recheck 的候选库（datasketch / text-dedup / 后缀数组库）**未安装未实测** | §11.3 的 Build 决策仍属「证据不足的 Build」 | 若 Step 9 前补装评估则改写 §11.3；否则收口时如实标注为未评估 |
| U-21 | `make_op` 唯一入口的静态扫描门禁 + shims 时序 ast 断言**尚未落地**（Step 9 才写） | 落地前「唯一入口」「shims 先于 import」仅靠约定，审查总评指出的四类风险未全部转成机械判据 | ★ v1.4 更新：**部分消**——shims 时序 ast 断言（`tests/test_dj.py::test_shims_order_static_and_runtime`）与 data_juicer 导入位置门禁（`test_static_scan_gate`）已落地；剩余缺口：「`make_op` 是唯一 op 构造入口」仍无机械判据（现门禁只禁 `data_juicer` 出现在 `pipeline/stages/` 与 `lib/recheck.py`，不禁止阶段直接构造 `dj.DocumentDeduplicator(...)` 绕过 `explicit_num_proc`）⇒ 收口如实登记为未消 |
| U-22 | pandera **真嵌套 schema**（`messages` 元素结构）未评估：`PythonList` 只判「是不是 list」，`ArrowList` 固定 `list<item: string>`，`ArrowStruct` 为空 struct，narwhals `List` / `Struct` 构造期即 `TypeError`，polars 引擎不可用（polars 未安装） | 契约阶段只能用 object 列 + 自定义 `Check`，元素结构校验为自写逻辑 | 若后续要真嵌套 schema，须评估 ArrowDtype + 自写 engine；本批不做（探针 ⑤ 已把「为何不用」钉成读数） |
| U-23 | socket 守卫**不拦截**子进程再起 Python / `os.system` / C 扩展 / 直接读写 socket fd | I-8 只能声称「约定级守卫 + 已知绕过清单」，**不得声称网络已隔离** | 单测只覆盖 Python 层 `socket`；真实隔离需 OS 级沙箱（Windows 无 `resource`，本批不做） |
| U-18 | Python 下限由 numpy 2.5.5 钉到 3.12 | 若要降到 3.11 须换 numpy | 本批声明 3.12；不声称 3.11 可用 |
| — | DESIGN `U-3`~`U-15` 全部未消 | G1 不可判过 | 承 DESIGN §11，本档不重复展开 |
| — | `tools/probes/` **未跟踪**（收口 commit 前；`git ls-files tools/probes` = 0 条；`tools/probes/__pycache__` 由 `.gitignore` 第 1 行 `__pycache__/` 忽略，不入库） | 探针读数暂不可由他人重放 | 收口提交（含本档）一并提交 `tools/probes/` 全量；★ **本档不预写「已消」**——须待提交落地、拿到 commit sha 后由收口后补记（与 §2.4 ★ 注「读数文件随收口提交入库」同口径） |

## 14. 修订历史

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-10 | v1.0 | 初版——按权威源 v1.8.1 落 Step 5：13 模块实施要点 + 5 组接口 + 14 行错误处理 + I-1~I-14 实施位置 + 测试策略（用例 A-F）+ §11 外部复用五节（Adopt / Adapter / Build + 安装件源码锚点 + 164 dists 许可证扫描）+ §12 派生需求 DR-1~DR-9 + §13 缺口 G-1~G-4 / U-16~U-18 |
| 2026-12-10 | v1.1 | 落实第一轮 RULE-5（`--mode design`，15 条发现）判定 R1-R15：新增 §2.4 E1 读数复现清单；DR-1 判据由私有属性改 canary；DR-3 补剥离路径与新签名；DR-4 补上界与实测；DR-8 补 provisional 投影默认；§6 错误处理加 `error_code` 列；§8.1 删覆盖率目标；§11.3 补候选评估表（T2）；§11.4 许可证读数修正（强 5 / 弱 5，含 `tqdm` · `certifi` 在运行时链）；§11.5 补可重放计数；§3.7 socket 守卫可判化；§3.9 补 `free_models` 覆盖面 grep；§3.11 补白名单拒绝理由与扩充流程；§5.1 补 3.11 预案；§9.8 改两轮 pass；G-1 补 `implement` 档；新增 U-19 / U-20 / U-21；补总评四项（`free_models` 覆盖面 grep 已由发现 4 处置 · shims 时序 ast 判据 · `make_op` 静态扫描门禁 · venv 与缓存回退 + 升级回退锚点） |
| 2026-12-10 | v1.2 | 落实第二轮 RULE-5（`--mode implement`，15 条发现 + 总评 = 9 成立 / 5 部分 / 2 不成立）R1-R16：§2.2 贴 `pip index versions` 首段逐字回显 + numpy `Requires-Python` 原始读数 + yanked / pre-release 已知边界；§2.4 收录探针 ④ / ⑤；§3.2 订正 pandera 嵌套 dtype 表述（**v1.1 事实断言被读数推翻**）+ 导入路径判据 + `U-22`；§3.4 补单簇内存尖峰与 `U-19` 细化；§3.5 补 `compute_stats_single` 源码锚点（**总评「方法不存在」被 E1 推翻**）；§3.7 显式登记守卫已知限制 + `U-23`；§3.9 补防御式二次置空 + shims 静态保证（**模块顶层调用点 = 0**）+ 投影换行消歧；§3.10 补归一化自写 + n-gram 交叉验证；§5.1 订正 stdlib 措辞（3.12 新增 vs 3.13+）；§6 新增 `E_RECHECK_NGRAM_MISMATCH`；§7 I-6 / I-8 改可判；§8.1 / §8.4 补断言点与红→绿模板；§9 标签按 RULE-1 升级为 `[已复核·第二轮]`、§9.7 状态列改第二轮裁决；§11.2 补具名锚点行；§11.5 补 sympy 筛选标准；§13 新增 `U-22` / `U-23`；另补两条一致性修正（G-1 行与 §9.8 标题的「第二轮待执行」陈旧措辞） |
| 2026-12-11 | v1.3 | **Step 8 文档一致性 Review 回写**（机械读数见 [CHECKLIST §1.5](./CHECKLIST.md)；自查·单视角）：① §8.1 补 `lib/safe_math` · `cli` · 集成用例 A-F 三行，并把 `verify_math` 的测试文件由 `tests/test_safe_math.py` 改为 `tests/test_verify_math.py`（与 §10 步骤 6 对齐）② §3.9 投影由 provisional 改为 DESIGN v1.2 冻结的 `role-content-newline-v1`（含换行消歧 + role 白名单）③ §4.2 两条新签名注明「DESIGN v1.2 已回写」，§4 签名一致性结论改为「不再有 DESIGN 未定义的签名」④ §6 两处「须回 DESIGN v1.2」改为「已回写」⑤ §12 DR-1 / DR-2 / DR-3 / DR-8 的「回 DESIGN？」列改为「已回 DESIGN v1.2」⑥ 头部版本引用升 DESIGN v1.2 / RESEARCH v1.2 |
| 2026-12-13 | v1.4 | **Step 9/10 回写**：① §3.8 三行改写（六条交付前断言 · manifest 13 键 = DESIGN §6.3 的 12 字段 + `projection` · quality-report 9 指标 + `notes` / `exec_guard` 两个实现附加键）② §8.1 「实际断言数」13 行按 `p014_assert_counts.py` 机械重数回填，★ 注更新为 **143 用例 / 466 assert / 收集 149**；Step 10 增补 `tests/test_contract.py::test_input_rows_not_mutated` 与 `tests/test_deliver.py::test_input_rows_not_mutated`（补 CHECKLIST §3.1 第 2 行 DoD「不原地改输入行」在 contract / deliver 两阶段的判据缺口）③ §8.4 注 4 换 Step 10 最终全量回归读数 ④ §13 `U-17` / `U-19` / `U-21` 按 Step 9/10 实况更新（`U-17` 仍未消 · `U-19` 改由 reject-log `evidence.cluster_size` 取最大值 · `U-21` 部分消） |
| 2026-12-14 | v1.5 | **收口第三轮 RULE-5 回写**（被审 v1.4 · 18 条发现 + 总评 · 判定 4 成立 / 11 部分成立 / 4 不成立 = 19 项）R1-R13：① 头部 Spec 步骤行与独立 pass 行改「三轮均已执行」② §1 陈旧段改为「本档不含实现代码，但实现已落地」③ §2.4 收录探针 ⑥（未守卫导入窗口副作用审计：0 审计事件 · `torch` 未进 `sys.modules`）④ §3.1 `run_stage` 签名补注解写法 + 机械核验口径（不一致项 = 0）⑤ §3.7 / §3.10 补判据落点用例 id ⑥ §3.9 shims 时序整条按实测重写（未守卫窗口 = `data_juicer.utils.lazy_loader` + 11 个子模块；**静态判据①盲区如实登记**：只匹配 `ast.Import` / `ast.ImportFrom`，看不见 `importlib.import_module`）⑦ §3.13 / §8.4 抬头订正「Step 9 才写 / 当前为空」⑧ §5.2 验证列改命令锚点 ⑨ §8.1 `lib/dj` 行补未覆盖注（copyleft import 闭包 `U-17` 未消）⑩ §8.4 注 2 补 fixture 构造脚本锚点 ⑪ §9.7 第 7 条 + §11.5 补 golden vector 落地读数（62 向量 = 正 30 / 负 32 · 锚点可解析 62/62 · 门槛口径只计 `sympy-*` / `derived-*` 来源）⑫ §11.2 补收录范围声明（本表只收 `data_juicer` 上游符号）⑬ §12 订正「DR 代码在 Step 9 落地」时序 · §13 G-1 改三轮已执行 · 末行按 `git ls-files tools/probes` = 0 实况改写 · §9.8 第三轮改「已执行」（`tokens=73657`，逐字命令行未留存，如实登记） |
