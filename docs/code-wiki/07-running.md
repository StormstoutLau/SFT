# 07 运行手册

> 所有命令均在 `D:\SFT` 下执行；PowerShell 5 不支持 `&&`，多命令请用 `;` 或分行。
> 本手册的「实测读数」来自 2026-12-03 快照，可直接作为回归基线。

## 1. 环境要求

| 项 | 实测值 | 说明 |
|---|---|---|
| OS | Windows | 路径为 `D:\SFT`；PowerShell 5 |
| Python | 3.13.5 | 运行治理脚本与 runner |
| git | 2.53.0.windows.2 | `step_enforce` / `console_gen` / runner 快照依赖 |
| pre-commit | 4.7.0 | 提交门禁 |
| 第三方 Python 包 | **无** | 全部脚本 stdlib only |

可选但本仓未使用：pytest 8.3.4、mypy 1.14.1、black 24.10.0（`IMPLEMENTATION.md` 登记为「本批未用」）。

## 2. 初始化

```powershell
# 1. 进入工作区
Set-Location D:\SFT

# 2. 安装提交钩子（一次）
pre-commit install

# 3. 确认 runner
python tools\spec_runner\spec_runner.py --version
# 期望：1.11.0
```

本仓没有 `requirements.txt` / `pyproject.toml`，不需要 `pip install`。若要运行 `sft_review.py`，需要能访问 OpenRouter，并准备 `D:\RPC\secrets\openrouter.key`。

## 3. 健康检查（一键）

```powershell
python scripts\dc_validator.py --check-all
python scripts\m7_stats.py
python scripts\repo_stats.py
python scripts\degradation_gate.py
python scripts\step_enforce.py
python scripts\spec_runner_adapter.py probe
```

### 3.1 期望输出（本快照实测）

```
DC 契约校验通过：56 文件，30 结果，0 违规
M7 统计校验通过：0 结果，0 违规
repo_stats 视图层对账通过：0 违规（P3 提示 0）
降级传播检查通过：56 文件，0 违规
step-enforce: mode=nothing pid=- sessions=- features=- source=
```

`probe` 未在本次快照中重跑；它的输出形态是 `gate[probe] verdict=pass exit=0`，并会新建一个 `sft-probe-<date>.jsonl`。

`20 结果` 里包含 `[skip]`（无 front-matter 的文件、不合规形态的 §10.1 等），不等于违规。

### 3.2 自测

```powershell
python scripts\dc_validator.py --selftest        # 39/39 PASS
python scripts\m7_stats.py --selftest            # 44/44 PASS
python scripts\repo_stats.py --selftest          # 27/27 PASS
python scripts\degradation_gate.py --selftest    # 7 个用例
python tools\spec_runner\spec_runner.py selftest # 79/83（见 §8 与 05 §9）
```

## 4. 五道门禁

### 4.1 `dc_validator.py`

```powershell
# 全仓
python scripts\dc_validator.py --check-all

# 单项
python scripts\dc_validator.py --check-frontmatter
python scripts\dc_validator.py --check-namespace
python scripts\dc_validator.py --check-counting
python scripts\dc_validator.py --check-links
python scripts\dc_validator.py --check-version-ref

# 指定文件（pre-commit 语义）
python scripts\dc_validator.py docs\PROGRESS.md spec\distributed-sft\DESIGN.md
```

| 退出码 | 含义 |
|---|---|
| 0 | 全部通过 |
| 1 | 发现契约违规 |
| 2 | 工具自身错误 |

### 4.2 `m7_stats.py`

```powershell
# 只读校验
python scripts\m7_stats.py

# 校验先行，重写 §5 hits 块
python scripts\m7_stats.py --write

# hits 缺失时 bootstrap（需要历史基线）
python scripts\m7_stats.py --write --seed-pre-ledger 6
```

⚠ **禁止手改 hits 统计**。账本失衡时 `--write` 会拒绝写入并 exit 1。

### 4.3 `repo_stats.py`

