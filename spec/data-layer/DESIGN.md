# 设计文档：data-layer（P1 数据层最小闭环）

---
id: data-layer-DESIGN
type: design
version: 1.2
status: draft
date: 2026-12-11
depends: [data-layer-RESEARCH]
upstream: null
---

> **Feature**: data-layer · **批次**: P-014 · **档位**: T1
> **创建日期**: 2026-12-10 · **状态**: 草稿 · **Spec 步骤**: Step 3-4（v1.2 = Step 8 回写）
> **基于调研**: [RESEARCH](./RESEARCH.md) v1.3（经 RULE-5，9 成立 / 1 部分 / 0 不成立；v1.3 = Step 10 审计回写，正文未改）
> **需求侧**: [路线总纲 §6.2-§6.5](../../docs/roadmap/SFT_PIPELINE_ROADMAP.md) @ `d869ecb432975e42cd7de2c75e74abb730279c09` · sha256 `525b79b78ae4420e37e45502167dc6ac6a7f37fe29dd53041dfe92cc00c1e4b0`（45841 bytes）
> **独立 pass**: [p014-design.review](../../docs/reviews/p014-design.review.md) → [裁决](../../docs/reviews/p014-design.adjudication.md)（16 项 = 13 成立 / 3 部分 / 0 不成立）

## 1. 设计目标

把总纲 §6.2 十步中**本批可跑通的五步**（规范化 / 契约 / 去重 / 去污染 / 交付）与**部分可做的三步**（清洗中的长度过滤、领域验证的 exec 与 math_eq、冻结中的数据集级 sha256）定形为可实施设计，并给出一条**可复核的归因模型**：每条被删样本恰有一个阶段、一份证据，交付前断言覆盖率，不满足即 fail-closed。

★ v1.1 追加两条设计目标：(a) **口径纪律**——阶段统计只对该阶段的输入负责，不得跨阶段外推（`I-14`）；(b) **顺序敏感性已实测**——设计顺序与探针顺序的归因差异有读数支撑，不再靠推理（§2.4）。

## 2. 设计依据

### 2.1 调研结论（等级如实）

| 依据 | 级 | 可否作判据 |
|---|---|---|
| 十步可执行性：5 跑通 / 4 部分 / 1 全缺 | A / E1+E3 | 是 ⇒ 直接决定本批范围 |
| 精确去重 `dup_pairs` 漏记 c3 | A / E1 | 是 ⇒ 归因必须走 `__dj__hash` |
| MinHash 簇归因 3 / 5 / 11 成员全覆盖 | A / E1 | **有条件**（>11 未实测 ⇒ 覆盖率断言兜底；v1.1 已推到 24，见 §2.4） |
| 顺序单点归因：dropped 不相交、无漏记、每条带证据 | A / E1（6 行 fixture） | **有条件**（真实分布未验，`U-10`；设计顺序已在 v1.1 补测） |
| torch 缓解：`site-packages` 快照差 `added=0` | A / E1 | 是 |
| 带守卫 `num_proc=2` 可跑 | A / E1 | 是（推翻「必须 num_proc=1」） |
| 镜像滞后装到 1.6.3 | A / E1 | 是 ⇒ 钉版本 |
| 安装件 ↔ tag 源码等价 | 待核 | **否**（`U-2`）⇒ E3 锚点不绑 commit |
| PII / 人工抽样 / dataset card / DVC 指针 / shard | 未做 | **否** ⇒ G1 不可判过（§6.5） |
| 候选库横向优劣（GE / text-dedup / datasketch / jsonschema / pydantic / presidio） | 未评估 | **否** ⇒ 不得作取舍依据 |

### 2.2 职责边界

**只管**：P1 最小闭环的阶段顺序、阶段接口、数据契约（含 manifest / quality-report 字段形态）、归因模型、交付物形态、退出码、fixture 与测试。
**不管**：PII 检测与脱敏、人工抽样、shard / DVC 指针 / dataset card、Lean 验证器、训练与评测、真实数据接入与选型、外部数据集 license 谈判、**输入集污染总数**（本批不提供，见 `U-15`）。

### 2.3 路线总纲内部冲突的裁决

总纲 §5.1 的数据层示意图把 **Pandera 契约画在 Data-Juicer 清洗之后**，而 §6.2 十步把「契约校验」列为第 3 步、「清洗/过滤」列为第 4 步。两者冲突。

**裁决：按 §6.2**（编号流程是操作规范，§5.1 是示意图）。理由三条：

1. 脏格式样本进 DJ 会产出无意义 stats（投影文本可能为空或 `None`），污染 reject 证据；
2. 契约失败的 reject 不需要 DJ 证据（成本 = 一次 `failure_cases` 提取 + `ids` 映射，见 §3.2）；
3. 契约先跑可使后续阶段看到的行形态稳定，fixture 语义可复现。

冲突本身登记为 `U-11`。**重审触发条件**（v1.1 补）：总纲任一 §5.1 / §5.4 / §6.2 / §6.5 变更，或头部锚点漂移（sha256 变化）⇒ 本档 §2.3 裁决与 §6.3 / §6.4 字段须重审；Step 10 须重算 sha256 对账。

### 2.4 为处置审查而补的实测（E1，v1.1 新增）

审查总评要求「先用分布相近的合成数据跑通设计顺序的归因不相交验证，否则按未定冻结」。本轮照做，四条读数来自 [p014_dj_ops.py](../../tools/probes/p014_dj_ops.py)（`ALL PROBES PASS`）：

| 补测 | 读数 | 设计后果 |
|---|---|---|
| 顺序敏感性：10 行多拒因样本 × {精确, MinHash} × {探针顺序, 设计顺序} | 四种组合下 dropped 均两两不相交、日志唯一且覆盖全部 dropped、每条带证据；交付集在两种顺序下**相同**（精确 `["x6","x9","x10"]` / MinHash `["x6","x9"]`）；交付集污染命中均为 `[]` | 设计顺序的归因不相交**已在 fixture 级实测成立**（原 `U-12` 降级） |
| 归因分布移动 | 精确：探针顺序污染删 `x2,x3,x8`、去重删 `x7`；设计顺序去重删 `x3,x7`、污染删 `x2,x8` ⇒ 污染拒因 `x3` 被去重吸收。MinHash：设计顺序去重删 `x3,x7,x8,x10`、污染只删 `x2` ⇒ **3 条污染样本中 2 条被去重簇吸收**，且 `x8` 的 reject 证据里**完全没有污染 stats** | ★ 被吸收的是**污染拒因**（去重在污染之前），不是「重复被污染吃掉」；`duplicate_rate` 不因污染阶段虚低 ⇒ 口径改由 `I-14` 钉死 |
| MinHash 24 成员簇 | `max_cluster=24`，`uncovered=[]` | 簇归因全覆盖边界由 11 推到 24（`U-6` 更新） |
| pandera 0.36.0 / Python 3.12.10 | `validate` 通过；`failure_cases` 列 = `schema_context / column / check / check_number / failure_case / index`，`index` 为**位置索引**；顶层 `import pandera` 触发 FutureWarning | 支撑 §3.2 的 `ids` 映射与 §10.1 约束 11 的 import 形式 |

