# 异构审查判定（第三轮 · 收口）：P-014 数据层 IMPLEMENTATION

---
id: data-layer-IMPLEMENTATION-ADJUDICATION3
type: design
version: 1.0
status: in-review
date: 2026-12-14
depends: [data-layer-IMPLEMENTATION]
upstream: null
---

> **被审**: [IMPLEMENTATION](../../spec/data-layer/IMPLEMENTATION.md) v1.4（判定针对 v1.4；处置落 v1.5）
> **审查者**: `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode implement` 九维），与实现者（MiniMax-M3-Pro）异家族
> **轮次**: 第三轮 —— 收口（Step 10）的 RULE-5 主动 pass，非补审
> **原始审查**: [p014-implementation.review3.md](./p014-implementation.review3.md) —— 18 条发现 + 总评；`tokens=73657`（prompt 63670 / completion 9987）；一次通过，无重试
> **本轮背景文件**: `spec/data-layer/DESIGN.md` · `pipeline/models.py` · `pipeline/stages/deliver.py` · `pipeline/stages/dedup.py` · `pipeline/lib/dj.py` · `pipeline/cli.py`
> **本轮未提供的背景**: `tools/probes/**`（全部探针脚本与读数文件）· `spec/data-layer/RESEARCH.md` · `pipeline/stages/` 其余六段 · `tests/**` ⇒ 审查者据此下的「读数不可复现 / 无法核对 / RESEARCH §7 无法核对」判断，按**本轮上下文缺口**处置，不计为文档缺陷

## 1. 判定汇总

| 类别 | 条数 | 发现号 |
|---|---|---|
| 成立 | 4 | 发现 7 · 14 · 15 · 17 |
| 部分成立 | 11 | 发现 1 · 3 · 6 · 8 · 10 · 11 · 12 · 13 · 16 · 18 · 总评 |
| 不成立 | 4 | 发现 2 · 4 · 5 · 9 |

判定对象 = 18 条发现 + 1 段总评 = 19 项。审查者自标级别：P1×4（发现 1 / 2 / 5 / 11）· P2×10（发现 3 / 4 / 6 / 7 / 8 / 9 / 10 / 12 / 13 / 15）· P3×4（发现 14 / 16 / 17 / 18）。

★ 本轮形态与前两轮相反：**审查者有 4 项断言被本轮读数推翻**（发现 2 / 4 / 5 / 9），而**本档 v1.4 的一类缺陷由审查者首次点出**（发现 11 暴露的「Step 9 未发生」陈旧措辞，共 5 处）。两侧都按读数裁决。

## 2. 判定前的补测（E1 / E2）

