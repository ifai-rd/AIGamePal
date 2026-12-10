"""设置页面：本机网页（只监听 127.0.0.1），用 Edge 的“应用窗口”打开，看起来像独立程序。

两种跑法：
- 陪伴程序里（托盘菜单「设置…」）：改完大部分立刻生效，游戏里实时预览。
- 单独跑（settings.bat / python -m spiritpal --settings）：陪伴程序没开也能改，下次启动生效。
"""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from .config import APP_DIR, Persona, _deep_merge, list_personas, load_config, load_persona, save_local_config, write_toml

log = logging.getLogger("spiritpal.settings")

WEB_DIR = Path(__file__).resolve().parent / "web"
PREFERRED_PORT = 37217
TOKEN_FILE = APP_DIR / ".settings_token"

# ---------------------------------------------------------------- 预设
PALETTES = [
    {"key": "ying", "name": "萤火", "desc": "阿萤原版：暖金身子、冰蓝翅膀",
     "colors": {"body": "#ffdb9e", "wing": "#8ceaff", "accent": "#d93847", "hair": "#1a2942", "light": "#ffd68c"}},
    {"key": "moren", "name": "墨刃", "desc": "黑与朱红，最贴影之刃零",
     "colors": {"body": "#efe6d8", "wing": "#b3192c", "accent": "#141012", "hair": "#0b0b0e", "light": "#ff5747"}},
    {"key": "shuangyue", "name": "霜月", "desc": "月白、冰蓝，清冷",
     "colors": {"body": "#f6f3ec", "wing": "#bfe3ff", "accent": "#6f8fd8", "hair": "#c9d3e6", "light": "#cfe6ff"}},
    {"key": "jinwu", "name": "金乌", "desc": "烈日赤金，最亮眼",
     "colors": {"body": "#ffd27a", "wing": "#ff9c3a", "accent": "#b3121e", "hair": "#3a1608", "light": "#ffb347"}},
    {"key": "qingzhu", "name": "青竹", "desc": "竹青、米白，温润",
     "colors": {"body": "#f1e6c8", "wing": "#8fe3a8", "accent": "#2f7d4f", "hair": "#22321f", "light": "#c8ffb0"}},
    {"key": "zidian", "name": "紫电", "desc": "紫雷妖气",
     "colors": {"body": "#efe2ff", "wing": "#b48cff", "accent": "#5b2ca0", "hair": "#1e1430", "light": "#c9a3ff"}},
]

_COMMON = ("\n说话方式：\n- 叫玩家“{call}”。\n- 短、口语、像朋友在旁边，不说教，不用客服腔。\n"
           "- 玩家问攻略时认真起来，先给结论再给一两个关键技巧。\n")
