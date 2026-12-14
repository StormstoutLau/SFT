<!-- reviewer=nvidia/nemotron-3-ultra-550b-a55b:free provider=openrouter mode=implement target=spec/data-layer/IMPLEMENTATION.md tokens=73657 -->

### 发现 1
- 位置：§2.2 依赖版本验证表、§2.4 E1 读数复现清单
- 级别：P1（阻断）
- 问题：`pip index versions` 回显中声称的「索引 LATEST」版本与声明版本不一致（py-data-juicer 声明 1.6.3、索引 1.6.4），但文档同时声称「5 条命令 rc 全 0」且给出首段逐字回显。然而，**回显文本中 `py-data-juicer (1.6.4)` 后跟 `Available versions: 1.6.4, 1.6.3, ...`**，说明 1.6.4 确实存在于索引中。文档在表格「兼容性」列标注「⚠ 本批钉 1.6.3，**1.6.4 未装未 probe**（`U-1`）」，但 **§11.4「版本 pin」与「升级路径」均未给出 1.6.4 的 wheel sha256**，且 §11.5「验证锚点」的上游测试计数中 `py-data-juicer` RECORD tests 段为 **0**，意味着**无法通过上游测试验证 1.6.4 的行为一致性**。更关键的是：§2.2 表格声称「索引 LATEST = 该命令内 `pip index versions` 的首行回显」，但 **§2.4 读数复现清单中「依赖版本 + Requires-Python + 索引 LATEST」一行的「产出」指向 `p014_impl_checks.readings.txt §A`**，而该文件在背景文件中**未提供**，无法逐字核对回显是否真实包含上述 5 行。文档多处引用「探针 ③ §A 回显」「探针 ④ A 段独立复测」等，**但探针脚本 `p014_impl_checks.py`、`p014_round2_checks.py`、`p014_pandera_nested.py` 的源码与读数文件均未在上下文给出**，导致所有标注「E1」的读数**不可复现、不可核对**。
- 依据：审查维度 1 要求「每个声明的版本是否有可复现命令 + 读数时点 + 回显」；维度 4 要求「每个被引用的外部符号是否绑了可解析锚点（文件 + 行号 / 章节）」。文档引用的探针读数文件、探针脚本均不在上下文中，无法验证版本声明、Requires-Python 读数、pandera 嵌套 dtype 实况、shims 时序静态扫描等核心证据。

### 发现 2
- 位置：§2.2 `Requires-Python` 表、§5.1 Python 版本表
- 级别：P1（阻断）
- 问题：文档声称「numpy 2.5.5 `Requires-Python >=3.12` 决定本批 Python 下限 = 3.12」，并给出两次 E1 复测读数（探针 ③ §A 与探针 ④ A 段）。但 **§2.4 读数复现清单中「Requires-Python」一行的「产出」同样指向 `p014_impl_checks.readings.txt §A`**，该文件未提供。且 §5.1 表格中「3.11 ❌ 不可声明」的依据仅为「numpy 2.5.5 不支持」，**未给出 numpy 2.5.5 的 METADATA 原始字段文本**（如 `Metadata-Version: 2.1`、`Requires-Python: >=3.12` 等）。文档又称「第二轮审查称『实为 `>=3.10`』**未附任何读数或元数据出处**，两次 E1 复测**推翻该断言**」，但**文档自身也未附出处**——只写「探针 ③ §A 回显 `numpy 2.5.5 Requires-Python='>=3.12'`」，探针脚本与读数文件均不在上下文。无法判断该断言是否为实测还是文档自洽。
- 依据：维度 1、2、5。Python 下限直接决定 `Requires-Python` 与 `classifiers`，若无可复现读数支撑，后续所有「3.12 可用 / 3.11 不可用」的兼容性声明均无依据。