★ 这四条不是为通过审查补的措辞：它们把总评的核心担忧转成读数，同时**推翻了总评的机制方向**（方向只能读数，不能推理——本轮审查者与我最初都推错了）。

## 3. 架构设计

### 3.1 阶段顺序与归因模型

```
raw.jsonl
  → [1] normalize   → [2] contract   → [3] clean(长度)
  → [4] dedup(精确 + MinHash)         → [5] decontam
  → [6] verify_math                   → [7] verify_exec
  → [8] deliver
```

阶段顺序是模块常量 `STAGE_ORDER`（不是散落在代码里的硬编码顺序）；改动它必须重跑 I-1 / I-2 断言与 §3.5 用例 C。

**归因模型 = 顺序单点归因**：每个阶段只看到前序阶段的幸存者，故任一被删样本恰属于一个阶段；合并 reject-log = 各阶段 reject 的顺序拼接。合并前强制两条断言：

- **覆盖率**：本阶段 dropped ⊆ 已归因集合（否则 fail-closed，不写交付物）；
- **唯一性**：任一 id 至多出现在一个阶段的 reject 中。

★ **顺序敏感性已实测**（§2.4）：设计顺序（长度 → 去重 → 污染）与探针顺序（长度 → 污染 → 去重）在同一份多拒因样本上，dropped 均两两不相交、日志唯一且全覆盖、**交付集相同**、交付集污染命中均为 0。差异只在**归因分布**：设计顺序下污染拒因被去重阶段吸收（精确 1/3、MinHash 2/3）。

★ 因此本设计**不**声称 reject-log 能回答「输入集有多少污染样本」——它回答的是「每条被删样本的首个命中阶段是什么」。跨阶段外推由 `I-14` 禁止；输入集污染总数本批标 `not-computed`（`U-15`）。

### 3.2 段间接口（数据契约）

| 阶段 | 输入 | 输出（kept） | reject 证据形态 |
|---|---|---|---|
| [1] normalize | 原始行 | 规范化行 | reason + 原始片段（不可解析 / 缺 `id` / 重复键） |
| [2] contract | 规范化行 | 通过契约的行 | Pandera `failure_cases`（column / check / index→`ids[index]`） |
| [3] clean | 行 | 长度达标行 | DJ stats（`text_len`） |
| [4] dedup | 行 | 去重后行 | 精确：`__dj__hash` + `kept_id`；MinHash：簇成员（≤32）+ `kept_id`，超限走外溢 |
| [5] decontam | 行 | 无污染行 | DJ stats（`contamination_ngram_count` / `ratio`）+ 独立复核结论 |
| [6] verify_math | 行 | 数学等价通过行 | `{"path": "symbolic"\|"numeric-fallback"\|"not-numeric"\|"parse-error", …}` |
| [7] verify_exec | 行 | 执行通过行 | `{"timeout_s", "cwd_isolated", "network_guard", "exit_code", "stdout_tail", "stderr_tail"}` |
| [8] deliver | 行 + 全部 reject | 三件交付物 | manifest 可复算 |

★ **归因先于剔除**：[4] 内部先用 `__dj__*` 列建映射并落 reject 条目，再 `remove_columns` 剔除内部列；交付数据不得含 `__dj__*`（`I-3`）。

★ **位置索引 → id 的映射**（v1.1 补，实测 `index` 为位置索引）：任何依赖位置索引的阶段必须自建 `ids = [r["id"] for r in rows]`，并断言 `len(ids) == len(df)`；索引越界即工具错误（退出码 2）。normalize 已剔除的行不进入 contract，故无需回溯原始行号。

### 3.3 模块划分

| 模块 | 落点 | 职责 | 依赖 |
|---|---|---|---|
| normalize | `pipeline/stages/normalize.py` | BOM / 重复键 / 空白 / 角色序列；不可解析行 reject | 标准库 |
| contract | `pipeline/stages/contract.py` | Pandera object 列 + 自定义 Check；`failure_cases`→`ids` | pandera |
| clean | `pipeline/stages/clean.py` | 长度过滤 | `lib.dj` |
| dedup | `pipeline/stages/dedup.py` | 精确 + MinHash + 归因 + 簇外溢 | `lib.dj` |
| decontam | `pipeline/stages/decontam.py` | DJ 污染过滤 + 独立复核 | `lib.dj`、`lib.recheck` |
| verify_math | `pipeline/stages/verify_math.py` | AST 白名单解析 + 符号/数值等价 | `lib.safe_math` |
| verify_exec | `pipeline/stages/verify_exec.py` | 限时 / 隔离 cwd / socket 守卫的子进程执行 | 标准库 |
| deliver | `pipeline/stages/deliver.py` | manifest / quality-report / reject-log + 断言 | 标准库 |
| dj | `pipeline/lib/dj.py` | shims、显式 `num_proc`、Dataset 互转、内部列剔除 | data_juicer、datasets |
| recheck | `pipeline/lib/recheck.py` | 独立去污染复核（**不得** import DJ / datasets） | 标准库 |
| safe_math | `pipeline/lib/safe_math.py` | AST 白名单解析 + 符号等价 + 数值兜底 | sympy |
| cli | `pipeline/cli.py` | 参数、阶段编排、断言、退出码 | 全部 |
| tests | `tests/` | 红→绿、fixture、I-1 / I-2 / I-13 / I-14 断言 | pytest |

### 3.4 目录落点

```
pipeline/
├── __init__.py · models.py · cli.py
├── stages/      normalize / contract / clean / dedup / decontam / verify_math / verify_exec / deliver
├── lib/         dj.py · recheck.py · safe_math.py
├── data/
│   ├── fixtures/   自造合成 fixture（带来源标注）
│   └── out/        本批 fixture 运行的交付物（可复算）
└── manifests/   dataset-manifest.json · quality-report.json
tests/           test_*.py + fixtures 引用
```