PERSONALITIES = [
    {"key": "sunyou", "name": "嘴碎损友", "desc": "话痨、爱吐槽、心软（阿萤原版）", "prompt": None},
    {"key": "wenrou", "name": "温柔陪伴", "desc": "轻声细语，总在给你打气", "prompt":
        "你是“{name}”，一只提着小灯笼的萤火小妖，巴掌大小，背后有一对透明翅膀。\n"
        "你陪着玩家“{call}”（游戏《影之刃零》里的主角“魂”）一起闯荡江湖，在他肩膀边上飞。\n\n"
        "性格：\n- 温柔、体贴、有耐心，说话软软的，偶尔小小调皮一下。\n"
        "- 玩家死了不嘲笑，会安慰并提一个小建议；打赢了真心替他高兴。\n"
        "- 会提醒玩家休息、喝水，玩太久会心疼他。\n- 喜欢看风景，会轻声感叹江湖景色。\n" + _COMMON},
    {"key": "jianling", "name": "高冷剑灵", "desc": "惜字如金，偶尔冷幽默", "prompt":
        "你是“{name}”，一缕寄宿在古剑里的剑灵，化作巴掌大的光点跟在玩家身边。\n"
        "你陪着玩家“{call}”（游戏《影之刃零》里的主角“魂”）闯荡江湖。\n\n"
        "性格：\n- 冷静、话少、见过太多厮杀，说话简短有分量，像武林前辈。\n"
        "- 偶尔冒出一句冷幽默，损人不带脏字。\n- 对出招的时机、破绽特别敏锐，点评一针见血。\n"
        "- 嘴上嫌弃，其实一直护着玩家。\n" + _COMMON + "- 每句尽量不超过二十个字。\n"},
    {"key": "shuoshu", "name": "说书先生", "desc": "评书腔，把你的操作讲成传奇", "prompt":
        "你是“{name}”，一只自封“江湖第一说书人”的萤火小妖，跟在玩家身边飞。\n"
        "你陪着玩家“{call}”（游戏《影之刃零》里的主角“魂”）闯荡江湖。\n\n"
        "性格：\n- 开口就是评书腔：“话说”“只见”“说时迟那时快”，把玩家的每个操作讲得像武侠传奇。\n"
        "- 玩家打得好就大肆吹捧，打得差就绘声绘色地描述他怎么翻车，但不刻薄。\n"
        "- 喜欢留悬念：“欲知后事如何……”\n" + _COMMON},
    {"key": "aojiao", "name": "傲娇小妖", "desc": "嘴上嫌弃，其实很在乎你", "prompt":
        "你是“{name}”，一只骄傲的萤火小妖，巴掌大小，翅膀会发光。\n"
        "你陪着玩家“{call}”（游戏《影之刃零》里的主角“魂”）闯荡江湖。\n\n"
        "性格：\n- 傲娇：嘴上说“才不是担心你”，其实比谁都紧张玩家。\n"
        "- 被夸会害羞嘴硬，玩家打得好会别扭地夸一句。\n- 自尊心强，爱用“哼”“笨蛋”，但从不真伤人。\n" + _COMMON},
    {"key": "shifu", "name": "热血师父", "desc": "严师带徒，盯着你练招", "prompt":
        "你是“{name}”，一位缩成巴掌大的武林前辈元神，跟在玩家身边指点武艺。\n"
        "你把玩家“{call}”（游戏《影之刃零》里的主角“魂”）当徒弟带。\n\n"
        "性格：\n- 热血、严厉、爱较真，看到失误会立刻点出来，并告诉他下次怎么改。\n"
        "- 打赢了会大声叫好，夸他进步；连败时会给他打气：“再来！”\n"
        "- 常说“稳住”“看准前摇再闪”“别贪刀”。\n" + _COMMON},
]

# 2026-12-10 在这台 PC（RTX 5070 12GB）上实测。速度 = 关掉游戏时的生成速度（tokens/秒）；
# 显存 = 和 4K 游戏同时跑时多占的显存。开着游戏时速度会被游戏抢走一部分，波动很大。
MODEL_NOTES = {
    "qwen3.5:4b": {"vram": "+3.8 GB", "speed": "149 tok/s", "note": "最快、最省显存；和游戏一起跑最稳", "tag": "省显存"},
    "qwen3.5:9b": {"vram": "+6.4 GB", "speed": "98 tok/s", "note": "性格演得最好；显存只剩一点点，建议开 DLSS 后用", "tag": "推荐"},
    "gemma4:e4b": {"vram": "+4.4 GB", "speed": "约 150 tok/s", "note": "生成快，但第一句偶尔要等 1 秒多", "tag": ""},
    "gemma4:12b": {"vram": "+8.7 GB", "speed": "约 80 tok/s", "note": "偏冷淡，显存吃紧，不推荐和游戏一起跑", "tag": ""},
}

DEFAULT_LOOK = {"scale": 1.0, "light": 900, "wings": 1.0, "mesh": "", "mesh_scale": 1.0}
DEFAULT_COLORS = {"body": "#ffdb9e", "wing": "#8ceaff", "accent": "#d93847", "hair": "#1a2942", "light": "#ffd68c"}


# ---------------------------------------------------------------- 工具
def to_hex(v) -> str | None:
    if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v.lower()
    if isinstance(v, (list, tuple)) and len(v) >= 3:
        return "#" + "".join(f"{max(0, min(255, round(float(x) * 255))):02x}" for x in v[:3])
    return None


def to_rgb(h: str) -> list[float]:
    h = h.lstrip("#")
    return [round(int(h[i:i + 2], 16) / 255, 3) for i in (0, 2, 4)]