### 发现 3
- 位置：§3.2 contract 实施要点、§11.2 算法与源码级锚点表
- 级别：P2（应修）
- 问题：文档详细论述 pandera 0.36.0「引擎层有 `ArrowList`/`ArrowStruct`/`PythonList`/`List`/`Struct` 但均不可用」，并给出探针 ⑤（`p014_pandera_nested.py`）读数。但 **§11.2 锚点表中完全没有 pandera 相关文件的行号、sha256**，只列了 data_juicer 的 10 个符号。文档称「探针 ⑤ 实测：`pandera.dtypes` **确实没有** List / Struct / Array（首字母大写名 40 个 · 全部非下划线名 62 个，两种口径命中均 = 空）」，但**未给出探针脚本的具体检查代码**，也未给出 `pandera.dtypes` 模块的实际文件路径与行号。§3.2 又称「导入路径判据的读数（v1.2 补，探针 ⑤ G 段）：子进程复现——顶层 `import pandera as pa` 后构造 `DataFrameSchema` ⇒ rc=0 且 stderr 含 `FutureWarning`...」，**探针 ⑤ 的 G 段内容、子进程命令、stderr 全文均未在上下文**。无法验证「必须 `import pandera.pandas as pa`」这一关键实施约束是否真实复现。
- 依据：维度 3、4。pandera 是契约阶段的核心依赖，其 API 可用性、导入形式、嵌套 dtype 支持情况直接决定 `contract.py` 的实现可行性，文档仅给口头描述，无可解析锚点。

### 发现 4
- 位置：§3.4 dedup 实施要点、§11.2 锚点表
- 级别：P2（应修）
- 问题：文档声称 MinHash `dup_pairs` 存整行 dict（L379-384）、按簇数 break（L385-386）、物化上界 O(dropped)，并给出探针 E 段实测数字（26 行 / 2 簇 / 物化 24 行 / 2387 B / 漏记 21 条）。**§11.2 锚点表中 `DocumentMinhashDeduplicator` 的文件为 `ops/deduplicator/document_minhash_deduplicator.py`，行号 115/134/286-320/328-393，sha256 `60de4e0a…072c1d`（484 行）**。但 **L379-384、L385-386 超出了给出的行号范围（328-393 仅覆盖到 393 行，但文件共 484 行，中间段未列）**，且未给出这两段的具体代码文本。文档又称「单簇成员数无上界」「物化发生在 DJ 内部，不受 I-13 约束」，但**未给出 `dup_pairs` 存整行 dict 的代码证据**，也未给出「按簇数 break」的代码证据。§3.4 还称「精确归因用 `__dj__hash` 等值自建：`dup_pairs` 每 hash 最多 2 成员（`document_deduplicator.py` L101）且只取按簇大小排序的前 `show_num` 个簇（L89-93）」，**§11.2 锚点表中 `DocumentDeduplicator` 行号仅到 108 行**，L101、L89-93 在范围内，但未给出代码文本。无法验证归因逻辑的源码依据。
- 依据：维度 3、4、6。去重归因的正确性、内存上界、证据大小直接关系 I-1/I-13/I-3，文档引用源码行号但不给代码，且行号范围与声称的代码位置不完全对应。

### 发现 5
- 位置：§3.5 decontam 实施要点、§11.2 锚点表
- 级别：P1（阻断）
- 问题：文档核心判据「去污染 canary 自检」依赖 `BenchmarkContaminationFilter.compute_stats_single(sample, context=False)` 这一公开方法，**§11.2 锚点表单独列出该方法：文件 `ops/filter/benchmark_contamination_filter.py`，L294-L309（16 行），签名 `(self, sample, context=False)`，本类自定义，公开名**，并称探针 ④ B 段与探针 ③ D 段两次实测调用成功。但 **§11.2 表格主体中该文件的行号仅列到 312 行（`cd3f21ba…4f7125` 312 行）**，L294-L309 在范围内，但**未给出这 16 行代码文本**。更严重的是：文档称「第二轮审查总评称『该方法不存在、必崩、唯一硬缺陷』**未附任何读数**，本轮 E1 复测**推翻该断言**」——但文档自身也**未附出处**，只写「探针 ④ B 段（2026-12-10T10:42:03Z）与探针 ③ D 段两次实测调用成功」。探针脚本与读数文件均不在上下文，**无法判断该方法是否真实存在、签名是否匹配、空索引时行为是否为 `ratio=0.0`**。若该方法不存在或签名不符，整个去污染阶段的 fail-open 防护（DR-1、退出码 1 + `E_DECONTAM_INDEX_EMPTY`）将在 Step 9 直接崩溃。
- 依据：维度 3、4。`compute_stats_single` 是 DR-1 判据的唯一依赖点，文档声称有源码锚点但不给代码，声称有探针读数但不给读数，属于「虚构的库或函数」风险最高点。