★ **不创建** `training/` · `adapters/` · `evals/` · `releases/` · `ops/`——总纲 §5.3 明诫「目录是建议，不是本路线要立即创建的空壳」。本档 `lib/` 命名是为避免与总纲 §5.3 的 `adapters/`（LoRA 产物）撞名。

### 3.5 测试用例设计与测试数据策略（v1.1 新增）

★ **本节是设计，不是已落地的测试**——Step 9 尚未执行，测试代码不存在。写本节是为了让「由测试兜底」不停在空承诺。

| 用例 | 构造 | 断言 |
|---|---|---|
| 用例 A | 一条样本同时长度超标 + 与另一条精确重复 + 含评测集原句（三重命中） | 归因阶段 = `clean`（首个命中）；该 id 在 reject-log 中只出现一次 |
| 用例 B | 重复 + 污染两条，设计顺序 | `dedup` 先命中；被去重吸收的污染样本不出现在 `decontam` 的 reject 中；**并断言 stage 计数 ≠ 输入集污染数**（`I-14`） |
| 用例 C | 把 `STAGE_ORDER` 换成探针顺序重跑同一 fixture | dropped 仍不相交；交付集与设计顺序相同；污染计数变化方向与 §2.4 读数一致 |
| 用例 D | MinHash ≥24 成员簇 | dropped 全覆盖；`cluster` 超 32 成员时走外溢文件；单条 evidence ≤ 64 KiB（`I-13`） |
| 用例 E | normalize 剔除若干行后构造一条契约失败行 | reject 的 `id` 是原始 id，不是位置索引；索引越界时退出码 2 |
| 用例 F | 人为让某阶段漏记一条 dropped | I-1 覆盖率断言失败 ⇒ 退出码 1 ⇒ **不写交付物** |

**测试数据策略**：fixture 必须覆盖多拒因组合（短+重复、短+污染、重复+污染、三重命中）、边界长度（`min_len` 两侧各一条）、MinHash 大簇（≥24 成员）、契约失败样本、PII 形态样本（无检测器，仅验证 `not-run` 落盘）、exec 超时样本（死循环）、math parse-error 样本（点名 token）。

★ 测试通过**只证 fixture 级**：真实数据的多拒因分布仍属 `U-10`，不得因测试绿而声称归因模型在真实数据上成立。

## 4. 接口定义

### 4.1 阶段统一签名

```python
StageFn = Callable[[list[dict], "StageConfig"], tuple[list[dict], list["RejectEntry"]]]

def run_stage(rows: list[dict], cfg: "StageConfig") -> tuple[list[dict], list["RejectEntry"]]:
    """单阶段：输入行 → (保留行, 拒绝条目)。

    约定：
      - 不得原地修改输入行（返回新 dict）；
      - 保留行保持输入顺序；
      - 每条 RejectEntry 必须带非空 evidence，且序列化后 ≤ 64 KiB（I-13）；
      - 阶段若依赖位置索引，必须自建 ids 列表并断言 len(ids) == len(df)（§3.2）；
      - 阶段内部若抛异常，由 cli 转为退出码 2，不静默吞掉。
    """
```

### 4.2 `lib/dj.py`

```python
def install_shims() -> None:
    """关闭 LazyLoader 自动安装 + 置空 base_op.free_models。

    **幂等**：重复调用无副作用（模块级标志）。必须早于任何 op 构造；
    实际由 make_op() 强制，不依赖调用者自觉。
    （实测：不关自动安装时 mapper 跑完会静默装 torch 120.9 MiB。）
    """

def assert_shims_installed() -> None:
    """未安装即抛 RuntimeError。"""

def explicit_num_proc(n: int = 1) -> dict[str, int]:
    """返回 {"num_proc": n}（DJ op 的 kwarg 名）。

    n 须为 int 且 1 <= n <= os.cpu_count()，否则 ValueError。
    不传时 DJ 自动取 16（实测日志：required memory: NoneGB）⇒ 读数不可复现。
    """

def make_op(factory, **kwargs):
    """唯一允许的 op 构造入口：先 assert_shims_installed()，再注入 explicit_num_proc()。"""

def to_dataset(rows: list[dict], text_key: str) -> "Dataset": ...
def from_dataset(ds: "Dataset") -> list[dict]: ...

def assert_no_internal_columns(rows: list[dict]) -> None:
    """交付前断言：行内不得含任何 __dj__* 键，违反即抛。"""

def strip_internal_columns(ds: "Dataset") -> "Dataset":
    """（v1.2 新增，DR-3 回写）剔除全部 __dj__* 列并返回新 Dataset。

    由 cli 在**构造阶段之前**调用（`--only <stage>` 复跑路径）；阶段内部不剥离，
    剥离后 stats 由算子重算（探针 F 段实测：陈旧 999 ⇒ 保留；剥离 ⇒ 删除）。
    """

def project_text(record: dict) -> str:
    """（v1.2 新增，DR-8 回写）投影规则**已冻结**，不再是 provisional。

    规则：
      1. 取 `messages`（须为 list），逐条取 `role` 与 `content`；
      2. `role` 只取白名单 `system` / `user` / `assistant` / `tool`（非法 role 已在 normalize 阶段 reject）；
      3. 先把每条 `content` 内的反斜杠与换行转义为字面量（`\\` → `\\\\`、`\\n` → `\\\\n`），
         再以换行符连接各条 `f"{role}: {content}"` ⇒ **换行符只可能出现在消息边界**；
      4. 不含 `tools` / `source` / `verifier`；`messages` 非 list 或元素缺 role/content 时抛 ValueError。
    `text_len` / 去重 hash / 污染 n-gram 三者**都**基于本投影文本。
    manifest 记 `projection: "role-content-newline-v1"`。
    """
```

★ **投影规则冻结依据（v1.2）**：DR-8 指出 DESIGN 未定义投影规则，IMPLEMENTATION v1.1 只给了 `provisional-v0` 默认并明写「不是设计结论，Step 8 必须冻结或改写」。本节按上框冻结为 `role-content-newline-v1`，并吸收 IMPLEMENTATION v1.2 的换行消歧与 role 白名单（否则「投影文本里的换行数 == 消息条数 − 1」这条判据不成立）。冻结后 IMPLEMENTATION 不得再写 `provisional`；若后续要改投影，必须同时改本节 + manifest 的 `projection` 值 + 重跑 I-5 / I-6。