| 读数 | 命令 / 落点 | 要点 | 处置的发现 |
|---|---|---|---|
| ⑥ 未守卫导入窗口 | `python tools/probes/p014_shims_window.py`（[读数](../../tools/probes/p014_shims_window.readings.txt)，2026-12-14T03:19:34Z） | 裸解释器（**不装 shims**）导入 `data_juicer.utils.lazy_loader`：审计钩子监视 `subprocess.Popen` / `os.system` / `os.exec` / `os.posix_spawn` / `socket.connect` / `socket.getaddrinfo` / `socket.gethostbyname` / `urllib.Request` / `http.client.connect` ⇒ **事件数 = 0**；`torch in sys.modules = False`；加载 11 个 data_juicer 子模块 + 已装的 `datasets` / `numpy` / `pandas` | 发现 7 / 15 / 总评 |
| DESIGN 白名单存在性 | `grep -n "白名单" spec/data-layer/DESIGN.md` | §4.3 标题（L235）= `lib/safe_math.py`；L248「允许函数（白名单表）：sqrt abs exp log sin cos tan pow Rational」· L250「允许符号（白名单表）：pi E」· L265「扩充须改本节而非改代码」 | 发现 9 |
| 锚点行号区间包含性 | 读 IMPLEMENTATION L563 / L580 | 锚点行号 `328-393（process）`（该文件 484 行）；文档引用的 `L379-384` / `L385-386` ⊂ [328, 393] | 发现 4 |
| RESEARCH wheel sha256 | `grep -n "0c198867\|f9ed1191" spec/data-layer/RESEARCH.md` | §7 的 L315 / L316 逐字含两个 sha256，与 §11.4 引用一致 | 发现 13 |
| 探针与读数文件在仓 | `ls tools/probes/` | `p014_impl_checks.py` · `p014_round2_checks.py` · `p014_pandera_nested.py` · `p014_signature_check.py` · `p014_step9_redgreen.py` · `p014_golden_anchors.py` 及各自 `.readings.txt` 均在仓内 | 发现 1 / 2 / 3 / 5 / 6 / 12 / 13 / 16 / 17 |
| 签名一致性机械核验 | [p014_signature_check.readings.txt](../../tools/probes/p014_signature_check.readings.txt) | 8 个阶段 `run_stage` + 14 个 lib / cli 函数的三元组一致；**不一致项 = 0**；判定 PASS | 发现 16 |
| golden vector 落地读数 | [p014_golden_anchors.readings.txt](../../tools/probes/p014_golden_anchors.readings.txt) | fixture `pipeline/data/fixtures/sympy_golden.jsonl`：向量 62 = 正例 30 / 负例 32（`sympy-test` 正例 24 + `derived-float-expected` 6；负例 `sympy-parse-error` 14 + `self-authored` 12 + `derived-unequal` 6）；锚点可解析 62 / 62（文件不存在 0 · 行号越界 0 · 行内无 token 0） | 发现 12 / 13 |
| 判据落点（socket 守卫 / n-gram 交叉验证） | [p014_checklist_selectors.readings.txt](../../tools/probes/p014_checklist_selectors.readings.txt) | §2.7 socket 守卫 3 用例（`test_socket_guard_blocks_and_parent_unaffected` · `test_socket_guard_runs_before_user_code` · `test_socket_guard_raises_runtime_error`）· §2.10 n-gram 集合交叉验证 2 用例（`test_ngram_cross_validation_sets_equal` · `test_ngram_cross_validation_detects_drift`） | 发现 6 / 8 / 10 |
| 陈旧措辞位点 | 读 IMPLEMENTATION L24 / L274 / L439 / L626 / L646 | 五处仍写「Step 9 未发生」，与 §8.1 已回填的 13 行「实际断言数」、§8.4 已填的 13 行红→绿表、已落盘的 62 条 golden vector 矛盾 | 发现 11 |

★ 探针 ⑥ 的场景选择理由（对抗性）：`install_shims()` 的第一步 `_guard_lazy_loader()` 自身就要导入 `data_juicer.utils.lazy_loader`，因此「守卫安装前已有一个 data_juicer 子模块被导入」是确定事实；本探针要回答的是该窗口**是否真的产生安装副作用**，而不是回避这一窗口。

## 3. 成立项

### 成立 1 — 发现 7：shims 守卫窗口与实现自相矛盾

- 位点：`pipeline/lib/dj.py` L56-57（`_guard_lazy_loader()` 首行 `_import("data_juicer.utils.lazy_loader")`）· 同文件 docstring L6-8（「`_guard_lazy_loader()` 先于任何 data_juicer 模块被导入」）· IMPLEMENTATION §3.9 L238（「必须在**任何** `data_juicer` 子模块被 import 之前生效」+ 静态判据①「`install_shims()` 行号 < 首个 `import data_juicer` 行号」）。
- 判定：**成立**（P2 应修）。三个位点互相矛盾；且静态判据①只匹配 `ast.Import` / `ast.ImportFrom`（`tests/test_dj.py::test_shims_order_static_and_runtime` L73-82），对 `importlib.import_module` 形式的动态导入**无效**——门禁存在盲区。
- 严重性修正：审查者主张「必现静默下载 torch / 阻断级 / 污染环境」**不成立** —— 探针 ⑥ 读数为 0 个副作用事件且 `torch` 未进入 `sys.modules`；与 §3.9 L235 既有 E1（`_install_package` 与 `LazyLoader(` 共 267 处出现、**模块顶层调用点 = 0**）一致。
- 处置：R4（§3.9 改实测口径 + 判据①盲区说明）· R5（`dj.py` docstring 更正）。

