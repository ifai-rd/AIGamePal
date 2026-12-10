# 1.3.0：设置页面 + 游戏内实时设置

在你电脑上已经改过的版本（mod 1.2.0：每帧刷新、四种飞行姿态；陪伴程序的 [perf] 限核）上合并时，请只加下面这些，不要整体覆盖。

## 新文件（直接复制）
- game-mod/ue4ss/Mods/SpiritPal/Scripts/livecfg.lua
- companion/spiritpal/settings_store.py
- companion/spiritpal/settings_ui.py
- companion/settings.bat（CRLF）
- tests/test_livecfg.py

## 需要合并的小改动
1. Scripts/main.lua
   - 在 `local GameState = require("gamestate")` 下面加：`local LiveCfg = require("livecfg")`
   - 在 frame() 里、`local ctx = context()` 之前加：`LiveCfg.poll(S, cfg, RUNTIME, now)`
2. Scripts/follow.lua：最终翅膀角度乘上 `(c.WingAmplitude or 1)`（设置页面的“扇翅幅度”）
3. 战斗行为：livecfg 会设置 `cfg.CombatBehavior = "dodge" | "hide"`，同时设置 `cfg.HideInCombat`。新的防遮挡逻辑请读这两个值
4. companion/spiritpal/config.py 的 load_persona：如果有 persona.local.toml，就把它深度合并到 persona.toml 之上
5. companion/spiritpal/__main__.py：在托盘菜单最前面加“设置…”，调用 settings_ui.open_settings(on_restart=重启本程序)
6. companion/config.toml：`[llm] model = "qwen3.5:4b"`（用户已选 4b）

## 设置存在哪
- companion/config.local.toml：程序设置（模型、语音引擎、按键、话痨程度）
- personas/<角色>/persona.local.toml：角色设置（名字、称呼、性格、音色、颜色）
- <游戏>/…/SpiritPal/runtime/settings.txt：游戏内实时设置，游戏每 2 秒读一次，白名单键：
  Scale, Mode, SideOffset, HeightOffset, BackOffset, WingAmplitude, LightIntensity, LightRadius, BubbleFontSize,
  ShowBubble, ShowNameTag, HideInCombat, CombatBehavior, NameTag, BodyColor, WingColor, AccentColor, HairColor, LightColor

# 1.3.1：本地攻略包
- 新增 companion/guides/01~07_*.md（68 段，Boss 打法 30+、战斗基础、真结局与易错过、养成道具），guides/README.md 写了出处。直接复制即可，不影响代码。
- 检索实测：彭猛、第一个Boss、白赤练二阶段、真结局、红光怎么躲、药怎么升级、终章Boss 等都能命中正确段落。
