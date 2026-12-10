# 05 Spec_Runner 详解

> 文件：[tools/spec_runner/spec_runner.py](../../tools/spec_runner/spec_runner.py)（v1.11.0，1425 行）
> 说明：[tools/spec_runner/README.md](../../tools/spec_runner/README.md)

## 1. 定位

Spec_Runner 是一个**薄壳流程执行器**，只做三件事：

1. **门禁物理化**：`gate` 执行外部命令，verdict 是 exit code 的机械映射，不做 LLM 判断；
2. **跨会话状态持久化**：append-only JSONL 事件流，状态 = 事件流的派生视图；
3. **取证副产物化**：事件流本身就是 E1 级证据，`replay` 即复现。

它不内置 Spec_Workflow 的规则，也不依赖其路径；与上游是「双向零依赖」。

## 2. 事件模型

### 2.1 文件位置

```
tools/spec_runner/sessions/<session_id>.jsonl
```

- 默认由 `sessions_dir()` 从 `__file__` 派生；
- 可用 `SR_SESSIONS_DIR` 注入（本仓 adapter 就是这样把事件流固定在本仓的）；
- 文件名即 session id，必须匹配 `^[a-z0-9-]{1,64}$`。

### 2.2 行 schema（十字段）

| 字段 | 类型 | 说明 |
|---|---|---|
| `ts` | string | 本地时区 ISO，秒级 |
| `seq` | int | 流内从 1 单调递增 |
| `session` | string | session id |
| `source` | enum | `system` / `user` / `assistant` / `tool` / `gate` |
| `model` | string / null | LLM 事件必填 |
| `provider` | string / null | LLM 事件必填 |
| `event` | enum | 见下表 |
| `input` | object / null | 事件输入 |
| `output` | object / null | 事件输出 |
| `gate` | object / null | gate 事件专用载荷 |

### 2.3 事件类型

| event | 典型 source | 说明 |
|---|---|---|
| `session_start` | system | 新 session 首次 run 时写入 |
| `prompt` | user | 用户提示词 |
| `llm_request` | assistant | 装配后的实际请求（messages + params） |
| `llm_response` | assistant | 端点原始响应 |
| `tool` | tool | 工具调用（含 `endpoint_unreachable`） |
| `gate` | gate | 门禁执行结果 |
| `decision` | assistant | 决策记录（八字段 + metadata） |
| `endpoint_unreachable` | tool | 端点预检失败 |
| `session_end` | system | run 结束 |

### 2.4 写入端把守

`EventWriter.append()` 是**常规追加**的唯一写路径：

- 校验 session id / source / event；
- `llm_request` / `llm_response` 必须带非空 `model` 和 `provider`；
- `gate` 事件必须带 gate 载荷；
- `seq = 末行 seq + 1`；
- 文件以 `mode="a"` 打开，单行写 + flush；没有 rewrite 代码路径。

例外：`fork` 会把源流前 N 行直接复制到**新文件**，不经过 `append()`；它仍然是 append-only（新流从 1 开始），不改写源流。

坏行读取会抛 `SessionParseError`，消息格式为 `<路径>:<行号>: <msg>`（DR-19 方向 B）。

## 3. 命令面

### 3.1 `gate` —— 门禁执行器

```powershell
python tools\spec_runner\spec_runner.py gate `
    --name dc-validator `
    --cmd "python scripts/dc_validator.py --check-all" `
    --session sft-gate-20261203 `
    --cwd D:\SFT
```

行为：

1. `subprocess.run(cmd, shell=True, capture_output=True, cwd=...)`；
2. 取 stdout 末 2000 字符；
3. `verdict = "pass" if returncode == 0 else "fail"`；
4. 写 gate 事件；
5. **透传 returncode**（因此可嵌套进 pre-commit/CI）。

### 3.2 `run` —— LLM 运行

