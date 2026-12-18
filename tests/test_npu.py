"""英特尔 NPU 加速：没有 NPU、没装 OpenVINO 的电脑（包括 CI）上，各处都要安静地退回原来的方式；
NPU 那条路上的纯逻辑（补齐后剪掉多出的声音、流式扣下工具调用、OpenAI 兼容服务、攻略语义合并、设置页开关）单独测。"""
import json
import os
import pathlib
import sys
import threading

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "companion"))

from spiritpal import npu, stt  # noqa: E402
from spiritpal.guides import GuideFinder, Passage  # noqa: E402
from spiritpal.llm import LLM, _seconds  # noqa: E402
from spiritpal.npu_llm import StreamFilter, serve, split_tools, to_history  # noqa: E402
from spiritpal.tts import KokoroOV, _load_kokoro_ov  # noqa: E402


def test_kokoro_static_crop():
    """NPU 版把音素补到 512 个；念完按预测时长剪掉补出来的那段（照抄 OpenVINO GenAI 官方做法）。"""

    class Req:
        def infer(self, feed):
            self.feed = feed

        def get_output_tensor(self, i):
            class T:
                pass
            t = T()
            if i == 0:
                t.data = np.ones(1000, dtype=np.float32)
            else:   # 前 4 个（真音素 + 首尾）各 10 帧，补齐的 6 个各 15 帧 → 留 40/130
                t.data = np.array([10, 10, 10, 10, 15, 15, 15, 15, 15, 15], dtype=np.int64)
            return t

    k = KokoroOV.__new__(KokoroOV)
    k.vocab, k.ctx, k.names, k.static, k.has_dur = {"a": 5, "b": 6}, 10, ["input_ids", "ref_s", "speed"], True, True
    k.req, k.lock = Req(), threading.Lock()
    wave = k.infer("ab", np.zeros(256, dtype=np.float32), 1.1)
    ids = k.req.feed["input_ids"]
    assert ids.shape == (1, 10) and ids[0, :4].tolist() == [0, 5, 6, 0] and (ids[0, 4:] == KokoroOV.PAD_ID).all(), ids
    assert k.req.feed["ref_s"].shape == (1, 256)
    assert abs(len(wave) - int(1000 * 40 / 130)) <= 1, len(wave)
    # 动态形状（CPU）：不补不剪
    k.static = False
    assert len(k.infer("ab", np.zeros(256), 1.0)) == 1000
    assert k.req.feed["input_ids"].shape == (1, 4)
    print("PASS kokoro static crop")


def test_kokoro_npu_not_ready():
    try:
        _load_kokoro_ov({})
    except RuntimeError as e:
        assert "npu.bat" in str(e) or "NPU" in str(e), e
    else:
        raise AssertionError("模型没准备好时应该报错（调用方会退回 CPU）")
    print("PASS kokoro npu not ready")


def test_stt_falls_back():
    """语音识别选了 NPU 但用不了：退回 CPU 版 SenseVoice，而且 device 不能把 "npu" 传给 FunASR。"""
    seen = {}

    class FakeSV:
        def __init__(self, cfg, hint=""):
            seen["sv"] = cfg.get("device")

    old = stt.SenseVoiceSTT
    stt.SenseVoiceSTT = FakeSV
    try:
        r = stt.build_stt({"engine": "sensevoice", "device": "npu"})
    finally:
        stt.SenseVoiceSTT = old
    assert isinstance(r, FakeSV) and seen["sv"] == "npu", seen   # FakeSV 收到原样配置；真类里会把 npu 换成 cpu
    src = pathlib.Path(stt.__file__).read_text(encoding="utf-8")
    assert 'device in ("auto", "npu")' in src and 'if device == "npu":' in src
    print("PASS stt falls back")


def test_npu_status_without_openvino():
    s = npu.status()
    assert set(s) >= {"openvino", "npu", "tts", "stt", "guides", "llm"}
    if not s["openvino"]:
        assert not npu.has_npu() and "npu.bat" in npu.summary()
    assert os.environ.get("OPENVINO_TELEMETRY_OPTOUT") == "1", "OpenVINO 的使用统计要关掉"
    print("PASS npu status")


