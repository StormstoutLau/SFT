# 调研文档：data-layer（P1 数据层最小闭环）

---
id: data-layer-RESEARCH
type: design
version: 1.3
status: draft
date: 2026-12-12
depends: [domain-sft-pipeline-DESIGN]
upstream: null
---

> **批次**: P-014 · **档位**: T1（新增 `pipeline/` + `tests/` ⇒ Layer-1，非 T3）
> **回答三问**：① 总纲 §6.2 十步里哪些能在主控 CPU 上跑通、哪些被范围或依赖卡住 ② 契约 / 去重 / 去污染三段用现成件还是自写、边界在哪 ③ reject-log 的「可复核」在现成件上能否做到逐样本归因
> **需求侧锚点**: [路线总纲 §6.2-§6.5](../../docs/roadmap/SFT_PIPELINE_ROADMAP.md)（L294-370@d869ecb）· [七段设计](../domain-sft-pipeline/DESIGN.md)（P-012；本层对应其 [2] 可验证性过滤段）
> **读取日**: 2026-12-10（本文档全部外部来源的读取日；上传/发布日另列）
> **v1.1 变更**: 经 RULE-5 异构审查（10 条发现 = 9 成立 / 1 部分成立 / 0 不成立）修订；判定见 [p014-research.adjudication](../../docs/reviews/p014-research.adjudication.md)。新增四项实测：多拒因合并、11 成员 MinHash 簇、site-packages 快照差、num_proc=2 可行性。

## 1. 调研目标

判定 P1 数据层最小闭环的**可执行边界**与**归因可行性**，为 DESIGN 提供硬约束：

1. 总纲 §6.2 十步流程中，哪些能在主控（Windows / CPU，不依赖三站）跑通，哪些被范围或依赖卡住。
2. 契约校验 / 去重 / 去污染三段，用现成件（Pandera、Data-Juicer）还是自写；现成件的边界在哪。
3. reject-log 的「可复核」（总纲 §6.5 G1 第 6 项）能否在现成件上做到**逐样本归因 + 证据**，且**多拒因样本**不漏记、不重复归因。

## 2. 调研方法

### 2.1 工具与降级链（F3）

| 通道 | 状态 | 实际通道 / 读数 |
|---|---|---|
| PyPI 直连（pip） | ✅ 可用但慢（本会话实测约 70 KB/s） | 降级至清华镜像 |
| 清华镜像 | ✅ 可用（约 917 KB/s） | **本批实际安装通道** |
| 镜像版本滞后 | ⚠ 实测存在 | `pip index versions py-data-juicer`：镜像 latest=**1.6.3**；PyPI latest=**1.6.4**（上传 2026-12-10T06:50Z） |
| GitHub API（tag → commit） | ✅ | v1.6.3 → `b5fb99b8b4b7cc34a49e79e7f7cf0f48ddb7d26c`；v1.6.4 → `2f21b2fa02c2ea347b8d94be71028ac539861546` |
| GitHub contents API（按 tag 取源码比对） | ❌ 404（全部路径） | **未取证**：安装件与 tag 源码的字节等价性未验（见 §6.4 `U-2`） |
| raw.githubusercontent | ❌ http=000 | 同上 |
| arXiv API | ✅ | 3 篇（§7，仅元数据） |
| PyPI JSON（整页） | ⚠ 过大（>20 万字符） | 改用脚本取字段（版本 / 上传时间 / wheel sha256） |

⚠ **降级含义**：本批依赖装到的是 **1.6.3 而非当日最新 1.6.4**；这不是"选旧版"，是镜像滞后。1.6.4 **未安装、未 probe**，不得当作已验证。

### 2.2 范围与场景选择理由（E2 要求）

本批全部运行时取证来自两份**入库**探针（可重放，E1）：

```
D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_dj_ops.py      # exit 0
D:\SFT-env\data-layer\Scripts\python.exe tools/probes/p014_contracts.py   # exit 0
```

场景选择理由（每条对抗样本对应一种预期失败，不是随机凑数）：

| fixture | 预期失败 | 用来回答 |
|---|---|---|
| `s2`（"hi"） | 长度过滤删 | 过滤段能否给出**带证据**的 reject |
| `s3`（与 `s1` 完全相同） | 精确去重删 | 精确去重归因是否完整 |
| `s4`（含评测集原句） | 去污染删 | n-gram 命中是否可量化 |
| `s5`（`weights`→`weight`） | 近似去重删 | MinHash 归因是否完整 |
| `s6`（制表符 / 多空格 / 首尾空白） | 规范化改写 | 现成 mapper 到底改了什么 |
| `c1..c4`（3 重复 + 1 异） | 精确去重删 2 | `dup_pairs` 是否覆盖全部被删成员 |
| `m1..m6`（5 近似 + 1 无关） | MinHash 删 4 | 5 成员簇归因是否全覆盖 |
| `b1..b13`（12 近似 + 1 无关） | MinHash 删 10 | 簇放大到 11 成员后归因是否仍全覆盖 |
| `t1..t6`（多拒因混合） | 三阶段各删若干 | 合并 reject-log 能否不漏记、不重复归因 |
| 契约对抗 10 行 | 每行一种违规 | `failure_cases` 能否映射回记录 id |
| math 对抗 7 载荷 | 注入 / 越权 | 符号等价判定是否安全 |