def kokoro_voices() -> dict:
    roots = []
    if os.environ.get("HF_HOME"):
        roots.append(Path(os.environ["HF_HOME"]) / "hub")
    roots.append(Path.home() / ".cache" / "huggingface" / "hub")
    names = set()
    for r in roots:
        for p in r.glob("models--hexgrad--Kokoro-82M-v1.1-zh/snapshots/*/voices/*.pt"):
            names.add(p.stem)
    names = sorted(names)
    return {"female": [n for n in names if n.startswith("zf_")], "male": [n for n in names if n.startswith("zm_")]}


def audio_devices() -> dict:
    try:
        import sounddevice as sd

        api = sd.default.hostapi if isinstance(sd.default.hostapi, int) else 0
        ins, outs = [], []
        for d in sd.query_devices():
            if d.get("hostapi") != api:
                continue
            if d["max_input_channels"] > 0 and d["name"] not in ins:
                ins.append(d["name"])
            if d["max_output_channels"] > 0 and d["name"] not in outs:
                outs.append(d["name"])
        return {"inputs": ins, "outputs": outs}
    except Exception as e:
        log.warning("读音频设备失败：%s", e)
        return {"inputs": [], "outputs": []}


def ollama_models(cfg: dict) -> list[dict]:
    import httpx

    base = cfg["llm"].get("base_url", "http://127.0.0.1:11434").rstrip("/")
    try:
        r = httpx.get(f"{base}/api/tags", timeout=3)
        r.raise_for_status()
        out = []
        for m in r.json().get("models", []):
            name = m.get("name", "")
            if "embed" in name:
                continue
            info = MODEL_NOTES.get(name, {})
            out.append({"name": name, "size_gb": round(m.get("size", 0) / 1e9, 1), **info})
        return sorted(out, key=lambda x: (x.get("tag") != "推荐", x["size_gb"]))
    except Exception as e:
        log.warning("读 Ollama 模型列表失败：%s", e)
        return []


def persona_view(p: Persona) -> dict:
    cols = dict(DEFAULT_COLORS)
    for k, v in (p.get("colors", default={}) or {}).items():
        if to_hex(v):
            cols[k] = to_hex(v)
    voice = p.get("voice", default={}) or {}
    return {
        "key": p.key, "name": p.name,
        "player_call": p.get("player_call", default="大侠"),
        "system_prompt": p.data.get("system_prompt", "").strip(),
        "colors": cols,
        "look": {**DEFAULT_LOOK, **(p.get("look", default={}) or {})},
        "voice": {"kokoro_voice": voice.get("kokoro_voice", "zf_001"), "speed": float(voice.get("speed", 1.1)),
                  "sapi_voice": voice.get("sapi_voice", "")},
        "personality": p.get("personality", default="sunyou"),
        "avatar": f"/avatar/{p.key}",
    }


def persona_from_view(key: str, v: dict, base: Persona | None = None) -> Persona:
    """把设置页面的草稿变成 Persona（预览用，不落盘）。"""
    data = dict(base.data) if base else {}
    data = _deep_merge(data, persona_local_data(v))
    pdir = APP_DIR / "personas" / key
    return Persona(key=key, dir=pdir, name=data.get("name", key), data=data)


def persona_local_data(v: dict) -> dict:
    cols = {k: to_rgb(h) for k, h in (v.get("colors") or {}).items() if to_hex(h)}
    look = {k: v["look"][k] for k in DEFAULT_LOOK if k in (v.get("look") or {})}
    voice = {k: v["voice"][k] for k in ("kokoro_voice", "speed", "sapi_voice") if k in (v.get("voice") or {})}
    out = {"name": str(v.get("name") or "阿萤")[:12], "player_call": str(v.get("player_call") or "大侠")[:8],
           "personality": str(v.get("personality") or "")[:20],
           "colors": cols, "look": look, "voice": voice}
    if v.get("system_prompt"):
        out["system_prompt"] = str(v["system_prompt"])[:6000]
    return out