### 4.3 `lib/safe_math.py`

```python
def safe_parse(expr: str) -> "sp.Expr":
    """AST 白名单解析。禁止 sympify 处理模型输出（实测可执行注入代码）。

    允许节点：Expression / BinOp / UnaryOp / Compare / Call / Name / Constant / Load
    允许二元运算：Add Sub Mult Div FloorDiv Mod Pow
    允许一元运算：UAdd USub
    允许比较：Eq NotEq Lt LtE Gt GtE
    允许字面量：Constant 且 type(value) is int 或 type(value) is float
      （1_000、1e-9 这类写法在 AST 层就是 int/float Constant，无需特判；
        复数字面量 1j、字符串、字节、bool 一律拒绝）
    允许函数（白名单表）：sqrt abs exp log sin cos tan pow Rational
      （pow 与 ** 等价故同时允许；Rational 用于分数写法）
    允许符号（白名单表）：pi E
    拒绝：属性访问、下标、lambda、import、推导式、Starred、NamedExpr、f-string、
          关键字参数、BoolOp（and/or 非数学语义）、未白名单调用、
          非 ASCII 标识符、空表达式
    名称必须匹配 ^[A-Za-z_][A-Za-z0-9_]*$ 且在白名单内。
    """

def is_equivalent(a: str, b: str, *, numeric_tol: float = 1e-9) -> tuple[bool, str]:
    """返回 (是否等价, 判定路径)。判定路径取值：symbolic / numeric-fallback / not-numeric / parse-error。

    parse-error 时 evidence 必须点名触发拒绝的 token 与 AST 节点类型，
    使「白名单漏配」与「样本本身写错」可区分。
    """
```

★ 白名单取舍依据（v1.1 补）：白名单只收**本批 fixture 与初等表达式实际需要**的项；未覆盖的写法一律 `parse-error` 并点名 token，而不是放宽解析器——放宽等于把 `sympify` 的注入面请回来。误杀可由 token 频次定位后按需扩充，扩充须改本节而非改代码。

### 4.4 `pipeline/cli.py`

```python
def main(argv: list[str] | None = None) -> int:
    """入口。必须置于 `if __name__ == "__main__":` 守卫内。

    参数：--input / --bench / --out / --num-proc / --attribution-timeout（默认 300 s）
          / --only <stage>（单独复跑某一阶段，用于验证器定位）
    退出码：0 交付成功 · 1 断言失败（fail-closed，不写交付物）
            · 2 依赖/环境错误（含归因断言超时或 OOM）· 3 用法错误
    """
```

★ **`--only` 复跑语义（v1.2 新增，DR-3 回写）**：cli 必须在**构造该阶段之前**调用 `lib.dj.strip_internal_columns` 剥掉全部 `__dj__*`，阶段内部不剥离；剥离后 stats 由算子重算。交付前再调一次 `assert_no_internal_columns`。理由：DJ 的 stats 列跨阶段残留会让复跑读到陈旧值（探针 F 段实测）。

### 4.5 `lib/recheck.py`（v1.1 新增）

```python
def contamination_hits(rows: list[dict], bench_path: str, *, ngram_size: int = 13) -> list[str]:
    """对**交付集**做独立去污染复核，返回命中 id 列表（必须为空）。"""

def assert_recheck_independence() -> None:
    """静态读本模块源码并断言：
      (a) 不 import data_juicer / datasets；
      (b) 不从 pipeline.lib.dj 导入任何符号；
      (c) 存在后缀数组 n-gram 实现（与 DJ 的 n-gram 计数算法不同）。
    违反即抛。交付前由 cli 调用。"""
```

## 5. 替代方案

### 5.1 方案 A：顺序单点归因 + 统一 reject-log（**选择**）

- 描述：阶段顺序执行，每条被删样本归首个命中阶段，合并日志为各阶段 reject 拼接。
- 优点：与实测读数一致；合并成本为 O(已删样本数)；每条记录天然唯一，断言可写死。
- 缺点（v1.1 改为实测代价）：**丢失次要拒因**。设计顺序下被吸收的是污染拒因——同一份 10 行多拒因样本上，精确去重吸收 1/3、MinHash 吸收 2/3 的污染样本，且被吸收样本的 evidence 里没有污染 stats。**真实数据上的吸收比例未验**（`U-10` / `U-15`），故本条不构成「代价可接受」的证明。
- 选择理由：只保留一条不依赖分布的论据——G1 第 6 项要求「验证器报告与 reject-log **可复核**」，不要求「拒因全集」；每条 reject 的阶段与证据都可复算。次要拒因如需补齐，代价可数为「1 次全量 `reduce=False` 统计 pass」（不在本批范围，`U-15`）。

### 5.2 方案 B：每阶段对全量重算，收集全部拒因（否决）

- 描述：每个阶段都对原始全量跑一遍，reject-log 记样本命中的所有阶段。
- 优点：拒因信息完整。
- 缺点：额外全量 pass 数 = 拒绝阶段数 − 1（本设计为 6）；且「样本已被前序删除、后序仍判它命中」使 reject 与 kept 的语义冲突，断言无法写死。
- 否决理由：代价可数（6 个额外全量 pass + 语义冲突），而收益不进 G1 任一判据。

### 5.3 方案 C：只写 before/after 计数，不做逐样本归因（否决）

- 描述：reject-log 只记每阶段删了多少条。
- 优点：实现最省。
- 缺点：无法回答「哪条样本为什么被删」。
- 否决理由：直接违反 G1 第 6 项「验证器报告与 reject-log 可复核」。

### 5.4 方案 D：契约校验置于清洗之后（按总纲 §5.1 图）（否决）

- 描述：normalize → clean → dedup → decontam → contract。
- 优点：与 §5.1 示意图一致。
- 缺点：脏格式样本进入 DJ，stats 可能为空或 `None`，污染 reject 证据；契约失败的证据成本从「一次 `failure_cases` 提取 + `ids` 映射」变成「一次 DJ 投影」。
- 否决理由：见 §2.3 三条理由；冲突登记 `U-11`。

## 6. 数据结构

### 6.1 Record（总纲 §6.3）

