# 异构审查判定（第二轮）：P-014 数据层 IMPLEMENTATION

---
id: data-layer-IMPLEMENTATION-ADJUDICATION2
type: design
version: 1.0
status: in-review
date: 2026-12-10
depends: [data-layer-IMPLEMENTATION]
upstream: null
---

> **被审**: [IMPLEMENTATION](../../spec/data-layer/IMPLEMENTATION.md) v1.1（判定针对 v1.1；处置已落在 v1.2）
> **审查者**: `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode implement`），与实现者（MiniMax-M3-Pro）异家族
> **取证**: [p014-implementation.review2.md](./p014-implementation.review2.md)（15 条发现 + 1 段总评，header 记 `tokens=46149`）
> **补测**: [p014_round2_checks.py](../../tools/probes/p014_round2_checks.py) · [p014_pandera_nested.py](../../tools/probes/p014_pandera_nested.py)（读数见 §2）
> **前一轮**: [p014-implementation.adjudication.md](./p014-implementation.adjudication.md)（第一轮 `--mode design`，15 成立 / 1 部分 / 0 不成立）

## 1. 判定汇总

| 类别 | 条数 |
|---|---|
| 成立 | 9 |
| 部分成立 | 5 |
| 不成立 | 2 |

判定对象 = 审查的 15 条发现 + 1 段总评，共 16 项。★ 本轮与第一轮相反：**审查者有 4 项断言被本轮 E1 读数推翻**（发现 2 / 4 / 11 / 总评主断言），同时**本档 v1.1 有 1 条事实断言被读数推翻**（发现 3）。两侧都按读数裁决，不按立场。

## 2. 判定前的补测（E1）

第二轮发现 1 / 2 / 3 / 4 / 11 / 14 / 15 同源：**用摘要或标签代替可复放读数**（审查者一侧同样如此）。本轮新建两支探针，全量读数落盘：

| 探针 | 段 | 读数要点 | 处置的发现 |
|---|---|---|---|
| ④ [p014_round2_checks.py](../../tools/probes/p014_round2_checks.py)（[读数](../../tools/probes/p014_round2_checks.readings.txt)，2026-12-10T10:42:03Z） | A | 11 个包 `Requires-Python` 原始值；numpy = `{'version': '2.5.5', 'Requires-Python': '>=3.12'}` | 发现 2 / 15 |
| 同上 | B | `compute_stats_single`：`hasattr=True` · 签名 `(self, sample, context=False)` · L294-L309（16 行）· 本类自定义 · 公开名 | 发现 4 / 总评 |
| 同上 | C | `pandera.dtypes` 首字母大写名 40 个，含 List/Struct/Array 的 = 空 | 发现 3 |
| 同上 | D | `data_juicer` 内 `_install_package` + `LazyLoader(` 共 267 处出现，**模块顶层调用点 = 0** | 发现 11 |
| 同上 | E | sympy 612 个 `tests/test_*.py` · `sympy/core/tests/` 40 个 · 其中 `assert … == …` 行 4547 条 | 发现 14 |
| 同上 | F | `itertools.batched` · `pathlib.Path.walk` · `typing.override` 在 3.12.10 均可用 | 发现 15 |
| ⑤ [p014_pandera_nested.py](../../tools/probes/p014_pandera_nested.py)（[读数](../../tools/probes/p014_pandera_nested.readings.txt)，2026-12-10T10:48:59Z） | A | `pandera.dtypes` 两种口径（40 / 62）命中均空；`pandas_engine` = `ArrowList` · `ArrowStruct` · `PythonList`；`narwhals_engine` = `List` · `Struct`；`polars_engine` 不可用（polars 未安装） | 发现 3 |
| 同上 | C | `PythonList`：`list[dict]` 与 `list[int]` 均 validate 通过，`str` 报 `SchemaError: expected series 'messages' to have type <class 'list'>, got str` ⇒ **元素 schema 不受检** | 发现 3 |
| 同上 | D / E | `ArrowList` 固定 `list<item: string>`（object 列报 `got object`；`list<item: struct<role,content>>` 的 ArrowDtype 列报 `got list<item: struct<role: string, content: string>>`）；`ArrowStruct` 为空 struct（object 列报 `got object`） | 发现 3 |
| 同上 | F | narwhals `List` / `Struct` 在**构造期**即抛 `TypeError: dtype '<class 'pandera.engines.narwhals_engine.List'>' not understood` | 发现 3 |
| 同上 | G | 子进程复现：顶层 `import pandera as pa` ⇒ rc=0 且 stderr 含 `FutureWarning: Importing pandas-specific classes and functions from the top-level pandera module will be removed in a future version of pandera`；`import pandera.pandas as pa` ⇒ rc=0 且无该警告 | 发现 3（本档 v1.1 已有该判据，本轮补读数） |

