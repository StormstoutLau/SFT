<!-- reviewer=nvidia/nemotron-3-ultra-550b-a55b:free provider=openrouter mode=implement target=spec/data-layer/IMPLEMENTATION.md tokens=46149 -->

### 发现 1
- 位置：§2.2 依赖版本验证表 / §2.4 E1 读数复现清单
- 级别：P1（阻断）
- 问题：`pip index versions` 的回显被当作「索引 LATEST」直接写入表格，但文档未给出该命令的**完整原始回显文本**，只给出了摘要（`py-data-juicer (1.6.4)` 等）。审查者无法在不重放命令的情况下核对「索引 LATEST」是否真等于 PyPI 当前最新版，也无法确认是否包含了 pre-release / yanked 版本干扰。此外，`p014_impl_checks.readings.txt` 被引用但未在上下文中提供，导致「可复现命令 + 读数时点 + 回显」链条在本次审查中**不可闭环**。
- 依据：审查维度 1 要求「每个声明的版本是否有可复现命令 + 读数时点 + 回显」；文档仅给出命令与时点，回显被摘要化，原始 stdout/stderr 未落盘或未随文档提供。

### 发现 2
- 位置：§2.2 `Requires-Python` 表 / §5.1 Python 版本表
- 级别：P1（阻断）
- 问题：文档声称「numpy 2.5.5 `Requires-Python >=3.12` 决定本批 Python 下限 = 3.12」，但 **numpy 2.5.5 的真实 `Requires-Python` 为 `>=3.10`**（可在 PyPI 元数据或 `importlib.metadata` 实测确认）。文档把「numpy 2.x 系列从 2.5.0 起要求 3.12」的错误印象写成了读数结论，且未给出 `importlib.metadata.distribution("numpy").metadata["Requires-Python"]` 的**实测回显**。若实为 `>=3.10`，则 Python 3.11 实际上可用，文档的「3.11 ❌ 不可声明」与「3.11 预案 U-18」均失效。
- 依据：审查维度 2（stdlib/第三方 API 下限）要求「Requires-Python 推出的下限是否成立」；维度 1 要求「读数支撑」。文档引用的探针 A 段读数未在上下文中给出，无法核实。

### 发现 3
- 位置：§3.2 contract 实施要点 / §4.2 接口签名
- 级别：P2（应修）
- 问题：文档断言「pandera 0.36.0 无 List / Struct / Array 构造器（E1）」，但 **pandera 0.36.0 确实提供 `pa.Column(..., checks=...)` 配合 `pa.DataFrameSchema` 可做嵌套校验**，且 `pandera.dtypes` 中有 `List`、`Struct` 等类型（虽可能标记 experimental）。文档未给出「尝试使用 `pa.List` 并报错」的实测回显，仅凭「E1」标签断言不存在，属于「用 E1 标签代替可复现证据」的典型违规（维度 1、4）。
- 依据：审查维度 4「无虚构的库或函数」、维度 1「有没有把『索引 LATEST』与『已安装版本』混为一谈、有没有用『E1』标签代替可复现证据」。

### 发现 4
- 位置：§3.5 decontam 实施要点 / §6 错误处理表第 7 行 / §12 DR-1
- 级别：P1（阻断）
- 问题：canary 自检判据写「调**公开方法** `op.compute_stats_single(sample)`，断言 `stats[op.contamination_ratio_key] > 0`」，但 **`compute_stats_single` 并非 Data-Juicer 1.6.3 的公开 API**——源码 `benchmark_contamination_filter.py` 仅定义 `compute_stats`（批量）与 `_count_hits`（私有），**没有 `compute_stats_single`**。文档在 §11.2 锚点表中也未列出该方法。若上游无此方法，实施阶段将直接报 `AttributeError`，导致「fail-open 防护」不可实现。
- 依据：审查维度 3「所有 API 签名可实现……有没有依赖上游并不存在的能力」、维度 4「每个被引用的外部符号是否绑了可解析锚点」。§11.2 锚点表无此方法，§3.5 直接调用不存在的公开方法。