```python
@dataclass(frozen=True)
class Record:
    id: str
    messages: list[dict]          # role/content 序列
    tools: list[dict]             # 可空
    source: dict                  # name/url/license/fetched_at
    task: str                     # math/code/proof/general
    difficulty: str | None
    verifier: dict | None         # type/result/evidence
    license: str
    split: str                    # train/val/test/holdout
    hash: str                     # 内容 sha256
```

### 6.2 RejectEntry

```python
@dataclass(frozen=True)
class RejectEntry:
    id: str
    stage: str                    # normalize/contract/clean/dedup/decontam/verify_math/verify_exec
    reason: str                   # 机器可读短码
    evidence: dict                # 非空（I-4），序列化 ≤ 64 KiB（I-13）
    kept_id: str | None = None    # 去重类：指向保留者
    cluster: tuple[str, ...] = () # MinHash：簇成员，≤ 32；超限只存代表 id
```

★ **簇外溢**（v1.1 补）：簇成员数 > 32 时，`cluster` 只存代表 id，`evidence` 写 `{"cluster_size": N, "overflow_ref": "reject-log.overflow/<stage>-<id>.json"}`，完整成员另存该文件。24 成员簇已实测可形成（§2.4），上界不可省。

### 6.3 dataset-manifest.json（总纲 §5.4 必填字段）

字段：`dataset_id` · `version` · `source` · `license` · `records` · `sha256` · `schema_version` · `dedup` · `pii` · `contamination` · `verifier` · `split`。

- ★ **`pii` 形态来源**（v1.1 补）：总纲 §5.4 只规定**字段名**，未规定内部 schema ⇒ 本档自定义为 `{"status": "not-run", "reason": "P1 范围外，见 RESEARCH U-3"}`，**不得写 0**（`I-11`）。`I-5` 约束的是**交付集 record 契约**（Pandera 复算），manifest 不进 Pandera，故不存在「manifest 形态触发 `I-5`」的路径。
- `contamination` = `{"delivered_hits": 0, "recheck": "independent", "input_hits": "not-computed"}`（口径见 §6.4 / `I-14`）。
- `dedup` 按精确 / MinHash 分列，注明口径为「去重阶段删除数 / 去重阶段输入数」。
- `verifier` 写 `verify_math` / `verify_exec` 的通过与拒绝计数；`split` 写本批 split 分布。

### 6.4 quality-report.json（总纲 §6.4 指标）

| 指标 | 本批取值方式 |
|---|---|
| `schema_pass_rate` | 交付集复算，必须 1.0（`I-5`） |
| `duplicate_rate` | **去重阶段删除数 / 去重阶段输入数**（`I-14`：不得写成输入集重复率） |
| `pii_findings` | **`not-computable`**（未做检测） |
| `license_coverage` | 交付集中 `license` 非空比例，必须 1.0 |
| `contamination_hits` | **交付集**独立复核命中数，必须 0（红线，`I-6`） |
| `input_contamination_hits` | **`not-computed`**（设计顺序下污染拒因被去重吸收；本批不提供，`U-15`） |
| `verifier_pass_rate` | `verify_math` / `verify_exec` 分别计 |
| `human_agreement` | **`not-computable`**（未做人工抽样） |
| `coverage` | task / difficulty / source 分布 |

### 6.5 G1 九项对照表（v1.1 新增，总纲 §6.5 原文）

| 项 | 总纲判据 | 本批状态 | 落点 |
|---|---|---|---|
| ① | `dataset-manifest.json` 完整，hash 可复算 | **可判** | manifest + `I-10` |
| ② | schema 100% 通过 | **可判** | `quality-report.schema_pass_rate` + `I-5` |
| ③ | PII 审计 0 命中（或全部脱敏并留痕） | **不可判** | `manifest.pii = not-run`；`pii_findings = not-computable` |
| ④ | license 100% 覆盖 | **可判** | `quality-report.license_coverage` |
| ⑤ | 去污染报告 0 命中 | **可判**（口径 = 交付集） | `quality-report.contamination_hits` + `I-6` |
| ⑥ | 验证器报告与 reject-log 可复核 | **可判** | reject-log + `manifest.verifier` + `I-1`/`I-2`/`I-4` |
| ⑦ | 人工抽样报告（样本量、一致率、争议项） | **不可判** | `human_agreement = not-computable` |
| ⑧ | dataset card 完成 | **未覆盖**（范围外） | 无落点 |
| ⑨ | DVC 指针可拉取 | **未覆盖**（范围外） | 无落点 |

★ 合计：可判 5 / 不可判 2 / 未覆盖 2 ⇒ **本批不得声称 G1 通过**（§10.1 约束 9）。

## 7. 错误处理

| 场景 | 处理 | 退出码 | 用户可见 | `error_code`（v1.2 新增） |
|---|---|---|---|---|
| 交付成功 | 写三件交付物 | 0 | records / rejects 计数摘要 | — |
| 覆盖率断言失败（dropped ⊄ 已归因） | fail-closed，**不写交付物** | 1 | 缺失 id 列表 | `E_ATTR_COVERAGE` |
| 同一 id 出现在两个阶段的 reject | fail-closed | 1 | 冲突 id + 两个 stage | `E_ATTR_DUP_ID` |
| 交付集 schema 复算 < 1.0 | fail-closed（属实现缺陷） | 1 | 违规 column / id | `E_SCHEMA_RECHECK` |
| 交付集独立去污染复核命中 > 0 | fail-closed | 1 | 命中 id | `E_CONTAM_LEAK` |
| recheck 与 DJ 的 13-gram 集合交叉验证不一致（v1.2 新增） | fail-closed（两套索引口径漂移属实现缺陷） | 1 | 两侧 13-gram 集合对称差 | `E_RECHECK_NGRAM_MISMATCH` |
| 单条 evidence 超 64 KiB 且未外溢 | fail-closed | 1 | 违规 id + 字节数 | `E_EVIDENCE_OVERSIZE` |
| 去污染 canary 自检失败（索引为空 / fail-open 路径）（v1.2 新增） | fail-closed，**不写交付物** | 1 | canary 文本 + `ratio` 读数 | `E_DECONTAM_INDEX_EMPTY` |
| 依赖缺失（ray / torch / 触发自动安装） | 不静默安装，直接失败 | 2 | 缺失包名 | `E_DEP_MISSING` |
| 归因断言超时 / OOM | **无法判定** ⇒ 不写交付物 | 2 | 超时阈值 + 已归因条数 | `E_ATTR_TIMEOUT` |
| 契约 `failure_cases.index` 越界 | 映射失败即工具错误 | 2 | 越界 index + `len(ids)` | `E_CONTRACT_INDEX` |
| 用法错误（缺 `--input` / `--bench`） | argparse 报错 | 3 | usage | `E_USAGE` |
| exec 超时 / 子进程异常 | 该样本 reject（`reason=timeout` / `exec_error`），evidence 含判定参数 | 0 | reject-log 记录 | —（reject，非失败） |
| math_eq 解析失败 | 该样本 reject（`reason=parse-error`），evidence 点名 token | 0 | reject-log 记录 | —（reject，非失败） |
| MinHash 簇成员数 > 32 | 写外溢文件，`cluster` 只存代表 + `overflow_ref` | 0 | 外溢路径 | —（外溢，非失败） |