★ 补测不是为通过审查而补的措辞：④ B 段**推翻了审查总评的「唯一必现必崩硬缺陷」**，⑤ A/C/D/E/F 段**推翻了本档 v1.1 §3.2 的事实断言**（原句「pandera 0.36.0 无 List / Struct / Array 构造器」——`pandera.dtypes` 确无，但引擎层有）。

## 3. 成立项

### 成立 1 — 发现 3：pandera 嵌套 dtype 断言不准确

**判定：成立。** v1.1 §3.2 写「pandera 0.36.0 无 List / Struct / Array 构造器（E1）」——`pandera.dtypes` 确实没有（两种计数口径命中均空），但 `pandas_engine` 有 `ArrowList` / `ArrowStruct` / `PythonList`、`narwhals_engine` 有 `List` / `Struct` ⇒ 原句不准确，且只给了标签未给实测。★ 审查者对 `pandera.dtypes` 的具体指认（「`pandera.dtypes` 中有 List、Struct」）同样不准确；其结论方向（存在嵌套构造器）成立。
**处置**：§3.2 改写为精确表述 + 逐构造器 validate 实测（为何仍不能用现成构造器表达 `messages` 元素结构）+ 登记 `U-22`；另把 v1.1 已有的导入路径判据由「E1 标签」升级为探针 ⑤ G 段的可重放读数。

### 成立 2 — 发现 6：单簇成员无上界 ⇒ 物化内存尖峰

**判定：成立。** `show_num` 是**簇数**上限（L385-386），`dup_pairs` 存**整行 dict**（L379-384）⇒ 物化量 = O(Σ簇成员)，单簇成员数无上界；且该物化发生在 DJ 内部，**不受 I-13 约束**（I-13 只管本批写出的 evidence）。v1.1 只登记「O(dropped) 真实规模未验」，未点出「单簇」这一最坏情形。
**处置**：§3.4 补三条缓解（归因不依赖 `dup_pairs` · evidence 侧簇外溢兜底 · quality-report 记 `max_cluster_size`）+ `U-19` 细化；★ 明确**不声称已限**。

### 成立 3 — 发现 7：I-6「算法不同」论证不足

**判定：成立。** 后缀数组与 DJ 的 blake2b + 排序数组 + `searchsorted` **同阶**（建索引 O(N log N) · 查询 O(M log N)），且同为精确 n-gram 匹配 ⇒ 仅实现细节不同；若复用同一归一化逻辑，DJ 索引的 bug 会被复现，「0 命中」自证失效。
**处置**：§3.10 补「归一化自写 + 静态断言（源码内不得出现 `data_juicer` / `datasets` / `pipeline.lib.dj` 符号）」+ **n-gram 集合交叉验证判据**（DJ 索引 vs recheck 索引在 fixture 上集合相等，不等即 fail-closed）；§6 新增 `E_RECHECK_NGRAM_MISMATCH` 行；§7 I-6 行改可判形式。

### 成立 4 — 发现 8：I-8 判据与实施能力不匹配

**判定：成立。** v1.1 §3.7 已诚实登记绕过清单，但 §7 的 I-8 行仍以「socket 守卫单测绿」为判据，未把「不拦截子进程再起 Python」写进不变式或缺口表。
**处置**：§3.7 补「已知限制显式登记」（四项绕过）+ 登记 `U-23`；§7 I-8 行改写为「约定级守卫 + 已知绕过清单，**不声称网络已隔离**」。

