"""称呼规则：有的角色要求玩家用固定的称呼叫她（比如女王要玩家叫“主人”），不叫就先提醒、再罢工。

人设文件里写一段 [address_rule] 就开启（没写的角色完全不受影响）：

    [address_rule]
    required = ["主人", "女王"]   # 玩家说话里带这些词之一才算叫对（“女王大人”里有“女王”，也算）
    strike_after = 2              # 连着几句没叫就罢工（第 1 句只提醒）
    warn_lines = ["【生气】你叫我什么？"]       # 第一次没叫时直接念其中一句（不经过大模型，必定生效）
    strike = "你在罢工：……"                     # 罢工期间回答玩家、对游戏事件开口时给她的指示
    recover = "他服软了：先说“哼，早这么乖不就好了。”……"   # 叫回来以后第一句的指示
    still_strike = "他叫了，但还在顶嘴：……"     # 叫了却在顶嘴时的指示（继续罢工）
    defiance = ["凭什么", "偏不"]               # 带这些词算顶嘴，叫了也不解除罢工

罢工期间：不查攻略、不念写好的鼓励短句和台词池，只按 strike 指示阴阳怪气地旁观解说。
状态只在这次游戏里有效，重开程序就清零。
"""
from __future__ import annotations

import logging
import re

log = logging.getLogger("spiritpal.address")

# 不放“我不”“不叫”这种太短的：“主人，我不会打这个 Boss”是服软求教，不是顶嘴
DEFAULT_DEFIANCE = ["凭什么", "偏不", "就不", "我不叫", "我不服", "你算什么", "你算老几", "闭嘴", "滚", "烦死", "管得着", "少管",
                    "别管我", "爱叫不叫", "才不叫"]

DEFAULT_WARN = "玩家这句话没有叫你“{word}”。这一句先不回答他的问题，只冷冷地反问一句“你叫我什么？”，十个字以内。"
DEFAULT_STRIKE = ("【你在罢工】玩家不肯叫你“{word}”，你生气了：拒绝提供任何攻略、提示、建议和鼓励，"
                  "他问什么都不教；只阴阳怪气地旁观解说他的操作，比如“哦，闪早了。”“这招都敢吃，有胆量。”。"
                  "他得先叫你“{word}”并服软，你才恢复指导。")
DEFAULT_RECOVER = "玩家刚叫了你“{word}”，服软了，罢工解除：先阴阳一句“哼，早这么乖不就好了。”，再正常回答他。"
DEFAULT_STILL = ("玩家虽然叫了你“{word}”，但还在顶嘴，不算服软：继续罢工，冷冷地回一句，"
                 "不提供任何攻略、提示和鼓励。")


class AddressRule:
    NORMAL, WARNED, STRIKE = "normal", "warned", "strike"

    def __init__(self, data: dict):
        req = data.get("required") or []
        if isinstance(req, str):
            req = [req]
        self.required = [str(w) for w in req if str(w).strip()]
        self.strike_after = max(1, int(data.get("strike_after", 2)))
        self.word = self.required[0] if self.required else ""   # 日志和默认指示里写的称呼
        self.warn_tmpl = data.get("warn") or DEFAULT_WARN
        self.strike_tmpl = data.get("strike") or DEFAULT_STRIKE
        self.recover_tmpl = data.get("recover") or DEFAULT_RECOVER
        self.still_tmpl = data.get("still_strike") or DEFAULT_STILL
        dfy = data.get("defiance")
        self.defiance = [str(w) for w in (dfy if isinstance(dfy, list) else DEFAULT_DEFIANCE)]
        wl = data.get("warn_lines") or ["你叫我什么？"]
        self.warn_lines = [str(x) for x in (wl if isinstance(wl, list) else [wl]) if str(x).strip()]
        self.misses = 0
        self.keep_lines: list[str] = []   # 这一句回答里必须放行的固定台词（服软后的开场白）
        self.state = self.NORMAL

    @classmethod
    def from_persona(cls, persona) -> "AddressRule | None":
        try:
            data = persona.get("address_rule", default=None)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(data, dict) or not data.get("required"):
            return None
        return cls(data)

    @property
    def on_strike(self) -> bool:
        return self.state == self.STRIKE

    def _fmt(self, tmpl: str) -> str:
        try:
            return tmpl.format(word=self.word)
        except (KeyError, IndexError, ValueError):
            return tmpl

    def called_right(self, text: str) -> bool:
        """说话里真的在叫“主人”才算。“我都没喊你主人”“凭什么叫你主人”“才不叫主人”“你不是我主人”不算（12-15 实机误判）。"""
        t = re.sub(r"\s+", "", text or "")
        for w in self.required:
            ew = re.escape(w)
            neg = re.compile(r"(没|不|别|凭什么|休想|甭|算什么|才不)(让我|要我|想让我)?(有|要|想|会|用)?(喊|叫|称呼|称|当|认|是)?(过)?(你)?(我的|我)?(做|为|作)?" + ew)
            for m in re.finditer(ew, t):
                if not neg.search(t[:m.end()][-(len(w) + 10):]):
                    return True
        return False

    def strip_call(self, text: str) -> str:
        """去掉句首的称呼（“主人，”“女王大人，”），查攻略时用（12-16 实机：搜索词成了“影之刃零 主人，这怎么打”）。"""
        if not self.required:
            return text
        words = "|".join(re.escape(w) for w in sorted(self.required, key=len, reverse=True))
        pat = re.compile(r"^\s*(?:(?:" + words + r")(?:大人|陛下|殿下)?[\s，,。.!！~、：:]*)+")
        out = pat.sub("", text or "").strip()
        return out or text

    def defiant(self, text: str) -> bool:
        t = re.sub(r"\s+", "", text or "")
        return any(w in t for w in self.defiance)

    def on_user(self, text: str) -> str:
        """玩家说了一句话：更新状态，返回这一句回答时要加给她的指示（没有就是空字符串）。"""
        self.keep_lines = []
        if not self.required:
            return ""
        if self.called_right(text):
            if self.state == self.STRIKE:
                if self.defiant(text):
                    log.info("称呼规则：叫了%s但在顶嘴，继续罢工", self.word)
                    return self._fmt(self.still_tmpl)
                log.info("称呼规则：叫了%s，服软，解除罢工", self.word)
                self.state, self.misses = self.NORMAL, 0
                note = self._fmt(self.recover_tmpl)
                # 指示里用引号写好的开场白（“哼，早这么乖不就好了。”）：查不到攻略时也要放行（12-15 实机被过滤掉了）
                self.keep_lines = [q for q in re.findall(r"“([^”]{4,})”", note) if q not in self.required]
                return note
            self.state, self.misses = self.NORMAL, 0
            return ""
        self.misses += 1
        if self.state == self.STRIKE or self.misses >= self.strike_after:
            if self.state != self.STRIKE:
                log.info("称呼规则：连着 %d 句没叫%s，罢工", self.misses, self.word)
            self.state = self.STRIKE
            return self._fmt(self.strike_tmpl)
        self.state = self.WARNED
        log.info("称呼规则：没叫%s，提醒一次", self.word)
        return self._fmt(self.warn_tmpl)

    def warn_line(self) -> str:
        """第一次没叫时直接念的一句（不交给大模型：实测 deepseek-flash 会无视提醒照样回答）。"""
        import random

        return random.choice(self.warn_lines) if self.warn_lines else "你叫我什么？"

    def event_note(self) -> str:
        """罢工期间对游戏事件开口时的指示。"""
        return self._fmt(self.strike_tmpl) if self.on_strike else ""
