"""陪伴程序端到端测试：模拟 Ollama（流式 + 工具调用）、真实文件桥、假 TTS/播放器。"""
import json, sys, threading, time, tempfile, pathlib, http.server, socketserver
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
import numpy as np
from spiritpal.config import load_config, load_persona
from spiritpal.game_link import GameLink
from spiritpal.llm import LLM
from spiritpal.brain import Brain
from spiritpal.speaker import Speaker
from spiritpal.guides import GuideFinder, tokenize
from spiritpal.tts import NoTTS, clean_for_speech

REQUESTS = []

class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps({"models": [{"name": "qwen3.5:9b"}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        n = int(self.headers["Content-Length"]); req = json.loads(self.rfile.read(n)); REQUESTS.append(req)
        last = req["messages"][-1]["content"]
        system = req["messages"][0]["content"]
        if req.get("tools") and "怎么打" in last:
            chunks = [{"message": {"content": "", "tool_calls": [{"function": {"name": "search_guide", "arguments": {"query": "魔渊 打法"}}}]}, "done": True}]
        elif "攻略资料" in last or ("攻略资料（" in system and "怎么打" in last):
            chunks = [{"message": {"content": "【得意】"}}, {"message": {"content": "听好了大侠！魔渊二阶段会跳劈，"}}, {"message": {"content": "往他左边闪就行。"}, "done": True}]
        elif "游戏事件" in last:
            chunks = [{"message": {"content": "【得意】记下了记下了，第三次！"}, "done": True}]
        else:
            chunks = [{"message": {"content": "<think></think>【开心】"}}, {"message": {"content": "哎哟喂，大侠你终于理我啦！"}}, {"message": {"content": "今天想去哪儿挨揍"}}, {"message": {"content": "？"}, "done": True}]
        self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
        for c in chunks:
            self.wfile.write((json.dumps(c, ensure_ascii=False) + "\n").encode()); self.wfile.flush(); time.sleep(0.01)

class FakePlayer:
    playing = False; on_level = None
    def stop(self): pass
    def play(self, a, r): return True

def main():
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Fake); port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    rt = pathlib.Path(tempfile.mkdtemp())
    (rt / "state.json").write_text(json.dumps({"inGame": True, "map": "PBZ_Test", "hp": 300, "hpMax": 1000, "deaths": 2, "sessionMinutes": 15}))
    (rt / "events.jsonl").write_text("")
    cfg = load_config(); cfg["llm"]["base_url"] = f"http://127.0.0.1:{port}"
    cfg["llm"]["model"] = "qwen3.5:9b"   # 和假服务器的模型列表一致（本机 config.local.toml 可能选了别的）
    cfg["guides"]["web_search"] = False
    cfg["banter"]["chattiness"] = 1.0
    persona = load_persona("ayin")
    gdir = pathlib.Path(tempfile.mkdtemp()); (gdir / "boss.md").write_text("# 魔渊 打法\n二阶段跳劈往左闪，破防后处决。\n# 阿花\n新娘阿花怕火。\n", encoding="utf-8")
    cfg["guides"]["local_dir"] = str(gdir)
    link = GameLink(rt)
    spoken = []
    class UI:
        def subtitle(self, t, s): spoken.append(t)
        def speaking(self, on): pass
        def status(self, t): pass
        def user_text(self, t): pass
    llm = LLM(cfg["llm"]); assert llm.check() is None
    sp = Speaker(NoTTS(), FakePlayer(), link, UI())
    brain = Brain(cfg, persona, llm, GuideFinder(cfg["guides"], ROOT / "companion"), link, sp, pathlib.Path(tempfile.mkdtemp()), UI())

    def wait(n, timeout=15):
        t = time.time()
        while len(spoken) < n and time.time() - t < timeout: time.sleep(0.05)
        while sp.busy and time.time() - t < timeout: time.sleep(0.05)

    brain.user_said("阿萤你好")
    wait(2)
    print("闲聊:", spoken)
    assert spoken[0] == "哎哟喂，大侠你终于理我啦！" and spoken[1] == "今天想去哪儿挨揍？"
    sysmsg = REQUESTS[-1]["messages"][0]["content"]
    assert "30%" in sysmsg and "阿萤" in sysmsg and "PBZ_Test" in sysmsg
    assert REQUESTS[-1]["think"] is False and REQUESTS[-1]["tools"]

    # 默认 keyword 模式：不等模型调工具，先查资料塞进系统提示再答
    spoken.clear()
    brain.user_said("魔渊怎么打")
    wait(3)
    print("攻略(keyword):", spoken)
    assert "等我翻翻攻略本！" in spoken and any("左边闪" in s for s in spoken)
    assert "二阶段跳劈往左闪" in REQUESTS[-1]["messages"][0]["content"] and not REQUESTS[-1].get("tools")

    # tool 模式：交给模型调用 search_guide（老逻辑）
    brain.cfg["guides"]["trigger"] = "tool"
    spoken.clear()
    brain.user_said("魔渊怎么打")
    wait(3)
    print("攻略(tool):", spoken)
    assert "等我翻翻攻略本！" in spoken and any("左边闪" in s for s in spoken)
    assert "二阶段跳劈往左闪" in REQUESTS[-1]["messages"][-1]["content"]
    brain.cfg["guides"]["trigger"] = "keyword"

    # 话太多：闲聊最多 2 句；自创标签、括号动作、加粗都不念
    from spiritpal.brain import clean_spoken
    assert clean_spoken("**短刀**（掏出小本本）好用😀") == "短刀好用"

    spoken.clear()
    with open(rt / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "player_died", "deaths": 3, "seq": 1}) + "\n")
    for ev in link.poll_events(): brain.game_event(ev)
    wait(1)
    print("死亡吐槽:", spoken)
    assert spoken == ["记下了记下了，第三次！"]
    assert "第 3 次死亡" in REQUESTS[-1]["messages"][-1]["content"]

    inbox = (rt / "inbox.txt").read_text(encoding="utf-8").splitlines()
    print("发给游戏的指令:", inbox[:6], "...共", len(inbox))
    assert inbox[0].startswith("#epoch") and any(l.startswith("say\t记下了") for l in inbox)
    assert any(l == "emote\tsmug" for l in inbox) and any(l.startswith("talk\t1") for l in inbox)

    # inbox 轮转：游戏确认后清空
    ep = inbox[0].split("\t")[1]
    for i in range(70): link.send("ping")
    (rt / "ack.txt").write_text(f"{ep}\t{link._lines}")
    link.send("say", "新的一轮")
    new = (rt / "inbox.txt").read_text(encoding="utf-8").splitlines()
    assert new[0] != inbox[0] and new[1] == "say\t新的一轮", new[:2]

    assert clean_for_speech("（叉腰）哼～大侠😀 **厉害**") == "哼大侠 厉害"
    print("PASS companion e2e")

main()