### 成立 5 — 发现 10：§9.1-§9.7 的并发结论构成预填

**判定：成立。** 权威源 `SPEC_PROCESS.md` v1.8.1 Step 6 七条明写「须在实施文档完稿后执行并贴读数，禁止预填『通过』」；RULE-1 要求同次写入的 review 章节标 `[自查·并发]`，并在独立 pass 后**升级为 `[已复核]` 或记录发现**。v1.1 的 §9.7 状态列已填 ✅/⚠ ⇒ 属预填。
**处置**：§9 头部按 RULE-1 改写；七条标签统一升级为 `[已复核·第二轮]`（七条均被第二轮触及：发现 1 / 2 / 3 / 4 / 6 / 7 / 9 / 11 / 14 / 15）；§9.7 状态列改写为「第二轮裁决 + 读数出处」；§9.8 改三轮计划（第三轮收口时执行，未执行不得预填）。

### 成立 6 — 发现 12：投影规则的消息边界歧义

**判定：成立。** `content` 内换行会与消息边界换行混淆 ⇒ 长度过滤 / 去重 hash / 污染 n-gram 三阶段口径不可复算（I-14 漏洞）。
**处置**：§3.9 补投影消歧（`content` 内反斜杠与换行先转义为字面量，再以换行连接）+ `role` 白名单（非法 role 在 normalize 阶段 reject）+ 单测判据（投影后换行符个数 == 消息条数 − 1）。

### 成立 7 — 发现 13：缺红→绿记录模板

**判定：成立。** §8.1 是计划值且未标注回填字段；§8.4 只写「不得预填」而无模板 ⇒ Step 9 / Step 10 无法机械核验「是否已记录红→绿」。
**处置**：§8.4 补 5 列记录模板（测试文件 / 断言点 / 红读数 / 绿读数 / commit）+ 机械核验判据（本表行数 < §8.1 模块数即判未完成）；§8.1 标注「计划值，Step 9 追加实际断言数与红→绿日志路径两列」。

### 成立 8 — 发现 14：sympy golden vector 缺筛选标准与数量目标

**判定：成立。** §11.5 只给 1360 条计数，无筛选标准、无数量目标、无记录位置 ⇒ 「有引用无实据」。
**处置**：§11.5 补 5 条筛选判据（单行 `assert expr == expected` · `expr` 必须能被 `safe_parse` 白名单解析 · 期望值三类各取样 · **≥20 正例 + ≥10 负例** · 每条记 `文件:行号` 写入 fixture `source` 字段）；读数升级为 612 文件 / core 40 / 4547 `assert ==` 行（探针 ④ E 段）；★ 本档**未逐条读取** sympy 测试内容，不预填向量。

### 成立 9 — 发现 15：stdlib 版本界线偏移一代

**判定：成立。** `itertools.batched` · `pathlib.Path.walk` · `typing.override` 均为 **3.12 新增**，v1.1 写成「3.12 之后才引入」⇒ 界线偏移一代；本解释器 3.12.10 实测三者可用（探针 ④ F 段）。
**处置**：§5.1 改为「**不使用 3.13+ 才引入的 API**」+ 订正说明（本批主动不用属**自限制**，不是必要性限制）。

## 4. 部分成立项