```powershell
python scripts\repo_stats.py
python scripts\repo_stats.py --selftest
```

只读，没有 `--write`。修改 `CODE_WIKI.md` 的 §10 stats 块、新增 `spec/<feature>/`、增删 `scripts/*.py`、改 hook 数、改 P 行数后，都要重跑。

### 4.4 `degradation_gate.py`

```powershell
python scripts\degradation_gate.py
python scripts\degradation_gate.py spec\distributed-sft\RESEARCH.md
python scripts\degradation_gate.py --selftest
```

### 4.5 `step_enforce.py`

```powershell
# 本地（pre-commit 语义；自动求交 git 变更集）
python scripts\step_enforce.py

# CI：给出旧 ref 与分支
python scripts\step_enforce.py --base origin\main --branch p012-design

# 生成 digest 块（P≥137 的 finalize 用）
python scripts\step_enforce.py --doc-digest distributed-sft

# 检测 evil merge
python scripts\step_enforce.py --check-merge <commit>
```

| 退出码 | 含义 |
|---|---|
| 0 | 通过（或 `mode=nothing`） |
| 1 | 批次声明缺失、feature 未覆盖、session 不完整、digest 不匹配 |
| 2 | git 或映射错误（fail-closed） |

## 5. Spec_Runner 与 Adapter

### 5.1 Adapter（推荐入口）

```powershell
# 列出 GATES
python scripts\spec_runner_adapter.py gates

# 接入自检（echo 探针）
python scripts\spec_runner_adapter.py probe

# 跑单个门禁并入流
python scripts\spec_runner_adapter.py gate dc-validator
python scripts\spec_runner_adapter.py gate m7-stats

# 指定 session
python scripts\spec_runner_adapter.py gate repo-stats --session sft-p012-check-20261203

# 预览命令不执行
python scripts\spec_runner_adapter.py dry-run gate step-enforce

# 透传 run
python scripts\spec_runner_adapter.py run --task review --session sft-review-20261203 `
    --require-gate dc-validator --prompt-file task.md

# 派生/重放
python scripts\spec_runner_adapter.py status --session sft-p012-pipeline-design-20261112
python scripts\spec_runner_adapter.py replay --session sft-p012-pipeline-design-20261112
```

### 5.2 直接调用 Runner

```powershell
python tools\spec_runner\spec_runner.py gate --name unit --cmd "python -m pytest" --session sft-unit-20261203 --cwd D:\SFT
python tools\spec_runner\spec_runner.py status --session sft-p001-bootstrap-20261112
python tools\spec_runner\spec_runner.py replay --session sft-p001-bootstrap-20261112
python tools\spec_runner\spec_runner.py step-gate --session sft-p001-bootstrap-20261112 --expect research design implement verify finalize
python tools\spec_runner\spec_runner.py verify-anchor --session sft-p001-bootstrap-20261112 --detail
python tools\spec_runner\spec_runner.py anchor-audit
python tools\spec_runner\spec_runner.py backflow-audit
python tools\spec_runner\spec_runner.py selftest
```

⚠ `spec_runner.py step-enforce --pid P-012` 使用内置 `specwf-` 前缀，本仓会匹配不到；批次级强制请用 `scripts\step_enforce.py`。

### 5.3 写决策链

准备 `decisions.json`：

```json
[
  {
    "step_id": "research",
    "step_seq": 1,
    "category": "调研取证",
    "scenario": "三站离线，无法做训练实测",
    "reasoning": "以 D:\\RPC 留档与 arXiv T1 源替代",
    "outcome": "L0 方案进入候选",
    "evidence": [
      {"grade": "E3", "anchor": "spec/distributed-sft/RESEARCH.md §3.1"},
      {"grade": "E1", "anchor": "tools/spec_runner/sessions/sft-p002-research-20261112.jsonl#L3"}
    ]
  }
]
```

写入：

```powershell
python scripts\sft_decision.py --session sft-p002-research-20261112 --file decisions.json
python scripts\sft_decision.py --session ... --file decisions.json --dry-run
```

然后校验：

```powershell
python tools\spec_runner\spec_runner.py step-gate --session sft-p002-research-20261112 --expect research design implement verify finalize
python tools\spec_runner\spec_runner.py verify-anchor --session sft-p002-research-20261112
```

### 5.4 事件流位置

```powershell
Get-ChildItem tools\spec_runner\sessions
# sft-p001-bootstrap-20261112.jsonl
# sft-p002-research-20261112.jsonl
# ...
```

本快照共 16 个文件，前缀均为 `sft-`。

## 6. 异构审查（RULE-5）

```powershell
# 调研文档
python scripts\sft_review.py --target spec\distributed-sft\RESEARCH.md `
    --out docs\reviews\p0xx-research.review.md

# 设计文档
python scripts\sft_review.py --target spec\distributed-sft\DESIGN.md --mode design `
    --out docs\reviews\p0xx-design.review.md