def test_llm_npu_provider():
    llm = LLM({"provider": "npu", "keep_alive": "10m"})
    assert llm.base == "http://127.0.0.1:8011/v1" and not llm.remote and llm.provider == "npu"
    assert llm.can_see() is False, "NPU 上的模型看不了图，别把截图发过去"
    assert llm._extra == {"chat_template_kwargs": {"enable_thinking": False}}
    cmd = llm._launch_cmd()
    assert cmd[1:3] == ["-m", "spiritpal.npu_llm"] and "--parent" in cmd and cmd[cmd.index("--idle") + 1] == "600", cmd
    assert not llm._local(), "显存保护只管 Ollama，NPU 不占显存"
    assert _seconds("2h") == 7200 and _seconds("-1") == 0
    if not npu.ready(npu.LLM_DIR):   # 模型没准备好：不去拉起服务，check 给出能看懂的提示
        assert llm.ensure_server(wait=0.1) is False
        assert "npu.bat" in (llm.check() or ""), llm.check()
    print("PASS llm npu provider")


def test_stream_filter():
    f = StreamFilter()
    out = ""
    for p in ["你好", "<thi", "nk>想想</th", "ink>\n", "大侠", "，查一下", "<tool", "_call>\n{\"name\": \"search_guide\", ",
              "\"arguments\": {\"query\": \"庞镇\"}}\n</tool_call>"]:
        out += f.feed(p)
    rest, calls = f.finish()
    assert out + rest == "你好大侠，查一下", repr(out + rest)
    assert calls == [{"name": "search_guide", "arguments": {"query": "庞镇"}}], calls
    # 一个 "<" 不是标签：最后要吐出来
    f = StreamFilter()
    out = f.feed("1<2")
    rest, calls = f.finish()
    assert out + rest == "1<2" and not calls
    text, calls = split_tools('好的<tool_call>{"name":"a","arguments":{"q":1}}</tool_call>')
    assert text == "好的" and calls[0]["name"] == "a"
    h = to_history([{"role": "assistant", "content": None,
                     "tool_calls": [{"id": "1", "function": {"name": "a", "arguments": "{\"q\": 1}"}}]},
                    {"role": "user", "content": [{"type": "text", "text": "看看"}, {"type": "image_url", "image_url": {}}]}])
    assert h[0]["tool_calls"][0]["function"]["arguments"] == {"q": 1} and h[1]["content"] == "看看", h
    print("PASS stream filter")


class FakeEngine:
    name = "qwen3-4b"

    def __init__(self, pieces):
        self.pieces = pieces
        self.lock = threading.Lock()
        self.last_used = 0
        self.got = None

    def generate(self, messages, tools, max_tokens, temperature, think, on_text):
        self.got = dict(messages=messages, tools=tools, max_tokens=max_tokens, think=think)
        for p in self.pieces:
            on_text(p)


def test_server_with_llm_client():
    """陪伴程序的 LLM 客户端（OpenAI 兼容那条路）直接连 NPU 小服务：流式出字、工具调用、/models 都要通。"""
    eng = FakeEngine(["大侠", "，我查查", "<tool_call>{\"name\": \"search_guide\", \"arguments\": {\"query\": \"庞镇\"}}</tool_call>"])
    srv = serve(eng, 0)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        llm = LLM({"provider": "openai", "base_url": f"http://127.0.0.1:{port}/v1", "model": "qwen3-4b"})
        assert llm.check() is None, llm.check()
        tools = [{"type": "function", "function": {"name": "search_guide", "parameters": {}}}]
        chunks = list(llm.stream([{"role": "user", "content": "庞镇怎么打"}], tools=tools, max_tokens=50))
        text = "".join(c.text for c in chunks)
        calls = [tc for c in chunks for tc in c.tool_calls]
        assert text == "大侠，我查查", repr(text)
        assert calls == [{"name": "search_guide", "arguments": {"query": "庞镇"}}], calls
        assert eng.got["tools"] == tools and eng.got["max_tokens"] == 50 and eng.got["think"] is False
        eng.pieces = ["好的。"]
        assert llm.complete([{"role": "user", "content": "嗯"}]) == "好的。"
        import httpx

        r = httpx.post(f"http://127.0.0.1:{port}/v1/chat/completions",
                       json={"messages": [{"role": "user", "content": "x"}], "stream": False}, timeout=5)
        assert r.json()["choices"][0]["message"]["content"] == "好的。", r.text
    finally:
        srv.shutdown()
    print("PASS server with llm client")