| # | 发现 | 成立部分 | 不成立部分 | 处置 |
|---|---|---|---|---|
| 1 | 发现 1：`pip index versions` 原始回显未入档 / 读数文件未随上下文 | v1.1 只给摘要（`py-data-juicer (1.6.4)` 等），未贴原始 stdout；未说明 pre-release / yanked 边界 | 「`p014_impl_checks.readings.txt` 被引用但不存在 ⇒ 链条不可闭环」——该文件本批已落盘（75 KB，§A 含 5 条 rc=0 回显），审查者上下文未含 | §2.2 贴首段逐字回显 + 三条已知边界（未加 `--pre` · `pip index versions` 不标注 yanked ⇒ 未核对 · 时点快照）；§2.4 收录探针 ④ / ⑤ |
| 2 | 发现 4：`compute_stats_single` 不存在 / §11.2 锚点表未列 | §11.2 只写 `294-309（stats）` 未点名方法；§3.5 未给源码行号 | 「方法不存在、必崩、唯一硬缺陷」——探针 ④ B 段实测 `hasattr=True` · 签名 `(self, sample, context=False)` · L294-L309 · 本类自定义 · 公开名；探针 ③ D 段两次调用成功（正常 bench `ratio=1.0 hits=49` · 空索引 `ratio=0.0 hits=0`） | §3.5 补源码锚点 + 明写总评被 E1 推翻；§11.2 补具名锚点行 |
| 3 | 发现 5：`unittest_utils.free_models` 缺二次置空 | v1.1 只写「本批不 import」，未给防御式置空，也未给运行时 / 静态证明 | 无——该模块 L14 确为 `from … import free_models`，事后置 `base_op.free_models` 对它无效，审查者机制判断正确 | §3.9 补防御式二次置空 + 两条判据（运行时断言 `"data_juicer.utils.unittest_utils" not in sys.modules` + 静态扫描 `grep -rn "unittest_utils" pipeline/` 命中 = 0）；§8.1 补断言点 |
| 4 | 发现 11：缺「DJ 无子模块顶层触发 `_install_package`」的全量静态扫描 | v1.1 确实只有运行时 `"torch" not in sys.modules` 的事后验证，无静态扫描 | 其风险前提（「任一子模块顶层触发即静默下载 torch」）被本轮全量 ast 扫描排除——267 处出现、**模块顶层调用点 = 0** | §3.9 补静态保证读数，**取代**事后验证 |
| 5 | 总评：canary 方法不存在是唯一必现必崩硬缺陷 | 次要崩溃点（发现 5 / 发现 6）成立，已分别处置 | 主断言被 E1 推翻（方法存在且两次调用成功）；「唯一硬缺陷」不成立 | 见发现 4 / 5 / 6 的处置 |

## 5. 不成立项

### 不成立 1 — 发现 2：numpy 2.5.5 的 `Requires-Python` 实为 `>=3.10`

**判定：不成立。** 两次独立读数：`importlib.metadata.distribution("numpy").metadata["Requires-Python"]` = **`>=3.12`**——探针 ③ §A 首行 `numpy 2.5.5 Requires-Python='>=3.12'`（2026-12-10T10:26:33Z）+ 探针 ④ A 段 `{'version': '2.5.5', 'Requires-Python': '>=3.12'}`（2026-12-10T10:42:03Z）。审查者**未附任何读数或元数据出处**。⇒ §5.1「3.11 ❌ 不可声明」与 `U-18` 预案继续有效。
**处置**：§2.2 贴原始读数行，使该断言可被第三方复核（不是为驳回而驳回）。

### 不成立 2 — 发现 9：MPL-2.0 合规判定缺失

**判定：不成立。** v1.1 §11.4 已写「MPL-2.0 按原样分发不触发源码披露」——审查者建议补的正是该句。
**处置**：无正文改动；`tqdm` 双许可（`MPL-2.0 AND MIT`）本轮**未复核** ⇒ 在 §9.7 第 5 行登记为读数边界（**不得声称已核**）。

## 6. 元结论

1. **审查者也会错，且错在「未附读数」上**（发现 2 / 4 / 11 / 总评）：本轮 4 项被 E1 推翻。⇒ 纪律：判定审查意见同样要求读数，不以「审查者说的」为准。
2. **读数同样会推翻本档自己的断言**（发现 3）：与 DESIGN 轮「顺序方向写反」、IMPLEMENTATION 第一轮「许可证结论过强」同族——方向只能读数，不能推理。
3. **「E1 标签」纪律在第二轮仍被触发**（发现 1 / 3 / 14）：本轮补的是原始回显与引擎层实测，不是措辞。
4. **判据要落到可机械核验的形式**（发现 7 / 8 / 10 / 13）：I-6 改「不共享代码 + n-gram 集合交叉验证」、I-8 改「约定级守卫 + 已知绕过清单」、§9 标签按 RULE-1 升级、§8.4 给记录模板。
5. **未评估 ≠ 不采用**（`U-19` 细化 / `U-22` / `U-23`）：三处缺口如实登记，不写成已解决。
6. **本轮 9/16 成立、5/16 部分成立、2/16 不成立，不得归因为「文档变好」**：第二轮是本仓第一次 `implement` 档独立 pass（九维：依赖版本真实性 / API 下限 / 签名可实现 / 无虚构库 / 兼容性已验证 / 低效操作 / 外部复用七条 / 预填结论 / 失败可区分），审查面显著宽于第一轮。收口（Step 10）计划第三轮，目标 = v1.2。