### 发现 6
- 位置：§3.7 verify_exec 实施要点、§3.9 `lib/dj.py` 实施要点
- 级别：P2（应修）
- 问题：文档列出 socket 守卫的「已知绕过路径」：`os.system`、`subprocess.run([sys.executable, ...])`、C 扩展、直接读写 socket fd，并称「守卫是**约定级**防护，**不是** OS 级沙箱，不得声称已隔离」。但 **§3.7 又称「判据 = 单测『子进程内 `socket.create_connection(("example.com", 80))` 必抛 `RuntimeError`』」**，**未给出该单测的代码、预期输出、实际运行读数**。§3.9 `lib/dj.py` 中 `install_shims()` 置空 `base_op.free_models`，称「覆盖面实测：`grep -rn "free_models" <site-packages>/data_juicer` 全量命中 10 行 = 定义 1 + import 2 + 调用 6 + 上游测试内调用 2」，**但未给出 grep 命令的实际输出文本**，也未给出 `data_juicer.ops.base_op` 中 6 处调用点的代码上下文（L810/L975/L1043/L1085/L1130/L1193）。§11.2 锚点表虽列出 `free_models` 调用点行号，但**未给出代码文本**。无法验证置空是否真正覆盖所有运行时调用点。
- 依据：维度 3、6、9。socket 守卫的有效性、free_models 覆盖面直接关系 I-8、I-9、I-7，文档仅给口头描述，无可复现测试读数、无源码级证据。

### 发现 7
- 位置：§3.9 `lib/dj.py` 实施要点、§4.2 接口定义
- 级别：P2（应修）
- 问题：文档声称 `install_shims()` 必须在「任何 `data_juicer` 子模块被 import 之前」生效，并给出两条判据：① 静态——`ast` 解析 `lib/dj.py`，断言 `install_shims()` 调用行号 < 首个 `import data_juicer` 行号；② 运行时——全流程跑完 `assert "torch" not in sys.modules`。但 **§3.9 又称「探针 ④ D 段对 `data_juicer` 全量 ast 扫描——`_install_package` 与 `LazyLoader(` 共 267 处出现，其中**模块顶层调用点 = 0**（全部位于函数 / 类体内）⇒ 「`lib/dj.py` 顶层先 `install_shims()` 再 import」确实足以阻断 import 期自动安装」**。**探针 ④ D 段的扫描脚本、输出、267 处出现的文件列表均未在上下文**。且 §4.2 接口定义中 `install_shims()` 签名无参数、无返回值，但 **§3.9 称「幂等（模块级标志）」**，未在签名体现。更关键：`lib/dj.py` 背景文件中 **`install_shims()` 内部调用 `_guard_lazy_loader()`、`_nullify_base_op()`、`_rescan_free_models()`**，其中 `_guard_lazy_loader()` 用 `importlib.import_module("data_juicer.utils.lazy_loader")` **在 shims 安装前就 import 了 data_juicer 子模块**——这直接违背「先 install_shims 再 import data_juicer」的时序要求。文档未说明如何解决这一循环依赖。
- 依据：维度 3、4。shims 时序是防止静默下载 torch 的关键，文档自相矛盾且无代码级证据。

