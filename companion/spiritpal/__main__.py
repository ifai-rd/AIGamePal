"""SpiritPal 灵伴 · 桌面陪伴程序入口。

python -m spiritpal            正常启动（悬浮立绘 + 托盘 + 按键说话）
python -m spiritpal --check    检查环境（Ollama、模型、麦克风、游戏目录）
python -m spiritpal --voices   试听 Kokoro 中文女声，挑一个喜欢的
python -m spiritpal --console  不开界面，在命令行里打字聊天（调试用）
"""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from pathlib import Path

from .config import APP_DIR, load_config, load_persona, resolve_runtime_dir

log = logging.getLogger("spiritpal")


def setup_logging():
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(fmt)
    root.addHandler(h)
    fh = logging.FileHandler(APP_DIR / "spiritpal.log", encoding="utf-8", mode="w")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    for noisy in ("httpx", "httpcore", "faster_whisper", "urllib3", "phonemizer", "jieba"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def cmd_check(cfg, persona):
    from .llm import LLM

    ok = True
    print(f"角色：{persona.name}（{persona.dir}）")
    rt = resolve_runtime_dir(cfg["game"])
    if rt and rt.exists():
        print(f"[✓] 找到游戏 mod 通信目录：{rt}")
    else:
        ok = False
        print(f"[✗] 没找到游戏 mod 的 runtime 目录（{rt}）。先装游戏内 mod，或在 config.toml 填 game_dir / runtime_dir。")
    err = LLM(cfg["llm"]).check()
    print("[✓] 本地大模型可用" if not err else f"[✗] {err}")
    ok &= not err
    try:
        import sounddevice as sd

        print(f"[✓] 默认麦克风：{sd.query_devices(kind='input')['name']}")
        print(f"[✓] 默认扬声器：{sd.query_devices(kind='output')['name']}")
    except Exception as e:
        ok = False
        print(f"[✗] 音频设备异常：{e}")
    for mod, why in [("funasr", "语音识别 SenseVoice"), ("faster_whisper", "语音识别 Whisper（备用，可选）"), ("kokoro", "Kokoro 语音（可选）"), ("PySide6", "悬浮立绘"),
                     ("pynput", "快捷键"), ("ddgs", "联网搜攻略（可选）")]:
        try:
            __import__(mod)
            print(f"[✓] {why}：{mod}")
        except ImportError:
            print(f"[{'!' if '可选' in why else '✗'}] {why}：没装 {mod}")
    print("\n一切正常，可以启动了！" if ok else "\n有问题的项按提示处理后再试。")


def cmd_model(args) -> int:
    from .model_import import ModelError, import_model
    from .settings_store import SettingsStore

    st = SettingsStore()
    rd = st.runtime_dir()
    if not rd or not rd.parent.exists():
        print("没找到游戏 mod 目录。先装好游戏内 mod，或在 config.local.toml 的 [game] 填 game_dir。")
        return 1
    vals = st.load_game()
    if args.reset_model:
        vals["Model"] = ""
        st.save_game(vals)
        print("已换回默认小精灵（游戏里 2 秒内生效）")
        return 0
    try:
        stats = import_model(args.import_model, rd / "model.txt", args.model_size, args.model_yaw)
    except (ModelError, OSError, KeyError, ValueError) as e:
        print(f"导入失败：{e}")
        return 1
    vals["Model"] = f"custom:{int(time.time())}"
    st.save_game(vals)
    print(f"已导入：{stats['vertices']} 个顶点、{stats['triangles']} 个三角形、{stats['colors']} 种颜色，部件 {', '.join(stats['groups'])}")
    print("游戏开着的话 2 秒内换上；没开就下次进游戏生效。换回默认：python -m spiritpal --reset-model")
    return 0


def cmd_voices(cfg, persona):
    from .audio import Player
    from .tts import KokoroTTS

    player = Player(cfg["tts"].get("output_device", ""))
    base = dict(persona.get("voice", default={}) or {})
    for i in range(1, 100):
        v = f"zf_{i:03d}"
        try:
            t = KokoroTTS(cfg["tts"].get("kokoro", {}), {**base, "kokoro_voice": v}) if i == 1 else t
            t.voice = v
            audio, rate = t.synth(f"大侠，我是{v[-3:]}号，今天也要努力别死哦！")
        except Exception as e:
            print(f"{v} 失败：{e}")
            continue
        print(f"正在播放 {v}  （Ctrl+C 停止）")
        player.play(audio, rate)
        time.sleep(0.3)


class App:
    def __init__(self, cfg, persona, ui_enabled=True):
        from .audio import Player, Recorder
        from .game_link import GameLink

        self.cfg, self.persona = cfg, persona
        self.link = GameLink(resolve_runtime_dir(cfg["game"]))
        if not self.link.ok:
            log.warning("没找到游戏 mod 通信目录，先以“只有桌面立绘”的模式运行。装好 mod 后重启本程序。")
        self.recorder = Recorder(cfg["stt"].get("input_device", ""))
        self.player = Player(cfg["tts"].get("output_device", ""), float(cfg["tts"].get("volume", 1.0)))
        self.bus = None
        self.stt = self.brain = self.speaker = None
        self.ready = False
        self.was_connected = False

    def load_models(self):
        """耗时加载放后台线程：Whisper、TTS、大模型预热。"""
        from .brain import Brain
        from .guides import GuideFinder
        from .llm import LLM
        from .speaker import Speaker
        from .stt import build_stt
        from .tts import build_tts

        ui = self.bus
        try:
            if ui: ui.status("加载语音识别…")
            try:
                self.stt = build_stt(self.cfg["stt"], extra_hint=self.persona.name)
            except Exception as e:
                log.error("语音识别加载失败（只能打字聊天）：%s", e)
            if ui: ui.status("加载语音合成…")
            tts = build_tts(self.cfg["tts"], self.persona.get("voice", default={}) or {})
            self.speaker = Speaker(tts, self.player, self.link, ui)
            llm = LLM(self.cfg["llm"])
            err = llm.check()
            if err:
                log.error(err)
                if ui: ui.status(err[:40])
            guides = GuideFinder(self.cfg["guides"], APP_DIR)
            self.brain = Brain(self.cfg, self.persona, llm, guides, self.link, self.speaker, APP_DIR, ui)
            if ui: ui.status("预热大模型…")
            try:
                llm.complete([{"role": "user", "content": "你好"}], max_tokens=1)
            except Exception:
                pass
            self.ready = True
            if ui: ui.status("")
            self.brain.memory.data["sessions"] = self.brain.memory.data.get("sessions", 0) + 1
            self.brain.memory.save()
            self.brain.game_event({"type": "session_start"})
            log.info("准备就绪！按住 [%s] 说话。", self.cfg["hotkeys"].get("push_to_talk"))
        except Exception:
            log.exception("初始化失败")
            if ui: ui.status("初始化失败，看 spiritpal.log")

    # ------------------------------------------------------------ 按键说话
    def ptt_down(self):
        if not self.ready:
            return
        self.brain.interrupt()
        try:
            self.recorder.start()
        except Exception as e:
            log.error("麦克风打不开：%s", e)
            return
        if self.bus: self.bus.listening(True)
        self.link.emote("surprised")

    def ptt_up(self):
        if not self.ready:
            return
        audio = self.recorder.stop()
        if self.bus: self.bus.listening(False)
        threading.Thread(target=self._transcribe, args=(audio,), daemon=True).start()

    def _transcribe(self, audio):
        if not self.stt:
            return
        if self.bus: self.bus.status("识别中…")
        try:
            text = self.stt.transcribe(audio)
        except Exception as e:
            log.warning("识别失败：%s", e)
            text = ""
        if self.bus: self.bus.status("")
        if text:
            emo = getattr(self.stt, "last_emotion", None)
            log.info("你：%s%s", text, f"（语气：{emo}）" if emo else "")
            self.brain.user_said(text, emotion=emo)
        elif self.bus:
            self.bus.status("没听清，再说一次？")

    def typed(self, text):
        if self.ready and text:
            log.info("你（打字）：%s", text)
            self.brain.user_said(text)

    # ------------------------------------------------------------ 游戏事件
    def pump(self):
        if not self.ready:
            return
        conn = self.link.connected()
        if conn and not self.was_connected:
            log.info("已连上游戏！")
            colors = self.persona.get("colors", default=None)
            self.link.set_persona(self.persona.name, colors)
        self.was_connected = conn
        for ev in self.link.poll_events():
            log.info("游戏事件：%s", ev)
            self.brain.game_event(ev)


def run_gui(cfg, persona):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .hotkey import Hotkeys
    from .overlay import AvatarWindow, ChatInput, UiBus, make_tray

    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    app = App(cfg, persona)
    bus = UiBus()
    app.bus = bus
    app.player.on_level = bus.level

    win = AvatarWindow(persona, cfg["overlay"], bus) if cfg["overlay"].get("enabled", True) else None
    if win:
        win.show()
    chat = ChatInput(app.typed)
    chat.setPlaceholderText(f"跟{persona.name}说点什么…（回车发送，Esc 取消）")

    def toggle_overlay():
        if win:
            win.setVisible(not win.isVisible())

    def toggle_mute():
        if app.speaker:
            app.speaker.muted = not app.speaker.muted
            bus.status("已静音" if app.speaker.muted else "")

    def toggle_banter():
        if app.brain:
            app.brain.set_banter(not app.brain.banter_on)
            bus.status("主动吐槽：开" if app.brain.banter_on else "主动吐槽：关")

    def stop_talking():
        if app.brain:
            app.brain.interrupt()

    # pynput 回调在别的线程，切回界面线程
    def on_ui(fn):
        return lambda: bus.call_soon(fn)

    hk = cfg["hotkeys"]
    keys = Hotkeys(hk, app.ptt_down, app.ptt_up, {
        hk.get("type_chat", ""): on_ui(chat.popup),
        hk.get("stop_talking", ""): stop_talking,
        hk.get("toggle_banter", ""): on_ui(toggle_banter),
    })
    keys.start()

    def open_settings_window():
        # 设置页面：外观类改动实时同步到游戏；角色/声音/模型/按键保存后自动重启本程序
        from .settings_ui import open_settings

        def restart():
            import subprocess
            subprocess.Popen([sys.executable, "-m", "spiritpal"], cwd=str(APP_DIR))
            qapp.quit()

        qapp._settings_win = open_settings(on_restart=restart)

    tray = make_tray(qapp, persona, {
        "设置…": open_settings_window,
        "打字聊天": chat.popup,
        "显示/隐藏立绘": toggle_overlay,
        "静音/取消静音": toggle_mute,
        "主动吐槽 开/关": toggle_banter,
        "让她闭嘴": stop_talking,
        "-": None,
        "退出": qapp.quit,
    })
    tray.showMessage("灵伴 SpiritPal", f"{persona.name}正在醒来…按住 {hk.get('push_to_talk')} 跟她说话")

    timer = QTimer()
    timer.timeout.connect(app.pump)
    timer.start(200)
    threading.Thread(target=app.load_models, daemon=True).start()
    sys.exit(qapp.exec())


def run_console(cfg, persona):
    app = App(cfg, persona)
    app.load_models()
    print(f"命令行模式：直接输入文字和{persona.name}聊天，输入 q 退出。")
    stop = threading.Event()

    def pump_loop():
        while not stop.is_set():
            app.pump()
            time.sleep(0.2)

    threading.Thread(target=pump_loop, daemon=True).start()
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if line.lower() in ("q", "quit", "exit"):
            break
        app.typed(line)
    stop.set()


def apply_perf(perf: dict):
    """让陪伴程序给游戏让路：限制语音模型用的 CPU 线程数，进程优先级调低。
    必须在加载 PyTorch / 语音模型之前调用（线程数环境变量只在库初始化时读取）。"""
    import os

    threads = int(perf.get("cpu_threads", 4) or 0)
    if threads > 0:
        for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            os.environ.setdefault(var, str(threads))
        try:
            import torch  # noqa: F401  已装才设置；没装就跳过

            torch.set_num_threads(threads)
        except Exception:  # noqa: BLE001
            pass
    low = bool(perf.get("low_priority", True))
    if low:
        try:
            if sys.platform == "win32":
                import ctypes

                BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
                ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)
            else:
                os.nice(5)
        except Exception:  # noqa: BLE001
            low = False
    logging.getLogger("spiritpal").info("性能：推理线程 %s，低优先级 %s", threads or "不限", low)


def main():
    ap = argparse.ArgumentParser(prog="spiritpal")
    ap.add_argument("--config", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--voices", action="store_true")
    ap.add_argument("--console", action="store_true")
    ap.add_argument("--import-model", metavar="文件", help="把 .glb/.gltf/.obj 模型换到游戏里的精灵身上")
    ap.add_argument("--model-size", type=float, default=30.0, help="模型最长边缩放到多少厘米（默认 30）")
    ap.add_argument("--model-yaw", type=float, default=0.0, help="朝向修正角度（0/90/180/270）")
    ap.add_argument("--reset-model", action="store_true", help="换回默认小精灵")
    args = ap.parse_args()
    setup_logging()
    cfg = load_config(args.config)
    persona = load_persona(cfg["persona"].get("name", "ayin"))
    if not args.check:
        apply_perf(cfg.get("perf", {}) or {})
    if args.import_model or args.reset_model:
        raise SystemExit(cmd_model(args))
    if args.check:
        cmd_check(cfg, persona)
    elif args.voices:
        cmd_voices(cfg, persona)
    elif args.console:
        run_console(cfg, persona)
    else:
        run_gui(cfg, persona)


if __name__ == "__main__":
    main()
