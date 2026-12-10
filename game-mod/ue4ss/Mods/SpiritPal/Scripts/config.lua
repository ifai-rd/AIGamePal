-- SpiritPal 游戏内配置。改完重启游戏生效。
-- 距离单位：厘米（UE 单位）。角度：度。
return {
    Enabled = true,

    ---------------------------------------------------------------- 跟随
    Mode = "shoulder_right",    -- shoulder_right（右肩）/ shoulder_left（左肩）/ above（头顶）
    SideOffset = 70,            -- 离角色中心的横向距离
    BackOffset = 25,            -- 往镜头方向退多少
    HeightOffset = 85,          -- 相对角色中心（腰部）的高度
    LeadSeconds = 0.20,         -- 跑动时往前领先多少秒的位移
    SmoothTime = 0.18,          -- 跟随平滑时间，越小越紧
    IdleSmoothTime = 0.65,      -- 巡游时的平滑时间
    MaxSpeed = 2400,            -- 最大飞行速度（cm/s），会随玩家速度自动提高
    TeleportDistance = 1800,    -- 超过这个距离直接闪现到身边
    IdleSpeedThreshold = 25,    -- 低于这个速度算“站着”
    IdleDelay = 2.5,            -- 站多久开始绕着你飞
    IdleOrbitRadius = 95,
    IdleOrbitPeriod = 9.0,
    CombatExtraHeight = 55,     -- 战斗时飞高一点，别挡刀
    CombatExtraBack = 45,
    HideInCombat = false,       -- true = 战斗中直接隐身
    HideWhenPaused = true,
    HideInCutscene = true,

    ---------------------------------------------------------------- 动画
    BobHz = 0.55, BobAmplitude = 7,
    -- 扇翅频率（次/秒）。跑动时只略微加快：扇得太快，游戏每帧只能采到两三个姿势，看起来像掉帧
    FlapHz = 4.2, FlapHzFast = 1.6, FlapAngle = 34,
    FlapMinFramesPerBeat = 9,   -- 每扇一下至少要有这么多帧画面，帧率低时自动放慢扇翅
    TurnRate = 5.0, MaxLean = 18,
    Scale = 1.0,                -- 整体缩放

    ---------------------------------------------------------------- 外观
    -- 默认用引擎基础形状拼一只发光小精灵（不依赖任何第三方模型）。
    -- 想换成游戏里现成的模型（或你自己打包的模型），把 BodyMeshOverride 填成 StaticMesh 路径，
    -- 例如 "/Game/xxx/SM_Something.SM_Something"；留空使用默认拼装外观。
    BodyMeshOverride = "",
    BodyOverrideScale = 1.0,
    -- 颜色（0~1）。陪伴程序换角色时会通过指令覆盖。
    BodyColor = { R = 1.00, G = 0.86, B = 0.55 },
    WingColor = { R = 0.55, G = 0.92, B = 1.00 },
    AccentColor = { R = 1.00, G = 0.45, B = 0.55 },
    HairColor = { R = 0.10, G = 0.16, B = 0.26 },
    LightColor = { R = 255, G = 214, B = 140 },
    LightIntensity = 900,       -- 点光源亮度，0 = 不发光
    LightRadius = 260,
    -- 可选：挂一个游戏自带的 Niagara 特效当拖尾（填 NiagaraSystem 路径，留空不挂）
    TrailNiagara = "",

    ---------------------------------------------------------------- 字幕气泡
    ShowBubble = true,
    BubbleFontSize = 20,
    BubbleMaxCharsPerLine = 18,
    BubbleMinSeconds = 2.5,
    ShowNameTag = true,
    NameTag = "阿萤",

    ---------------------------------------------------------------- 与陪伴程序通信
    BridgeEnabled = true,
    StateIntervalMs = 400,      -- 游戏状态写出间隔
    InboxIntervalMs = 80,       -- 读取指令间隔
    LowHpRatio = 0.25,
    BigHitRatio = 0.22,         -- 单次掉血超过最大血量的这个比例 = “被打懵了”
    IdleChatSeconds = 75,       -- 发呆多久触发闲聊事件

    ---------------------------------------------------------------- 快捷键（UE4SS 键名）
    KeyToggle = "F10",          -- 显示/隐藏
    KeyCycleMode = "F10",       -- 配合 Ctrl：切换右肩/左肩/头顶
    KeyDiagnostics = "F10",     -- 配合 Ctrl+Shift：写诊断日志

    UpdateEveryFrame = true,    -- 跟着游戏每一帧刷新（推荐）；旧版 UE4SS 不支持时自动改用 UpdateMs
    UpdateMs = 16,              -- 备用：按毫秒刷新的间隔
    Debug = false,
}
