"""陪伴“大脑”：管对话、记忆、游戏事件吐槽、找攻略。"""
from __future__ import annotations

import json
import logging
import queue
import random
import re
import threading
import time
from collections import deque
from pathlib import Path

from .llm import LLM

log = logging.getLogger("spiritpal.brain")

EMOTE_TAGS = {
    "开心": "happy", "得意": "smug", "惊讶": "surprised", "生气": "angry",
    "难过": "sad", "平静": "neutral", "激动": "excited",
}
TAG_RE = re.compile(r"^\s*[【\[]\s*(" + "|".join(EMOTE_TAGS) + r")\s*[】\]]\s*")
SENT_END = re.compile(r"([。！？!?…~～]+|\n)")
ANY_TAG_RE = re.compile(r"^\s*[【\[]\s*([^】\]]{1,4})\s*[】\]]\s*")   # 模型自创的标签（如【叹气】）也剥掉，不念出来
JUNK_RE = re.compile(r"\*+|#+|`+|（[^）]{0,30}）|\([^)]{0,30}\)|[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def clean_spoken(s: str) -> str:
    """去掉 markdown、括号动作、表情符号——这些念出来很怪（实测 qwen3.5:4b 十句里有三句带这些）。"""
    return JUNK_RE.sub("", s).strip()

GUIDE_WORDS = re.compile(r"攻略|怎么打|怎么过|打不过|怎么拿|在哪|哪里|怎么走|配装|加点|弱点|机制|打法|推荐|技巧|收集|位置|去哪")

TOOLS = [
    {"type": "function", "function": {
        "name": "search_guide",
        "description": "查《影之刃零》的攻略资料：Boss打法、地图路线、收集品位置、配装、机制等。玩家问游戏相关的具体问题时调用。",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "搜索关键词，中文，例如“魔渊 打法”"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "remember",
        "description": "记住关于玩家的一件长期有用的小事（称呼、喜好、约定等），以后聊天会用到。",
        "parameters": {"type": "object", "properties": {
            "fact": {"type": "string", "description": "要记住的事，一句话"}},
            "required": ["fact"]}}},
]

# 事件 → (优先级, 基础触发概率, 冷却秒数)
EVENT_RULES = {
    "player_died": (10, 0.95, 20),
    "boss_appeared": (9, 0.9, 60),
    "boss_gone": (8, 0.9, 30),
    "player_respawned": (3, 0.35, 60),
    "big_hit": (6, 0.45, 25),
    "low_hp": (7, 0.7, 40),
    "recovered": (2, 0.25, 90),
    "map_changed": (5, 0.8, 60),
    "idle_long": (4, 0.9, 180),
    "combat_start": (1, 0.15, 90),
    "combat_end": (2, 0.3, 60),
    "session_start": (10, 1.0, 0),
}


class Memory:
    def __init__(self, path: Path):
        self.path = path
        self.data = {"facts": [], "total_deaths": 0, "bosses": {}, "sessions": 0}
        try:
            self.data.update(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as e:
            log.warning("保存记忆失败：%s", e)

    def remember(self, fact: str):
        fact = fact.strip()[:80]
        if fact and fact not in self.data["facts"]:
            self.data["facts"] = (self.data["facts"] + [fact])[-30:]
            self.save()


class Brain:
    def __init__(self, cfg: dict, persona, llm: LLM, guides, link, speaker, app_dir: Path, ui=None):
        self.cfg, self.persona, self.llm, self.guides = cfg, persona, llm, guides
        self.link, self.speaker, self.ui = link, speaker, ui
        self.history: deque = deque(maxlen=2 * int(cfg["llm"].get("max_history_turns", 12)))
        self.memory = Memory(app_dir / f"memory_{persona.key}.json")
        self.banter_on = bool(cfg["banter"].get("enabled", True))
        self.chattiness = float(cfg["banter"].get("chattiness", 0.6))
        self.min_gap = float(cfg["banter"].get("min_gap_seconds", 18))
        self._jobs: queue.PriorityQueue = queue.PriorityQueue()
        self._counter = 0
        self._cancel = 0
        self._last_spoke = 0.0
        self._last_event: dict[str, float] = {}
        self._user_last = time.time()
        threading.Thread(target=self._worker, daemon=True, name="brain").start()

    # ------------------------------------------------------------ 外部调用
    def user_said(self, text: str, emotion: str | None = None):
        self._user_last = time.time()
        self._push(0, ("user", f"{text}\n（语音里听得出玩家的语气：{emotion}）" if emotion else text))

    def game_event(self, ev: dict):
        kind = ev.get("type", "")
        if kind in ("player_died",):
            self.memory.data["total_deaths"] = self.memory.data.get("total_deaths", 0) + 1
            self.memory.save()
        if kind == "boss_gone" and ev.get("likelyDefeated"):
            b = self.memory.data.setdefault("bosses", {})
            b[ev.get("boss", "?")] = b.get(ev.get("boss", "?"), 0) + 1
            self.memory.save()
        rule = EVENT_RULES.get(kind)
        if not rule or not self.banter_on:
            return
        prio, prob, cooldown = rule
        now = time.time()
        if now - self._last_event.get(kind, 0) < cooldown:
            return
        if kind != "session_start":
            if now - self._last_spoke < self.min_gap * (1.4 - self.chattiness) and prio < 9:
                return
            if random.random() > prob * (0.35 + 0.9 * self.chattiness):
                return
            if self.speaker.busy and prio < 9:
                return
        self._last_event[kind] = now
        self._push(10 - prio, ("event", ev))

    def interrupt(self):
        self._cancel += 1
        self.speaker.stop()
        # 清掉还没处理的事件吐槽
        try:
            while True:
                self._jobs.get_nowait()
        except queue.Empty:
            pass

    def set_banter(self, on: bool):
        self.banter_on = on

    # ------------------------------------------------------------ 内部
    def _push(self, prio: int, job):
        self._counter += 1
        self._jobs.put((prio, self._counter, job))

    def _worker(self):
        while True:
            _, _, (kind, payload) = self._jobs.get()
            try:
                if kind == "user":
                    self._reply(payload)
                else:
                    self._react(payload)
            except Exception as e:
                log.exception("处理失败")
                if self.ui:
                    self.ui.status(f"出错了：{e}")

    def _game_context(self) -> str:
        s = self.link.state() if self.link else {}
        if not s or not s.get("inGame"):
            return "（游戏没在运行，或者玩家还在主菜单。）"
        bits = []
        if s.get("map"):
            bits.append(f"当前地图代号：{s['map']}")
        if s.get("hp") is not None and s.get("hpMax"):
            bits.append(f"玩家血量：{s['hp']:.0f}/{s['hpMax']:.0f}（{100 * s['hp'] / max(1, s['hpMax']):.0f}%）")
        if s.get("dead"):
            bits.append("玩家现在是死亡状态")
        if s.get("boss"):
            bh = ""
            if s.get("bossHp") is not None and s.get("bossHpMax"):
                bh = f"，Boss 剩余血量 {100 * s['bossHp'] / max(1, s['bossHpMax']):.0f}%"
            bits.append(f"正在打 Boss：{s['boss']}{bh}")
        elif s.get("combat"):
            bits.append("正在战斗")
        bits.append(f"本次游戏已玩 {s.get('sessionMinutes', 0)} 分钟，本次死亡 {s.get('deaths', 0)} 次")
        return "；".join(bits) + "。"

    def _system(self, extra: str = "") -> str:
        p = self.persona
        mem = self.memory.data
        facts = "；".join(mem.get("facts", [])[-12:]) or "暂无"
        bosses = "、".join(f"{k}×{v}" for k, v in list(mem.get("bosses", {}).items())[-10:]) or "暂无"
        maps = p.get("map_names", default={}) or {}
        map_hint = ("地图代号对照：" + "，".join(f"{k}={v}" for k, v in maps.items()) + "。") if maps else ""
        return (
            f"{p.system_prompt}\n\n"
            f"【说话规则】你说的话会被直接念出来并显示成游戏字幕：只用口语中文，不要表情符号、不要 markdown、不要括号动作描写。"
            f"平时一到两句、四十字以内；讲攻略时也控制在一百二十字以内，挑最关键的说。"
            f"每次回答开头加一个情绪标签，只能是【开心】【得意】【惊讶】【生气】【难过】【平静】【激动】之一。"
            f"不知道的游戏细节不要编，可以调用 search_guide 去查，查不到就老实说。\n"
            f"【说话长度示范】大侠又死了→“【得意】记下了记下了，第七次！这精英怪怕不是你失散多年的克星。”"
            f"大侠说不想玩了→“【平静】歇会儿嘛，本萤给你点着灯笼，喝口水再来砍它。”\n"
            f"【游戏实时状态】{self._game_context()}\n{map_hint}"
            f"【长期记忆】玩家累计死亡 {mem.get('total_deaths', 0)} 次；打过的 Boss：{bosses}；关于玩家：{facts}\n"
            f"{extra}"
        )

    def _speak_stream(self, chunks, cancel_id: int, max_sentences: int = 0) -> str:
        """边生成边按句子送去说。返回完整文本。max_sentences>0 时说够这么多句就停（实测模型经常超字数）。"""
        buf, full, emote, first = "", "", None, True
        spoken = 0
        in_think = False
        for c in chunks:
            if cancel_id != self._cancel:
                return full
            t = c.text
            if not t:
                continue
            # 过滤推理模型的 <think> 段
            if "<think>" in t:
                in_think = True
                t = t.split("<think>", 1)[0]
            if in_think:
                if "</think>" in c.text:
                    in_think = False
                    t = c.text.split("</think>", 1)[1]
                else:
                    continue
            buf += t
            full += t
            if first:
                m = TAG_RE.match(buf) or ANY_TAG_RE.match(buf)
                if m:
                    emote = EMOTE_TAGS.get(m.group(1))
                    buf = buf[m.end():]
                    first = False
                elif len(buf) > 6 or not buf.lstrip().startswith(("【", "[")):
                    first = False
            if first:
                continue
            while True:
                m = SENT_END.search(buf)
                if not m:
                    break
                sent, buf = buf[: m.end()], buf[m.end():]
                sent = clean_spoken(sent)
                if sent and len(sent) > 1:
                    self.speaker.say(sent, emote)
                    emote = None
                    if len(sent) >= 6 and not sent.endswith(("…", "……", "～", "~")):
                        spoken += 1          # “哎哟喂？”“不过嘛……”这类短句/没说完的不算一句
                    if max_sentences and spoken >= max_sentences:
                        buf = ""
                        break
            if max_sentences and spoken >= max_sentences:
                break                      # 不再读后面的生成，Ollama 那边随连接关闭停止
            if len(buf) > 60:  # 太长没有标点，强行切
                self.speaker.say(clean_spoken(buf), emote)
                emote, buf = None, ""
                spoken += 1
        if buf.strip() and cancel_id == self._cancel and not (max_sentences and spoken >= max_sentences):
            m = TAG_RE.match(buf) or ANY_TAG_RE.match(buf)
            if m:
                emote, buf = EMOTE_TAGS.get(m.group(1)), buf[m.end():]
            if clean_spoken(buf):
                self.speaker.say(clean_spoken(buf), emote)
        self._last_spoke = time.time()
        return clean_spoken(ANY_TAG_RE.sub("", TAG_RE.sub("", full)))

    def _reply(self, text: str):
        cancel_id = self._cancel
        if self.ui:
            self.ui.status("思考中…")
            self.ui.user_text(text)
        msgs = [{"role": "system", "content": self._system()}, *self.history,
                {"role": "user", "content": text}]
        gcfg = self.cfg.get("guides", {})
        # 实测（2026-12-10，qwen3.5 4b/9b、gemma4 e4b/12b，各 6 次攻略提问）：没有一个模型主动调用 search_guide，
        # 全都直接编攻略。所以默认用关键词判断：像是在问攻略，就先查资料再回答，不指望模型自己去查。
        keyword_mode = gcfg.get("trigger", "keyword") == "keyword"
        tools = TOOLS if self.llm.tools_supported else None
        is_guide = bool(GUIDE_WORDS.search(text))
        if is_guide and (keyword_mode or not tools):
            self.speaker.say("等我翻翻攻略本！", "excited")
            ref = self._lookup(text)
            if ref:
                extra = (f"【攻略资料（只参考相关的部分）】\n{ref}\n"
                         "【回答攻略的规则】只根据上面的资料回答，资料没提到的位置、打法、数值一律不要编；"
                         "资料对不上就直说“这个本萤也没查到准的”，再建议大侠怎么找。\n")
                msgs[0]["content"] = self._system(extra)
            else:
                # 实测 qwen3.5:4b：哪怕叮嘱“没资料别编”，还是会编出招式名和宝箱位置。
                # 所以没查到资料时，干脆不把问题交给它回答，只让它说“没查到”。
                msgs[0]["content"] = self._system()
                msgs[-1] = {"role": "user", "content":
                            f"[系统指令，不是玩家说的话] 大侠问：“{text}”。攻略本里没查到这个。"
                            "用你的风格说一到两句：承认没查到，劝他去B站或攻略站搜一下。"
                            "不许提任何具体的位置、招式名、打法或数值。"}
            if keyword_mode:
                tools = None
        answer = ""
        calls = []

        def gen():
            for c in self.llm.stream(msgs, tools, max_tokens=320 if is_guide else 160):
                if c.tool_calls:
                    calls.extend(c.tool_calls)
                yield c

        answer = self._speak_stream(gen(), cancel_id, max_sentences=int(gcfg.get("max_sentences", 4)) if is_guide
                                    else int(self.cfg["llm"].get("max_sentences", 2)))
        if calls and cancel_id == self._cancel:
            results = []
            for c in calls:
                args = c.get("arguments") or {}
                if c["name"] == "search_guide":
                    q = str(args.get("query") or text)
                    if not answer:
                        self.speaker.say("等我翻翻攻略本！", "excited")
                    results.append(f"[攻略查询：{q}]\n" + (self._lookup(q) or "没查到相关资料。"))
                elif c["name"] == "remember":
                    self.memory.remember(str(args.get("fact", "")))
            if results and cancel_id == self._cancel:
                # 把查到的资料当作补充信息喂回去（兼容所有模型/接口，不依赖 tool 消息格式）
                msgs2 = msgs + [
                    {"role": "assistant", "content": answer or "等我翻翻攻略本！"},
                    {"role": "user", "content": "[系统补充的攻略资料，不是玩家说的话]\n" + "\n\n".join(results)
                        + f"\n\n请根据资料回答玩家刚才的问题：{text}\n资料里没有的就说不确定，别编。"},
                ]
                answer2 = self._speak_stream(self.llm.stream(msgs2, None, max_tokens=500), cancel_id)
                answer = (answer + " " + answer2).strip()
            elif not answer and cancel_id == self._cancel:
                self.speaker.say("好，记住啦！", "happy")
                answer = "好，记住啦！"
        if self.ui:
            self.ui.status("")
        self.history.append({"role": "user", "content": text})
        self.history.append({"role": "assistant", "content": answer})

    def _lookup(self, query: str) -> str:
        if self.ui:
            self.ui.status(f"查攻略：{query}")
        try:
            return self.guides.lookup(query) if self.guides else ""
        except Exception as e:
            log.warning("查攻略失败：%s", e)
            return ""

    def _react(self, ev: dict):
        cancel_id = self._cancel
        kind = ev.get("type")
        prompts = self.persona.get("events", default={}) or {}
        tmpl = prompts.get(kind)
        if not tmpl:
            return
        try:
            desc = tmpl.format(**{k: ("" if v is None else ("是" if v is True else "否" if v is False else v)) for k, v in ev.items()},
                               total_deaths=self.memory.data.get("total_deaths", 0))
        except (KeyError, IndexError, ValueError):
            desc = tmpl
        if kind == "player_died" and ev.get("boss") and ev.get("bossHpRatio") is not None:
            desc += f"（死在 Boss {ev['boss']} 手里，Boss 还剩 {100 * ev['bossHpRatio']:.0f}% 血）"
        msgs = [{"role": "system", "content": self._system()},
                *list(self.history)[-4:],
                {"role": "user", "content": f"[游戏事件，不是玩家说的话] {desc}\n用你的风格说一句（二十五字以内）。"}]
        answer = self._speak_stream(self.llm.stream(msgs, None, max_tokens=120), cancel_id, max_sentences=2)
        if answer:
            self.history.append({"role": "assistant", "content": answer})