# 审查 + 细化方案
python scripts\sft_review.py --target spec\domain-sft-pipeline\RESEARCH.md --mode consult `
    --context spec\distributed-sft\DESIGN.md `
    --out docs\reviews\p0xx-pipeline.review.md
```

前置条件：

- `D:\RPC\secrets\openrouter.key` 存在且首行是有效 key；
- 网络可达 `https://openrouter.ai/api/v1`；
- 默认模型 `nvidia/nemotron-3-ultra-550b-a55b:free`（可用 `--model` 或 `OR_MODEL` 覆盖）。

审查完成后，必须另写 `adjudication.md` 做逐条判定——**不能把 review 原文当判定**。

## 7. 控制台生成

```powershell
# 预览
python scripts\console_gen.py --stdout

# 写 docs\CONSOLE.md
python scripts\console_gen.py

# 只读核对（过期 exit 1）
python scripts\console_gen.py --check

# 生成并 git add
python scripts\console_gen.py --stage
```

⚠ 当前 `console_gen.py` 只识别 `specwf-p*.jsonl`，本仓 `sft-p*.jsonl` 不会进入决策链视图；生成的控制台在「决策链状态机」「行动队列」等区块会缺少本仓数据。这是已知缺口，不是命令失败。

## 8. 故障排查

| 现象 | 根因 | 处置 |
|---|---|---|
| `step_enforce: git error: invalid object name 'HEAD'` | 空仓尚无首次提交 | 首次提交 `git commit --no-verify`；之后正常（历史缺口，现已不复现） |
| `step_enforce` 报「P 行无 session」 | 本仓前缀是 `sft-`，旧脚本硬编码 `specwf-` | 用本仓 `scripts/step_enforce.py`（已修为 `sft-`） |
| `verify-anchor` 对中文文件名判 hard | 锚点正则只接受 ASCII 路径 | 改用 ASCII 文件名，或改指同裁决的 ASCII 落点 |
| `verify-anchor` 对 `§决策` 判 hard | 章节号只接受数字或字母+数字（`§3.5`/`§B4`） | 用数字章节号，或改指有编号的章节 |
| `runner selftest` 79/83 | 4 项 fixture 指向本仓不存在的上游文档 | 属夹具可移植性问题；不影响本仓命令 |
| `console_gen --check` 报过期 | `docs/CONSOLE.md` 不存在或源已变 | 跑 `python scripts\console_gen.py` 生成 |
| `repo_stats` 报 `declared.X 声明 N ≠ 机械重数 M` | 改了文件但没改 `CODE_WIKI.md` §10 | 按提示改 `declared`，或删/加文件后同步 |
| `dc_validator` 报「档 1 相对链接不可解析」 | Markdown 链接目标不存在 | 修链接；示例/占位放进代码围栏或 `spec/templates/` |
| `dc_validator` 报「DC4 重复 id」 | 两份文档 front-matter id 相同 | 改 id；id 全仓唯一 |
| `m7_stats --write` 拒绝写入 | 账本表算术/跨表失衡 | 先修 §1/§2 的表，再 `--write` |
| `degradation_gate` 报「结论区引用 X 无降级标记」 | 结论区裸写了已标未验的 ID | 在结论行补 `[依赖假设 A-N]`，或改成反引号指针引用 |
| `sft_review.py` HTTP 401 | OpenRouter key 无效/缺失 | 检查 `D:\RPC\secrets\openrouter.key` |
| `sft_review.py` 返回非 JSON | 网关错误页 | 同通道重试一次；仍失败则换模型/通道 |
| PowerShell 报 `&&` 语法错误 | PowerShell 5 不支持 `&&` | 用 `;` 或分行 |
| Python 找不到模块 | 不在仓根执行 | `Set-Location D:\SFT` 后再跑 |

