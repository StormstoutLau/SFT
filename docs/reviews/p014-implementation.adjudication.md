# 异构审查判定：P-014 数据层 IMPLEMENTATION

---
id: data-layer-IMPLEMENTATION-ADJUDICATION
type: design
version: 1.0
status: in-review
date: 2026-12-10
depends: [data-layer-IMPLEMENTATION]
upstream: null
---

> **被审**: [IMPLEMENTATION](../../spec/data-layer/IMPLEMENTATION.md) v1.0（判定针对 v1.0；处置已落在 v1.1）
> **审查者**: `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode design`），与实现者（MiniMax-M3-Pro）异家族
> **取证**: [p014-implementation.review.md](./p014-implementation.review.md)（15 条发现 + 1 段总评，header 记 `tokens=38752`）
> **通道注记**: 本轮一次通过，无网关错误、无换通道。

## 1. 判定汇总

| 类别 | 条数 |
|---|---|
| 成立 | 15 |
| 部分成立 | 1 |
| 不成立 | 0 |

判定对象 = 审查的 15 条发现 + 1 段总评，共 16 项。

## 2. 判定前的补测（E1）

审查的发现 1 / 10 / 15 同源：**用「E1」标签代替可复现证据**。本轮照做补测——新建 [p014_impl_checks.py](../../tools/probes/p014_impl_checks.py)（A-F 六段，可按段单独重跑），全量读数落盘 [p014_impl_checks.readings.txt](../../tools/probes/p014_impl_checks.readings.txt)（76048 bytes，exit 0，末行 `ALL CHECKS PASS`，`torch in sys.modules: False`）。