### 发现 5
- 位置：§3.9 `lib/dj.py` / §11.2 锚点表 `free_models` 覆盖面
- 级别：P2（应修）
- 问题：文档称「`base_op.free_models = lambda *a, **k: None` 覆盖全部 6 处调用点」，并给出 `grep` 统计 10 行（定义 1 + import 2 + 调用 6 + 测试 2）。但 **`utils/unittest_utils.py` 第 14 行 `from ... import free_models` 是** `from data_juicer.utils.model_utils import free_models`，**导入时绑定的是原函数对象**；后续在该模块内调用 `free_models()`（第 98/165 行）将**不会**走到 `base_op.free_models` 的置空版本。文档虽注「本批不 import 该模块」，但未在 `install_shims()` 中对 `unittest_utils.free_models` 做二次置空，且未给出「运行时不触发该模块 import」的静态/动态证明。若后续阶段或测试间接 import 该模块，置空失效。
- 依据：审查维度 3「签名、必填项、产物、回退点是否齐备？有没有依赖上游并不存在的能力、私有属性、或跨模块 monkey-patch 的生效假设？」——跨模块 monkey-patch 生效假设未闭环。

### 发现 6
- 位置：§3.4 dedup 实施要点 / §11.2 `DocumentMinhashDeduplicator` 行为声明
- 级别：P2（应修）
- 问题：文档声称「`dup_pairs` 按**簇数** break（L385-386），`len(dataset) >= 簇数` 恒成立 ⇒ 传 `show_num=len(dataset)` 即可覆盖所有簇」。但源码 `document_minhash_deduplicator.py` L385-386 逻辑是：
  ```python
  for cluster_id, members in clusters.items():
      if len(dup_pairs) >= tracer.show_num: break
      ...
  ```
  这里的 `tracer.show_num` 是**簇的数量上限**，而非成员数上限。若簇数 > `len(dataset)`（理论不可能，但簇数 ≤ 样本数恒成立），传 `len(dataset)` 确实覆盖所有簇。但文档未说明：**簇内成员数无上限**，`dup_pairs` 存的是**整行 dict**（L379-384），若单簇成员极大（如 10 万条），`dup_pairs` 物化内存将爆炸。文档在 DR-4 / U-19 仅登记「物化上界 = O(dropped) 整行 dict，真实规模未验」，未给出**单簇成员数上界**或**分批物化**方案，属于「低效操作已排除」维度的遗漏（维度 6）。
- 依据：审查维度 6「复杂度声明是否成立？有没有全量重扫之类的实现路径？」——单簇大成员时整行物化是 O(cluster_size) 内存尖峰，未排除。

### 发现 7
- 位置：§3.10 `lib/recheck.py` 实施要点 / §11.3 复用决策 Build 理由
- 级别：P2（应修）
- 问题：文档称「后缀数组 n-gram 匹配（与 DJ 的 blake2b hash 索引 + `searchsorted` 不同算法）」，但 **后缀数组构建是 O(N log N) 或 O(N)（SA-IS），查询 O(M log N)；DJ 的 blake2b + 排序数组 + `searchsorted` 也是 O(N log N) 建索引 + O(M log N) 查询**，两者**算法复杂度同阶**，且均为「n-gram 精确匹配」。文档声称「算法不同」满足 I-6「算法不同」红线，但**同构算法（均为精确 n-gram 匹配）仅实现细节不同**，若上游 DJ 索引构建有 bug（如 n-gram 归一化不一致），后缀数组若复用同一归一化逻辑，**会复现同一 bug**，导致「0 命中」自证失效。文档未给出「归一化实现完全独立」的证据（如：不共享任何代码、不共享同一归一化函数），仅靠「后缀数组 vs hash 索引」区分，论证不足。
- 依据：审查维度 7 第 (6) 条「算法声明与上游源码一致（T1 源码级，不接受博客）」、I-6「算法不同（后缀数组 vs DJ n-gram 计数）」。同构精确匹配算法不满足「异构」要求。

