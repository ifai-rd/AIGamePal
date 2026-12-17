"""中文文字 → 注音符号 → 模型的符号编号。照 CjangCjengh/vits 的 chinese_cleaners（MIT）。

要 jieba、pypinyin、cn2an：装 Kokoro 中文（misaki[zh]）时已经顺带装上了。
"""
from __future__ import annotations

import re

_NUM = re.compile(r"\d+(?:\.?\d+)?")
_HAN = re.compile("[\u4e00-\u9fff]")


def number_to_chinese(text: str) -> str:
    import cn2an

    for n in _NUM.findall(text):
        try:
            text = text.replace(n, cn2an.an2cn(n), 1)
        except Exception:  # noqa: BLE001  奇怪的数字就原样留着（后面会被丢掉）
            pass
    return text


def chinese_to_bopomofo(text: str) -> str:
    import jieba
    from pypinyin import BOPOMOFO, lazy_pinyin

    text = text.replace("、", "，").replace("；", "，").replace("：", "，")
    out = ""
    for word in jieba.lcut(text, cut_all=False):
        if not _HAN.search(word):
            out += word
            continue
        bpmf = [re.sub(r"([\u3105-\u3129])$", r"\1ˉ", b) for b in lazy_pinyin(word, BOPOMOFO)]
        if out != "":
            out += " "
        out += "".join(bpmf)
    return out


_PUNCT = str.maketrans({",": "，", ".": "。", "!": "！", "?": "？", "~": "！", "～": "！",
                        "·": " ", "—": "—", "-": "—", "…": "…"})


# 模型只认中文注音，英文字母会被丢掉；游戏里常说的几个词先换成中文读音
_WORDS = [(re.compile(rf"(?<![A-Za-z]){w}(?![A-Za-z])", re.I), r) for w, r in (
    ("boss", "波士"), ("bug", "八哥"), ("ok", "欧克"), ("hp", "血量"), ("mp", "蓝量"), ("ai", "诶爱"))]


def chinese_cleaners(text: str) -> str:
    for pat, rep in _WORDS:
        text = pat.sub(rep, text)
    text = text.translate(_PUNCT)
    text = number_to_chinese(text)
    text = chinese_to_bopomofo(text)
    return re.sub(r"([ˉˊˇˋ˙])$", r"\1。", text)


def text_to_ids(text: str, symbols: list[str], add_blank: bool = True) -> list[int]:
    """模型不认识的字符直接丢掉（英文字母、表情等）。"""
    table = {s: i for i, s in enumerate(symbols)}
    ids = [table[c] for c in chinese_cleaners(text) if c in table]
    if add_blank:
        blanked = [0] * (len(ids) * 2 + 1)
        blanked[1::2] = ids
        ids = blanked
    return ids
