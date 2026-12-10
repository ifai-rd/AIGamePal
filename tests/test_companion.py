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
VISION = {"on": True}

class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps({"models": [{"name": "qwen3.5:4b"}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        n = int(self.headers["Content-Length"]); req = json.loads(self.rfile.read(n))
        if self.path == "/api/show":
            caps = ["completion", "vision"] if VISION["on"] else ["completion", "tools"]
            body = json.dumps({"capabilities": caps}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)
            return
        REQUESTS.append(req)
        last = req["messages"][-1]["content"]
        system = req["messages"][0]["content"]
        if req.get("tools") and "记住" in last:
            chunks = [{"message": {"content": "", "tool_calls": [{"function": {"name": "remember", "arguments": {"fact": "玩家喜欢用双刀"}}}]}, "done": True}]
        elif req["messages"][-1].get("images"):
            chunks = [{"message": {"content": "【惊讶】我看到你只剩三成血了！快喝药。"}, "done": True}]
        elif "【今日战报】" in system:
            chunks = [{"message": {"content": "【得意】今天玩了十五分钟。死了两次。还没打赢谁。本萤给你打个及格分！"}, "done": True}]
        elif "【没查到资料】" in system:
            chunks = [{"message": {"content": "【难过】本萤的小本本上没记这个呢。去 B 站搜搜吧！影刹会幻影连招，在断魂崖枯树下有宝箱。"}, "done": True}]
        elif "【攻略资料" in system:
            chunks = [{"message": {"content": "【得意】"}}, {"message": {"content": "听好了大侠！魔渊二阶段会跳劈，"}}, {"message": {"content": "往他左边闪就行。"}, "done": True}]
        elif "游戏事件" in last:
            chunks = [{"message": {"content": "【得意】记下了记下了，第三次！"}, "done": True}]
        elif "话痨测试" in last:
            chunks = [{"message": {"content": "【叹气】哎哟喂？大侠你可算来了。本萤等得灯都快灭了。**今天**去哪儿？（叉腰）我还有好多话。再说一句。"}, "done": True}]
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

    spoken.clear()
    brain.user_said("魔渊二阶段怎么打")
    wait(2)
    print("攻略:", spoken)
    assert any("左边闪" in s for s in spoken)
    req = REQUESTS[-1]
    assert "二阶段跳劈往左闪" in req["messages"][0]["content"] and not req.get("tools")   # 程序先查，不靠模型调工具

    # 查不到：不准编，只说一两句承认没查到（模型硬编的第三句被截掉）
    spoken.clear()
    brain.user_said("影刹怎么打")
    wait(1)
    time.sleep(0.5)
    print("查不到:", spoken)
    assert "【没查到资料】" in REQUESTS[-1]["messages"][0]["content"]
    assert spoken == ["本萤的小本本上没记这个呢。", "去 B 站搜搜吧！"], spoken

    # 话太多：闲聊最多两句完整的话，短感叹不算；自创标签和括号动作不念
    spoken.clear()
    brain.user_said("话痨测试")
    wait(2)
    time.sleep(0.5)
    print("话痨:", spoken)
    assert len(spoken) == 3 and spoken[0] == "哎哟喂？", spoken
    assert not any("叹气" in s or "再说一句" in s for s in spoken), spoken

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

    # 看一眼：截图挂在最后一条用户消息上，交给能看图的模型
    import spiritpal.vision as vision
    vision.grab_screen = lambda max_side=1024: ("QUFBQQ==", "ok")
    spoken.clear()
    brain.user_said("你看我现在这个血量危险吗")
    wait(1)
    time.sleep(0.3)
    print("看一眼:", spoken)
    req = REQUESTS[-1]
    assert req["messages"][-1]["images"] == ["QUFBQQ=="] and "【看画面】" in req["messages"][0]["content"]
    assert not req.get("tools") and spoken and "三成血" in spoken[0]
    # 历史里只存文字，不存图片
    assert all("images" not in m for m in brain.history)
    # 模型看不了图：按“看一眼”键时老实说，不截图
    VISION["on"] = False
    llm._vision = None
    n0 = len(REQUESTS)
    spoken.clear()
    brain.look()
    wait(1)
    time.sleep(0.3)
    print("看不见:", spoken)
    assert any("看不见" in s for s in spoken) and len(spoken) == 1, spoken
    assert all(not r["messages"][-1].get("images") for r in REQUESTS[n0:])
    # 今日战报：用真实数字，允许三四句
    spoken.clear()
    brain.user_said("来个今日战报")
    wait(3)
    time.sleep(0.3)
    print("战报:", spoken)
    assert "【今日战报】" in REQUESTS[-1]["messages"][0]["content"] and len(spoken) >= 3

    # 截图编码：缩小并压成 JPEG
    import base64
    arr = (np.random.default_rng(0).random((1440, 2560, 3)) * 255).astype(np.uint8)
    jpg = base64.b64decode(vision.encode_jpeg(arr, 1024))
    assert jpg[:2] == b"\xff\xd8" and len(jpg) < 2_000_000

    assert clean_for_speech("（叉腰）哼～大侠😀 **厉害**") == "哼大侠 厉害"
    print("PASS companion e2e")

main()