另有两个**子进程负例**（主进程已装 ray、已置空 `free_models`，在主进程里做这两个负例都不成立）、一个 **site-packages 快照差**子进程、一个 **num_proc=2** 子进程。

## 3. 调研发现

### 3.1 问①：十步流程的可执行性

| 步 | 总纲要求 | 本批状态 | 依据 |
|---|---|---|---|
| 1 来源登记 | source-manifest | **部分** — 以记录级 `source`（name/url/license/fetched_at）承载；独立 source-manifest 未做 | 总纲 L297-298 |
| 2 规范化 | 统一 JSONL schema；去 BOM / 空白 / 重复键 | **可跑，但须自写** — DJ mapper 只做空白字符规范化 + trim，**不折叠内部连续空白**，且投影文本改写不回写 `messages` | 探针读数：`'  alpha\t beta   gamma  '` → `'alpha  beta   gamma'` |
| 3 契约校验 | Pandera | **可跑** — 嵌套字段只能 object 列 + 自定义 Check；`failure_cases` 带 column / check / index | 探针读数：对抗 10 行 → 12 条 failure_cases，覆盖 9 列 |
| 4 清洗/过滤 | 语言 / 长度 / 重复 / 模板化 / 乱码 / 低信息量 / PII 脱敏 | **部分** — 长度过滤可跑；语言 / 模板化 / 乱码 / 低信息量未做；**PII 脱敏未做** | 范围裁决 + 探针读数 |
| 5 去重 | 精确 hash + MinHash；before/after 计数 | **可跑** — 归因路径见 §3.3 | 探针读数 |
| 6 去污染 | 对冻结评测集 n-gram / 精确匹配 | **可跑** — DJ `BenchmarkContaminationFilter`（char 13-gram，threshold 0.0） | 探针读数：命中 49 n-gram / ratio 0.671 |
| 7 领域验证 | exec / math_eq / lean | **部分** — exec、math_eq 本批做；**lean 后置** | 承 P-012 分层（Lean 路双阻塞） |
| 8 人工抽样 | 分层抽样 / 双人标注 / 一致性 | **范围外** | 用户裁决 |
| 9 冻结 | shard + sha256 + DVC 指针 + dataset card | **部分** — 可算数据集级 sha256；shard / DVC 指针 / dataset card 未做 | 范围裁决 |
| 10 交付 | dataset-manifest.json + quality-report.json + reject-log.jsonl | **可跑** — 多拒因合并已实测（§3.3.2） | 总纲 §6.2 步骤 10（三件交付物）+ §5.4（`dataset-manifest.json` 必填字段） |

★ **结论（问①）**：十步中 **5 步可跑通**（2/3/5/6/10，其中规范化须自写）、**4 步部分**（1/4/7/9）、**1 步全缺**（8）。
⇒ 总纲 §6.5 的 **Gate G1 九项无法全判**：PII 审计、人工抽样、dataset card、DVC 指针四项在本批不可判（见 §6.4 `U-3` `U-4`）。

### 3.2 问②：候选方案扫描

| 段 | 候选 | 本批取舍 | 依据 |
|---|---|---|---|
| 契约 | **Pandera 0.36.0**（已装） | **采用** | `failure_cases` 可映射 id；object + Check 可表达嵌套（E1） |
| 契约 | Great Expectations 1.25.0 | 不采用（**未评估**） | 仅核到存在 + 维护状态（PyPI 2026-11-12） |
| 契约 | jsonschema 4.26.0 / pydantic 2.14.4 | 不采用（**未评估**） | 仅核到版本与上传日 |
| 去重 | **DJ 精确 + MinHash 去重器**（已装） | **采用** | 官方 `run` / `process` 可用；归因路径见 §3.3（E1） |
| 去重 | text-dedup 0.4.1 / datasketch 2.0.0 | 不采用（**未评估**） | 仅核到版本与上传日；本批已有 DJ |
| 去重 | 自写 sha256 精确去重 | **采用为独立复核** | DJ 精确去重归因依赖 `__dj__hash`，须有独立实现可复核 |
| 去污染 | **DJ `BenchmarkContaminationFilter`**（已装） | **采用** | char 13-gram 命中可量化（E1） |
| 去污染 | 自写 n-gram | **保留为独立复核脚本** | 「0 命中」不得只由同一实现自证 |
| 规范化 | DJ `WhitespaceNormalizationMapper` | 不采用为主实现（**已评估**） | 不折叠内部空白、不回写 `messages`（E1 实测） |
| 规范化 | 自写（message 级） | **采用** | 需覆盖 BOM / 重复键 / 空白 / 角色序列 |
| PII | presidio-analyzer 2.2.366 | 不采用（**未评估**） | 登记 §6.4 `U-3` |