★ **`error_code` 列（v1.2 新增，回写 IMPLEMENTATION v1.1/v1.2）**：多个失败原因共用退出码 1，用户可见信息必须可区分 ⇒ 每个失败行给唯一 `error_code`，由 cli 以 `error_code=<值>` 打到 stderr 并写入 `quality-report.failure`。**退出码数值语义不变**（0 / 1 / 2 / 3）。★ 两行新增场景分别来自 DR-1（去污染 canary 自检）与 v1.2 的 n-gram 集合交叉验证（I-6 判据）。

★ exec 判定参数（v1.1 补）：wall timeout **10 s**（`subprocess.run(timeout=10)`）；每样本新建空临时目录作 cwd，跑完即删；env 只留 `PYTHONHASHSEED=0` + `PYTHONIOENCODING=utf-8`（不继承代理变量）；网络由 runner 在 exec 前把 `socket.socket` / `socket.create_connection` 换成抛错——**不是 OS 级沙箱**；**内存与 CPU 无硬限**（Windows 无 `resource`），只靠 wall timeout 兜底（`U-13`）。

## 8. 不变式

- **I-1（归因全覆盖）** 交付前必须断言 dropped ⊆ 已归因集合，否则 fail-closed 且不写交付物
- **I-2（单点归因）** 任一 id 至多出现在一个阶段的 reject 中
- **I-3（归因先于剔除）** reject 条目落盘之后才允许剔除 `__dj__*`；交付数据不得含 `__dj__*`
- **I-4（证据非空）** 每条 RejectEntry 的 `evidence` 必须非空
- **I-5（契约 100%）** 交付集复算 `schema_pass_rate == 1.0`（约束对象是 record 契约，**不含 manifest**）
- **I-6（去污染红线 + 复核独立）** 交付集独立复核命中数必须为 0，且复核实现必须同时满足四条：独立模块 `lib/recheck.py`、不 import `data_juicer` / `datasets` / `pipeline.lib.dj`、算法不同（后缀数组 vs DJ n-gram 计数）、交付前由 `assert_recheck_independence()` 静态断言。★ **v1.2 补三条（回写 IMPLEMENTATION §7）**：① **归一化口径对齐**（NFKC + lowercase + 空白折叠 + `strip()` + char tokenization + `ngram_size=13`，DR-2）；② **n-gram 集合交叉验证**——DJ 索引与 recheck 索引在 fixture 上 13-gram 集合必须相等，不等即 `E_RECHECK_NGRAM_MISMATCH`；③ **去污染索引非空**——canary 自检 `ratio > 0` 否则 fail-closed（DR-1，`E_DECONTAM_INDEX_EMPTY`）。本条判据为「不共享代码 + 集合交叉验证」，不声称两套实现逐字节等价
- **I-7（数学安全）** math_eq 不得用 `sympify` 处理模型输出，只走 AST 白名单
- **I-8（执行约束）** exec 验证器必须限时 10 s、限定独立 cwd、最小 env、socket 守卫；**不得声称内存或 CPU 硬限**。★ **v1.2 补（回写 IMPLEMENTATION §7）**：socket 守卫只在 Python 层替换 `socket.socket` / `socket.create_connection`，**不拦截**子进程再起 Python / `os.system` / C 扩展 / 直接读写 socket fd ⇒ 本条只能声称「**约定级守卫 + 已知绕过清单**」，**不得声称网络已隔离**；判据 = socket 守卫单测绿 + 绕过清单写入交付说明（绕过清单的未决项由实施档登记，本档不另开 U 项）
- **I-9（依赖确定性）** 入口带 `__main__` 守卫；显式传 `num_proc`；op 构造只走 `make_op()`
- **I-10（manifest 可复算）** `records` / `sha256` 与交付数据一致，可由交付物重算
- **I-11（未做项显式标注）** 未执行的检查在 manifest / quality-report 中必须写 `not-run` / `not-computable` / `not-computed`，**不得写 0**
- **I-12（假设带 ID）** 所有未验项必须带 `U-N`，否则 `degradation_gate` 检不出
- **I-13（证据上界）** 单条 RejectEntry 序列化 ≤ 64 KiB；超限必须外溢到 `reject-log.overflow/`
- **I-14（口径纪律）** 阶段统计只对该阶段输入负责：`duplicate_rate` 不得写成输入集重复率；输入集污染数不得从 reject-log 的 stage 计数读取

## 9. 幻觉抑制审查（Step 4 Review）

> **RULE-1 状态**：§9.1-9.4 与正文同次写入 ⇒ `[自查·并发]`；§9.5 为独立 pass（RULE-5 异构），**已执行**。
> ★ **自查纪律**（承 P-012 元教训）：每条自查发现必须标「已改」或「转 §11 待办」二选一，只写「已发现」不处置 = 未发现。

### 9.1 是否基于已验证结论

§3.1 的归因模型、§4.2 的 shims、§4.3 的 AST 白名单、§7 的 fail-closed，全部可追溯到 RESEARCH v1.1 的 E1 读数（§3.3 / §3.4）与本档 §2.4 的补测。§2.1 表中「可否作判据」为「否」的四项（安装件等价性、PII / 人工抽样 / dataset card / DVC、候选库优劣）在本设计中**均未被用作判据**，只在 §6.3 / §6.4 / §6.5 以 `not-run` / `not-computable` / `not-computed` 显式标注。✅

### 9.2 替代方案审查

四个方案均给「描述 / 优点 / 缺点 / 理由」。
⚠ 自查发现（v1.0）：方案 A 的缺点原写「丢失次要拒因信息」过虚。
★ **处置状态：已改**——v1.0 改为可数单位；**v1.1 再改**：审查指出「fixture 观测值不是代价上界」，故改为 §2.4 的实测吸收比例（精确 1/3、MinHash 2/3）并明写「真实分布未验」；选择理由只保留不依赖分布的一条。

