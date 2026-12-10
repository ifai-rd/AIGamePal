"""找攻略：先查本地攻略库（guides/ 文件夹），不够再联网搜（可关）。

本地库：把 .md/.txt 攻略丢进 guides/，按段落切块，用中文二元组 BM25 检索，不需要额外模型。
联网：用 ddgs（DuckDuckGo 等）搜索，抓前几个网页正文交给本地大模型总结。
"""
from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("spiritpal.guides")


def tokenize(text: str) -> list[str]:
    text = text.lower()
    toks: list[str] = []
    for m in re.finditer(r"[a-z0-9]+|[一-鿿]+", text):
        s = m.group()
        if s[0] < "一":
            toks.append(s)
        else:
            toks.extend(s)                                   # 单字
            toks.extend(s[i:i + 2] for i in range(len(s) - 1))  # 二元组
    return toks


@dataclass
class Passage:
    source: str
    title: str
    text: str


class LocalGuides:
    def __init__(self, folder: Path):
        self.folder = folder
        self.passages: list[Passage] = []
        self._tf: list[Counter] = []
        self._df: Counter = Counter()
        self._avg = 1.0
        self.reload()

    def reload(self):
        self.passages, self._tf, self._df = [], [], Counter()
        if not self.folder.exists():
            return
        for p in sorted(self.folder.rglob("*")):
            if p.suffix.lower() not in (".md", ".txt") or p.name.lower() == "readme.md":
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            self.passages.extend(self._chunk(p.stem, text))
        for ps in self.passages:
            tf = Counter(tokenize(ps.title + " " + ps.text))
            self._tf.append(tf)
            self._df.update(tf.keys())
        self._avg = sum(sum(t.values()) for t in self._tf) / max(1, len(self._tf))
        log.info("本地攻略库：%d 段（%s）", len(self.passages), self.folder)

    @staticmethod
    def _chunk(source: str, text: str, size: int = 420) -> list[Passage]:
        out: list[Passage] = []
        title = source
        buf = ""
        for line in text.splitlines():
            h = re.match(r"^\s*#{1,6}\s*(.+)", line)
            if h:
                if buf.strip():
                    out.append(Passage(source, title, buf.strip()))
                title, buf = h.group(1).strip(), ""
                continue
            buf += line + "\n"
            if len(buf) > size:
                out.append(Passage(source, title, buf.strip()))
                buf = ""
        if buf.strip():
            out.append(Passage(source, title, buf.strip()))
        return out

    def search(self, query: str, k: int = 3) -> list[tuple[float, Passage]]:
        if not self.passages:
            return []
        q = tokenize(query)
        n = len(self.passages)
        scores = []
        for i, tf in enumerate(self._tf):
            dl = sum(tf.values())
            s = 0.0
            for t in set(q):
                f = tf.get(t, 0)
                if not f:
                    continue
                idf = math.log(1 + (n - self._df[t] + 0.5) / (self._df[t] + 0.5))
                s += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * dl / self._avg))
            if s > 0:
                scores.append((s, self.passages[i]))
        scores.sort(key=lambda x: -x[0])
        return scores[:k]


class WebGuides:
    def __init__(self, results: int = 4, prefix: str = "影之刃零", backend: str = "bing,auto"):
        self.results = results
        self.prefix = prefix
        self.backend = backend or "auto"
        import httpx

        self.down_until = 0.0     # 联网搜索不可用时先别再试，免得每个问题都干等 20 秒
        self.http = httpx.Client(timeout=5, follow_redirects=True,
                                 headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SpiritPal/1.0"})

    def search(self, query: str) -> list[dict]:
        try:
            from ddgs import DDGS
        except ImportError:
            try:
                from duckduckgo_search import DDGS  # 旧包名
            except ImportError:
                log.warning("没装 ddgs，无法联网搜攻略（pip install ddgs）")
                return []
        import time

        if time.time() < self.down_until:
            return []
        q = query if self.prefix in query else f"{self.prefix} {query}"
        import concurrent.futures as cf

        def run():
            try:
                return list(DDGS(timeout=5).text(q, region="cn-zh", max_results=self.results, backend=self.backend))
            except TypeError:  # 旧版没有 backend / timeout 参数
                return list(DDGS().text(q, region="cn-zh", max_results=self.results))

        pool = cf.ThreadPoolExecutor(max_workers=1)
        try:
            hits = pool.submit(run).result(timeout=6)   # 硬上限 6 秒：ddgs 会挨个换后端，一次失败要 20 秒
            pool.shutdown(wait=False)
            if not hits:
                raise RuntimeError("没有搜索结果")
        except Exception as e:
            pool.shutdown(wait=False)
            # 实测（2026-12-10，国内家庭宽带）：ddgs 的 yahoo/startpage/brave 后端全部超时，一次要等约 20 秒
            log.warning("联网搜索失败，10 分钟内不再尝试：%s", e)
            self.down_until = time.time() + 600
            return []
        out = []
        for h in hits:
            item = {"title": h.get("title", ""), "url": h.get("href", ""), "snippet": h.get("body", "")}
            item["text"] = self._fetch(item["url"]) if item["url"] else ""
            out.append(item)
        return out

    def _fetch(self, url: str, limit: int = 1800) -> str:
        try:
            r = self.http.get(url)
            if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
                return ""
            html = r.text
        except Exception:
            return ""
        try:
            import trafilatura

            text = trafilatura.extract(html, include_comments=False) or ""
        except Exception:
            text = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", html)
            text = re.sub(r"(?s)<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text)
        return text[:limit]


class GuideFinder:
    def __init__(self, cfg: dict, app_dir: Path):
        folder = Path(cfg.get("local_dir", "guides"))
        if not folder.is_absolute():
            folder = app_dir / folder
        self.local = LocalGuides(folder)
        self.web = WebGuides(int(cfg.get("web_results", 4)), cfg.get("query_prefix", "影之刃零"),
                             cfg.get("search_backend", "bing,auto")) \
            if cfg.get("web_search", True) else None

    def lookup(self, query: str) -> str:
        """返回给大模型看的资料文本（可能为空）。"""
        parts = []
        local = self.local.search(query, k=3)
        for score, p in local:
            parts.append(f"【本地攻略·{p.source}·{p.title}】\n{p.text[:600]}")
        strong_local = bool(local) and local[0][0] > 6
        if self.web and not strong_local:
            for h in self.web.search(query):
                body = h["text"] or h["snippet"]
                if body:
                    parts.append(f"【网页·{h['title']}】\n{body[:1200]}")
        return "\n\n".join(parts)[:5000]