⚠ **取舍语义（v1.1 修订）**：「不采用（未评估）」= **本批范围决定**，唯一依据是"未评估"；它**不得**被引用为"该库劣于已选库"的证据。已评估的只有 Pandera 与 DJ（且仅限本仓 fixture 场景）；两者之外的横向优劣**无任何证据**。

### 3.3 问③：reject-log 可复核性（★ 本批最硬的约束）

#### 3.3.1 单算子归因路径

| 段 | 归因路径 | 读数 | 判定 |
|---|---|---|---|
| 过滤（长度 / 污染） | `op.run(reduce=False)` 取 stats，与 `reduce=True` 的保留集求差 | 长度：rejected `s2`，stats `{"text_len": 2}`；污染：rejected `s4`，stats `{"contamination_ngram_count": 49, "contamination_ratio": 0.6712328767}` | ✅ 逐样本 + 数值证据 |
| 精确去重 | `op.process(hashed, show_num=len)` 的 `dup_pairs` | **3 重复簇只给 2 成员**：`dup_pairs=[[c1,c2]]`，被删 `c2,c3` ⇒ **漏记 c3** | ❌ 不可单独依赖 |
| 精确去重 | `__dj__hash` 等值自建映射 | `{"c2": "c1", "c3": "c1"}` | ✅ 覆盖全部 dropped |
| MinHash 去重 | `dup_pairs` 簇 | 3 成员簇 `[[s1,s3,s5]]`、5 成员簇 `[[m1..m5]]`、**11 成员簇 `[[b1,b2,b3,b4,b5,b6,b8,b9,b10,b11,b12]]`**，三次 dropped 全覆盖（漏记均为 `[]`） | ✅ 可用（>11 成员未实测） |

#### 3.3.2 多拒因合并（v1.1 新增实测）

v1.0 只证明了「每个算子各自能给出带证据的 reject」，**没有**证明「单一 reject-log.jsonl 可生成且逐样本可复核」。v1.1 补 `probe_sequential_stages`：长度 → 污染 → 精确去重 顺序执行，fixture `t1..t6` 中 `t2/t3` **同时**命中污染且互相重复。

| 验证项 | 读数 |
|---|---|
| 各阶段 dropped 是否相交 | `{"length": ["t1"], "contamination": ["t2", "t3"], "exact_dedup": ["t5"]}` — 两两不相交 |
| 每条被删样本记录数 | `log_ids=['t1','t2','t3','t5']` — 恰一条，无重复归因 |
| 每条是否带证据 | 4/4 有：长度 `{"text_len": 2}`；污染 `{"text_len": 75, "contamination_ngram_count": 49, "contamination_ratio": 0.7777777778}`；去重 `{"__dj__hash": "cfc2c66713efb3fd1eb114eacb2c8f99", "kept_id": "t4"}` |
| 多拒因样本归属 | `t2/t3` 止于**污染**阶段，去重阶段看不到它们 ⇒ 首个命中阶段单点归因 |
| 幸存集 | `["t4", "t6"]` |

★ **合并模型（实测支撑）**：**顺序单点归因**——前序阶段已删样本不进入后序阶段，故每条被删样本恰有一个 `stage` 与一份 `evidence`；合并日志 = 各阶段 dropped 的并集（无漏记、无重复）。这不是设计偏好，是顺序执行的必然结果，已在 6 行 fixture 上验证。

⚠ **未覆盖**：真实数据的多拒因分布、并发/乱序执行下的归因正确性未验（§6.4 `U-10`）。

#### 3.3.3 设计后果

1. 精确去重的归因**必须**用 hash 等值自建，`dup_pairs` 只能当辅助；
2. MinHash 可用簇归因，但 reject-log 须记**簇全成员 + 实际保留者**（保留谁由 DJ 决定，不是本层语义）；
3. **归因必须先于剔除**：`__dj__hash` 等内部列要先用于建映射并落 reject-log，再从交付数据中剔除，否则归因不可复核（v1.1 修订）；
4. **覆盖率断言 + fail-closed**：合并前必须断言「dropped 集合 ⊆ 已归因集合」，否则**不产出交付物**（v1.1 修订；MinHash 仅实测到 11 成员簇，不得当作任意规模可用）；
5. **不使用 tracer**（其收集受 `show_num` 截断，不适合完整 reject-log）；
6. `show_num=len(dataset)` 是全量取，须由 DESIGN 给出**规模上界判据**，越界即 fail-closed（§6.4 `U-7`）。