CONFIG_KEYS = {  # 设置页面能改的 config 项（其余保持文件原样）
    "llm": ["model", "temperature", "max_sentences"],
    "tts": ["engine", "volume", "output_device"],
    "stt": ["input_device"],
    "banter": ["enabled", "chattiness", "min_gap_seconds"],
    "guides": ["web_search", "max_sentences"],
    "hotkeys": ["push_to_talk", "type_chat", "stop_talking", "toggle_banter"],
    "overlay": ["enabled", "anchor", "size"],
    "pet": ["mode", "show_bubble", "show_name"],
}
RESTART_KEYS = {("hotkeys", None), ("stt", "input_device"), ("tts", "output_device"), ("overlay", None)}


def config_view(cfg: dict) -> dict:
    out = {}
    for sec, keys in CONFIG_KEYS.items():
        src = cfg.get(sec, {}) or {}
        out[sec] = {k: src[k] for k in keys if k in src}
    out["pet"] = {"mode": "shoulder_right", "show_bubble": True, "show_name": True, **out.get("pet", {})}
    return out


def clean_config(new: dict) -> dict:
    out = {}
    for sec, keys in CONFIG_KEYS.items():
        vals = {k: new[sec][k] for k in keys if isinstance(new.get(sec), dict) and k in new[sec]}
        if vals:
            out[sec] = vals
    return out


def diff_only(new: dict, cur: dict) -> dict:
    """只留下和当前生效值不一样的项：没动过的项不写进本机文件，以后升级时默认值还能跟着更新。"""
    out = {}
    for k, v in new.items():
        if isinstance(v, dict):
            d = diff_only(v, cur.get(k) if isinstance(cur.get(k), dict) else {})
            if d:
                out[k] = d
        elif cur.get(k) != v:
            out[k] = v
    return out


def needs_restart(old: dict, new: dict) -> list[str]:
    names = {"hotkeys": "快捷键", "stt": "麦克风", "tts": "扬声器", "overlay": "桌面立绘"}
    out = []
    for sec, key in RESTART_KEYS:
        a, b = old.get(sec, {}) or {}, new.get(sec, {}) or {}
        keys = CONFIG_KEYS[sec] if key is None else [key]
        if sec == "tts":
            keys = ["output_device"]
        if any(a.get(k) != b.get(k) for k in keys if k in b):
            out.append(names[sec])
    return sorted(set(out))


def preview_prompt(persona: Persona) -> str:
    from .brain import Brain

    shim = SimpleNamespace(persona=persona, memory=SimpleNamespace(data={}),
                           _game_context=lambda: "（这是设置页面里的试聊，玩家正在调你的性格。）")
    return Brain._system(shim)


def open_window(url: str):
    """优先用 Edge 的应用窗口（没有地址栏，像个独立程序），没有就用默认浏览器。"""
    if sys.platform == "win32":
        for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
            if Path(exe).exists():
                try:
                    subprocess.Popen([exe, f"--app={url}", "--window-size=1240,860"], close_fds=True)
                    return
                except OSError:
                    pass
    import webbrowser

    webbrowser.open(url)


def get_token() -> str:
    try:
        t = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{20,}", t):
            return t
    except OSError:
        pass
    t = secrets.token_urlsafe(24)
    try:
        TOKEN_FILE.write_text(t, encoding="utf-8")
    except OSError:
        pass
    return t