## 7. v1.2 落实清单（R1-R16，已全部落地）

| # | 改动 | 来源 |
|---|---|---|
| R1 | §2.2 贴 `pip index versions` 首段逐字回显（rc 全 0）+ pre-release / yanked / 时点快照三条已知边界 | 发现 1 |
| R2 | §2.2 贴 numpy `Requires-Python` 原始读数（两次独立复测） | 发现 2 |
| R3 | §2.4 收录探针 ④ / ⑤ 两行（命令 + 读数文件 + 时点） | 发现 1 / 3 / 4 / 11 / 14 / 15 |
| R4 | §3.2 pandera 嵌套 dtype 精确表述 + 引擎层实测 + 导入路径判据读数 + `U-22` | 发现 3 |
| R5 | §3.4 单簇内存尖峰 + 三条缓解 + `U-19` 细化（不声称已限） | 发现 6 |
| R6 | §3.5 `compute_stats_single` 源码锚点（L294-L309）+ 明写总评被 E1 推翻 | 发现 4 / 总评 |
| R7 | §3.7 守卫已知限制显式登记（四项绕过）+ `U-23` | 发现 8 |
| R8 | §3.9 防御式二次置空 + 两条判据 + shims 静态保证（模块顶层调用点 = 0） | 发现 5 / 11 |
| R9 | §3.9 投影换行消歧 + `role` 白名单 + 单测判据 | 发现 12 |
| R10 | §3.10 归一化自写 + n-gram 集合交叉验证；§6 新增 `E_RECHECK_NGRAM_MISMATCH`；§7 I-6 改可判 | 发现 7 |
| R11 | §5.1 stdlib 措辞订正（3.12 新增 vs 3.13+；自限制而非必要性限制） | 发现 15 |
| R12 | §7 I-8 改「约定级守卫 + 已知绕过清单，不声称网络已隔离」 | 发现 8 |
| R13 | §8.1 `tests/test_dj.py` 断言点补防御式置空与两条静态扫描；§8.4 补红→绿 5 列记录模板 | 发现 5 / 13 |
| R14 | §9 头部按 RULE-1 改写 + 七条标签升级 `[已复核·第二轮]` + §9.7 状态列改第二轮裁决 + §9.8 改三轮计划 | 发现 10 |
| R15 | §11.2 补 `compute_stats_single` 具名锚点行；§11.5 补 sympy 筛选标准与数量目标 | 发现 4 / 14 |
| R16 | §13 新增 `U-22` / `U-23` + `U-19` 细化；§14 补 v1.2 修订行 | 全文 |

★ **落地校验（本轮执行，脚本在 `tmp/`，已 gitignore，不作为可重放证据入库）**：从 v1.0 备份重放三批替换（v1.0→v1.1 43 处 + v1.1→v1.2），产物与当前文档**逐字符相同**（53146 字符）；全文 markdown 表块列数自洽（21 块，0 处不一致）。

★ **另补两处一致性修正（不占 R 号）**：§13 G-1 行的「第二轮 `--mode implement` 独立 pass（§9.8，**待执行**）」与 §9.8 标题的「—— 两轮」——均为 v1.2 落盘后自查发现的陈旧措辞（与 §9.8 正文、头部独立 pass 行矛盾），已在同批内订正并写入 §14 v1.2 行；因此终态字符数由 53007 变为 53146。

★ **诚实边界**：`tools/probes/` 现 5 支探针 + 3 份读数文件，**尚未入 git**，收口时随本批一并提交；在此之前「可重放」指本机可重放，尚未进入版本库。`U-22` / `U-23` 未消；`tqdm` 双许可未复核；单簇成员数上界未验；第三轮独立 pass 未执行。