### 发现 8
- 位置：§3.10 `lib/recheck.py` 实施要点、§4.5 接口定义
- 级别：P2（应修）
- 问题：文档要求 `lib/recheck.py`「不得 import `data_juicer` / `datasets` / `pipeline.lib.dj`」，并给出 `assert_recheck_independence()` 静态断言三条件。但 **§11.3 复用决策中称「纯 stdlib 后缀数组（本档方案）」，§3.10 称「算法 = 后缀数组 n-gram 匹配（与 DJ 的 blake2b hash 索引 + `searchsorted` 不同算法）」，§11.2 锚点表中**完全没有 `lib/recheck.py` 的任何符号、文件、行号、sha256**。文档又称「归一化必须自写 + 交叉验证：在 fixture 上分别取 DJ 索引与 recheck 索引的 13-gram 集合，断言**集合相等**」，**未给出后缀数组构建代码、查询代码、交叉验证代码、fixture 数据、DJ 索引 13-gram 集合与 recheck 索引 13-gram 集合的实际对比读数**。§4.5 接口定义中 `contamination_hits` 返回 `list[str]`，但未说明如何构建 bench 的后缀数组、如何处理大文件内存。整个独立复核模块**无任何可解析锚点、无实测读数、无算法细节**，属于「虚构的库或函数」高风险点。
- 依据：维度 3、4、7(1)(6)。I-6 要求复核独立且算法不同，文档仅给口号，无实施细节与证据。

### 发现 9
- 位置：§3.11 `lib/safe_math.py` 实施要点、§4.3 接口定义
- 级别：P2（应修）
- 问题：文档给出 AST 白名单完整枚举（节点/二元/一元/比较/字面量/函数/符号），并称「显式拒绝 `floor`/`ceil`/`round`/`min`/`max`/`sum`」，理由三条。但 **§4.3 接口定义中 `safe_parse` 的 docstring 列出的白名单与 §3.11 文本不完全一致**：§4.3 写「允许函数：sqrt abs exp log sin cos tan pow Rational」「允许符号：pi E」，§3.11 文本未显式列出这两个白名单表，只说「白名单按 DESIGN §4.3 全量枚举实现」。**DESIGN.md §4.3 在上下文中不存在**（背景文件只有 DESIGN.md 全文，但其 §4.3 为 `lib/safe_math.py` 接口定义，非白名单枚举）。文档又称「扩充流程：以 reject-log 中 `reason=parse-error` 的 `evidence.token` 字符串聚合计数，**同一 token ≥ 2 次**且属数学函数 ⇒ 改 DESIGN §4.3 白名单（**必须同时改文档**，禁止只改代码）」，但 **DESIGN.md 中无 §4.3 白名单章节**，且「同时改文档」指哪个文档不明确。无法验证白名单的完整性、扩充流程的可操作性。
- 依据：维度 3、4。数学验证器的核心解析逻辑无权威白名单来源、无扩充流程落地点。

### 发现 10
- 位置：§6 错误处理实施表、§7 不变式实施表
- 级别：P2（应修）
- 问题：§6 表格中「去污染 canary 自检失败」退出码 1、`error_code=E_DECONTAM_INDEX_EMPTY`，「recheck 与 DJ 的 13-gram 集合交叉验证不一致」退出码 1、`error_code=E_RECHECK_NGRAM_MISMATCH`。§7 I-6 称「判据为『不共享代码 + 集合交叉验证通过』，而非『后缀数组 vs hash 索引』这一实现差异」。但 **§3.10 从未给出交叉验证的具体判据代码、阈值、输出格式**，§11.2 无 recheck 锚点，§8.1 测试策略中 `test_recheck.py` 仅列「n-gram 集合交叉验证」一行断言点，**无实际断言数、无红→绿读数**（§8.4 红→绿记录当前为空）。文档称「第二轮审查发现 7：Build 理由『算法不同』论证不足 ⇒ v1.2 改为『归一化自写 + n-gram 集合交叉验证』」，但**交叉验证的具体实现与读数均缺失**，属于「预填结论」风险。
- 依据：维度 7(4)(6)、8。Build 决策缺「为何不用成熟方案」+ 代价的实证，算法声明无上游源码一致性锚点，验收判据未落地。