def test_guides_semantic_merge():
    """关键词没找准、意思找准了：意思最像的那段排第一，而且算“找到了”（不再去联网）。"""
    folder = pathlib.Path(__file__).resolve().parents[1] / "companion" / "guides"
    g = GuideFinder({"local_dir": str(folder), "web_search": False}, folder.parent)
    assert g.semantic is None, "没开语义搜索时不该建"
    target = Passage("x", "梅谷湖·双生剑姬", "她会分出两个身子，先打左边那个。")

    class FakeSem:
        def search(self, q, k=3):
            return [(0.72, target), (0.4, Passage("y", "无关", "无关"))]

    g.semantic = FakeSem()
    text, ok = g.lookup_scored("那个会分身的女的怎么打")
    assert ok and "双生剑姬" in text and "无关" not in text, text
    g.semantic = type("S", (), {"search": lambda self, q, k=3: [(0.3, target)]})()
    text, _ = g.lookup_scored("那个会分身的女的怎么打")
    assert "双生剑姬" not in text, "相似度太低的不要"
    print("PASS guides semantic merge")


def test_config_and_settings_keys():
    import tomllib

    cfg = tomllib.loads((pathlib.Path(__file__).resolve().parents[1] / "companion" / "config.toml").read_text(encoding="utf-8"))
    assert cfg["guides"]["semantic"] is False and cfg["tts"]["kokoro"]["device"] == "cpu" and cfg["stt"]["device"] == "cpu"
    assert "npu" in cfg, "要有 [npu] 段"
    src = (pathlib.Path(__file__).resolve().parents[1] / "companion" / "spiritpal" / "settings_ui.py").read_text(encoding="utf-8")
    for k in ('("npu", "英特尔 NPU")', '"tts.kokoro.device"', '"stt.device"', '"guides.semantic"', "_npu_prepare"):
        assert k in src, k
    bat = (pathlib.Path(__file__).resolve().parents[1] / "companion" / "npu.bat").read_bytes()
    assert b"\r\n" in bat and b"--npu-setup" in bat, "npu.bat 要 CRLF，并且调用 --npu-setup"
    print("PASS config and settings keys")


def test_settings_roundtrip():
    """设置页：打开开关、选英特尔 NPU，保存出来的配置对；关掉时 npu 改回 cpu。"""
    import importlib.util
    import shutil
    import tempfile

    if importlib.util.find_spec("PySide6") is None:
        print("SKIP settings roundtrip（没装 PySide6）")
        return
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print(f"SKIP settings roundtrip（PySide6 用不了：{e}）")
        return

    from spiritpal import settings_ui as su
    from spiritpal.settings_store import SettingsStore

    app = QApplication.instance() or QApplication([])
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        shutil.copy(pathlib.Path(su.APP_DIR) / "config.toml", tmp / "config.toml")
        w = su.SettingsWindow()
        w.store = SettingsStore(tmp)
        w.seg_where.set_value("npu")
        w.t_npu_tts.setChecked(True)
        w.t_npu_stt.setChecked(True)
        w.t_npu_guides.setChecked(True)
        w._collect_app()
        st = w.store
        assert st.get("llm.provider") == "npu" and st.get("tts.kokoro.device") == "npu"
        assert st.get("stt.device") == "npu" and st.get("guides.semantic") is True
        w._mind_vis()
        assert w.row_local.isHidden() and not w.row_npu_llm.isHidden(), "选 NPU 时藏起 Ollama 模型行、显示 NPU 说明"
        w.seg_where.set_value("local")
        w.t_npu_tts.setChecked(False)
        w.t_npu_stt.setChecked(False)
        w._collect_app()
        assert st.get("llm.provider") == "ollama" and st.get("tts.kokoro.device") == "cpu" and st.get("stt.device") == "cpu"
        # 后台“准备模型”把开关写进了文件：设置页要跟着打开，不然再点保存又写回关着
        disk = SettingsStore(tmp)
        disk.set("tts.kokoro.device", "npu")
        disk.set("guides.semantic", True)
        disk.save_app()
        w.t_npu_guides.setChecked(False)
        w._collect_app()
        assert w._npu_sync_switches() is True
        assert w.t_npu_tts.isChecked() and w.t_npu_guides.isChecked() and not w.t_npu_stt.isChecked()
        w._collect_app()
        assert st.get("tts.kokoro.device") == "npu" and st.get("guides.semantic") is True
        assert w._npu_sync_switches() is False
        w.close()
        app.processEvents()
        # 开关动画属性曾经叫 pos，和 QWidget 的位置撞名：一拨开关它就跳到这一行左上角
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget
        import time

        box = QWidget()
        lay = QHBoxLayout(box)
        lay.addWidget(QLabel("语音合成用 NPU"))
        t = su.Toggle(False)
        lay.addWidget(t)
        box.show()
        app.processEvents()
        x0 = t.geometry().x()
        t.setChecked(True)
        end = time.time() + 0.4
        while time.time() < end:
            app.processEvents()
        assert t.geometry().x() == x0 and t.get_pos() == 1.0, (x0, t.geometry(), t.get_pos())
        box.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS settings roundtrip")