### 3.4 环境与依赖实测

| 组件 | 版本 | 备注 |
|---|---|---|
| Python | 3.12.10 | venv = `D:\SFT-env\data-layer`（**移出仓内**） |
| pandas / numpy | 3.1.2 / 2.5.5 | — |
| pandera | 0.36.0 | wheel sha256 `f9ed1191…2a783` |
| py-data-juicer | **1.6.3** | wheel sha256 `0c198867…bb9d`；PyPI 最新为 1.6.4 |
| ray | 2.61.0 | 算子硬依赖（见下） |
| datasets / pyarrow | 5.2.0 / 26.0.1 | — |
| sympy / scipy | 1.14.0 / 1.18.1 | sympy 只作用于**已解析的 AST**，不直接吃模型输出 |
| dvc / pytest | 3.67.1 / 9.2.0 | dvc 安装致 `python-dateutil` 4.0.0→2.9.0.post0，回归验证通过 |

四个**会咬人**的环境事实（全部可重放）：

1. **ray 是硬依赖，且经 LazyLoader 惰性触发**：子进程屏蔽 ray 后，算子实例化失败（`ImportError: auto-install disabled; missing dependency: ray`）。含义不是"顶层 import"，而是**默认配置下 DJ 会静默 pip 安装缺失依赖**。
2. **torch 会被静默安装，且缓解须做文件系统级验证**：`free_models()` 调 `torch.cuda.empty_cache()`；不置空则每个 `op.run()` 结尾触发 torch（本会话实测自动安装 120.9 MiB）。子进程负例：关闭自动安装且不置空 `free_models` ⇒ `op.run` 抛 `ImportError … missing dependency: torch`。
   ⚠ **v1.1 修订**：`"torch" not in sys.modules` **不足以**证明"没装"——若 LazyLoader 走子进程 pip，主进程永远看不到 torch 进 `sys.modules`。故补 `probe_install_side_effects`：子进程内对 `site-packages` 目录项做前后快照差，读数 `added=0 torch_installed=False torch_in_modules=False` ⇒ 缓解在**文件系统层面**成立。
3. **num_proc 不是平台铁律**（v1.1 修订）：v1.0 写「Windows 必须 num_proc=1」，理由是「无 `__main__` 守卫时重跑主模块挂死」——但本仓探针**自带守卫**，该理由不成立。实测：带守卫的独立子脚本 `num_proc=2` 跑通（`RESULT OK n=2 cols=['id','text']`）。另读数：未显式传 `num_proc` 时 DJ 会自动取 16（`required memory: NoneGB`）⇒ **显式传值是确定性读数的必要条件**，但取值不必是 1。无守卫情形本批未实测（§6.4 `U-9`）。
4. **venv 必须放仓外**：仓内 `.venv-data` 会让 `dc_validator --check-all` 扫到 site-packages，产生 14 条假违规；移出后 0 违规。

## 4. 综合分析

### 4.1 关键发现总结

1. **十步里 5 步可跑通、4 步部分、1 步全缺 ⇒ G1 不可判过** [置信度 ★★★★★]（§3.1）
2. **现成件能覆盖契约 / 去重 / 去污染三段，但归因必须自建**——精确去重 `dup_pairs` 漏记是硬读数，不是推测 [★★★★★]（§3.3.1）
3. **统一 reject-log 可生成**：顺序单点归因在 6 行多拒因 fixture 上实测——dropped 两两不相交、每条恰一条记录、每条带证据 [★★★★☆；真实数据分布未验，见 `U-10`]（§3.3.2）
4. **契约可判定，但嵌套字段只能 object + Check**；`failure_cases` 带 index ⇒ reject-log 可映射回记录 id [★★★★★]
5. **math_eq 必须自写 AST 白名单解析**：`sympify` 会执行注入代码（副作用哨兵文件真的生成）[★★★★★]
6. **DJ 的两个隐式依赖（ray、torch）会静默装包** ⇒ 适配层必须关闭自动安装并置空 `free_models`，且**缓解须用 site-packages 快照差验证**（`sys.modules` 有盲区）[★★★★★]（§3.4）
7. **镜像滞后使本批装到 1.6.3 而非当日发布的 1.6.4** [★★★★★]（§2.1）
8. **MinHash 簇归因在 11 成员簇上仍全覆盖**（漏记 `[]`），但更大簇与真实规模未验 ⇒ 设计须带覆盖率断言并 fail-closed [★★★★☆]（§3.3.1）

### 4.2 landscape：本层在总纲里的位置

本层对应 P-012 七段中的 **[2] 可验证性过滤**段，落在**主控 CPU** 上跑（总纲 §5.2：主控可跑 CPU 数据任务），**不依赖三站**。