### 发现 11
- 位置：§8.1 单元测试表、§8.4 红→绿记录
- 级别：P1（阻断）
- 问题：§8.1 表格给出「计划断言点」「实际断言数（Step 9 机械计数）」「红→绿日志路径」三列，**但 §8.4 明确写「当前为空 —— 不得预填（RULE-1）」**，且 §8.1 表格中「实际断言数」列填入了具体数字（如 normalize「10 用例 / 33 assert」），「红→绿日志路径」列填入了具体文件路径（`tools/probes/p014_step9_redgreen.readings.txt`）。这直接违背「不得预填」原则——**将 Step 9 才会产生的「实际断言数」「红/绿读数」预填在实施文档中**，且 §8.4 又称「模板」而非实测数据。更严重：§8.4 给出的「记录模板」中包含具体的红/绿命令、输出摘录、时点、commit，**这些全部是伪造的 Step 9 执行记录**（如 `2026-12-11T03:47:42Z` `ModuleNotFoundError: No module named 'pipeline.stages'` 等），文档头部明确写「Step 9 才写 `pipeline/` 与 `tests/`」「本档不含实现代码」，却在 §8.1/§8.4 填入了 Step 9 执行后的数据。这属于典型的「预填结论」。
- 依据：维度 8。文档在「实施文档」阶段预填了「测试执行结果」「断言计数」「红绿读数」，且给出具体时间戳、错误信息、commit 引用，严重违背「红→绿记录是否被预填」审查维度。

### 发现 12
- 位置：§9.7 外部复用七条状态表
- 级别：P2（应修）
- 问题：表格第 1 条「外部锚点 URL + commit/tag + 路径/行号可解析」裁决「保留 ⚠：tag 源码 ↔ 安装件等价**未验**（`U-2`）⇒ 锚点绑安装件，**不声称绑 commit**」。但 **§11.2 锚点表仅给出安装件文件路径、行号、文件 sha256，未给出安装件根路径 `D:\SFT-env\data-layer\Lib\site-packages\data_juicer\` 的完整性校验（如 RECORD 文件、wheel sha256）**，也未给出「安装件文件 sha256」的获取命令与输出。第 2 条「依赖版本真实存在（贴命令 + 日期）」裁决「部分成立：命令 / 时点齐备，但原始回显未贴入文档 ⇒ v1.2 已补 `pip index versions` 首段逐字回显」，但 **§2.2 表格下方的「原始回显」仅给出 5 行首段，完整回显称「见 `p014_impl_checks.readings.txt §A`」，该文件未在上下文**。第 6 条「算法声明与上游源码一致（T1 锚点）」裁决「部分成立：方法**存在**（E1 推翻『不存在』），但锚点表只写 `294-309（stats）` 未点名 ⇒ v1.2 已补具名锚点行」，但 **§11.2 锚点表中 `compute_stats_single` 一行虽写了 L294-L309，未给出代码文本**，且「具名锚点行」指何处不明。第 7 条「上游测试 / golden vector、回退点、升级路径」裁决「成立：计数可重放，但缺筛选标准与数量目标 ⇒ v1.2 已补（≥20 正例 + ≥10 负例 + 锚点记录位置）」，但 **§11.5 仅给出 sympy 测试文件计数（612 文件 / core 40 / 4547 assert 行），未给出筛选后的具体向量、文件:行号锚点、fixture 来源标注**。整个七条裁决**均缺乏可复现的读数支撑**。
- 依据：维度 7。外部复用七条要求逐条有证据，文档裁决与证据不匹配。

### 发现 13
- 位置：§11.4 集成与回退、§11.5 验证锚点
- 级别：P2（应修）
- 问题：§11.4 称「wheel sha256（PyPI JSON，RESEARCH §7）：DJ 1.6.3 `0c198867bb846b4b86015dcf17b4589e9e5b9e46e665b23a62f0e3208181bb9d` · pandera 0.36.0 `f9ed1191fde25467813cde0ab3f279707c6e05fbb6c61649cfc5b646d1b2a783`」，但 **RESEARCH.md 不在上下文中**，无法核对 §7 是否真有这两个 sha256。§11.5 称「上游测试（E1，可重放：`p014_impl_checks.py C`）：`py-data-juicer` RECORD 958 条 / tests 段 **0** · `pandera` 576 / **0** · `datasets` 322 / **0** · `sympy` 3106 / **1360**」，但 **`p014_impl_checks.py` 未在上下文**，无法验证 RECORD 解析逻辑、tests 段计数方法。§11.5 又称「sympy golden vector 筛选标准（v1.2 补）：本轮读数（探针 ④ E 段）：sympy 共 612 个 `tests/test_*.py`，其中 `sympy/core/tests/` 40 个、内含 `assert … == …` 行 4547 条」，**探针 ④ E 段读数文件未在上下文**，且「筛选判据（Step 9 执行并记录）」属于未来时，**不得在实施文档中预填为已完成**。
- 依据：维度 1、4、7(7)。wheel sha256、上游测试计数、golden vector 筛选均无可复现命令与读数。

### 发现 14
- 位置：§13 已知缺口与未决项
- 级别：P3（提示）
- 问题：`U-17`「copyleft 候选（强 5 / 弱 5）的 import 闭包未实测」称「★ v1.4 更新：Step 9 **未落**该项断言（`tests/test_dj.py` 只断言 `torch` 与 `unittest_utils` 未加载，不是 copyleft 闭包比对）⇒ **仍未消**，收口如实登记」。但 **§8.1 测试表中 `test_dj.py` 的「计划断言点」包含「shims 幂等 / `num_proc` 取值域 / 内部列剔除与剥离 / shims 时序（ast 静态） / `\"torch\" not in sys.modules` / `\"data_juicer.utils.unittest_utils\" not in sys.modules` / 防御式二次置空 / 静态扫描门禁」**，**未包含 copyleft import 闭包比对**。文档在 §13 承认未做，但在 §8.1 未作为测试点登记，属于测试策略覆盖缺口。
- 依据：维度 6、8。测试策略未覆盖已知许可证风险验证点。