```powershell
python tools\spec_runner\spec_runner.py run `
    --task review --session sft-review-20261203 --resume `
    --require-gate dc-validator `
    --prompt-file task.md `
    --endpoint http://127.0.0.1:1234 --model qwen --provider lm-studio
```

流程：

```
校验 sid
  → 若 session 已存在且无 --resume → exit 2
  → 对每个 --require-gate：流中必须有该 gate 的 pass 事件，否则 exit 3
  → make_adapter（缺 endpoint/model/provider → exit 2）
  → 新 session 写 session_start
  → endpoint_ready() 预检（不可达 → 写 endpoint_unreachable，exit 1）
  → 读 --prompt 或 --prompt-file
  → 写 prompt
  → 写 llm_request（messages + params，带 model/provider）
  → adapter.chat()
  → 写 llm_response
  → 写 session_end
  → 打印响应文本
```

### 3.3 `status` —— 派生状态

```powershell
python tools\spec_runner\spec_runner.py status --session sft-p001-bootstrap-20261112
```

输出：`seq_max`、`last_event`、每个 gate 的 `verdict/seq/exit`。无 session 参数时扫描全部。

### 3.4 `replay` —— 重放校验

```powershell
python tools\spec_runner\spec_runner.py replay --session <sid>
```

校验：

- `seq` 从 1 开始且逐行 +1；
- 每行 `session` 与目标一致；
- 每个 `llm_request` 的 `input.messages` 非空。

### 3.5 `fork` —— 从事件 i 复制新流

```powershell
# 纯 fork
python tools\spec_runner\spec_runner.py fork --session A --seq 42 --new B

# fork + 返工图登记（三件 all-or-none）
python tools\spec_runner\spec_runner.py fork --session A --seq 42 --new B `
    --reason "上游结论被推翻" --trigger-kind upstream-overturned `
    --provenance manual:REVIEW-2026-12-03
```

规则：

- 目标 session 不得已存在；
- 复制 `seq <= N` 的行；`seq_from` 登记为**实际复制行数**；
- 注册三件必须同时给或同时不给；
- 校验先于任何写入；注册失败则 fork 不执行（无半成品）；
- `trigger_kind` 必须 ∈ 返工图的 `trigger_kinds`；`provenance` 必须是 `<前缀>:<载荷>` 且前缀 ∈ `provenance_prefixes`；
- 写入用临时文件 + `os.replace` 原子替换。

### 3.6 `step-gate` —— 决策链校验

```powershell
# 期望完整五步链
python tools\spec_runner\spec_runner.py step-gate --session <sid> `
    --expect research design implement verify finalize

# 只校验已登记链内部一致性
python tools\spec_runner\spec_runner.py step-gate --session <sid> --legacy
```

**必须显式声明二选一**（P-132）：既无 `--expect` 也无 `--legacy` → exit 2；两者同时给 → exit 2。

判定：

| 类别 | 规则 | 结果 |
|---|---|---|
| 硬性-1 | 八字段 + `metadata.step_id/step_seq` + evidence 非空 | exit 1 |
| 硬性-2 | `step_id` 在序表；`step_seq` = 序表位 | exit 1 |
| 硬性-2 | 同位重复（`sseq == prev`） | exit 1 |
| 受控回边 | `sseq < prev`（回退到上游步位） | 受理并打印 `[REWORK]` |
| 硬性-3 | P≥92 的 finalize 缺/非法 `upstream_impact`；非 none 未登记返工图 | exit 1 |
| 软性-4 | evidence 锚点形态不可解析 | exit 2 |
| 链一致性 | `--expect` 时已登记链 ≠ 期望 | exit 1 |

### 3.7 `step-enforce` —— 按 P 编号强制

```powershell
python tools\spec_runner\spec_runner.py step-enforce --pid P-024
```

- 在本仓 glob `specwf-p024-*.jsonl`（注意：runner 内置前缀是 `specwf-`，本仓的 `scripts/step_enforce.py` 已改用 `sft-`）；
- 取文件名排序末位（最新）；
- 以 `--legacy` 跑 `step-gate`。

**本仓使用提醒**：直接跑 runner 的 `step-enforce` 会匹配不到 `sft-` session；批次级强制应使用 `scripts/step_enforce.py`。

### 3.8 `verify-anchor` —— 锚点真实性

```powershell
python tools\spec_runner\spec_runner.py verify-anchor --session <sid>
python tools\spec_runner\spec_runner.py verify-anchor --session <sid> --detail
```

对每个 decision 的 `metadata.evidence[].anchor`：

| 形态 | 判定 |
|---|---|
| `path.md §3.5` | 文件存在；某标题首 token（去尾点）= `3.5` → 真实 |
| `path.py#L120` | 文件存在；120 ≤ 总行数 → 真实 |
| `https://...` | soft（本地不可核） |
| 其他 | unresolved → hard |