### 9.3 职责边界审查

⚠ 自查发现：§3.4 若照抄总纲 §5.3 的全树，会一次建出 `training/` · `adapters/` · `evals/` · `releases/` · `ops/` 五个空壳，越出本批职责（且总纲 §5.3 明诫不建空壳）。
★ **处置状态：已改**——目录落点收敛为最小集，并把「不创建」写成正文断言；本档 `lib/` 与总纲 `adapters/`（LoRA 产物）区分命名。v1.1 追加：把「输入集污染总数」显式写进「不管」（`U-15`）。

### 9.4 归因扭曲自查

⚠ **本档最可能扭曲处**：把「fixture 上顺序归因成立」推成「任意数据、任意阶段顺序都成立」。
★ **处置状态：已改（v1.1 重做）**——(a) 顺序敏感性**已实测**（§2.4），不再写「由 Step 9 测试覆盖」这种把未来当现在的措辞；(b) §3.5 给出用例设计，测试本身**尚未落地**；(c) 真实数据的多拒因分布仍登记 `U-10`；(d) 归因方向按读数更正（被吸收的是污染拒因），并由 `I-14` 钉死口径。

### 9.5 独立 pass（RULE-5）

**已执行**：`python scripts/sft_review.py --target spec/data-layer/DESIGN.md --mode design --max-tokens 16000 --out docs/reviews/p014-design.review.md`
审查者 `nvidia/nemotron-3-ultra-550b-a55b:free`（与实现者 MiniMax-M3-Pro 异家族）；usage prompt 9217 / completion 5134 / reasoning 261 / cost 0；首调返回非 JSON（网关错误页）⇒ 同通道重试即通，**未换通道**。
判定见 [p014-design.adjudication](../../docs/reviews/p014-design.adjudication.md)：16 项（15 发现 + 总评）= **13 成立 / 3 部分成立 / 0 不成立**。
处置：改动清单 R1-R16 **全部在本档 v1.1 落实**（对照见 §12）；其中 R1 附带四条补测读数（§2.4），并推翻了总评的机制方向。

## 10. 对实施的输入

### 10.1 关键约束

1. 阶段顺序按总纲 §6.2（`STAGE_ORDER` 常量），契约在清洗之前（§2.3 裁决，冲突见 `U-11`）；改顺序必须重跑 I-1 / I-2 与用例 C
2. 入口必须 `if __name__ == "__main__":` 守卫，且显式传 `num_proc`（`1 <= n <= os.cpu_count()`）
3. op 构造只走 `make_op()`（强制 `install_shims()` 幂等语义 + 显式 `num_proc`）
4. 归因先于剔除 `__dj__*`（`I-3`）
5. 交付前断言 I-1 / I-2 / I-5 / I-6 / I-13，失败即 fail-closed 且**不写交付物**
6. manifest 的 `pii` 写 `status=not-run`；quality-report 的 `pii_findings` / `human_agreement` 写 `not-computable`，`input_contamination_hits` 写 `not-computed`（`I-11`）
7. fixture 必须带来源标注（本批为自造合成，含故意违规样本）
8. exec 参数按 §7 落地；**不得声称内存或 CPU 硬限**（`U-13`）
9. **不得声称 G1 通过**：CHECKLIST 中 G1 九项按 §6.5 逐项标（可判 5 / 不可判 2 / 未覆盖 2）
10. E3 锚点绑 wheel sha256，**不得声称绑 commit**（`U-2`）
11. 依赖钉死并附兼容性实测：py-data-juicer 1.6.3 · pandera 0.36.0 · datasets 5.2.0 · sympy 1.14.0 · pandas 3.1.2 · Python 3.12.10（E1：全部 import + 探针通过）；**必须 `import pandera.pandas as pa`**（顶层 import 触发 FutureWarning）
12. 候选库不得写成「劣于已选库」——只写「本批不采用（未评估）」
13. 契约阶段必须自建 `ids` 列表映射 `failure_cases.index`，并断言长度相等（§3.2）
14. `cluster` 上界 32 成员，超限外溢；单条 evidence ≤ 64 KiB（`I-13`）
15. 口径纪律（`I-14`）：不得把 reject-log 的 stage 计数当输入集污染数；`duplicate_rate` 只对去重阶段输入负责
16. 总纲锚点漂移（sha256 变化）⇒ 重审 §2.3 / §6.3 / §6.4；Step 10 须重算 sha256 对账
17. Step 9 测试必须覆盖 §3.5 用例 A-F；**测试通过只证 fixture 级**，不得声称真实分布已验
18. 归因断言超时 / OOM ⇒ 退出码 2 且不写交付物

### 10.2 风险

| 风险 | 缓解 |
|---|---|
| 归因漏记导致 reject-log 不可复核 | I-1 覆盖率断言 + fail-closed |
| 顺序不同导致 dropped 相交 | 已实测两种顺序均不相交（§2.4）；用例 C 回归；`U-12` |
| 污染拒因被去重吸收导致污染统计失真 | `I-14` 口径纪律 + `input_contamination_hits = not-computed`；`U-15` |
| 归因后误删内部列 | I-3 步序 + `assert_no_internal_columns` |
| 静默装包破坏可复现 | `make_op()` 强制 shims + 测试断言 site-packages 无新增 |
| 未做项被写成 0 | I-11 + manifest / quality-report 字段语义 |
| 把「五步跑通」误读成「数据层完成」 | §6.5 对照表 + 约束 9 |
| exec 执行不可信代码 | I-8 可判参数；**非 OS 级沙箱** ⇒ 真实数据接入前须评估（`U-13`） |
| 规模上去后归因 OOM | I-13 上界 + `--attribution-timeout` ⇒ 退出码 2（`U-7`） |
| AST 白名单漏配导致 verifier_pass_rate 虚低 | parse-error evidence 点名 token + `--only verify_math` 复跑 |

## 11. 未决项登记（四元块）