### 成立 2 — 发现 14：§8.1 未登记 copyleft import 闭包测试点

- 位点：§13 `U-17`（v1.4 已写「Step 9 **未落**该项断言…仍未消」）vs §8.1 `lib/dj` 行的「计划断言点」列（无该项）。
- 判定：**成立**（P3 提示）。缺口登记在两处不一致：§13 承认未做，§8.1 未标未覆盖。
- 处置：R10。

### 成立 3 — 发现 15：与发现 7 同源的实现矛盾

- 判定：**成立**，与发现 7 同一处实现矛盾（审查者分两条写）。处置并入 R4 / R5；**不重复计**形态 II。

### 成立 4 — 发现 17：§5.2 兼容性声明缺命令锚点

- 位点：§5.2（「探针 `ALL PROBES PASS`（E1）」），未给脚本名 / 命令 / 时点（§2.4 有读数复现清单，§5.2 未回指）。
- 判定：**成立**（P3 提示）。
- 处置：R12。

## 4. 部分成立项

### 部分 1 — 发现 1：索引 1.6.4 与 pin 1.6.3 不一致 + 「E1 读数不可复现」

- 成立部分：§2.4 读数复现清单未声明「读数文件在仓内、收口提交后他人可重放」；§13 末行仍写 `tools/probes/` 尚未入 git。
- 不成立部分：① 1.6.4 与 pin 1.6.3 的差异已由 §2.2 兼容性列 + §11.4 升级路径 + `U-1` 如实登记（「1.6.4 未装未 probe」）；② 要求 1.6.4 的 wheel sha256 超出本批范围（本批钉 1.6.3）；③ 「不可复现」属本轮上下文缺口（探针与读数文件均在仓）。
- 处置：R1。

### 部分 2 — 发现 3：pandera 无文件级锚点

- 成立部分：§11.2 锚点表只收 data_juicer 符号（实测 pandera 行 = 0），而 §11.2 未声明该表的收录范围。
- 不成立部分：探针 ⑤ 脚本与读数在仓（上下文缺口）。
- 处置：R2。

### 部分 3 — 发现 6：socket 守卫与 `free_models` 覆盖面缺判据落点

- 成立部分：§3.7 未把判据落点写成测试用例 id。
- 不成立部分：§11.2 L565 已列 6 处调用点行号；§3.9 L232 已给覆盖面实测（10 行 = 定义 1 + import 2 + 调用 6 + 上游测试 2）；单测已落地（§2.7 逐命令命中 3 用例）。
- 处置：R3。

### 部分 4 — 发现 8：`lib/recheck.py` 无锚点 / 无算法细节 / 无交叉验证读数

- 成立部分：§3.10 未指向测试锚点。
- 不成立部分：§11.2 是**外部上游**锚点表（recheck 为本仓自有模块，见 §3.0 第 10 行）；交叉验证判据已在 §3.10 L252 写成可判形式（集合相等 ⇒ fail-closed + `E_RECHECK_NGRAM_MISMATCH`），并由 2 个用例落地。
- 处置：R6。

### 部分 5 — 发现 10：§6 / §7 交叉验证判据缺失 + §8.4 为空

- 成立部分：与发现 8 同源（判据落点未指向测试）。
- 不成立部分：「§8.1 仅列一行断言点、无实际断言数 / 红→绿读数」与事实不符 —— §8.1 已回填 13 行「实际断言数」，§8.4 已填 13 行红→绿表。
- 处置：并入 R6 / R7。

### 部分 6 — 发现 11：§8.1 / §8.4 预填 Step 9 结果