退出码：`0` 全真实 / `1` 有 hard / `2` 有 soft。

⚠ **非 ASCII 文件名不受理**：路径字符类是 `[A-Za-z0-9_./-]+`；中文文件名的锚点会判 hard。本仓的规避策略是 ADR 文件名一律 ASCII。

### 3.9 `anchor-audit` —— 形态集合对账

```powershell
python tools\spec_runner\spec_runner.py anchor-audit
```

- J1 = `ANCHOR_RE`（step-gate 的软性面）；
- J2 = `_resolve_anchor` 可解析的 section/line 形态；
- 不变量 **J2 ⊆ J1**；差集非空 = 缺陷 → exit 1；
- 实现上无 session 时扫描 0 个并返回 0（模块 docstring 声称 exit 2，但代码未做该分支——以代码为准）。

### 3.10 `backflow-audit` —— 回写待处理

```powershell
python tools\spec_runner\spec_runner.py backflow-audit
```

三个机械信号：

| 信号 | 条件 |
|---|---|
| 待重入 | 决策链含受控回边，且 session 未登记返工图 |
| 待回写 | decision 的 `metadata.trigger` ∈ `trigger_kinds`，但 session 未登记 |
| 非法枚举 | `metadata.trigger` ∉ `trigger_kinds` |

退出码：`0` 无待处理 / `1` 检出 / `2` 无 session 或登记表不可用（降级，不当作通过）。

### 3.11 `selftest`

```powershell
python tools\spec_runner\spec_runner.py selftest
```

内置 83 项，使用 stdlib mock server，不访问网络。

## 4. 决策记录契约

decision 事件的 `input` 采用 FWK-DECISION-RECORD 八字段：

| 字段 | 说明 |
|---|---|
| `category` | 决策类别 |
| `scenario` | 场景 |
| `reasoning` | 推理 |
| `outcome` | 结论 |
| `confidence` | 置信度（默认 0.9） |
| `entities` | 关联实体（默认空） |
| `decision_maker` | 决策者（默认空） |
| `metadata` | 扩展：`step_id` / `step_seq` / `evidence` |

`metadata.evidence` 是数组，每项至少：

```json
{"grade": "E1", "anchor": "spec/x/RESEARCH.md §3"}
```

**五步序表**：`research → design → implement → verify → finalize`（`step_seq` 1-5）。

## 5. 返工图（`docs/rework-graph.json`）

runner 读取的真值源字段：

| 字段 | 用途 |
|---|---|
| `trigger_kinds` | 触发种类封闭集 |
| `provenance_prefixes` | provenance 前缀封闭集 |
| `forks` | 已登记返工边（`new`/`origin`/`seq_from`/`trigger_kind`/`reason`/`provenance`/`date`） |
| `non_rework` | 明确非返工的 session 名单 |

当前本仓**没有**这个文件，因此：

- `fork` 的注册三件不可用（会 exit 2）；
- `backflow-audit` 会降级 exit 2；
- `step-gate` 的 finalize impact 检查在返工图不可用时把非 none 耦合降为软性。

