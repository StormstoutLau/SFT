"""交付集独立去污染复核（I-6）：后缀数组 n-gram 匹配。

本模块**不导入**主检测器库、列式数据框架与适配层的任何符号；
归一化（NFKC / lowercase / 空白折叠 / `strip()` / char tokenization）全部自写，
仅依赖标准库。匹配算法 = 后缀数组 + 二分前缀查找，与主检测器的哈希索引 + 有序数组
查找不同算法；口径（DR-2）必须相同，否则「0 命中」不可比。

`bench_ngram_hashes` 里的哈希**只用于交叉验证对账**，不参与 `contamination_hits` 的匹配路径。
"""
from __future__ import annotations

import ast
import gzip
import hashlib
import json
import re
import unicodedata
from bisect import bisect_right
from pathlib import Path

__all__ = [
    "RecheckIndependenceError",
    "assert_recheck_independence",
    "bench_ngram_hashes",
    "bench_texts",
    "contamination_hits",
    "ngrams",
    "normalize",
    "project_text",
    "suffix_array",
]

_BENCH_TEXT_KEY = "text"
_ROLES = frozenset({"system", "user", "assistant", "tool"})
_WS = re.compile(r"\s+")
_STDLIB_ALLOWLIST = frozenset({
    "__future__", "ast", "bisect", "gzip", "hashlib", "json", "pathlib", "re", "unicodedata",
})


class RecheckIndependenceError(AssertionError):
    """独立性静态断言失败（I-6 判据）。"""


def _forbidden_tokens() -> tuple[str, ...]:
    # 拼接构造：断言本身不得让禁用符号出现在本模块源码里
    return ("data_" + "juicer", "data" + "sets", "pipeline.lib." + "dj")