- 不成立部分：「预填 / 伪造」—— §8.1「实际断言数」= `p014_assert_counts.py` 的 ast 机械重数；§8.4 红 / 绿读数由 `p014_step9_redgreen.py` 机械追加到 `tools/probes/p014_step9_redgreen.readings.txt`（含 `utc` / `cmd` / `exit` / 输出摘录），可重放。
- 成立部分：v1.4 遗留 5 处「Step 9 未发生」陈旧措辞，与已回填内容自相矛盾 —— §1 L24「本档不含实现代码…不声称 pipeline 已存在」· §3.13 L274「本档不预写测试代码…代码在 Step 9 落地」· §8.4 L439「**当前为空 —— 不得预填**（RULE-1）」紧接已填 13 行表 · §11.5 L626「本档未逐条读取 sympy 测试内容…筛选结果在 Step 9 落盘」· §12 L646「DR-1~DR-9 的代码在 Step 9 落地」。
- 处置：R7（五处改写）· R8（§11.5 回填 golden vector 落地读数）。

### 部分 7 — 发现 12：§9.7 七条裁决缺读数

- 成立部分：裁决文字未指向具体读数文件 / 行号。
- 不成立部分：「七条**均**缺读数」结论过强 —— 第 1 条已如实标 ⚠（`U-2`：锚点绑安装件、不声称绑 commit）· 第 2 条 v1.2 已贴 `pip index versions` 首段逐字回显 · 第 6 条 v1.2 已补具名锚点行（§11.2 L567）· 第 7 条 golden vector 现已落盘（62 向量）。
- 处置：R9。

### 部分 8 — 发现 13：RESEARCH §7 sha256 无法核对 + 筛选判据属未来时

- 不成立部分：RESEARCH §7 的 L315 / L316 逐字含两个 wheel sha256（上下文缺口）。
- 成立部分：§11.5 L626 仍写「筛选结果在 Step 9 落盘」，而 62 条向量已落盘并有锚点核验读数。
- 处置：并入 R7 / R8。

### 部分 9 — 发现 16：§3.1 签名注解写法与 DESIGN §4.1 不一致

- 成立部分：§3.1 L142 写 `cfg: StageConfig` / `list[RejectEntry]`（无前向引用引号），DESIGN §4.1 写 `cfg: "StageConfig"`。
- 不成立部分：机械核验口径 = 参数名 / 种类 / 默认值，**不一致项 = 0**（判定 PASS）⇒ 不影响可实现性；「探针未在上下文」属上下文缺口。
- 处置：R11。

### 部分 10 — 发现 18：步骤 8 无红读数的合理化 + fixture 细节未给

- 不成立部分：§8.4 ★ 注 2 已给口径（步骤 8 不新增实现模块 ⇒ 无「模块缺失」型红；**不补造红读数**）+ 两条对抗性用例（用例 E 索引越界 → 退出码 2 · 用例 F 人为漏记 → 退出码 1 且不写交付物）。
- 成立部分：注 2 未指向 fixture 构造脚本。
- 处置：R13。

### 部分 11 — 总评：shims 循环依赖 = 阻断级

- 核心观察成立（见成立 1）；严重性主张（必现下载 torch / 阻断 / 污染环境 / 后续读数不可复现）被探针 ⑥ 读数推翻 ⇒ 降为 P2 应修。

## 5. 不成立项

### 不成立 1 — 发现 2：numpy 2.5.5 的 `Requires-Python` 无出处

§2.2 已贴 METADATA 原始读数，并记两次独立复测（探针 ③ §A / ④ A 段，2026-12-10）；第二轮同名断言已在 [adjudication2](./p014-implementation.adjudication2.md) 判为不成立（补测 ④ A 段两次读数均 `>=3.12`）。本轮在文档已补出处后仍称「文档自身也未附出处」，与文档事实不符。

### 不成立 2 — 发现 4：MinHash 行号超出 §11.2 给出的范围

§11.2 L563 锚点行号为 `328-393（process）`（该文件 484 行）；文档引用的 `L379-384` / `L385-386` 落在 [328, 393] 区间内。审查者自述亦自相矛盾（「328-393 仅覆盖到 393 行」）。

### 不成立 3 — 发现 5：`compute_stats_single` 是否存在无法判断

§11.2 L567 已具名锚点（文件 + `L294-L309` + 签名 `(self, sample, context=False)` + 「本类自定义 · 公开名」+ 探针 ④ B 段 `inspect.getsourcelines` 实测）。第二轮同名断言（「方法不存在、必崩、唯一硬缺陷」）已被 E1 推翻并记入 adjudication2；本轮未给新读数即重提。