三站状态不在本批关键路径上。关于旧取证（2026-11-11 全不通）：2026-12-10 重测显示三个 `192.168.10.x` 地址可达（1-3 ms）、同尾号 `192.168.1.x` 不可达，但**这组地址与 A/B/C 站的对应关系未核实**，L3 可达也不等于服务可用 ⇒ 新读数**既不能证实也不能证伪**"三站离线"。故本批**不改写** P-003 / P-007 的 blocked 判定，CODE_WIKI §3 的旧表述**不可直接沿用**（§6.4 `U-8`）。

### 4.3 研究空白

1. PII 检测 / 脱敏未做 ⇒ `pii_findings` 红线**无法计算**。
2. 人工抽样未做 ⇒ `human_agreement` 无值。
3. 冻结三件套（shard / DVC 指针 / dataset card）未做。
4. Lean 验证器后置（本批只做 exec / math_eq）。
5. 大规模（>10⁵ 行）下 reject 归因的内存与耗时未实测，且**规模上界判据尚未定义**。
6. 安装件与 tag 源码的字节等价性未验 ⇒ E3 锚点只能绑 wheel sha256，不能绑 commit。
7. 候选横向对比只核到"存在 + 在维护"，API 适配未评 ⇒ 无优劣证据。
8. 无 `__main__` 守卫时多进程的行为未实测（本批不依赖该情形，但不得写成平台铁律）。
9. 真实数据上的多拒因分布与归因正确性未验。

## 5. 幻觉抑制审查（Step 2 Review）

### 5.1 文献与来源验证（F4）

| 引用 | 标识 | 验证方式 | 状态 |
|---|---|---|---|
| Pandera | PyPI 0.36.0 | PyPI JSON（脚本取字段） | 已验证（T1；上传 2026-11-10T03:40:45Z；wheel sha256 `f9ed1191…2a783`） |
| Data-Juicer（已装） | PyPI 1.6.3 | PyPI JSON | 已验证（T1；上传 2026-11-24T09:12:31Z；wheel sha256 `0c198867…bb9d`） |
| Data-Juicer（最新） | PyPI 1.6.4 | PyPI JSON | 已验证（T1；上传 2026-12-10T06:50Z）——**未安装、未 probe** |
| data-juicer tag | v1.6.3 / v1.6.4 | GitHub API | 已验证（T1；commit `b5fb99b8…` / `2f21b2fa…`） |
| DVC | PyPI 3.67.1 | PyPI JSON | 已验证（T1；上传 2026-03-31） |
| SymPy | PyPI 1.14.0 | PyPI JSON | 已验证（T1；上传 2025-04-27） |
| datasets | PyPI 5.2.0 | PyPI JSON | 已验证（T1；上传 2026-11-09） |
| arXiv 2309.02033v3 / 2107.06499v2 / 2005.14165v4 | 背景引用 | arXiv API | **仅元数据已验证；正文未读 ⇒ 不作任何技术选型依据**（v1.1 修订） |
| 安装件 ↔ tag 源码等价 | — | GitHub contents API 404 | **未验证**（§6.4 `U-2`） |
| 候选库适配（GE / text-dedup / datasketch / jsonschema / pydantic / presidio） | PyPI 各版本 | PyPI JSON | **仅存在性与维护状态已验证，适配未取证** |

### 5.2 技术声明验证

| 声明 | 来源 | 状态 |
|---|---|---|
| 无 ray 时算子不可用 | 子进程负例 | 已验证（E1） |
| 不置空 `free_models` 则 `op.run` 触 torch | 子进程负例 | 已验证（E1） |
| torch 被静默安装 120.9 MiB | 本会话实测 | 已验证（E2；本批探针已关自动安装，未复现） |
| **关自动安装后不再装包** | site-packages 快照差 | **已验证（E1；`added=0`）**（v1.1 新增） |
| 精确去重 `dup_pairs` 漏记成员 | 探针读数（3 重复簇） | 已验证（E1） |
| MinHash `dup_pairs` 覆盖全部 dropped | 探针读数（3 / 5 / 11 成员簇） | 已验证（E1；>11 成员未实测） |
| **顺序多阶段 dropped 互不相交且合并无漏记** | 探针读数（6 行多拒因 fixture） | **已验证（E1）**（v1.1 新增） |
| Pandera 无 List / Struct / Array 构造器 | 探针读数 | 已验证（E1；仅对本版本 0.36.0 成立） |
| `sympify` 会执行注入代码 | 探针读数（副作用哨兵） | 已验证（E2） |
| DJ mapper 不折叠内部空白 | 探针读数 | 已验证（E1） |
| 镜像滞后致装到 1.6.3 | `pip index` 双通道读数 | 已验证（E1） |
| 「Windows 必须 num_proc=1」 | 探针读数 | **原表述已推翻**（带守卫 `num_proc=2` 跑通）；无守卫情形未实测 |
| 「三站离线」（CODE_WIKI §3，2026-11-11） | 本批重测 | **不可沿用**：重测读数无法指认目标（地址归属未核实）⇒ 不改写旧判定 |
| 候选库 API 适配 | — | **未取证** |