def test_setup_installs_and_enables():
    """“准备模型”一条龙：缺组件先自己装；准备好的几项开关写进 config.local.toml（没有 NPU 时语音两项不开）。"""
    import shutil
    import tempfile

    calls = []
    old = (npu._pip, npu._missing, npu.has_npu, npu.ready, npu.subprocess.run)
    try:
        npu._missing = lambda m: True
        npu._pip = lambda args, say=print: calls.append(args) or True

        class R:
            returncode = 0
        npu.subprocess.run = lambda *a, **k: R()
        assert npu.ensure_deps(say=lambda *_: None)
        assert calls and calls[0][0] == "-r" and calls[0][1].endswith("requirements-npu.txt"), calls
        npu._pip = lambda args, say=print: False
        assert not npu.ensure_deps(say=lambda *_: None)
        npu.subprocess.run = old[4]

        tmp = pathlib.Path(tempfile.mkdtemp())
        shutil.copy(pathlib.Path(__file__).resolve().parents[1] / "companion" / "config.toml", tmp / "config.toml")
        npu.ready = lambda name, cfg=None: name != npu.SENSEVOICE_DIR   # 语音识别没准备好
        npu.has_npu = lambda: False
        assert npu.enable_switches(["tts", "stt", "guides", "llm"], app_dir=tmp, say=lambda *_: None) == ["guides"]
        npu.has_npu = lambda: True
        assert npu.enable_switches(["tts", "stt", "guides"], app_dir=tmp, say=lambda *_: None) == ["tts", "guides"]
        from spiritpal.settings_store import SettingsStore
        st = SettingsStore(tmp)
        assert st.get("tts.kokoro.device") == "npu" and st.get("guides.semantic") is True
        assert st.get("stt.device") != "npu" and st.get("llm.provider") != "npu"   # 大模型不自动换
        shutil.rmtree(tmp, ignore_errors=True)
    finally:
        npu._pip, npu._missing, npu.has_npu, npu.ready, npu.subprocess.run = old
    print("PASS setup installs and enables")


def test_prepare_survives_gbk_console():
    """12-18 实机：中文 Windows 上打印 ✗ 时报 UnicodeEncodeError，整个准备过程直接退出，后面几样都没做。"""
    done = []
    old = dict(npu.PREPARERS)
    try:
        def bad(cfg):
            raise RuntimeError("转换失败")
        npu.PREPARERS.update({"tts": bad, "stt": lambda cfg: done.append("stt") or "ok", "guides": lambda cfg: done.append("guides") or "ok"})

        def gbk_say(msg):
            msg.encode("gbk")   # ✓/✗ 在 GBK 里编不了
        assert npu.prepare(["tts", "stt", "guides"], {}, say=gbk_say) is False
        assert done == ["stt", "guides"], done
    finally:
        npu.PREPARERS.clear()
        npu.PREPARERS.update(old)
    env = npu.utf8_env()
    assert env["PYTHONUTF8"] == "1" and env["PYTHONIOENCODING"] == "utf-8"
    bat = (pathlib.Path(__file__).resolve().parents[1] / "companion" / "npu.bat").read_bytes()
    assert b"set PYTHONUTF8=1" in bat
    print("PASS prepare survives gbk console")