这是「未接」状态，不应被解读为「无返工」。

## 6. 环境变量

| 变量 | 作用域 | 作用 |
|---|---|---|
| `SR_SESSIONS_DIR` | runner / adapter | 会话目录 |
| `SR_GIT_AUTOCOMMIT` | runner | `=1` 时 gate/run 后自动提交本次 `<sid>.jsonl`（`--no-verify`） |
| `SR_REWORK_REGISTRY` | runner | 返工图路径 |
| `SR_ENDPOINT` / `SR_MODEL` / `SR_PROVIDER` | runner / adapter | LLM 端点参数 |
| `OR_KEY_FILE` / `OR_BASE` / `OR_MODEL` | `sft_review.py` | OpenRouter 审查参数 |

## 7. 退出码总表

| 命令 | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| `gate` | 命令 exit 0 | 命令 exit 非 0（透传） | — | — |
| `run` | 成功 | 端点不可达 | 参数/会话错误 | 前置 gate 未过 |
| `status` | 正常 | — | — | — |
| `replay` | 通过 | 校验失败 | — | — |
| `fork` | 成功 | — | 参数/注册/目标已存在 | — |
| `step-gate` | 通过 | 硬性违规 | 软性存疑 / 声明缺失 | — |
| `verify-anchor` | 全真实 | 硬性违规 | 软性存疑 | — |
| `anchor-audit` | 不变量成立 | 不变量违反 | — | — |
| `backflow-audit` | 无待处理 | 检出待处理/非法枚举 | 登记表不可用/无 session | — |
| `selftest` | 全过 | 有失败 | — | — |

## 8. 本仓集成点

| 集成 | 文件 | 作用 |
|---|---|---|
| 事件流注入 | `scripts/spec_runner_adapter.py` | `SR_SESSIONS_DIR` 指向本仓 sessions |
| 门禁表 | 同上 | 6 个 gate 名称 → 命令 |
| 决策写入 | `scripts/sft_decision.py` | 复用 `EventWriter` 补 CLI 缺口 |
| 批次强制 | `scripts/step_enforce.py` | 用本仓 `sft-` 前缀定位 session，调 `step-gate` |
| 控制台 | `scripts/console_gen.py` | **未适配 `sft-` 前缀**（已知缺口） |

## 9. 当前实测状态

| 项 | 读数 | 说明 |
|---|---|---|
| `--version` | `1.11.0` | E1 |
| `selftest` | **79/83 passed** | 4 项失败均为夹具依赖上游文档 |
| 失败项 | F30 / F35 / F36 / F46 | 分别指向 `spec/step-gate/DESIGN.md`、`spec/independent-verify/RESEARCH.md`、`adr/ADR-0006-...md`，本仓不存在 |
| 本仓 sessions | 16 个 `.jsonl` | 前缀 `sft-`，含 probe/门禁/批次 |

**如何理解这 4 个失败**：selftest 的 fixture 把锚点写成上游仓的真实文档路径；本仓是独立工作区，未复制那些文档，所以 `_check_anchor` 判「文件不存在」。这是**夹具可移植性问题**，不是 `_check_anchor` 的判据错误。若要本仓自测全绿，需要把 fixture 改成仓内存在的路径（属于上游件改动，须登记差异）。

## 10. 设计约束与已知边界

| 约束 | 含义 |
|---|---|
| stdlib only | 无第三方依赖，无供应链面 |
| append-only | 无 rewrite 路径；fork 也是复制到新流 |
| 同 session 复用需 `--resume` | RULE-1 时序独立的物理化 |
| 端点运行时注入 | 不硬编码 endpoint/model/provider |
| 非 ASCII 锚点不受理 | 中文文件名无法机检 |
| `specwf-` 前缀 | runner 内置的批次前缀与本仓 `sft-` 不同；批次级强制用 `scripts/step_enforce.py` |
| 返工图可选 | 缺失时相关命令降级 exit 2，不静默通过 |