### 5.3 待修正项与自查（RULE-4）

自查（单视角）检出 3 项，均已在本文档内改掉：

1. 初稿把「无 ray 不可用」写成"顶层 import 硬依赖"——子进程读数显示是经 LazyLoader 触发 ⇒ 表述已按读数改写为"惰性加载 + 自动安装"。
2. 初稿把 MinHash 归因写成"簇全覆盖"——当时只测了 3 成员簇 ⇒ 补 5 成员与 11 成员簇探针后才写（§3.3.1）。
3. 「三站离线」沿用 2026-11-11 旧取证 ⇒ 本批重测并标"地址归属未核实"（§4.2）。

**RULE-5 独立 pass**（v1.1）：审查者 `nvidia/nemotron-3-ultra-550b-a55b:free`（`--mode research`），与本批实现者基座（MiniMax-M3-Pro）**异家族**；取证 `docs/reviews/p014-research.review.md`（prompt 10089 / completion 7216 / reasoning 4019，cost 0）。**10 条发现 = 9 成立 / 1 部分成立 / 0 不成立**，逐条判定与处置见 [p014-research.adjudication](../../docs/reviews/p014-research.adjudication.md)。其中 3 条 P1 全部成立并已实测处置（多拒因合并、MinHash 外推、torch 缓解盲区），未以"降级声明"替代取证。

## 6. 对设计的输入

### 6.1 可用的技术方案

| 段 | 方案 | 条件 |
|---|---|---|
| 规范化 | 自写（message 级；BOM / 重复键 / 空白 / 角色序列） | — |
| 契约 | Pandera 0.36.0，object 列 + 自定义 Check | `failure_cases.index` 必须映射回记录 id |
| 去重 | DJ 精确 + MinHash；归因分别用 `__dj__hash` 等值 / `dup_pairs` 簇；另留自写 sha256 精确去重作独立复核 | MinHash 仅实测到 11 成员簇 ⇒ **须带覆盖率断言 + fail-closed**（`U-6`） |
| 去污染 | DJ `BenchmarkContaminationFilter` + 独立复核脚本 | 「0 命中」不得只由同一实现自证 |
| 领域验证 | exec（本批 fixture 级）、math_eq（AST 白名单 + 符号等价 + 数值兜底） | exec 须限时 / 限定目录 / 禁网络 |
| 交付 | 自写 dataset-manifest / quality-report / reject-log | 合并模型 = **顺序单点归因**（§3.3.2 已实测）；须定义规模上界并 fail-closed（`U-7`） |

### 6.2 关键约束（设计必须遵守）

1. 记录形态按总纲 §6.3（`source` / `verifier` 为**对象**，非扁平字符串）。
2. 契约：嵌套字段用 object 列 + 自定义 Check；`failure_cases` 的 index 必须映射回记录 id。
3. 归因：精确去重用 hash 等值自建；MinHash 用簇并记全成员 + 保留者；过滤用 stats。
4. **归因先于剔除**：先用 `__dj__*` 内部列建映射并落 reject-log，再剔除内部列；交付物中不得含 `__dj__*`（v1.1 新增）。
5. **合并模型**：阶段顺序执行，每条被删样本恰一个 `stage` + 一份 `evidence`；多拒因样本归首个命中阶段；合并日志 = 各阶段 dropped 并集（v1.1 新增）。
6. **覆盖率断言 + fail-closed**：合并前断言 dropped ⊆ 已归因集合，断言失败则**不产出交付物**（v1.1 新增）。
7. **不使用 tracer**（`show_num` 截断）。
8. 适配层必须：关闭 LazyLoader 自动安装、置空 `free_models`；入口脚本带 `__main__` 守卫；**显式传 `num_proc`**（不传则 DJ 自动取 16，读数不可复现）；输出前剔除 `__dj__*` 内部列。
9. **安装副作用验证须用 site-packages 快照差**，不得只用 `sys.modules`（v1.1 新增）。
10. math_eq 只用 AST 白名单解析；**禁止**用 `sympify` 处理模型输出。
11. 规范化在 message 级自写（DJ mapper 不回写 `messages`、不折叠内部空白）。
12. 去污染「0 命中」不得只由同一实现自证（须留独立复核脚本）。
13. venv 置于仓外（`D:\SFT-env\data-layer`），避免污染 `dc_validator` 扫描。
14. fixture 须标注来源（本批为自造合成，含故意违规样本）。
15. exec 验证器执行样本代码时必须限时、限定工作目录、禁网络（本批 fixture 自造、代码可控，但机制须在）。
16. **E3 锚点绑定**：DJ 相关引用一律绑 wheel sha256（+ 文件 sha256），**不得声称绑 commit**（`U-2` 未消）。
17. **候选库取舍语义**：「未评估 ⇒ 不采用」只能写成范围决定，不得写成优劣结论（v1.1 新增）。
18. **规模上界**：DESIGN 必须给出归因全量收集的规模上界判据，越界 fail-closed（`U-7`）。