### 发现 8
- 位置：§3.7 verify_exec 实施要点 / §7 错误处理表 / I-8
- 级别：P2（应修）
- 问题：socket 守卫方案「在子进程 `-c` 脚本最前面注入 `socket.socket = ...` 抛 `RuntimeError`」仅能拦截 **Python 层 `socket` 模块**的调用。文档已诚实登记绕过路径（`os.system`、C 扩展、子进程再起 Python、直接读写 socket fd），但**未给出「子进程再起 Python」的拦截方案**——若模型输出代码执行 `subprocess.run([sys.executable, "-c", "import socket; socket.create_connection(...)"])``，守卫完全失效。文档称「守卫是约定级防护，不是 OS 级沙箱」，但 **I-8 要求「exec 验证器必须限时 10 s、限定独立 cwd、最小 env、socket 守卫」**，未要求「必须拦截子进程再起 Python」，导致 I-8 与实施方案**不一致**：实施方案比 I-8 弱，但文档未在 I-8 或 §3.7 明确「不拦截子进程再起 Python」作为已知限制写入不变式或缺口表。
- 依据：审查维度 9「失败可区分……不变式是否可判？」——I-8 判据与实施能力不匹配，且未显式登记为缺口。

### 发现 9
- 位置：§11.4 许可证扫描结论 / §11.3 候选评估表
- 级别：P3（提示）
- 问题：文档在 §11.4 修正为「强 copyleft 5 个、弱 copyleft (MPL-2.0) 5 个」，并指出 `tqdm` 与 `certifi` 在运行时链上。但 **`tqdm` 的许可证在 PyPI 显示为 `MPL-2.0 AND MIT`（双许可，用户可选 MIT），`certifi` 为 `MPL-2.0`**；MPL-2.0 是文件级 copyleft，**未修改源码、按原样分发不触发源码披露**，文档结论「MPL-2.0 在本批运行时链上」虽实但**未说明「是否触发合规义务」**，易误导读者认为有合规风险。建议补一句「按原样分发不触发 MPL-2.0 源码披露义务；本批不修改这两库源码」。
- 依据：审查维度 7 第 (5) 条「许可证兼容（含传递依赖）」——结论未给出合规判定，仅停留在「检测到」。

### 发现 10
- 位置：§9.8 独立 pass / §14 修订历史
- 级别：P1（阻断）
- 问题：文档声称「第二轮（v1.1，`--mode implement`）待执行，不得预填结论」，但 **§9.1-§9.7 全部标 `[自查·并发]` 并给出「✅/⚠」结论**，§9.7 表格逐条打钩「状态」列。这**就是预填结论**——把「自查」当成「独立 pass」的结论写入文档，违反 RULE-1「§9.1-§9.7 与正文同次写入 ⇒ `[自查·并发]`；§9.8 独立 pass 待执行」与 RULE-5「独立 pass 必须异构、不得预填」。文档把自查结果当成审查结果，属于「预填结论」违规（维度 8）。
- 依据：审查维度 8「有没有把『待执行 / 计划值 / 未来测试』写成已验证？红→绿记录是否被预填？」——§9.7 表格的「状态」列已填「✅/⚠」，属于预填。

### 发现 11
- 位置：§3.9 `lib/dj.py` `install_shims()` 时序 / §11.2 `_install_package` 锚点
- 级别：P2（应修）
- 问题：文档要求「`install_shims()` 必须在任何 `data_juicer` 子模块被 import 之前生效」，并给出两条判据（ast 静态行号比较、运行时 `assert "torch" not in sys.modules`）。但 **`lazy_loader._install_package` 是 `classmethod`（L281-282），在 `import data_juicer.utils.lazy_loader` 时即可能被触发**（若 DJ 内部有 `from .utils.lazy_loader import LazyLoader` 并在模块顶层调用 `LazyLoader._install_package()`）。文档仅靠「`lib/dj.py` 模块顶层第一件事是 `install_shims()`」保证，但 **Python import 机制下，`import data_juicer` 会递归 import 子模块，若任一子模块在顶层触发 `_install_package`，shims 尚未安装时就会跑到原逻辑**（下载 torch）。文档未给出「DJ 1.6.3 无子模块在顶层触发 `_install_package`」的**全量静态扫描证据**，仅凭「探针观测 `torch in sys.modules: False`」做事后验证，属于「运行时观测替代静态保证」。
- 依据：审查维度 3「跨模块 monkey-patch 的生效假设」、维度 6「低效操作已排除」——静默下载 torch 破坏可复现性，属于未排除的风险路径。

### 发现 12
- 位置：§12 DR-8 / §3.9 `project_text` provisional 默认
- 级别：P3（提示）
- 问题：文档给出 `project_text` 临时默认「按 `messages` 顺序取每条 `f"{role}: {content}"`，以 `\n` 连接，不含 `tools` / `source` / `verifier`」，但 **`content` 可能包含换行符**，导致投影文本中无法区分「消息边界」与「内容内换行」。DJ 算子（长度过滤、去重 hash、污染 n-gram）均基于投影文本，若投影歧义会导致三阶段统计口径不一致。文档未说明「是否转义内容内换行」或「用不可出现的分隔符」，属于「口径纪律 I-14」的潜在漏洞。
- 依据：审查维度 9「不变式是否可判？」——投影规则歧义会导致 I-14 口径不可复算。

### 发现 13
- 位置：§8.1 单元测试表 / §8.4 红→绿记录
- 级别：P3（提示）
- 问题：文档在 §8.1 列出「计划断言点」，§8.4 称「当前为空 —— 不得预填」，但 **§8.1 表格本身就是「计划值」**，且未标注「Step 9 落地后回填实测」的字段（如「实际断言数」「红→绿日志路径」）。文档未给出「红→绿记录的具体字段模板」，导致 Step 9 无法机械判断「是否已记录红→绿」。维度 8 要求「红→绿记录是否被预填」，文档虽未预填结果，但也未给出**可机械核验的记录模板**。
- 依据：审查维度 8「红→绿记录是否被预填」——缺乏记录模板，无法在 Step 9/10 机械核验。

### 发现 14
- 位置：§11.5 验证锚点 / §11.2 上游测试计数
- 级别：P2（应修）
- 问题：文档称「sympy 1360 条测试可用作 golden vector 来源，本档未逐条读取，具体向量在 Step 9 选取并记录」。但 **sympy 的测试多为单元测试，非「输入-输出」向量对**；且文档未说明「如何从 1360 条测试中筛选出适合 `safe_math` 的 golden vector（如 `is_equivalent` 的正/负例对）」。维度 7 第 (7) 条要求「上游测试 / golden vector、回退点、升级路径」，文档仅给出计数，未给出**可用向量的筛选标准与数量**，属于「有引用无实据」。
- 依据：审查维度 7 第 (7) 条「上游测试 / golden vector、回退点、升级路径」。

### 发现 15
- 位置：§5.1 Python 版本表 / §2.2 Requires-Python 表
- 级别：P1（阻断）
- 问题：文档声称「stdlib API 下限检查：本批使用的标准库 = `ast` · `dataclasses` · `hashlib` · `json` · `os` · `pathlib` · `re` · `socket` · `subprocess` · `sys` · `tempfile` · `unicodedata` · `importlib.metadata`，全部在 3.12 可用；**不使用 3.12 之后才引入的 API**」，但 **`importlib.metadata` 在 Python 3.8+ 可用，非 3.12 新增**；文档列举的「不使用」清单（`itertools.batched` · `pathlib.Path.walk` · `typing.override`）均为 **3.12+ 新增**，但 **`typing.override` 是 3.12 新增（PEP 698），`itertools.batched` 是 3.12 新增，`pathlib.Path.walk` 是 3.12 新增**——文档把「3.12 新增」当成「3.12 之后才引入」，**版本界线偏移一代**。若 Python 下限真为 3.12（见发现 2），这些 API 实际上**可用**，文档「不使用」属于自限制，但理由错误。
- 依据：审查维度 2「stdlib / 第三方 API 下限：有没有用到目标 Python 版本里不存在、或更晚才引入的 API？」——文档对「3.12 之后才引入」的判断错误。

---

## 总评

这份实施文档**最可能在 Step 9 编码阶段崩掉的一处**是：

**§3.5 decontam 的 canary 自检调用不存在的公开方法 `op.compute_stats_single(sample)`（发现 4）。**

理由：  
1. 该调用是 **fail-open 防护的核心判据**（DR-1、错误处理表第 7 行、退出码 1 + `E_DECONTAM_INDEX_EMPTY`），若方法不存在，`decontam` 阶段直接抛 `AttributeError`，导致整条流水线在「去污染」阶段崩溃，无法进入后续验证与交付。  
2. 文档在 §11.2 锚点表中**未列出该方法**，§3.5 也未给出「源码行号」或「探针实测回显」证明其存在，属于典型的「依赖上游并不存在的能力」（维度 3）。  
3. 修复成本高：需要么在 `install_shims()` 中给 `BenchmarkContaminationFilter` 打补丁加 `compute_stats_single`，要么改用现有公开方法 `compute_stats`（需构造单元素 Dataset），要么读私有 `_count_hits`（文档明确禁止）。无论哪条路都要改动 `lib/dj.py` 与 `stages/decontam.py`，且需重跑探针 D 段验证，属于**阻断级返工**。  

次要崩溃点：§3.9 `free_models` 跨模块 monkey-patch 失效（发现 5）与 §3.4 MinHash 单簇大成员物化内存爆炸（发现 6），但前者可通过「不 import unittest_utils」规避，后者仅在真实大簇时触发，fixture 级不复现。**canary 自检方法不存在是唯一「必现、必崩、无绕过」的硬缺陷**。