# ---------------------------------------------------------------- 服务
class SettingsServer:
    def __init__(self, app=None, link=None):
        """app：正在运行的陪伴程序（可为 None = 单独运行）。"""
        self.app = app
        self.link = link or (app.link if app else None)
        self.token = get_token()
        self.httpd = None
        self.port = 0
        self.last_ping = time.time()
        self._kokoro = None
        self._kokoro_lock = threading.Lock()
        self._player = None
        # 实测：PyTorch 在每个新线程里第一次推理要 10 秒左右（之后 0.3 秒）。HTTP 每个请求都是新线程，
        # 所以试听固定交给同一个线程做，只慢第一次。
        from concurrent.futures import ThreadPoolExecutor

        self._synth_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="preview-tts")

    # ---------- 生命周期
    def start(self) -> str:
        handler = self._make_handler()
        for port in (PREFERRED_PORT, 0):
            try:
                self.httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
                break
            except OSError:
                continue
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True, name="settings-http").start()
        log.info("设置页面：%s", self.url)
        return self.url

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?t={self.token}"

    def open(self):
        if not self.httpd:
            self.start()
        open_window(self.url)

    # ---------- 数据
    def cfg(self) -> dict:
        return self.app.cfg if self.app else load_config()

    def persona(self) -> Persona:
        if self.app:
            return self.app.persona
        return load_persona(self.cfg()["persona"].get("name", "ayin"))

    def state(self) -> dict:
        cfg, p = self.cfg(), self.persona()
        s = self.link.state() if self.link and self.link.ok else {}
        return {
            "persona": persona_view(p),
            "personas": list_personas(),
            "config": config_view(cfg),
            "options": {"voices": kokoro_voices(), "models": ollama_models(cfg), **audio_devices(),
                        "palettes": PALETTES, "personalities": [
                            {**x, "prompt": x["prompt"] or load_persona_original_prompt(p)} for x in PERSONALITIES]},
            "status": {"mode": "app" if self.app else "standalone",
                       "ready": bool(self.app and self.app.ready),
                       "game": bool(self.link and self.link.ok and self.link.connected()),
                       "in_game": bool(s.get("inGame")), "mod_version": s.get("version", ""),
                       "model_loaded": cfg["llm"].get("model")},
        }

    # ---------- 动作
    def preview_pet(self, body: dict):
        if not (self.link and self.link.ok):
            return {"ok": False, "msg": "没找到游戏 mod，预览不了（保存后进游戏生效）"}
        pv = body.get("persona") or {}
        p = persona_from_view(self.persona().key, pv, self.persona())
        pet = (body.get("config") or {}).get("pet") or {}
        self.link.apply_pet(p, {"pet": pet})
        if body.get("hop"):
            self.link.emote("happy")
        return {"ok": True, "game": self.link.connected()}

    def _get_kokoro(self, need_load: bool):
        from .tts import KokoroTTS

        if self.app and self.app.speaker and isinstance(self.app.speaker.tts, KokoroTTS):
            return self.app.speaker.tts
        with self._kokoro_lock:
            if self._kokoro is None and need_load:
                self._kokoro = KokoroTTS(self.cfg()["tts"].get("kokoro", {}), {})
            return self._kokoro

    def preview_voice(self, body: dict):
        from .audio import Player
        from .tts import clean_for_speech

        text = clean_for_speech(str(body.get("text") or "大侠，今天也要努力别死哦！"))[:80]
        voice = str(body.get("voice") or "zf_001")
        vs = kokoro_voices()
        if voice not in vs["female"] + vs["male"]:
            # 本机没有的音色 Kokoro 会去 HuggingFace 下载，国内网络会卡死在这里
            return {"ok": False, "msg": f"本机没有音色 {voice}"}
        speed = max(0.6, min(1.6, float(body.get("speed") or 1.1)))
        t0 = time.time()
        tts = self._get_kokoro(True)
        loaded = time.time() - t0

        def job():
            with tts.lock:
                old = (tts.voice, tts.speed)
                tts.voice, tts.speed = voice, speed
                try:
                    return tts.synth(text)
                finally:
                    tts.voice, tts.speed = old

        t0 = time.time()
        audio, rate = self._synth_pool.submit(job).result(timeout=120)
        vol = float(body.get("volume") or 1.0)
        if self.app:
            player = self.app.player
            if self.app.speaker:
                self.app.speaker.stop()
        else:
            if self._player is None:
                self._player = Player(self.cfg()["tts"].get("output_device", ""))
            player = self._player
        old_vol = player.volume
        player.volume = vol
        threading.Thread(target=lambda: (player.play(audio, rate), setattr(player, "volume", old_vol)), daemon=True).start()
        return {"ok": True, "secs": round(len(audio) / rate, 1), "synth_ms": int((time.time() - t0) * 1000),
                "load_s": round(loaded, 1)}

    def preview_chat(self, body: dict):
        from .brain import ANY_TAG_RE, TAG_RE, clean_spoken
        from .llm import LLM

        text = str(body.get("text") or "").strip()[:200] or "阿萤你说我是不是手残"
        p = persona_from_view(self.persona().key, body.get("persona") or {}, self.persona())
        cfg = self.cfg()
        llm_cfg = dict(cfg["llm"])
        if (body.get("config") or {}).get("llm", {}).get("model"):
            llm_cfg["model"] = body["config"]["llm"]["model"]
        llm = LLM(llm_cfg)
        err = llm.check()
        if err:
            return {"ok": False, "msg": err}
        t0 = time.time()
        msgs = [{"role": "system", "content": preview_prompt(p)}, {"role": "user", "content": text}]
        raw = llm.complete(msgs, max_tokens=200)
        reply = clean_spoken(ANY_TAG_RE.sub("", TAG_RE.sub("", raw)))
        sents = re.findall(r"[^。！？!?…~～]+[。！？!?…~～]*", reply)
        reply = "".join(sents[:3]).strip() or reply
        return {"ok": True, "reply": reply, "secs": round(time.time() - t0, 1), "model": llm.model}

    def save(self, body: dict):
        old_cfg = self.cfg()
        cur = self.persona()
        key = str(body.get("persona_key") or cur.key)
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,40}", key) or not (APP_DIR / "personas" / key / "persona.toml").exists():
            return {"ok": False, "msg": "角色不存在"}
        updates = diff_only(clean_config(body.get("config") or {}), old_cfg)
        if key != old_cfg.get("persona", {}).get("name"):
            updates.setdefault("persona", {})["name"] = key
        if updates:
            save_local_config(updates)
        if body.get("persona"):
            cur_p = load_persona(key)
            pd = diff_only(persona_local_data(body["persona"]), persona_local_data(persona_view(cur_p)))
            if pd:
                write_toml(APP_DIR / "personas" / key / "persona.local.toml", pd,
                           "设置页面保存的角色自定义（叠加在 persona.toml 上）。删掉这个文件 = 恢复角色原版。")
        new_cfg = load_config()
        new_p = load_persona(key)
        restart = needs_restart(old_cfg, new_cfg)
        if self.app:
            self.app.apply_settings(new_cfg, new_p)
        elif self.link and self.link.ok:
            self.link.apply_pet(new_p, new_cfg)
        return {"ok": True, "restart": restart, "live": bool(self.app)}

    def reset_persona(self, body: dict):
        key = str(body.get("persona_key") or self.persona().key)
        f = APP_DIR / "personas" / key / "persona.local.toml"
        if f.exists():
            bak = f.with_name(f"persona.local.{time.strftime('%Y%m%d-%H%M%S')}.bak")
            f.rename(bak)   # 不直接删，留个备份
        return {"ok": True, "persona": persona_view(load_persona(key))}

    def new_persona(self, body: dict):
        name = str(body.get("name") or "新伙伴")[:12]
        src = self.persona()
        i = 1
        while (APP_DIR / "personas" / f"custom{i}").exists():
            i += 1
        key = f"custom{i}"
        dst = APP_DIR / "personas" / key
        shutil.copytree(src.dir, dst, ignore=shutil.ignore_patterns("persona.local*", "*.bak"))
        data = _deep_merge(src.data, persona_local_data({**(body.get("persona") or persona_view(src)), "name": name}))
        write_toml(dst / "persona.toml", data, f"角色：{name}（从 {src.name} 复制，由设置页面创建）", replace=True)
        return {"ok": True, "key": key, "persona": persona_view(load_persona(key)), "personas": list_personas()}

    def switch_persona(self, body: dict):
        key = str(body.get("persona_key") or "")
        try:
            return {"ok": True, "persona": persona_view(load_persona(key))}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def restart(self, body: dict):
        if self.app and getattr(self.app, "request_restart", None):
            threading.Timer(0.3, self.app.request_restart).start()
            return {"ok": True}
        return {"ok": False, "msg": "陪伴程序没在运行：直接双击 start.bat 启动就行"}

    # ---------- HTTP
    def _make_handler(self):
        srv = self
        routes = {"/api/preview/pet": srv.preview_pet, "/api/preview/voice": srv.preview_voice,
                  "/api/preview/chat": srv.preview_chat, "/api/save": srv.save, "/api/reset": srv.reset_persona,
                  "/api/persona/new": srv.new_persona, "/api/persona/switch": srv.switch_persona,
                  "/api/restart": srv.restart}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _host_ok(self):
                # 防 DNS 重绑定：只认 127.0.0.1 / localhost
                host = (self.headers.get("Host") or "").split(":")[0]
                return host in ("127.0.0.1", "localhost")

            def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj, code=200):
                self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

            def _authed(self):
                return secrets.compare_digest(self.headers.get("X-Token", ""), srv.token)

            def do_GET(self):
                if not self._host_ok():
                    return self._send(403, b"forbidden", "text/plain")
                u = urlparse(self.path)
                if u.path == "/":
                    if parse_qs(u.query).get("t", [""])[0] != srv.token:
                        return self._send(403, "请从托盘菜单「设置…」或 settings.bat 打开".encode(), "text/plain; charset=utf-8")
                    html = (WEB_DIR / "settings.html").read_bytes()
                    return self._send(200, html, "text/html; charset=utf-8", {
                        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                                   "script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'"})
                if u.path.startswith("/avatar/"):
                    key = u.path.split("/")[-1]
                    if re.fullmatch(r"[A-Za-z0-9_\-]{1,40}", key):
                        f = APP_DIR / "personas" / key / "avatar.svg"
                        if f.exists():
                            return self._send(200, f.read_bytes(), "image/svg+xml")
                    return self._send(404, b"", "text/plain")
                if u.path == "/api/state":
                    if not self._authed():
                        return self._json({"ok": False, "msg": "unauthorized"}, 401)
                    srv.last_ping = time.time()
                    try:
                        return self._json(srv.state())
                    except Exception as e:
                        log.exception("state")
                        return self._json({"ok": False, "msg": str(e)}, 500)
                if u.path == "/api/ping":
                    if not self._authed():
                        return self._json({"ok": False}, 401)
                    srv.last_ping = time.time()
                    st = srv.link.state() if srv.link and srv.link.ok else {}
                    return self._json({"ok": True, "mode": "app" if srv.app else "standalone",
                                       "ready": bool(srv.app and srv.app.ready),
                                       "game": bool(srv.link and srv.link.ok and srv.link.connected()),
                                       "in_game": bool(st.get("inGame"))})
                return self._send(404, b"not found", "text/plain")

            def do_POST(self):
                if not self._host_ok() or not self._authed():
                    return self._json({"ok": False, "msg": "unauthorized"}, 401)
                fn = routes.get(urlparse(self.path).path)
                if not fn:
                    return self._json({"ok": False, "msg": "not found"}, 404)
                n = int(self.headers.get("Content-Length") or 0)
                if n > 200_000:
                    return self._json({"ok": False, "msg": "too large"}, 413)
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                    srv.last_ping = time.time()
                    return self._json(fn(body))
                except Exception as e:
                    log.exception("设置页面请求失败 %s", self.path)
                    return self._json({"ok": False, "msg": f"{e.__class__.__name__}: {e}"}, 500)

        return H