### 6.3 风险

| 风险 | 依据 | 缓解 |
|---|---|---|
| 把"现成件跑通"当"数据层完成" | G1 九项中四项不可判 | 收口明写 G1 不可判过 |
| reject-log 漏记被删样本 | 精确 `dup_pairs` 漏记（E1） | hash 归因 + 覆盖率断言 fail-closed |
| 归因后剔除顺序搞反 | `__dj__hash` 既要用于归因又要被剔除 | 约束 #4 显式步序 |
| 把小簇实测外推成任意规模可用 | 11 成员簇外未实测 | 约束 #6 + `U-6` |
| 静默装包破坏可复现 | torch 120.9 MiB 实测 | 关自动安装 + site-packages 快照差验证 |
| 镜像滞后装到旧版 | `pip index` 读数 | 钉版本 + `U-1` |
| 大规模归因内存 / 耗时 | `show_num=len` 全量取 | 约束 #18 + `U-7` |
| PII 红线无法计算 | 范围外 | `U-3`；产物显式标注"未做 PII 检测" |
| 数学等价被注入 | `sympify` RCE | AST 白名单 |
| 执行不可信样本代码 | exec 验证器语义 | 限时 + 限定目录 + 禁网络 |
| 把"未评估"当"劣于" | §3.2 取舍语义 | 约束 #17 |
| 三站状态被误改写 | 重测地址归属未核实 | `U-8`；本批不改写旧判定 |

### 6.4 未决项登记（四元块）

| # | 判据 | 触发条件 | 当前倾向 | 证据等级 |
|---|---|---|---|---|
| U-1 | py-data-juicer 1.6.4 能否在本仓 venv 装成且两探针全绿 | 下一批次开工前，或出现与 DJ 相关的复现性问题时 | 钉 1.6.3（已 probe 通过）；1.6.4 今日 06:50Z 才发布，**未验证** | E1 |
| U-2 | 安装件与 v1.6.3 tag 源码逐文件等价 | 需要引用 DJ 源码行号作 E3 锚点时 | E3 锚点改绑 wheel sha256 + 文件 sha256，**commit 绑定留缺口** | 待核 |
| U-3 | `pii_findings` 可计算，且 fixture 中 PII 样本被拦或脱敏留痕 | 本批收口后开新批次，或 G1 判定前 | 本批不做；但**必须**使 G1 不可判过 | E3（总纲 L307 / L353 / L364） |
| U-4 | G1 九项逐项可判（人工抽样 / dataset card / DVC 指针 / shard） | G1 判定前 | 范围外，登记为 G1 未覆盖项 | E3（总纲 L360-370） |
| U-5 | Lean 三判据（编译 + sorry-free + axiom 审计）可跑 | B/C 站可用且离线吞吐实测后（承 P-012 阻塞） | 后置 | E4 |
| U-6 | >11 成员 MinHash 簇的 `dup_pairs` 仍覆盖全部 dropped | 归因设计定稿前，或出现大簇漏记时 | 3 / 5 / 11 成员簇均全覆盖；更大簇**未实测** ⇒ 约束 #6 覆盖率断言兜底 | E1（≤11 成员） |
| U-7 | 归因全量收集的规模上界可定义且越界行为可判 | DESIGN 定稿前，或数据量超过 fixture 量级时 | DESIGN 须给上界判据 + fail-closed；**判据本身待核** | 待核 |
| U-8 | 三个 ping 通的 `192.168.10.x` 地址确为 A/B/C 站 | 需要改写 P-003 / P-007 的 blocked 判定前 | **未核实地址归属**；本批不改写旧判定 | E1（ping 读数；地址不落本仓） |
| U-9 | 无 `__main__` 守卫时 `num_proc>1` 的实际行为 | 需要在无守卫脚本里用多进程时 | 本批不依赖该情形；不得写成平台铁律 | 未实测 |
| U-10 | 真实数据上的多拒因分布与顺序归因正确性 | 接入真实数据（非自造 fixture）时 | 6 行 fixture 已验证不相交 / 无漏记；真实分布**未验** | E1（fixture 级） |

★ **Step 8 时点注（2026-12-11，v1.2）**：本表保留**调研时点**读数。`U-6` 与 `U-10` 的「当前倾向」已被 DESIGN §2.4 的后续实测推进（簇边界 11 → **24** 成员；多拒因样本 6 行 → **10 行 × 两种顺序**），最新状态以 [DESIGN §11](./DESIGN.md) 的同名条目为准；本表不回改调研时点读数，以免把后继实测伪装成调研结论。两者是**时间序推进**，不是文档间矛盾（判定见 [CHECKLIST §1.1](./CHECKLIST.md)）。