### 不成立 4 — 发现 9：DESIGN.md 中无 §4.3 白名单章节

DESIGN §4.3 标题（L235）= `lib/safe_math.py`，其内 L248 / L250 为白名单表、L265 为扩充依据（「扩充须改本节而非改代码」）；§3.11 L259 / L260 已按 DESIGN §4.3 引用。审查者称该章节不存在，与事实不符。

## 6. 元结论

1. **本轮 19 项中 4 项被读数推翻，全部在审查者一侧**（发现 2 / 4 / 5 / 9）：形态与第二轮同族（版本下限、行号区间、具名锚点、章节存在性），说明「精确-looking 低语义载荷」字段仍是异构臂的高发面。
2. **上下文缺口会被当成文档缺陷**（发现 1 / 3 / 6 / 8 / 12 / 13 / 16 / 17）：本轮未把 `tools/probes/**` 与 `RESEARCH.md` 列入背景文件，审查者据此下的「不可复现 / 无法核对」共 8 条。⇒ 纪律：下一轮把读数文件与被引上游文档一并列入 `--context`，否则该类意见无法收敛。
3. **本档 v1.4 的真实缺陷是「时序标签滞留」**（发现 11）：Step 9 已落地并回填 §8.1 / §8.4，但 §1 / §3.13 / §8.4 抬头 / §11.5 / §12 仍写「Step 9 未发生」。这类缺陷只能靠「回写后全文扫一遍时序措辞」消除，机械门禁（DC1-DC5 / m7 / repo_stats / degradation）均不覆盖。
4. **实现与文档的时序主张必须写实测口径**（发现 7 / 15 / 总评）：`install_shims()` 存在一个确定的未守卫导入窗口；正确表述是「窗口内无安装副作用（E2 探针 0 事件）」，而不是「守卫先于任何 import」。
5. **静态门禁的盲区要显式登记**（发现 7）：`ast` 只看 `Import` / `ImportFrom`，`importlib.import_module` 不在判据内 ⇒ 判据①的覆盖范围须写进文档，否则「已落地门禁」会被读成「已覆盖」。
6. **未消缺口不因收口而消失**：`U-17`（copyleft import 闭包）、`U-20`（recheck 候选库未安装未实测）、`U-21` 剩余部分（`make_op` 唯一入口无机械判据）、`U-1` / `U-2` / `U-16` 均保持未消；本判定不声称 v1.5 已被第四轮覆盖。

## 7. v1.5 落实清单（R1-R13）

| # | 改动 | 来源 |
|---|---|---|
| R1 | §2.4 读数复现清单补「读数文件在仓内、收口提交后他人可重放」；§13 末行按提交实况改写 | 发现 1 |
| R2 | §11.2 补 ★ 收录范围声明：锚点表只收 data_juicer 上游符号，pandera / sympy / datasets 的判据锚点在 §3.2 / §3.11 / §2.4 | 发现 3 |
| R3 | §3.7 补判据落点（3 个 socket 守卫用例 id） | 发现 6 |
| R4 | §3.9 shims 时序表述改实测口径：守卫窗口 = `data_juicer.utils.lazy_loader` 单模块导入期 + 探针 ⑥ 读数 + 静态判据①的盲区说明 | 发现 7 / 15 / 总评 |
| R5 | `pipeline/lib/dj.py` docstring L6-8 更正（不写「先于任何 data_juicer 模块被导入」） | 发现 7 / 15 |
| R6 | §3.10 补判据落点（2 个 n-gram 交叉验证用例 id） | 发现 8 / 10 |
| R7 | 五处「Step 9 未发生」陈旧措辞改写为已落地口径（§1 / §3.13 / §8.4 抬头 / §11.5 / §12） | 发现 11 / 13 |
| R8 | §11.5 回填 golden vector 落地读数（62 向量 = 正 30 / 负 32，锚点可解析 62 / 62） | 发现 11 / 12 / 13 |
| R9 | §9.7 第 7 条补 golden vector 读数锚点 | 发现 12 |
| R10 | §8.1 `lib/dj` 行补「未覆盖：copyleft import 闭包比对（见 §13 `U-17`）」 | 发现 14 |
| R11 | §3.1 签名注解与 DESIGN §4.1 对齐（加前向引用引号）+ 注明机械核验口径 | 发现 16 |
| R12 | §5.2 补探针脚本名 / 命令 / 时点 | 发现 17 |
| R13 | §8.4 ★ 注 2 补 fixture 构造脚本锚点 | 发现 18 |