def test_sensevoice_static_for_npu():
    """12-18 实机：NPU 编译动态长度的 SenseVoice 失败。改成固定约 10 秒一段：帧数算法和 GenAI 新版一致，补静音、超长切段。"""
    assert npu.sv_static_frames(10) == 172 and npu.sv_static_frames(30) == 508   # 和 GenAI static_model.cpp 算出来的一样
    n = npu.sv_samples_for_frames(172)
    assert npu.sv_frames(n) == 172 and npu.sv_frames(n + 1) == 173

    calls = []

    class Res:
        def __init__(self, t, emo):
            self.texts, self.metadata = [t], [{"emotion": emo}]

    class Pipe:
        def generate(self, audio, **kw):
            calls.append(len(audio))
            return Res(f"<|zh|>第{len(calls)}段", "HAPPY" if len(calls) == 1 else "ANGRY")

    sv = stt.SenseVoiceNPU.__new__(stt.SenseVoiceNPU)
    sv.window, sv.pipe, sv.language, sv.last_emotion = 8000, Pipe(), "zh", None
    out = sv.transcribe(np.ones(20000, dtype=np.float32))   # 8000 + 8000 + 4000（不到 0.3 秒，丢掉）
    assert calls == [8000, 8000] and out == "第1段第2段", (calls, out)
    assert sv.last_emotion == stt.EMOTION_ZH["HAPPY"]

    try:
        import openvino as ov
        from openvino import opset13 as ops
    except ImportError:
        print("PASS sensevoice static（没装 OpenVINO，跳过模型改形状）")
        return
    import shutil
    import tempfile

    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        src = tmp / npu.SENSEVOICE_DIR
        src.mkdir()
        feats = ops.parameter([-1, -1, 560], ov.Type.f32, name="input_features")
        lens = ops.parameter([-1], ov.Type.i64, name="speech_lengths")
        lang = ops.parameter([-1], ov.Type.i64, name="language")
        tn = ops.parameter([-1], ov.Type.i64, name="textnorm")
        s = ops.reduce_sum(feats, ops.constant(np.array([2], dtype=np.int64)), False)
        m = ov.Model([s, lens, lang, tn], [feats, lens, lang, tn], "fake_sv")
        ov.save_model(m, str(src / "openvino_model.xml"))
        (src / "am.mvn").write_text("x")
        (src / "config.json").write_text("{}")
        npu._mark_ok(src, {})
        cfg = {"models_dir": str(tmp)}
        old = npu.model_path
        npu.model_path = lambda name, cfg=None: tmp / name
        try:
            out = npu.build_sensevoice_static(cfg)
            mt = (out / ".ok").stat().st_mtime_ns
            assert npu.build_sensevoice_static(cfg) == out and (out / ".ok").stat().st_mtime_ns == mt, "第二次不用重做"
        finally:
            npu.model_path = old
        got = ov.Core().read_model(str(out / "openvino_model.xml"))
        shp = {i.get_any_name(): i.get_partial_shape() for i in got.inputs}
        assert shp["input_features"].is_static and shp["input_features"].to_shape() == ov.Shape([1, 172, 560]), shp
        assert all(shp[k].is_static for k in shp)
        assert (out / "am.mvn").exists() and (out / "config.json").exists()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS sensevoice static for npu")


if __name__ == "__main__":
    test_kokoro_static_crop()
    test_kokoro_npu_not_ready()
    test_stt_falls_back()
    test_npu_status_without_openvino()
    test_llm_npu_provider()
    test_stream_filter()
    test_server_with_llm_client()
    test_guides_semantic_merge()
    test_config_and_settings_keys()
    test_settings_roundtrip()
    test_setup_installs_and_enables()
    test_prepare_survives_gbk_console()
    test_sensevoice_static_for_npu()