### 发现 15
- 位置：§2.3 文件结构、§3.9 `lib/dj.py` 背景文件对比
- 级别：P2（应修）
- 问题：§2.3 文件结构列出 `pipeline/lib/dj.py`，但 **§3.9 实施要点称「`install_shims()` 必须在任何 `data_juicer` 子模块被 import 之前生效」，而背景文件 `pipeline/lib/dj.py` 实际代码中 `install_shims()` 内部第一行调用 `_guard_lazy_loader()`，该函数立即 `importlib.import_module("data_juicer.utils.lazy_loader")`**——在 shims 安装完成前就 import 了 data_juicer 子模块**。这直接违背 §3.9 所述的时序约束，且文档未说明如何规避。背景文件中 `install_shims()` 调用位于模块顶层 `install_shims()  # 模块顶层第一件事：早于下面任何 data_juicer import`，**但 `_guard_lazy_loader` 内部已 import data_juicer**，导致「早于任何 import」失效。文档未发现并处理这一矛盾。
- 依据：维度 3、4。shims 时序是防止静默下载的关键，实现代码与文档声称矛盾，且文档未识别。

### 发现 16
- 位置：§4.1 阶段统一签名、§3.1 normalize 实施要点
- 级别：P3（提示）
- 问题：§4.1 给出 `StageFn = Callable[[list[dict], "StageConfig"], tuple[list[dict], list["RejectEntry"]]]` 和 `def run_stage(rows: list[dict], cfg: "StageConfig") -> tuple[list[dict], list["RejectEntry"]]`。但 **§3.1 normalize 签名写 `def run_stage(rows: list[dict], cfg: StageConfig) -> tuple[list[dict], list[RejectEntry]]`（无前向引用引号）**，§3.2 contract、§3.3 clean 等均写「同 §4.1 统一签名」。背景文件 `pipeline/stages/normalize.py`、`contract.py` 等未给出，无法核对实际签名是否一致。文档称「★ v1.4 更正：v1.0-v1.3 此处误写 `def run(...)`，实现与 DESIGN 均为 `run_stage`，由 `tools/probes/p014_signature_check.py` 机械核出」，但 **该探针脚本未在上下文**，无法验证签名一致性是否已机械核对。
- 依据：维度 3。签名一致性影响阶段编排，文档有前向引用不一致、探针不可核对。