★ R4 / R5 涉及 `pipeline/lib/dj.py` 的 docstring 改写（不改行为）；落地后重跑 `tests/test_dj.py` 确认仍绿。★ R7 的五处改写必须逐处回原文核对，不得抽样。

## 8. 形态 II 复发登记（本轮两侧）

> 字段类型沿用 M7 账本 §2 的七类。逐条位点与原文如下；两侧不重叠（adjudication 已点名的错误只计一次）。

**审查者侧 5 条**：

| # | 字段类型 | 位点 | 事实 |
|---|---|---|---|
| 1 | 映射闭合 | 发现 2「文档自身也未附出处」 | §2.2 已贴 METADATA 原始读数 + 两次独立复测 + 时点 |
| 2 | 行号 | 发现 4「`L379-384` / `L385-386` 超出 328-393 范围」 | 两段均落在 [328, 393] 内 |
| 3 | 映射闭合 | 发现 5「无法判断 `compute_stats_single` 是否真实存在」 | §11.2 L567 具名锚点 + 第二轮已 E1 推翻同名断言 |
| 4 | 章节号 | 发现 9「DESIGN.md 中无 §4.3 白名单章节」 | DESIGN §4.3（L235）含白名单表 L248 / L250 与扩充依据 L265 |
| 5 | 映射闭合 | 发现 11「§8.1 / §8.4 的 Step 9 读数系预填伪造」 | 读数由 `p014_assert_counts.py` / `p014_step9_redgreen.py` 机械产出并落盘，可重放 |

**实现者侧 5 条**（全部为映射闭合 —— 时序标签与承载事实错位）：

| # | 位点 | 陈旧措辞 | 事实 |
|---|---|---|---|
| 1 | §1 L24 | 「本档不含实现代码…不声称 pipeline 已存在」 | `pipeline/` 与 `tests/` 已落地，§8.1 / §8.4 已回填实测 |
| 2 | §3.13 L274 | 「本档不预写测试代码…代码在 Step 9 落地」 | 13 个测试文件已落地（143 用例 / 收集 149） |
| 3 | §8.4 L439 | 「**当前为空 —— 不得预填**（RULE-1）」 | 紧随其后的 13 行红→绿表已填 |
| 4 | §11.5 L626 | 「本档未逐条读取 sympy 测试内容…筛选结果在 Step 9 落盘」 | 62 条向量已落盘并通过锚点核验 |
| 5 | §12 L646 | 「DR-1~DR-9 的代码在 Step 9 落地」 | 代码已落地，验收项在 CHECKLIST §2-§9 |

**不计入形态 II 的项（如实登记）**：发现 1 的索引版本差异（机制 / 范围问题）· 发现 12「七条均缺读数」（结论过强）· 总评的严重性主张（结论过强，与读数矛盾）· 发现 13 的 RESEARCH 部分（上下文缺口，非错误断言）· 发现 15（与发现 7 同一断言，不重复计）。

## 9. 诚实边界

- 本轮为收口轮；判定针对 v1.4，处置落 v1.5，**不声称 v1.5 已被第四轮异构覆盖**。
- 探针 ⑥（`p014_shims_window.py`）为本轮新建；`tools/probes/` 全量随收口提交入库。
- `U-17` · `U-20` · `U-21` 剩余部分 · `U-1` · `U-2` · `U-16` 保持未消；本判定不改变其状态。
- 审查者的 8 条「不可复现 / 无法核对」类意见按上下文缺口处置，**不等于这些读数已被异构臂核对过** —— 它们只经实现者侧机械核验。
