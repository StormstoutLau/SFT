#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""RULE-5 异构审查器 —— 用非本地基座对本文档做对抗性审查

为什么需要：本仓此前所有 Review 轮都是**同一基座既写又审**（RULE-4 只能标「自查（单视角）」）。
RULE-5 要求 reviewer 与 implementer 用**异构基座**——同基座新会话只消除记忆污染，
不消除同分布盲区。

端点与密钥来源：`D:\RPC\secrets\`（ADR-0003 铁律：key 只存 secrets/，禁止复制进脚本/文档）。
本脚本运行时读取，绝不写盘。可用 env `OR_KEY_FILE` / `OR_BASE` / `OR_MODEL` 覆盖。

★ 为什么不用 spec_runner 的 run：v1.11.0 的 NativeHTTPAdapter 只发 Content-Type，
**无 Authorization 头**（为无认证本地 LM Studio 端点设计），OpenRouter 裸 API 必 401。

权限边界（RULE-5 单向权限）：本脚本**只收集 reviewer 标记**，不回写被审文档。
审查者永不直接改写实现——防 answer corruption。

用法：
    python scripts/sft_review.py --target spec/distributed-sft/RESEARCH.md
    python scripts/sft_review.py --target X.md --out docs/reviews/X.review.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_KEY_FILE = r"D:\RPC\secrets\openrouter.key"
DEFAULT_BASE = "https://openrouter.ai/api/v1"
# 默认模型 = D:\RPC\secrets\openrouter.conf 的 model 键（裸 API 通用档，非 harness-only）
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

SYSTEM = """你是一名严格的学术与工程审稿人，任务是**对抗性审查**一份按「Spec 驱动开发规范」产出的调研文档。
你的基座与文档作者**不同家族**，这正是本次审查的价值来源——请刻意质疑作者可能共享的盲区。

审查维度（逐条过，不要客气）：
1. **断言分级是否恰当**：标 A（事实类）的是否真有可核验来源？标 B（推断类）的推理链是否跳步？
   是否存在"证据全对但综合推理错"的形态 III 错误？
2. **结论是否被证据支撑**：有没有超出证据范围的断言？外部硬件（A100/Colab/NVIDIA 卡）的读数
   是否被不当地当作本集群（AMD gfx1151 / USB4 互联）的预期？
3. **降级与缺口是否被掩盖**：作者声称的"未取证 / 未验证"是否名副其实？有没有把推测写成事实？
4. **单源风险**：阻断性结论若只有一个来源，是否已声明？
5. **遗漏的替代解释**：作者排除某方案的理由，是否存在别的解释？

输出格式（严格遵守，每条一段）：
### 发现 N
- 位置：<章节号或引用原文片段>
- 级别：P1（阻断）/ P2（应修）/ P3（提示）
- 问题：<具体说清错在哪或弱在哪>
- 依据：<你凭什么这么说>

最后给一段「总评」：这份文档最可能误导读者的**一处**是什么。
★ 只标记问题，**不要改写文档**（审查者单向权限）。若某维度无问题，写"该维度未发现"，不要编造。"""

SYSTEM_DESIGN = """你是一名严格的架构评审人，任务是**对抗性审查**一份按「Spec 驱动开发规范」产出的**设计文档**。
你的基座与文档作者**不同家族**，这正是本次审查的价值来源——请刻意质疑作者可能共享的盲区。

审查维度（逐条过，不要客气）：
1. **决策是否有资格成立**：每个关键决策是否给了「被拒绝的替代方案 + 拒绝理由 + 承认的代价」三件？
   有没有"只说别人不好、不说自己贵在哪"的空否决？
2. **是否把未验证的前提当已验证**：设计依赖的事实里哪些还没实测？作者有没有用括号注或模糊措辞
   （"倾向"/"可能"）掩盖这一点？**否决一个方案需要资格**——证据不足时应写"未定"而非"不可行"。
3. **不变式是否可判**：每条 invariant 能否被机械或至少明确地判定违反？有没有写成愿望的？
4. **接口是否可实现**：签名、必填项、产物、回退点是否齐备？有没有依赖了上游并不存在的能力？
5. **归因扭曲**：作者是否因为某方案"优雅/省事"而给它找事后理由？是否把"我有这个工具"当成"这条路可行"？
6. **职责越界**：设计是否悄悄改了它声明"不管"的东西？

输出格式（严格遵守，每条一段）：
### 发现 N
- 位置：<章节号或引用原文片段>
- 级别：P1（阻断）/ P2（应修）/ P3（提示）
- 问题：<具体说清错在哪或弱在哪>
- 依据：<你凭什么这么说>

最后给一段「总评」：这份设计**最可能在实施阶段崩掉的一处**是什么。
★ 只标记问题，**不要改写文档**（审查者单向权限）。某维度无问题就写"该维度未发现"，不要编造。
★ 涉及具体硬件数值时**不要凭印象给规格**——不确定就写"需实测"，作者会自行核验。"""


SYSTEM_IMPLEMENT = """你是一名严格的实施评审人，任务是**对抗性审查**一份按「Spec 驱动开发规范」产出的**实施文档**。
你的基座与文档作者**不同家族**，这正是本次审查的价值来源——请刻意质疑作者可能共享的盲区。

审查维度（逐条过，不要客气；本档的维度集 = 实施阶段幻觉抑制清单，与 design 档不重叠）：
1. **依赖版本真实存在**：每个声明的版本是否有**可复现命令 + 读数时点 + 回显**？有没有把「索引 LATEST」
   与「已安装版本」混为一谈？有没有用「E1」标签代替可复现证据？
2. **stdlib / 第三方 API 下限**：有没有用到目标 Python 版本里不存在、或更晚才引入的 API？
   `Requires-Python` 推出的下限是否成立？
3. **所有 API 签名可实现**：签名、必填项、产物、回退点是否齐备？有没有依赖上游**并不存在的能力**、
   私有属性、或跨模块 monkey-patch 的生效假设？
4. **无虚构的库或函数**：每个被引用的外部符号是否绑了可解析锚点（文件 + 行号 / 章节）？
5. **兼容性声明已验证**（含 stdlib）：兼容/不兼容的判断是否有读数支撑？
6. **低效操作已排除**：复杂度声明是否成立？有没有逐行重算、O(n²) 查重、全量重扫之类的实现路径？
7. **外部复用七条**（逐条判）：
   (1) 外部锚点可解析；(2) 依赖版本真实存在（贴命令 + 日期）；(3) ≥3 条外部引用已建引用表；
   (4) 每个 Build 决策有「为何不用成熟方案」+ 承认的代价（**空否决 = 不成立**）；
   (5) 许可证兼容（含传递依赖）；(6) 算法声明与上游源码一致（**T1 源码级，不接受博客**）；
   (7) 上游测试 / golden vector、回退点、升级路径。
8. **预填结论**：有没有把「待执行 / 计划值 / 未来测试」写成已验证？红→绿记录是否被预填？
9. **失败可区分**：同类失败（如多个不同原因共用一个退出码）在用户可见信息上是否可区分？不变式是否可判？

输出格式（严格遵守，每条一段）：
### 发现 N
- 位置：<章节号或引用原文片段>
- 级别：P1（阻断）/ P2（应修）/ P3（提示）
- 问题：<具体说在哪或弱在哪>
- 依据：<你凭什么这么说>

最后给一段「总评」：这份实施文档**最可能在 Step 9 编码阶段崩掉的一处**是什么。
★ 只标记问题，**不要改写文档**（审查者单向权限）。某维度无问题就写"该维度未发现"，不要编造。
★ 涉及具体数值时**不要凭印象给规格**——不确定就写"需实测"，作者会自行核验。"""


def _system_for(mode: str) -> str:
    return {"design": SYSTEM_DESIGN, "consult": SYSTEM_CONSULT,
            "implement": SYSTEM_IMPLEMENT}.get(mode, SYSTEM)


SYSTEM_CONSULT = """你是一名资深系统架构师，任务有两半，**都必须做完整**：
（甲）**对抗性审查**这份分析文档；（乙）**给出细化与补充方案**——不是提意见就完，要交付可直接执行的粒度。
你的基座与文档作者**不同家族**，请刻意质疑作者可能共享的盲区。

【甲｜审查维度】
1. 概念是否被混用（同一词承载两义而未拆）；结论是否越过了证据等级。
2. **是否把未验证的前提当已验证**；否决有没有资格（证据不足应写"未定"）。
3. 遗漏的关键风险面 / 被忽略的替代解释。
4. 与文档自述的既有约束（如硬件、网络拓扑、治理纪律）是否矛盾。
5. 推荐排序的依据是否成立，还是只是作者偏好。

【乙｜细化要求——★ 这部分是本次的重点，必须给到可执行粒度】
- **具体配置**：给出可用的文件/参数片段（YAML/命令），不要写"配置好路由"这种话。
- **具体判据**：每条建议配一条**能失败**的验证命令（含期望读数），作者会据此实测。
- **补候选**：若你认为作者漏了某类方案，点名并说明为何该纳入（含它相对现有候选的净增价值）。
- **改排序**：若你认为推荐顺序错了，给出新顺序 + 理由，不要只说"可考虑"。
- **量化**：能给数量级就给（吞吐、连接数、密钥长度、包体大小），但**不确定就写"需实测"，禁止凭印象编硬件规格**。

输出格式：
## 审查发现
### 发现 N
- 位置 / 级别(P1-P3) / 问题 / 依据
## 细化方案
### D1 <主题>
- 建议：<可执行内容，含配置或命令>
- 判据：<能失败的验证命令 + 期望读数>
- 相对原文的净增价值：<一句话>
## 排序修订
<若认为推荐顺序错了，给新序 + 理由；否则写"排序无异议">
## 总评
<这份分析最可能让读者做出错误决策的一处>

★ 审查部分只标记；细化部分是你被明确要求补充的产出——**要具体到能抄进文档**。"""


def read_key(path: str) -> str:
    p = Path(path)
    if not p.is_file():
        raise SystemExit(f"key 文件不存在: {path}")
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s
    raise SystemExit(f"key 文件无有效行（全是注释？）: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(prog="sft_review")
    ap.add_argument("--target", required=True)
    ap.add_argument("--mode", choices=("research", "design", "implement", "consult"), default="research",
                    help="被审文档类型（决定审查维度集；implement = 实施档幻觉抑制九维；"
                         "consult = 审查 + 要求细化方案）")
    ap.add_argument("--context", action="append", default=[],
                    help="附加上下文文件（只作背景，非被审对象；可多次）")
    ap.add_argument("--out", help="审查结果落盘路径（默认打印）")
    ap.add_argument("--model", default=os.environ.get("OR_MODEL", DEFAULT_MODEL))
    ap.add_argument("--base", default=os.environ.get("OR_BASE", DEFAULT_BASE))
    ap.add_argument("--key-file", default=os.environ.get("OR_KEY_FILE", DEFAULT_KEY_FILE))
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--extra", default="",
                    help="本轮附加审查约束（追加到 user 尾部；用于治「虚构代码引文」类复发）")
    a = ap.parse_args()

    doc = (ROOT / a.target).read_text(encoding="utf-8")
    key = read_key(a.key_file)

    ctx_txt = ""
    for c in a.context:
        p = ROOT / c
        if p.is_file():
            ctx_txt += f"\n--- 背景文件：{c} ---\n{p.read_text(encoding='utf-8')}\n"
        else:
            print(f"[review] 上下文文件缺失，跳过: {c}", file=sys.stderr)

    tail = ("请完成两半：先按【甲】逐条给审查发现，再按【乙】给出**可抄进文档**的细化方案"
            "（具体配置 / 能失败的验证命令 / 补候选 / 必要时改排序）。"
            if a.mode == "consult" else "请按审查维度逐条给出发现。")
    if a.extra:
        tail += f"\n★ 本轮附加约束：{a.extra}"
    user = (f"被审文档路径：{a.target}\n\n"
            f"以下是文档全文（{len(doc)} 字符）：\n\n---\n{doc}\n---\n"
            f"{ctx_txt}\n{tail}")

    payload = json.dumps({
        "model": a.model,
        "messages": [{"role": "system", "content": _system_for(a.mode)},
                     {"role": "user", "content": user}],
        "max_tokens": a.max_tokens,
        "temperature": 0.3,
    }).encode("utf-8")

    req = urllib.request.Request(
        a.base.rstrip("/") + "/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
        method="POST")
    print(f"[review] model={a.model} target={a.target} bytes={len(doc)}", file=sys.stderr)
    try:
        with urllib.request.urlopen(req, timeout=a.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"[review] HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}",
              file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"[review] 失败: {type(e).__name__}: {e}", file=sys.stderr)
        return 1

    text = data["choices"][0]["message"]["content"]
    usage = data.get("usage") or {}
    header = (f"<!-- reviewer={a.model} provider=openrouter mode={a.mode} "
              f"target={a.target} tokens={usage.get('total_tokens', '?')} -->\n\n")
    out = header + text + "\n"
    if a.out:
        p = ROOT / a.out
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out, encoding="utf-8")
        print(f"[review] 已写入 {a.out}（{len(text)} 字符，usage={usage}）", file=sys.stderr)
    else:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