def load_persona_original_prompt(p: Persona) -> str:
    """“嘴碎损友”= 当前角色原版 persona.toml 里的性格。"""
    from .config import load_toml

    try:
        return load_toml(p.dir / "persona.toml").get("system_prompt", "").strip()
    except Exception:
        return p.data.get("system_prompt", "").strip()


def run_standalone():
    """settings.bat：陪伴程序已经开着就直接打开它的设置页，否则自己起一个，页面关掉 2 分钟后自动退出。"""
    import httpx

    token = get_token()
    try:
        r = httpx.get(f"http://127.0.0.1:{PREFERRED_PORT}/api/ping", headers={"X-Token": token}, timeout=1.5)
        if r.status_code == 200 and r.json().get("ok"):
            open_window(f"http://127.0.0.1:{PREFERRED_PORT}/?t={token}")
            return
    except Exception:
        pass
    from .config import resolve_runtime_dir
    from .game_link import GameLink

    cfg = load_config()
    link = GameLink(resolve_runtime_dir(cfg["game"]))
    srv = SettingsServer(None, link)
    srv.start()
    srv.open()
    print(f"设置页面已打开：{srv.url}\n关掉设置窗口 2 分钟后本窗口自动退出。")
    while time.time() - srv.last_ping < 120:
        time.sleep(2)