## 9. 新增一个批次的完整清单

```powershell
# 1. 登记 P 行（手工编辑 docs\PROGRESS.md）
#    | P-013 | 事项 | 依据（链到 spec\<feature>\） | pending | P? | 验收标准 |

# 2. 建 session（任选一种）
python scripts\spec_runner_adapter.py gate probe --session sft-p013-topic-20261203
# 或
python scripts\sft_decision.py --session sft-p013-topic-20261203 --file decisions.json

# 3. 写四文档
#    spec\<feature>\RESEARCH.md
#    spec\<feature>\DESIGN.md
#    spec\<feature>\IMPLEMENTATION.md
#    spec\<feature>\CHECKLIST.md
#    每份带七字段 front-matter

# 4. RULE-5 审查（建议 Step 2/4/6/8）
python scripts\sft_review.py --target spec\<feature>\RESEARCH.md --mode research `
    --out docs\reviews\p013-research.review.md

# 5. 写 adjudication，按成立项修订

# 6. 决策链
python scripts\sft_decision.py --session sft-p013-topic-20261203 --file decisions.json
python tools\spec_runner\spec_runner.py step-gate --session sft-p013-topic-20261203 `
    --expect research design implement verify finalize
python tools\spec_runner\spec_runner.py verify-anchor --session sft-p013-topic-20261203

# 7. 台账收口
#    PROGRESS 状态改 done
#    M7 追加样本 -> python scripts\m7_stats.py --write
#    discoveries 登记（如有）

# 8. 门禁
python scripts\dc_validator.py --check-all
python scripts\m7_stats.py
python scripts\repo_stats.py
python scripts\degradation_gate.py
python scripts\step_enforce.py

# 9. 提交（pre-commit 会再跑一遍）
git add -A
git commit -m "feat(P-013): ..."
```

## 10. 变更 → 验证矩阵

| 你改了什么 | 必跑 |
|---|---|
| 任意 `.md` | `dc_validator --check-all` |
| `docs/PROGRESS.md` | `dc_validator` + `repo_stats` + `step_enforce` + `console_gen --check` |
| `docs/M7_EVIDENCE_LOG.md` | `m7_stats` + `repo_stats` |
| `docs/discoveries/README.md` | `dc_validator` + `repo_stats` |
| `CODE_WIKI.md` | `repo_stats` + `dc_validator` |
| `spec/<feature>/` 四文档 | `dc_validator` + `degradation_gate` + `step_enforce` |
| `scripts/*.py` | `repo_stats`（脚本数）+ 对应 `--selftest` + `dc_validator`（如果脚本内含 Markdown 链接不适用，但仍跑全量） |
| `.pre-commit-config.yaml` | `repo_stats`（hook 数）+ 全部门禁 |
| `tools/spec_runner/sessions/*.jsonl` | `step_enforce` + `replay` |

## 11. 提交前检查

1. `git status` 确认没有意外文件（尤其 `local/` 不应被加入）；
2. 五道门禁全绿；
3. M7 / PROGRESS / discoveries 三本台账同步；
4. 新增文档的链接可解析；
5. 没有手改 hits 统计；
6. 如果改了 `CODE_WIKI.md` §10，`repo_stats` 通过。