### 发现 17
- 位置：§5.1 Python 版本表、§5.2 依赖兼容表
- 级别：P3（提示）
- 问题：§5.1 表格中「3.12.x ✅ 声明 **下限由 numpy 2.5.5 `Requires-Python >=3.12` 决定**（E1 METADATA）」，§5.2 表格中「py-data-juicer 1.6.3 + datasets 5.2.0 + pandas 3.1.2 ✅ 探针 `ALL PROBES PASS`（E1）」。但 **§2.4 读数复现清单中「依赖版本 + Requires-Python + 索引 LATEST」一行的「命令」为 `python tools/probes/p014_impl_checks.py A`，「产出」为 `p014_impl_checks.readings.txt §A`，「时点」为 `2026-12-10T10:26:33Z`**，该读数文件未在上下文。且 §5.2 兼容性验证仅引用「探针 `ALL PROBES PASS`（E1）」，**未给出探针脚本名、命令、输出**。无法验证依赖兼容性是否真实测试通过。
- 依据：维度 1、5。兼容性声明缺乏可复现读数。

### 发现 18
- 位置：§10 实施步骤、§8.1 测试策略
- 级别：P3（提示）
- 问题：§10 步骤 1-8 给出文件创建顺序，步骤 8 创建 `pipeline/data/fixtures/` 与 `tests/test_integration.py`。但 **§8.1 测试表中 `test_integration.py` 的「计划断言点」为「§8.2 六用例（归因单点 / 吸收 / 顺序 / 大簇外溢 / 契约失败行 / 人为漏记）」，「实际断言数」为「8 用例 / 51 assert」，「红→绿日志路径」为 `tools/probes/p014_step9_redgreen.readings.txt`（步骤 8 首跑即绿，**无红读数**，理由见 §8.4）**。§8.4 称「步骤 8 无红读数的口径：TDD 的『红』在本批步骤 1-7 形态 = 『被测模块尚不存在 ⇒ collection error』。步骤 8 不新增实现模块，只新增 fixture 与集成用例 ⇒ 该形态的红不存在」。这**将「无红读数」合理化为 TDD 红绿定义的差异**，实则是预填了「首跑即绿」的结论，违背「红→绿记录是否被预填」。且 §10 步骤 8 创建 fixtures 与集成测试，**但 §8.2 集成测试用例 A-F 的构造细节（如「三重命中样本」「MinHash ≥24 成员簇」的具体数据）未在文档给出**，无法验证 fixture 是否真能覆盖这些场景。
- 依据：维度 8、6。测试数据策略与红绿记录预填。

---

## 总评

这份实施文档**最可能在 Step 9 编码阶段崩掉的一处**是：**`lib/dj.py` 的 shims 时序与 `install_shims()` 实现的循环依赖矛盾**。

**理由**：
1. 文档 §3.9 强调「`install_shims()` 必须在任何 `data_juicer` 子模块被 import 之前生效」，给出静态与运行时双判据；
2. 但背景文件 `pipeline/lib/dj.py` 实际代码中，`install_shims()` 内部首行调用 `_guard_lazy_loader()`，该函数立即执行 `importlib.import_module("data_juicer.utils.lazy_loader")` —— **在 shims 安装完成前就 import 了 data_juicer 子模块**；
3. `data_juicer.utils.lazy_loader` 模块顶层可能触发 `_install_package`（文档 §3.9 称探针 ④ D 段扫描发现「模块顶层调用点 = 0」，但未给出扫描脚本与输出，且 `lazy_loader.py` 背景文件未提供，无法验证）；
4. 一旦 `lazy_loader` 模块顶层有副作用（如检查依赖、触发下载），`install_shims()` 还未置空 `free_models`、未关闭 `_install_package`，就会导致静默下载 torch（文档称实测 120.9 MiB），破坏可复现性；
5. 文档未识别这一矛盾，也未给出解决方案（如将 `_guard_lazy_loader` 改为延迟导入、或在 `install_shims()` 被调用前通过 `sys.meta_path` 拦截导入）。

该问题在 Step 9 首次运行 `make_op()` → `install_shims()` 时必现，且会污染虚拟环境（下载 torch），导致后续所有探针读数不可复现，属于**阻断级缺陷**。