## 7. 参考文献

**T1 一手（PyPI，读取日 2026-12-10）**

1. Pandera 0.36.0 — 上传 2026-11-10T03:40:45Z — wheel `pandera-0.36.0-py3-none-any.whl` sha256 `f9ed1191fde25467813cde0ab3f279707c6e05fbb6c61649cfc5b646d1b2a783`
2. py-data-juicer 1.6.3 — 上传 2026-11-24T09:12:31Z — wheel sha256 `0c198867bb846b4b86015dcf17b4589e9e5b9e46e665b23a62f0e3208181bb9d`
3. py-data-juicer 1.6.4 — 上传 2026-12-10T06:50Z（**未安装**）
4. dvc 3.67.1 — 上传 2026-03-31T05:07:27Z
5. sympy 1.14.0 — 上传 2025-04-27T18:04:59Z
6. datasets 5.2.0 — 上传 2026-11-09T21:37:45Z
7. 候选（仅存在性）：great_expectations 1.25.0（2026-11-12）· text-dedup 0.4.1（2025-12-28）· datasketch 2.0.0（2026-07-05）· jsonschema 4.26.0（2026-01-07）· pydantic 2.14.4（2026-11-19）· presidio-analyzer 2.2.366（2026-10-27）

**T1 一手（GitHub API，读取日 2026-12-10）**

8. `datajuicer/data-juicer` tag v1.6.3 → commit `b5fb99b8b4b7cc34a49e79e7f7cf0f48ddb7d26c`
9. `datajuicer/data-juicer` tag v1.6.4 → commit `2f21b2fa02c2ea347b8d94be71028ac539861546`

**背景引用（arXiv，读取日 2026-12-10；仅元数据已核，正文未读 ⇒ 不作技术依据）**

10. Chen et al. *Data-Juicer: A One-Stop Data Processing System for Large Language Models*. **arXiv:2309.02033v3**. 2023-09-05 / 2023-12-20.
11. Lee et al. *Deduplicating Training Data Makes Language Models Better*. **arXiv:2107.06499v2**. 2021-07-14 / 2022-03-24.
12. Brown et al. *Language Models are Few-Shot Learners*. **arXiv:2005.14165v4**. 2020-05-28 / 2020-07-22.

**仓内取证**

13. `docs/roadmap/SFT_PIPELINE_ROADMAP.md` L294-370 @ `d869ecb432975e42cd7de2c75e74abb730279c09`（E3）
14. `spec/domain-sft-pipeline/DESIGN.md`（P-012 七段定形；本层对应 [2] 段）
15. `tools/probes/p014_dj_ops.py` · `tools/probes/p014_contracts.py`（E1 可重放；读数见 §3.3 / §3.4）

**F5（先失败记录）**：本文档无代码改动 ⇒ N/A；本批次 Step 9 的红→绿两读数记入 IMPLEMENTATION / CHECKLIST。

**fixture 来源标注**：本批 fixture 为**自造合成**（含故意违规样本），非外部数据；来源登记见 IMPLEMENTATION。

## 修订历史

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-10 | v1.0 | 初版——三问分答 + 十步可执行性 + 候选扫描 + reject-log 归因实测 + 环境四事实 + 未决 `U-1`~`U-8` |
| 2026-12-10 | v1.1 | RULE-5 异构审查（9 成立 / 1 部分 / 0 不成立）修订：① 补多拒因顺序合并实测（§3.3.2）② MinHash 簇实测边界 5→11 成员并加覆盖率断言 fail-closed ③ torch 缓解改用 site-packages 快照差验证 ④ 推翻「Windows 必须 num_proc=1」并实测 num_proc=2 ⑤ 归因先于剔除的步序 ⑥ 候选「未评估 ⇒ 不采用」语义澄清 ⑦ arXiv 降为背景引用 ⑧ 新增 `U-9` `U-10`，`U-6` `U-7` 按实测更新 |
| 2026-12-11 | v1.2 | **Step 8 文档一致性 Review**：§6.4 增时点注——`U-6` / `U-10` 的「当前倾向」已被 DESIGN §2.4 后续实测推进（11→24 成员；6 行→10 行 × 两种顺序），本表保留调研时点读数，最新状态以 DESIGN §11 为准；判定为时间序推进而非矛盾。正文其余部分未改 |
| 2026-12-12 | v1.3 | **Step 10 审计回写**：§3.1 十步表第 10 行「依据」列的章节号更正——原写「总纲 §5.4 必填字段」，但 §5.4 只给 `dataset-manifest.json` 的必填字段，三件交付物（`dataset-manifest.json` + `quality-report.json` + `reject-log.jsonl`）出自 §6.2 步骤 10 ⇒ 改为「§6.2 步骤 10 + §5.4」。正文其余部分未改 |