def _assert_source_independent(src: str) -> None:
    for token in _forbidden_tokens():
        if token in src:
            raise RecheckIndependenceError(f"源码出现禁用符号：{token}")

    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        for name in names:
            if name.split(".")[0] not in _STDLIB_ALLOWLIST:
                raise RecheckIndependenceError(f"越界导入：{name}")

    funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    if "suffix_array" not in funcs:
        raise RecheckIndependenceError("缺后缀数组实现")
    called = {
        n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    if "suffix_array" not in called:
        raise RecheckIndependenceError("后缀数组实现未被调用")


def assert_recheck_independence() -> None:
    """静态读本模块源码并断言：(a) 不导入主检测器库 / 列式数据框架；(b) 不从适配层导入任何符号；
    (c) 存在后缀数组实现且被调用。违反即抛 `RecheckIndependenceError`。交付前由 cli 调用。"""
    _assert_source_independent(Path(__file__).read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    """归一化（DR-2 口径，自写）：NFKC → lowercase → `\\s+`→单空格 → `strip()`。"""
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    return _WS.sub(" ", unicodedata.normalize("NFKC", text).lower()).strip()


def ngrams(text: str, ngram_size: int = 13) -> list[str]:
    """char tokenization 的连续 n-gram（与主检测器口径一致）。"""
    if ngram_size < 1:
        raise ValueError(f"ngram_size 必须为正整数，实得 {ngram_size}")
    if len(text) < ngram_size:
        return []
    return [text[i:i + ngram_size] for i in range(len(text) - ngram_size + 1)]


def _hash64(text: str) -> int:
    digest = hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, byteorder="big", signed=False)


def suffix_array(text: str) -> list[int]:
    """前缀倍增法后缀数组，O(n log² n)，仅标准库。"""
    n = len(text)
    if n == 0:
        return []
    sa = list(range(n))
    rank = [ord(ch) for ch in text]
    step = 1
    while True:
        def key(i: int, step: int = step, rank: list[int] = rank) -> tuple[int, int]:
            return rank[i], rank[i + step] if i + step < n else -1

        sa.sort(key=key)
        new_rank = [0] * n
        for idx in range(1, n):
            new_rank[sa[idx]] = new_rank[sa[idx - 1]] + (key(sa[idx]) != key(sa[idx - 1]))
        rank = new_rank
        if rank[sa[-1]] == n - 1:
            return sa
        step *= 2


class _BenchIndex:
    """bench 文本拼接后的后缀数组索引；文档起始偏移用于排除跨文档的伪 n-gram。"""

    def __init__(self, texts: list[str], ngram_size: int) -> None:
        self._text = "".join(texts)
        self._starts: list[int] = []
        pos = 0
        for text in texts:
            self._starts.append(pos)
            pos += len(text)
        self._sa = suffix_array(self._text)
        self._ngram_size = ngram_size

    def contains(self, pattern: str) -> bool:
        text, sa, starts = self._text, self._sa, self._starts
        size = len(pattern)
        if size == 0 or not sa:
            return False
        lo, hi = 0, len(sa)
        while lo < hi:
            mid = (lo + hi) // 2
            if text[sa[mid]:sa[mid] + size] < pattern:
                lo = mid + 1
            else:
                hi = mid
        idx = lo
        while idx < len(sa):
            pos = sa[idx]
            if text[pos:pos + size] != pattern:
                break
            nxt = bisect_right(starts, pos)
            if not (nxt < len(starts) and starts[nxt] < pos + size):
                return True
            idx += 1
        return False


def _pick_text(record: object) -> str:
    if isinstance(record, str):
        return record
    if isinstance(record, dict):
        value = record.get(_BENCH_TEXT_KEY)
        if value is None:
            raise ValueError(f"bench 记录缺字段 {_BENCH_TEXT_KEY!r}：{sorted(record)[:10]}")
        if isinstance(value, (list, tuple)):
            return "\n".join(str(item) for item in value)
        return str(value)
    return str(record)


def bench_texts(bench_path: str) -> list[str]:
    path = Path(bench_path)
    if not path.exists():
        raise FileNotFoundError(f"bench 文件不存在：{bench_path}")
    lower = path.name.lower()
    opener = gzip.open if lower.endswith(".gz") else open
    texts: list[str] = []

    if lower.endswith((".txt", ".txt.gz")):
        with opener(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    texts.append(line)
        return texts

    if lower.endswith((".jsonl", ".jsonl.gz")):
        with opener(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                text = _pick_text(json.loads(line))
                if text:
                    texts.append(text)
        return texts

    if lower.endswith((".json", ".json.gz")):
        with opener(path, "rt", encoding="utf-8") as fh:
            payload = json.load(fh)
        if isinstance(payload, dict):
            if _BENCH_TEXT_KEY in payload:
                payload = [payload]
            else:
                records: list[object] = []
                for value in payload.values():
                    if isinstance(value, list):
                        records.extend(value)
                    else:
                        records.append(value)
                payload = records
        for record in payload:
            text = _pick_text(record)
            if text:
                texts.append(text)
        return texts

    raise ValueError(f"不支持的 bench 格式：{bench_path}")


def bench_ngram_hashes(bench_path: str, *, ngram_size: int = 13) -> set[int]:
    """bench 侧 n-gram 哈希集合，仅供与主检测器索引做集合交叉验证。"""
    hashes: set[int] = set()
    for raw in bench_texts(bench_path):
        for gram in ngrams(normalize(raw), ngram_size):
            hashes.add(_hash64(gram))
    return hashes


def project_text(record: dict) -> str:
    """投影规则 role-content-newline-v1 的独立实现（不共享适配层代码）。"""
    messages = record.get("messages")
    if not isinstance(messages, list):
        raise ValueError("recheck 投影：messages 必须为 list")
    parts: list[str] = []
    for msg in messages:
        if not isinstance(msg, dict) or "role" not in msg or "content" not in msg:
            raise ValueError("recheck 投影：消息缺 role / content")
        role, content = msg["role"], msg["content"]
        if role not in _ROLES:
            raise ValueError(f"recheck 投影：非法 role {role!r}")
        if not isinstance(content, str):
            raise ValueError("recheck 投影：content 必须为 str")
        escaped = content.replace("\\", "\\\\").replace("\n", "\\n")
        parts.append(f"{role}: {escaped}")
    return "\n".join(parts)


def contamination_hits(rows: list[dict], bench_path: str, *, ngram_size: int = 13) -> list[str]:
    """对交付集做独立去污染复核，返回命中 id 列表（必须为空）。"""
    index = _BenchIndex([normalize(t) for t in bench_texts(bench_path)], ngram_size)
    hits: list[str] = []
    for row in rows:
        text = normalize(project_text(row))
        if any(index.contains(gram) for gram in ngrams(text, ngram_size)):
            hits.append(row["id"])
    return hits
