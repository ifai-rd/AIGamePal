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
    -- 战斗时让开视线：飞到右上方、往远离镜头的方向躲（负数 = 离镜头更远），缩小并调暗灯光
    CombatExtraHeight = 65,
    CombatExtraBack = -60,
    CombatExtraSide = 60,
    CombatScale = 0.75,
    CombatLightScale = 0.35,
    -- 按这些键（攻击/重击）后 N 秒内也算战斗，不用等挨打
    AttackKeys = { "LEFT_MOUSE_BUTTON", "RIGHT_MOUSE_BUTTON" },
    CombatAfterAttackSeconds = 6,
    -- 永远别挡画面中间：精灵和镜头正前方的水平夹角小于这个角度时自动往旁边让
    AvoidCenterDeg = 14,
    -- 镜头贴得太近（比如镜头被墙挤过来）时先隐身，单位 cm
    HideCloserThan = 110,
    HideInCombat = false,       -- true = 战斗中直接隐身
    HideWhenPaused = true,
    HideInCutscene = true,

    ---------------------------------------------------------------- 动画
    BobHz = 0.55, BobAmplitude = 7,
    -- 防“扑棱掉帧”：翅膀一帧最多转这么多度。帧率低时自动放慢扇动，免得一拍只剩几个画面。
    -- （站着悬停时约 22 度/帧，看着是顺的；1.1.0 跑动时 40~56 度/帧就一顿一顿）
    MaxWingStepDeg = 30,
    -- 飞行姿态：按大侠的移动速度（cm/s）切换，切换时 0.2 秒左右平滑过渡。
    -- 实测 PBZ：走路约 130~200，小跑 300~400，奔跑 500~630，闪身/冲刺 2300+。
    --   hz 扇翅频率 · amp 扇动幅度（度）· lift 翅膀整体上扬（度）· down 下拍占一拍的比例（越小下拍越有力）
    --   heave 身体随下拍上提的幅度（cm）
    Gaits = {
        hover = { hz = 5.5, amp = 38, lift = 0,  down = 0.50, heave = 2.0 },   -- 站着：轻快悬停（和原来一样）
        walk  = { hz = 3.8, amp = 46, lift = 4,  down = 0.45, heave = 3.5 },   -- 走路：大幅、悠闲地扇
        run   = { hz = 5.5, amp = 50, lift = 6,  down = 0.42, heave = 6.0 },   -- 奔跑：最大幅度、有力下拍、身体一窜一窜
        dash  = { hz = 3.0, amp = 12, lift = 34, down = 0.50, heave = 0.0 },   -- 冲刺：翅膀收拢上扬，像箭一样窜出去
    },
    GaitWalkSpeed = 70,         -- 超过这个速度进入“走路”（低于 45 退回悬停）
    GaitRunSpeed = 280,         -- 超过这个速度进入“奔跑”（低于 220 退回走路）
    GaitDashSpeed = 900,        -- 超过这个速度进入“冲刺”（低于 700 退出，至少保持 0.3 秒）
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

    UpdateEveryFrame = true,    -- 每渲染一帧刷新一次（需要 UE4SS 的 EngineTick 钩子，PBZ 可用）；不可用时退回 UpdateMs 定时
    UpdateMs = 16,              -- 退回定时刷新时的间隔
    PredictFrame = true,        -- 用玩家速度补上一帧的位移，跑动时不会一帧前一帧后地抖
    Debug = false,
}