| 段 | 读数要点 | 处置的发现 |
|---|---|---|
| A | 依赖版本 + `Requires-Python` + `pip index versions` 首行回显（rc 全 0）；DJ 装 1.6.3 / 索引 LATEST **1.6.4** | 发现 1 / 15 |
| B | 164 个 distribution 全量许可证扫描：**强 copyleft 5 / 弱（MPL-2.0）5** + 反向依赖链 | 发现 10 |
| C | 上游测试分发（RECORD tests 段）：DJ 958/**0** · pandera 576/**0** · datasets 322/**0** · sympy 3106/**1360** | 发现 10 |
| D | 去污染 canary：正常 bench `ratio=1.0 / hits=49`；全短 bench `ratio=0.0 / hits=0` + 上游 WARNING `no 13-gram could be built ... will keep everything` | 发现 2 |
| E | MinHash `show_num`：`len(dataset)` → 2 簇 / 物化 24 行 / `dup_pairs` JSON 2387 B / `dropped=22` / 漏记 `[]`；`show_num=1` → 1 簇 / 物化 2 行 / **漏记 21 条** | 发现 3 |
| F | stats 复用 vs 剥离重算：陈旧 `text_len=999`（真实 2 字符）⇒ 样本**保留**；剥离 `__dj__stats__` 后 ⇒ **删除** | 发现 13 |

★ 补测不是为通过审查而补的措辞，它**推翻了本档 v1.0 的一条结论**：B 段显示 `tqdm`（MPL-2.0 AND MIT）与 `certifi`（MPL-2.0）是 `py-data-juicer` / `datasets` / `huggingface_hub` / `requests` 的**硬依赖** ⇒ v1.0 写「风险集中在 dvc 工具链」**过强**，MPL-2.0 在本批运行时链上。D 段则把 DR-1 的判据从私有属性换成公开方法（见成立 2）。

## 3. 成立项

### 成立 1 — 发现 1：版本下限缺可复现命令与回显

**判定：成立。** §2.2 只写「E1：读 dist-info METADATA」「`pip index versions`，读取时点 2026-12-10T10:07:55Z」，无命令、无回显 ⇒ 审查者无法复现，「Python 下限 = 3.12」这一钉死决策的证据链断裂。
**处置**：新增 §2.4「E1 读数复现清单」（读数 / 命令 / 产出 / 时点 四列，覆盖探针 A-F 与既有三个探针）；§2.1 四行、§2.2 命令行与 `Requires-Python` 行、§9.1 全部改指该表与读数文件。

### 成立 2 — 发现 2：DR-1 依赖私有属性 `op._index`

**判定：成立。** `_index` 在 `__init__` 内构建、无公共 getter，作判据等于依赖私有实现细节，上游重命名即碎。
**处置**：DR-1 判据改为 **canary 自检**——取 bench 首条文本，调**公开方法** `op.compute_stats_single(sample)`，断言 `stats[op.contamination_ratio_key] > 0`，否则 fail-closed（退出码 1 + `error_code=E_DECONTAM_INDEX_EMPTY`）；`getattr(op, "_index", None).size` 降级为**诊断值**。探针 D 段证明该判据能区分「正常（1.0 / 49）」与「fail-open（0.0 / 0）」。

### 成立 3 — 发现 3：`show_num` 上界未实测

**判定：成立**（核心 = 缺实测上界）。★ 审查者正文已自撤前半段（「`len(dataset)` 不保证 ≥ 簇数」被其自己判为「此处逻辑成立」），成立部分是「DJ 未文档化 `show_num` 上限语义，文档未给实测上界」。
**处置**：§3.4 写入探针 E 段读数（两种 `show_num` 的簇数 / 物化行数 / JSON 字节 / 漏记数），并登记 `U-19`（物化上界 = O(dropped) 整行 dict，真实规模未验）。

### 成立 4 — 发现 5：Build 决策缺「评估过的替代方案」

**判定：成立。** §11.3 只给「不采用成熟库」的理由，未给「评估过但拒绝」的证据 ⇒ 空否决。
**处置**：§11.3 补候选评估表（`datasketch` 2.0.0 / `text-dedup` 0.4.1 / 纯 stdlib 后缀数组 / 后缀数组 C 扩展），每行给「为何不采用 + 若采用的代价」；★ **全表标注 T2 级判断（未安装未实测）**，登记 `U-20`，仍标「证据不足的 Build」，不得升级为「已评估」。

### 成立 5 — 发现 6：白名单边界缺拒绝理由与扩充口径

**判定：成立。** 未说明为何不允许 `floor` / `ceil` / `round` / `min` / `max` / `sum`；「token 频次」无统计口径与阈值。
**处置**：§3.11 补三条拒绝理由（整数截断破坏 symbolic / numeric 两路可比性 · 聚合类语义随参数个数变化 · 本批 fixture 不含）；扩充流程钉死为「reject-log `evidence.token` 字符串聚合计数 ≥ 2 且属数学函数 ⇒ 必须同时改 DESIGN §4.3 + 重跑 `tests/test_safe_math.py`」，< 2 视为样本写错不扩充。

### 成立 6 — 发现 7：DR-1 与 I-6 共用退出码 1 不可区分

**判定：成立。** 「索引构建失效」与「漏过污染」同为退出码 1，用户可见信息无法区分。
**处置**：§6 错误处理表新增 `error_code` 列（`E_ATTR_COVERAGE` / `E_ATTR_DUP_ID` / `E_SCHEMA_RECHECK` / `E_CONTAM_LEAK` / `E_EVIDENCE_OVERSIZE` / `E_DECONTAM_INDEX_EMPTY` / `E_DEP_MISSING` / `E_ATTR_TIMEOUT` / `E_CONTRACT_INDEX` / `E_USAGE`），由 cli 打 `error_code=<值>` 到 stderr 并写入 `quality-report.failure`；★ **不改 DESIGN 的退出码数值**（0/1/2/3 语义不变），DESIGN v1.2 回补该列。

### 成立 7 — 发现 8：`project_text` 语义未定 ⇒ 实施卡死

**判定：成立。** `text_len` / 去重 hash / 污染 n-gram 三处口径都基于投影文本，DESIGN 未定义则本批不可复现；把实施文档押在未定的上游接口上是真实风险。
**处置**：§3.9 给出 **provisional 默认**（`f"{role}: {content}"` 以 `\n` 连接，不含 `tools` / `source` / `verifier`），manifest 记 `projection: "provisional-v0"`；★ 明写该默认值**不是**设计结论，Step 8 一致性 Review 必须冻结或改写（DR-8 回 DESIGN v1.2）。

### 成立 8 — 发现 9：覆盖率目标无依据

**判定：成立。** 85% / 90% 拍板且会被读成「已达标」。
**处置**：§8.1 删除「覆盖率目标」列；验收判据改为「§8.2 用例 A-F 全绿 + I-1 / I-2 / I-13 / I-14 断言成立」，覆盖率只记录 Step 9 实测值、不设阈值、不作门禁。

### 成立 9 — 发现 10：许可证扫描与上游测试可用性「声称已做、未给证据」

**判定：成立。**
**处置**：§11.4 / §11.5 改为引用探针 B / C 段与读数文件；§2.4 收录两条命令。★ 同时**修正 v1.0 结论**（强 5 / 弱 5；`tqdm` · `certifi` 在运行时链），见 §2。

### 成立 10 — 发现 11：G-1 审查缺口未升级为阻断

**判定：成立。** 两个维度（依赖版本真实性 / 外部复用七条）无异构覆盖，却只列为「已知缺口」。
**处置**：给 `scripts/sft_review.py` 补 `implement` 档（九维，含上述两维度），§9.8 改为两轮 pass（第一轮 design 已跑、第二轮 implement **待执行**）；§13 G-1 改为「v1.1 已补档」，但**明写「第二轮结论出来前不得声称两维度已覆盖」**——缺口在第二轮跑完前仍然存在。

### 成立 11 — 发现 12：socket 守卫作用域不明、I-8 判据自相矛盾

**判定：成立。** 「必须有守卫」与「守卫非 OS 级、可绕过」共存于同一不变式 ⇒ 不可判。
**处置**：§3.7 可判化——守卫代码注入**子进程** `-c` 脚本最前面，替换 `socket.socket` / `create_connection` / `getaddrinfo` 抛 `RuntimeError`；作用域 = 仅该子进程；判据 = 单测「子进程内 `create_connection` 必抛」；**已知绕过路径如实登记**（`os.system` · C 扩展 · 子进程再起 Python · 直接读写 socket fd）⇒ 明写「约定级防护，不是 OS 级沙箱」；§7 I-8 行同步改为可判形式。

### 成立 12 — 发现 13：DR-3「剥离」有要求无实施路径

**判定：成立。** 缺时机、由谁调用、剥离后 stats 缺失如何处理。
**处置**：§3.12 钉死路径——**cli 在构造该阶段之前**调 `lib.dj.strip_internal_columns(ds)`；阶段内部不剥离；剥离后 stats 缺失由算子重算（四个算子均仅在键已存在时复用，锚点 `text_length_filter.py` L42-43 · `benchmark_contamination_filter.py` L296-297 · `document_minhash_deduplicator.py` L294-295 · `document_deduplicator.py` L54-55）；归因仍读阶段产出后的 `__dj__hash`（DR-5）；交付前再 `assert_no_internal_columns`。§4.2 补 `strip_internal_columns` 签名；探针 F 段给出实测。

### 成立 13 — 发现 14：3.11 硬约束无预案

**判定：成立。**
**处置**：§5.1 补预案——唯一路径 = 降 numpy 并重跑探针 A + `p014_dj_ops.py` + `p014_contracts.py`；★ 明写「本批未评估该组合，不预写可行」，并入 `U-18`。

### 成立 14 — 发现 15：全文「E1 / 实测 / 探针通过」标签无可复现证据

**判定：成立。** 与发现 1 / 10 同源，是本轮**最该治的形态**：标签只说明「我跑过」，不说明「你能重跑」。
**处置**：见成立 1——§2.4 复现清单 + §2.1 / §2.2 / §9.1 / §11.4 / §11.5 全部改指命令与读数文件；§2.4 末行明写「本档不引用任何只在会话里跑过、未落盘的读数」。

### 成立 15 — 总评：`lib/dj.py` shims 与 DJ 1.6.3 模块加载顺序耦合

**判定：成立**（四项风险全部成立，且全部处置）。
**处置**（逐项对应总评的四条理由）：

| 总评理由 | 处置 |
|---|---|
| ① `free_models` 置空能否覆盖全部调用点无 grep 证据 | §3.9 补全量 grep 读数：**10 行** = 定义 1（`utils/model_utils.py` L2336）+ import 2（`ops/base_op.py` L10 · `utils/unittest_utils.py` L14）+ 调用 6（**全部**在 `ops/base_op.py`）+ 上游测试内调用 2；并登记边界：`unittest_utils` 自带绑定，本批不 import |
| ② `_install_package` classmethod 时序若晚于 import 即触发静默安装 | §3.9 补 shims 时序约束（`lib/dj.py` 模块顶层第一件事 = `install_shims()`）+ 两条判据（ast 静态：调用行号 < 首个 `import data_juicer` 行号；运行时：`"torch" not in sys.modules`，探针已实测 False）；★ 不写「先 import 再 install」的负向测试（会真实触发 120.9 MiB 下载污染环境） |
| ③ `make_op` 唯一入口无静态约束 | §3.9 补静态扫描门禁（`grep -rn "data_juicer" pipeline/stages/ pipeline/lib/recheck.py` 命中必须为 0）；§8.1 `tests/test_dj.py` 断言点补该门禁与时序断言；登记 `U-21`（门禁 Step 9 才落地，落地前仍靠约定） |
| ④ 版本升级无缓冲、回退点不含 venv 与缓存 | §11.4 回退改为显式包含 venv 目录与 HF / DJ 缓存，**回退判据 = 「重跑探针 A 段读数与 §2.2 表逐行一致」**（不是「删了 pipeline」）；升级路径补「1.6.4 未装未 probe，失败回退 = 重新 pin 1.6.3 并重装，版本 pin 是唯一回退锚点」 |

## 4. 部分成立项

| # | 发现 | 成立部分 | 不成立部分 | 处置 |
|---|---|---|---|---|
| 1 | 发现 4：`base_op.free_models` 置空可能漏掉其它模块的直接绑定 | **文档缺证据**成立：v1.0 声称「覆盖全部 6 处调用点」却未给 grep 确认 | **实质担忧不成立**：本轮全量 grep 证明运行时 6 处调用点**全部**在 `ops/base_op.py` 内、走模块全局名；其它算子文件无直接调用 | §3.9 写入 grep 读数与边界（`utils/unittest_utils.py` L14 自带绑定，本批不 import；未来引入须另行置空）；§11.2 补该文件锚点行（sha256 `60f0efa2…f63f4c0`，282 行） |

## 5. 不成立项

无。

## 6. 元结论

1. **★「E1」标签 ≠ 证据**（成立 1 / 9 / 14）：本轮 3 条发现同源。标签只说明「我跑过」，不说明「你能重跑」。⇒ 纪律：凡写 E1，必须同批给出**命令 + 产出 + 时点**（本档 §2.4 复现清单即该纪律的落地形态）。
2. **判据必须走公开接口**（成立 2）：私有属性作判据 = 升级即碎；canary 走 `compute_stats_single` 既公开又能区分 fail-open 与正常。
3. **同一退出码下的失败必须可区分**（成立 6）：`error_code` 列不改退出码语义，只补用户可见区分。
4. **「未评估」不能写成「不采用」**（成立 4 / 13）：候选未装未实测时，只能写「未评估」并登记缺口，不得写成拒绝理由；本轮补的候选表全行标 T2 级。
5. **读数会推翻结论**（§2 的许可证修正）：与 DESIGN 轮「顺序方向写反」同族——方向只能读数，不能推理。
6. **本轮 15/16 成立、0 驳回，不可归因为「文档变好」**：IMPLEMENTATION 是本仓第一份实施级文档（13 模块 + 5 组接口 + 14 行错误处理 + §11 五节），可错面显著大于前几批；核验要求不得降低。第二轮 `--mode implement` 独立 pass 仍待执行。

## 7. v1.1 落实清单（R1-R20，已全部落地）

| # | 改动 | 来源 |
|---|---|---|
| R1 | 新增 §2.4「E1 读数复现清单」（命令 / 产出 / 时点） | 发现 1 / 10 / 15 |
| R2 | §2.1 四行 + §2.2 命令行与 `Requires-Python` 行 + §9.1 改指 §2.4 与读数文件 | 发现 1 / 15 |
| R3 | DR-1 判据改 canary（公开 `compute_stats_single`），`_index` 降为诊断值 | 发现 2 |
| R4 | §3.4 补 `show_num` 实测上界与漏记读数；登记 `U-19` | 发现 3 |
| R5 | §3.9 补 `free_models` 全量 grep 覆盖面与 `unittest_utils` 边界；§11.2 补锚点行 | 发现 4 / 总评① |
| R6 | §11.3 补候选评估表（★ 全行 T2 级）+ 登记 `U-20` | 发现 5 |
| R7 | §3.11 补白名单拒绝理由 + 扩充流程（token 计数 ≥ 2） | 发现 6 |
| R8 | §6 错误处理表加 `error_code` 列（10 个值），不改退出码数值 | 发现 7 |
| R9 | §3.9 补 `project_text` provisional 默认 + manifest `projection` 字段 | 发现 8 |
| R10 | §8.1 删「覆盖率目标」列；验收判据改用例 A-F + 四条不变式 | 发现 9 |
| R11 | §11.4 / §11.5 改引探针 B / C 段；许可证结论修正（强 5 / 弱 5） | 发现 10 |
| R12 | `scripts/sft_review.py` 补 `implement` 档；§9.8 改两轮 pass；G-1 改「已补档 + 第二轮待执行」 | 发现 11 |
| R13 | §3.7 socket 守卫可判化 + 已知绕过清单；§7 I-8 行同步 | 发现 12 |
| R14 | §3.12 剥离路径 + §4.2 `strip_internal_columns` 签名 + 探针 F 读数 | 发现 13 |
| R15 | §5.1 补 3.11 预案（未评估，不预写可行，并入 `U-18`） | 发现 14 |
| R16 | §3.9 补 `make_op` 静态扫描门禁 + shims 时序（ast 判据 + `torch not in sys.modules`） | 总评②③ |
| R17 | §8.1 `tests/test_dj.py` 断言点补时序 / torch / 静态扫描三项 | 总评②③ |
| R18 | §11.4 回退补 venv 与缓存、回退判据改「重跑探针 A 与 §2.2 逐行一致」；升级路径补 pin 回退锚点 | 总评④ |
| R19 | §13 新增 `U-21`（静态门禁与时序断言 Step 9 才落地） | 总评③ |
| R20 | §14 修订历史补 v1.1 行（含总评四项） | 全文 |

★ **落地校验（本轮执行，脚本在 `tmp/`，已 gitignore，不作为可重放证据入库）**：两批共 **43 处**替换，逐条断言 old 恰出现 1 次；从 v1.0 备份重放两批替换，产物与当前文档**逐字符相同**（42330 字符）。v1.1 的 markdown 表块列数自洽（20 块，0 处不一致）。
★ **诚实边界**：`tools/probes/`（三个探针 + 读数文件）**尚未入 git**，收口时随本批一并提交；在此之前 §2.4 的「可重放」指本机可重放，尚未进入版本库。
