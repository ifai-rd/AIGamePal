"""用模拟的 UE4SS 环境把 main.lua 跑起来：生成、跟随、气泡、指令、状态导出整条链路。"""
import pathlib, tempfile, shutil, json
from lupa import lua54
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "game-mod/ue4ss/Mods/SpiritPal"

def run():
    tmp = pathlib.Path(tempfile.mkdtemp()) / "SpiritPal"
    shutil.copytree(SRC, tmp)
    (tmp / "runtime").mkdir(exist_ok=True)
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = [[{(tmp/"Scripts").as_posix()}/?.lua;]] .. package.path')
    L.execute(r'''
    calls = {}
    local function rec(name) calls[name] = (calls[name] or 0) + 1 end
    local function Obj(name, extra)
      local o = extra or {}
      o.__name = name
      local mt = { __index = function(t, k)
          return function(self, ...) rec(k); return nil end
        end }
      o.IsValid = function() return true end
      o.GetAddress = function() return tostring(o) end
      o.GetFullName = function() return name end
      return setmetatable(o, mt)
    end
    MakeObj = Obj
    local pos = {X=0,Y=0,Z=100}
    PlayerPos = pos
    local health = {CurrentValue=1000}
    world = Obj("World")
    pawn = Obj("Pawn", {
      K2_GetActorLocation = function() return {X=PlayerPos.X,Y=PlayerPos.Y,Z=PlayerPos.Z} end,
      GetVelocity = function() return {X=300,Y=0,Z=0} end,
      GetWorld = function() return world end,
      AttributeSetBase = Obj("Attr", {Health=health, MaxHealth={CurrentValue=1000}}),
      bHidden = false,
    })
    PawnHealth = health
    cam = Obj("Cam", { GetCameraRotation=function() return {Pitch=0,Yaw=90,Roll=0} end,
                       GetViewTarget=function() return pawn end })
    pc = Obj("PC", { Pawn = pawn, PlayerCameraManager = cam, bCinematicMode=false,
      ProjectWorldLocationToScreen = function(self, w, out, rel) out.X = 800; out.Y = 400; return true end })
    lastPlaced = nil
    local function makeComp(n) return Obj(n, { K2_SetRelativeLocationAndRotation=function() rec("relLoc") end,
      K2_SetRelativeRotation=function() rec("relRot") end, SetRelativeScale3D=function() rec("relScale") end }) end
    actor = Obj("Actor", {
      StaticMeshComponent = makeComp("root"),
      AddComponentByClass = function(self, cls) rec("AddComponentByClass"); return makeComp("c") end,
      K2_SetActorLocationAndRotation = function(self, p, r) rec("place"); lastPlaced = {p.X,p.Y,p.Z,r.Yaw} end,
      SetActorHiddenInGame = function(self, h) rec("hidden_"..tostring(h)) end,
    })
    statics = Obj("Statics", {
      BeginDeferredActorSpawnFromClass = function(self, w, cls, t) rec("spawn"); return actor end,
      GetCurrentLevelName = function() return "PBZ_TestMap" end,
      IsGamePaused = function() return false end,
      GetWorldDeltaSeconds = function() return 1/60 end,
    })
    textBlocks = {}
    StaticFindObject = function(path)
      if path:find("GameplayStatics") then return statics end
      if path:find("Default__SubsystemBlueprintLibrary") then return Obj("SBL", {GetEngineSubsystem=function() return Obj("Sub", {IsWidgetAdded=function() return true end}) end}) end
      if path:find("WidgetLayoutLibrary") then return Obj("WLL", {GetViewportScale=function() return 2 end}) end
      return Obj(path)
    end
    LoadAsset = function(p) return Obj(p) end
    FindAllOf = function() return {} end
    FName = function(s) return s end
    FText = function(s) return s end
    bubbleText = nil
    StaticConstructObject = function(cls, outer, name)
      local o = Obj("UMG", {
        AddChildToCanvas = function() return Obj("Slot", {SetPosition=function(self,p) rec("slotpos"); LastSlot={p.X,p.Y} end}) end,
        SetText = function(self, t) rec("SetText"); bubbleText = (bubbleText or "") .. "|" .. t end,
        Font = { Size = 10, OutlineSettings = {} },
      })
      return o
    end
    package.loaded["UEHelpers"] = { GetPlayerController=function() return pc end, GetGameInstance=function() return Obj("GI") end }
    Key = setmetatable({}, {__index=function(t,k) return k end})
    ModifierKey = {CONTROL="C", SHIFT="S"}
    keybinds = {}
    RegisterKeyBind = function(k, a, b) keybinds[#keybinds+1] = b or a end
    ExecuteInGameThread = function(f) f() end
    RegisterLoadMapPostHook = function(f) end
    LoopInGameThreadWithDelay = function(ms, f) Loop = f end
    LoopInGameThreadAfterFrames = function(n, f) assert(n == 1); Loop = f; usedEveryFrame = true end
    _clock = 0
    os.clock = function() return _clock end
    ''')
    L.execute(f'dofile([[{(tmp/"Scripts/main.lua").as_posix()}]])')
    inbox = tmp / "runtime/inbox.txt"
    inbox.write_text("#epoch\tX\nsay\t大侠你又被打趴下啦\t4\ntalk\t1\t5\nemote\thappy\n", encoding="utf-8")
    for i in range(240):
        L.execute(f'_clock = {i/60}; PlayerPos.X = PlayerPos.X + 5; Loop()')
        if i == 120:
            L.execute('PawnHealth.CurrentValue = 0')
    calls = dict(L.eval('calls').items())
    placed = list(L.eval('lastPlaced').values())
    text = L.eval('bubbleText')
    state = json.loads((tmp / "runtime/state.json").read_text(encoding="utf-8"))
    events = [json.loads(l)["type"] for l in (tmp / "runtime/events.jsonl").read_text(encoding="utf-8").splitlines()]
    log = (tmp / "runtime/spiritpal.log").read_text(encoding="utf-8")
    print("calls:", {k: calls[k] for k in sorted(calls) if k in ("spawn","AddComponentByClass","place","SetText","slotpos","SetStaticMesh","CreateDynamicMaterialInstance")})
    print("最后位置:", [round(x) for x in placed], "玩家X:", L.eval('PlayerPos.X'))
    print("气泡:", text, "| 状态:", state)
    print("事件:", events)
    print("日志:\n" + log)
    assert L.eval('usedEveryFrame') is True
    per = (calls.get("relLoc",0) + calls.get("relRot",0) + calls.get("relScale",0)) / 200
    print("每帧部件引擎调用约", round(per, 1))
    assert per < 12, per
    assert calls["spawn"] == 1
    assert calls["AddComponentByClass"] >= 15
    assert calls["place"] > 100
    assert text and "大侠" in text
    assert state["inGame"] and state["map"] == "PBZ_TestMap" and state["dead"] is True
    assert "player_died" in events
    assert "WARN" not in log, log
    # 相机 yaw=90 → 右方是 -X 方向，精灵应在玩家 -X 侧 / 不应该离太远
    assert abs(placed[0] - L.eval('PlayerPos.X')) < 250
    # 快捷键能跑
    for f in L.eval('keybinds').values():
        f()
    print("PASS main mock")

if __name__ == "__main__":
    run()