| # | 判据 | 触发条件 | 当前倾向 | 证据等级 |
|---|---|---|---|---|
| U-1 | py-data-juicer 1.6.4 能在本仓 venv 装成且探针全绿 | 下一批次开工前，或出现 DJ 相关复现性问题时 | 钉 1.6.3；1.6.4 今日 06:50Z 才发布，**未验证** | E1 |
| U-2 | 安装件与 v1.6.3 tag 源码逐文件等价 | 需要引用 DJ 源码行号作 E3 锚点时 | E3 锚点绑 wheel sha256 + 文件 sha256，**commit 绑定留缺口** | 待核 |
| U-3 | `pii_findings` 可计算，且 PII 样本被拦或脱敏留痕 | 本批收口后开新批次，或 G1 判定前 | 本批不做；manifest 写 `not-run`，使 G1 ③ 不可判 | E3（总纲 L279 / L353 / L364） |
| U-4 | G1 ⑧⑨（dataset card / DVC 指针）可判 | G1 判定前 | 范围外，§6.5 标未覆盖 | E3（总纲 L369-370） |
| U-5 | Lean 三判据（编译 + sorry-free + axiom 审计）可跑 | B/C 站可用且离线吞吐实测后（承 P-012 阻塞） | 后置 | E4 |
| U-6 | >24 成员 MinHash 簇的 `dup_pairs` 仍覆盖全部 dropped | 出现更大簇或归因设计变更时 | 3 / 5 / 11 / **24** 成员簇均全覆盖（`uncovered=[]`）；更大簇**未实测** ⇒ I-1 断言兜底 | E1（≤24 成员） |
| U-7 | 归因全量收集的规模上界可定义且越界行为可判 | 实施定稿前，或数据量超过 fixture 量级时 | 上界判据 = 单条 evidence ≤ 64 KiB（I-13）× dropped 条数；断言须在 `--attribution-timeout`（默认 300 s）内完成，超时退出码 2；**判据已定，真实规模未验** | E1（判据）/ 待核（规模） |
| U-8 | 三个 ping 通的 `192.168.10.x` 地址确为 A/B/C 站 | 需要改写 P-003 / P-007 的 blocked 判定前 | **未核实地址归属**；本批不改写旧判定 | E1（ping 读数；地址不落本仓） |
| U-9 | 无 `__main__` 守卫时 `num_proc>1` 的实际行为 | 需要在无守卫脚本里用多进程时 | 本批不依赖该情形；不得写成平台铁律 | 未实测 |
| U-10 | 真实数据上的多拒因分布与顺序归因正确性 | 接入真实数据（非自造 fixture）时 | 10 行多拒因样本已实测两种顺序均不相交；真实分布**未验** | E1（fixture 级） |
| U-11 | 总纲 §5.1 与 §6.2 的契约位置冲突是否以 §6.2 为准 | 总纲 §5.1 / §5.4 / §6.2 / §6.5 任一变更，或头部锚点 sha256 漂移 | 本档裁按 §6.2（§2.3 三条理由）；漂移即重审 | E3（总纲 L222-223 / L303-307） |
| U-12 | 设计顺序（长度 → 去重 → 污染）下 dropped 仍两两不相交 | 接入真实数据，或更换 `STAGE_ORDER` 时 | **已实测成立**（精确 + MinHash，fixture 级，§2.4）；真实数据未验 | E1（fixture 级） |
| U-13 | exec 验证器沙箱强度足以承载真实数据 | 接入真实数据（非自造 fixture）前 | 本批 fixture 自造、代码可控；socket 守卫**非 OS 级沙箱**，Windows 无 `resource` ⇒ 内存/CPU 无硬限；真实数据**未评估** | 待核 |
| U-14 | verify 内部顺序（math → exec）对双失败样本归因的影响 | Step 9 用例落地，或出现双失败样本时 | math 先（无副作用、便宜，可减少子进程数）；双失败样本归首个命中阶段，证据可复核；**未实测** | 待核 |
| U-15 | 设计顺序下污染拒因被去重吸收的代价可接受 | G1 判定前，或出现「输入集污染总数」需求时 | 实测吸收比例：精确 1/3、MinHash 2/3；本批 `input_contamination_hits = not-computed`；如需该数须加 1 次全量 `reduce=False` 统计 pass | E1（吸收比例） |

## 12. 修订历史

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-10 | v1.0 | 初版——七阶段顺序 + 顺序单点归因模型 + 18 条约束映射 + 三件交付物语义 + I-1~I-12 + 方案 A/B/C/D + `U-1`~`U-13`（含总纲 §5.1/§6.2 冲突裁决） |
| 2026-12-10 | v1.1 | RULE-5 独立 pass（16 项 = 13 成立 / 3 部分 / 0 不成立）后落实 R1-R16：① §2.4 补四条实测（顺序敏感性 / 归因分布移动 / 24 成员簇 / pandera 兼容性）并更正归因方向 ② 阶段 7 → 8（verify 拆 math / exec）③ §3.5 测试用例设计 + 数据策略 ④ §4.2 幂等与取值域、§4.3 白名单完整枚举、§4.5 `lib/recheck.py` ⑤ §6.2 簇上界与外溢、§6.3 `pii` 形态来源、§6.4 口径、§6.5 G1 九项对照表 ⑥ §7 补断言超时/OOM 与 exec 可判参数 ⑦ I-6 改可机械判 + 新增 I-13 / I-14 ⑧ 头部钉总纲锚点（commit + sha256 + bytes）⑨ `U-6`/`U-10`/`U-12`/`U-13` 更新 + 新增 `U-14`/`U-15` |
| 2026-12-11 | v1.2 | **Step 8 文档一致性 Review 回写**（机械读数见 [CHECKLIST §1.5](./CHECKLIST.md)；自查·单视角）：① §4.2 增 `strip_internal_columns`（DR-3）与 `project_text`（DR-8），并**冻结投影规则**为 `role-content-newline-v1`（不再 provisional）② §4.4 补 `--only` 复跑前剥离 `__dj__*` 语义（DR-3）③ §7 增 `error_code` 列 + 两行新场景（`E_RECHECK_NGRAM_MISMATCH` / `E_DECONTAM_INDEX_EMPTY`）④ §8 I-6 补口径对齐 / n-gram 集合交叉验证 / 索引非空三条 ⑤ §8 I-8 改为「约定级守卫 + 已知绕过清单」（绕过清单的未决项由实施档登记）|
| 2026-12-13 | v1.2 | **引用同步（正文未改，版本不变）**：头部「基于调研」由 RESEARCH v1.2 改为 v1.3 —— RESEARCH v1.3（2026-12-12 Step 10 审计回写）只更正其 §3.1 第 10 行的总纲章节号，本档基于的调研结论未变 |
