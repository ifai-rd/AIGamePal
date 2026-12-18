# 灵伴 SpiritPal · 影之刃零 AI 飞行陪伴宠物

一只会跟着你飞、会说话、会吐槽、会帮你查攻略的小精灵「阿萤」。AI 全部跑在你自己的电脑上（本地大模型 + 本地语音识别 + 本地语音合成）。

![立绘](docs/avatar_preview.png)

> **关于角色**：「阿萤」是原创角色：提着小灯笼的萤火小妖，话痨、毒舌、心软，随身带一本记你死亡次数的“黑历史小本本”。
> 名字、性格、立绘、声音、游戏内配色**全部是配置文件**，想换随时换（见“自定义”一节）。

---

## 它能做什么

| 功能 | 说明 |
|---|---|
| 跟随飞行 | 在你右肩（可切左肩/头顶）旁边飞，跑动时贴身跟随、略微领先；站着不动 7 秒会落到你肩上收起翅膀歇着，一动就起飞；离太远直接闪现回来 |
| 飞行姿态 | 悬停 / 走路 / 奔跑 / 冲刺四种姿态，按你的速度自动切换；扇翅、前倾、身体起伏都不一样 |
| 战斗不挡视线 | 一按攻击键就飞到右上方、缩小变暗；任何时候离画面中心太近会自己让开（也可以设成战斗中隐身） |
| 换形象 | 自带 5 个原创形象：阿萤、纸鹤、灯笼妖、小剑灵、团雀；也能把网上下载的 3D 模型一键转成像素风形象放进游戏 |
| 智能隐身 | 暂停、过场动画、镜头切走、镜头贴脸时自动隐藏 |
| 头顶字幕 | 她说的话以中文气泡显示在她头顶，跟着她在屏幕上移动 |
| 语音对话 | 按住 `` ` ``（数字 1 左边那个键）说话，松开后她用语音回答 |
| 看懂游戏 | 知道你的血量、在哪张图、是不是在打 Boss、Boss 还剩多少血、你这次死了几次 |
| 主动吐槽 | 你死了、被一刀打掉一大截血、残血、遇到 Boss、打赢 Boss、换地图、发呆太久……她都会接话 |
| 找攻略 | 问“魔渊怎么打”之类的问题，她先翻自带的本地攻略包，没有就联网搜，再用本地大模型总结成一两句重点；什么都没查到就老实说，不乱编 |
| 看一眼屏幕 | 右键头像选“看一眼屏幕”，或者说“你看这个”，她会截一张图看看你的画面再说话（图片只在你电脑里） |
| 今日战报 | 托盘菜单“今日战报”或者问她“今天打得怎么样”，她按真实数字给你复盘再毒舌点评 |
| 紧急提醒 | 打架时残血马上喊“快喝药”，残血拖了好几秒还不回血会再催，喝了会夸（或损）；体力见底让你别贪刀。这几句不等 AI 想，零延迟 |
| 走路吐槽 | 从高处摔下去、推着摇杆对着墙跑、几分钟一直在原地绕圈（像迷路）时吐槽一句，迷路时还会问你要不要帮忙查路 |
| 卡关递攻略 | 在同一个 Boss 手里死到第 3、6、10 次，她会自己去查打法，挑一个最关键的技巧告诉你 |
| 省显卡模式 | 显卡小或者要留给别的程序时，在设置页“灵智”打开：完全不用大模型，事件来了念写好的台词，零延迟、不占显卡（代价是不能聊天、不会查攻略）。大模型中途没响应时也会自动用这些台词顶上 |
| 导演模式 | 拍视频用：话最多、提醒全开，每句话带时间记进“台词记录”文件夹，剪辑时按时间找镜头 |
| 长期记忆 | 累计死亡数、打过的 Boss、你让她记住的事（“记住我叫阿杰”），跨次游戏保留 |
| 桌面立绘 | 屏幕角落一个会眨眼、会动嘴的立绘 + 字幕（游戏用“无边框窗口”时能盖在游戏上） |
| 设置页面 | 双击 `settings.bat`：形象、配色、声音（可试听）、性格、模型、按键全部点点鼠标就能改，外观改动 2 秒内同步进游戏 |

## 整体结构

```
 ┌───────────── 游戏（影之刃零 + UE4SS）─────────────┐        ┌──────── 你的电脑（陪伴程序 Python）────────┐
 │  SpiritPal Lua mod                               │        │  按键说话 → SenseVoice 语音识别（本地）        │
 │   · 生成小精灵、跟随/动画                         │ 文件桥 │  → Ollama 本地大模型（人设 + 游戏状态 + 记忆）│
 │   · 头顶字幕气泡                                  │ ◀────▶ │  → 攻略：本地攻略库 / 联网搜索               │
 │   · 导出状态：血量/地图/Boss/死亡…                │runtime/│  → Kokoro 本地语音合成 → 扬声器              │
 │   · 执行指令：说话/表情/换色/换位置               │        │  · 悬浮立绘 · 托盘菜单                       │
 └──────────────────────────────────────────────────┘        └─────────────────────────────────────────────┘
```

为什么分两部分：游戏的 mod 接口（UE4SS Lua）不能跑大模型、语音识别和语音合成，所以 AI 放在游戏外面的程序里，两边通过 mod 目录下 `runtime/` 里的几个小文本文件实时通信（毫秒级，不碰网络端口，不改游戏文件和存档）。

---

## 安装（大约 20 分钟，大部分时间在下载模型）

### 最省事：一键安装

1. 下载这个项目（GitHub 页面上 Code → Download ZIP，或者到 Releases 下载 `AIGamePal-vX.Y.Z.zip`），解压到**全英文路径**，比如 `D:\SpiritPal`
2. 双击 **`install.bat`**

它会先给电脑做个体检（显卡和显存、内存、硬盘、麦克风、网络、游戏和 UE4SS 装没装），按你的显卡挑合适的大模型，然后一步一步帮你装：UE4SS（会打开下载页教你放）、游戏内 mod、Python、陪伴程序、Ollama 和大模型。**每一步都会先问你**，下载几个 GB 的东西前会说清楚多大。国内网络会自动换成国内的下载源。

只想看看电脑够不够、不装任何东西：双击 **`check_pc.bat`**。结果存在 `install-report.txt`，求助时发给别人看就行（里面没有账号密码）。

想自己一步步来，或者一键安装哪一步出了问题，看下面的手动安装。

> **不想自己折腾？** 如果你电脑上有 AI 编程助手（Claude Code、Codex、Cursor 等），在这个文件夹里打开它，说一句“帮我装好灵伴”就行。它会按 [skills/aigamepal-setup/SKILL.md](skills/aigamepal-setup/SKILL.md) 先检查你的电脑，再按你的显卡挑合适的模型、一步步装好。以后想换声音、换性格、精灵不出来，也可以直接问它。

### 需要什么

- Windows 10/11，Steam 版《影之刃零》
- 显卡建议 8GB 显存以上（游戏 + 本地大模型一起跑）。显存小也能用，见“性能建议”
- 大约 10GB 硬盘空间（大模型约 5GB、语音模型约 1.5GB）

### 第 1 步：装 UE4SS（游戏 mod 加载器）

如果你已经装过、并且别的 UE4SS mod 能正常用，跳过这步。

1. 下载 PBZ 专用 UE4SS：<https://github.com/KintaroModding/ue4ss/releases>，下载 `phantombladezero_ue4ss_...zip`
2. 退出游戏。Steam 库里右键《影之刃零》→ 管理 → 浏览本地文件，进入 `platform\steam`（这里有 `PBZ.exe`）
3. 把压缩包里的 `dwmapi.dll` 和整个 `ue4ss` 文件夹复制到 `platform\steam`，和 `PBZ.exe` 放一起

> 也可以用 [ModCraft 桌面端](https://www.modcraft.games/) 一键装 UE4SS。游戏更新后如果所有 UE4SS mod 都失效，等 UE4SS 作者更新即可。

### 第 2 步：装游戏内 mod

双击 **`install_mod.bat`**。它会自动找到游戏目录，把 `SpiritPal` 复制进 `ue4ss\Mods\`，并在 `mods.txt` 里启用。

<details><summary>手动安装</summary>

把 `game-mod\ue4ss\Mods\SpiritPal` 整个文件夹复制到 `<游戏>\platform\steam\ue4ss\Mods\`，然后在 `ue4ss\Mods\mods.txt` 的 `Keybinds : 1` 前面加一行：

```
SpiritPal : 1
```

最终应该是 `<游戏>\platform\steam\ue4ss\Mods\SpiritPal\Scripts\main.lua`。
</details>

装完先单独测一下：启动游戏、读档，大约 2 秒后右肩旁边会出现一只发光小精灵，头顶写着“阿萤”。按 `F10` 可以显示/隐藏。

### 第 3 步：装本地大模型 Ollama

1. 去 <https://ollama.com/download> 下载安装 Ollama（装完会在后台运行）
   国内网络注意：安装包实际从 GitHub 下载，可能很慢或失败（实测 15 秒 0 字节），多试几次或换个时间；装好以后 `ollama pull` 下模型走 Ollama 自己的服务器，国内实测正常
2. 打开“命令提示符”，下载模型（二选一）：

```
ollama pull qwen3.5:4b    ← 推荐（默认），约 3.3GB，和游戏一起跑也不卡
ollama pull qwen3.5:9b    ← 16GB 以上显存再用，约 6.6GB，演人设更好
```

默认就是 4b，不用改。想用 9b：设置页面“灵智”里选，或在 `companion\config.local.toml` 写 `[llm]` 和 `model = "qwen3.5:9b"`。

> 为什么默认 4b：实测（RTX 5070 12GB，4K）游戏自己占 5.7GB 显存；加 4b 共约 9.7GB，有余量；加 9b 共约 12.1GB，显存溢出，她说话从每秒 70 字掉到 16 字，游戏也会卡。

**不想跑本地模型？用远程 AI 接口（DeepSeek 等）**

显卡不够、或者不想让模型和游戏抢显存，可以跳过这一步，改用远程接口：

1. 去 [DeepSeek 开放平台](https://platform.deepseek.com/api_keys) 注册、充一点钱（陪聊很省，几块钱能用很久），创建一个 API Key
2. 打开设置 → “灵智”，“用哪里的模型”选 **远程 AI 接口**，服务商选 DeepSeek，把 Key 粘进去，点“测试连接”
3. 保存。默认模型是 `deepseek-v4-flash`（便宜、快）；也可以选 `deepseek-v4-pro`

也支持阿里云百炼（通义千问，默认 `qwen-plus`），以及任何 OpenAI 兼容接口（硅基流动、OpenRouter、Kimi、智谱……选“其他”，填服务商文档里的地址）。

注意：用远程接口时，你说的话、游戏状态和“看一眼”的截图会发给你选的服务商；Key 只存在你电脑上的 `companion\config.local.toml`。DeepSeek 默认模型看不了图，想用“看一眼”就选名字带 vl 的模型（比如百炼的 `qwen-vl-plus`）。
也支持 LM Studio / llama.cpp 等 OpenAI 兼容接口：`provider = "openai"`，`base_url` 填它的地址（如 `http://127.0.0.1:1234/v1`）。

### 第 4 步：装陪伴程序

1. 安装 **Python 3.12**。最省事：直接双击 `companion\setup.bat`，没装 Python 时它会问你要不要自动装（用 Windows 自带的 winget）。
   也可以手动装：<https://www.python.org/downloads/>（国内打不开就用 [npmmirror 镜像](https://registry.npmmirror.com/binary.html?path=python/3.12.10/)，下 `python-3.12.10-amd64.exe`），安装时勾选 **Add python.exe to PATH**。不要用 3.13 及以上，部分语音库还不支持
   国内网络不用额外设置：setup.bat 会自动测哪个下载源快（PyPI 官方 / 腾讯云镜像），陪伴程序连不上 HuggingFace 时也会自动改用 hf-mirror.com
2. 双击 `companion\setup.bat`，等它装完依赖（第一次较慢），最后会自动检查环境，每项都是 ✓ 就行
3. 双击 `companion\start.bat` 启动。第一次启动会自动下载语音识别和语音合成模型（约 1.5GB），立绘下方会显示进度


看到她跟你打招呼，就装好了。

---

## 怎么玩

| 按键 | 作用 |
|---|---|
| 按住 `` ` `` | 说话（松开发送，松开那一刻顺手截一张画面给她参考）。她正在说话时按下会打断她。双击打开“一直听” |
| `F10`（游戏内） | 显示/隐藏精灵 |
| `Ctrl+Shift+F10`（游戏内） | 写诊断日志（排查问题用） |

除了说话键没有别的快捷键。右键右下角头像或托盘图标：让她闭嘴、看一眼屏幕、主动吐槽开关、字幕和声音开关、生成战报图、设置、退出。精灵位置（右肩 / 左肩 / 头顶）在设置页里改。

可以试试这样跟她聊：

- “我刚才那波操作怎么样？”
- “魔渊二阶段怎么打？”（会去查攻略）
- “记住，以后叫我老板。”
- “我死了多少次了？”
- “你看这个怎么用？”（会截图看你的画面）
- “来个今日战报”

**想让立绘盖在游戏上面**：游戏设置里把显示模式改成“无边框窗口”。全屏独占模式下立绘会被游戏挡住，但游戏内的精灵和字幕、语音都照常工作。

---

## 自定义

**最简单的办法：双击 `companion\settings.bat` 打开设置页面**，下面这些全都能点鼠标改：形象和配色、声音（可以试听）、名字和性格、用哪个大模型、按键、战斗时躲开还是隐身。外观类的改动 2 秒内同步进游戏；声音、性格、模型保存后会自动重启陪伴程序。
下面是手动改文件的办法，给喜欢折腾的人。

### 换形象（游戏里那只小精灵长什么样）

设置页面“形象”里点一下就换。自带 5 个原创形象：

| 形象 | 样子 |
|---|---|
| 阿萤（默认） | 提着小灯笼的萤火小妖，扇着两对透明翅膀 |
| 纸鹤 | 一只会飞的折纸鹤，扇着纸翅膀 |
| 灯笼妖 | 一盏成了精的小红灯笼，头顶一簇火苗，穗子跟着晃 |
| 小剑灵 | 一柄有了灵智的短剑，护手上睁着一双眼睛，剑穗随风摆 |
| 团雀 | 圆滚滚的小麻雀，胖到几乎是个球 |

**用网上下载的 3D 模型**：设置页面“形象 → 导入 3D 模型…”，选文件就行，几秒钟转好、自动换上。

- **能用哪些文件**：`.glb`、`.gltf`、`.vrm`（VRoid 做的人物）、`.obj`、`.stl`、`.ply`。最常见的 `.fbx` 不能直接用：用免费的 [Blender](https://www.blender.org/) 打开，“文件 → 导出 → glTF 2.0”存成 `.glb` 再导入。
- **会变成什么样**：导入时存两份。一份是**高清版**：原模型的面和贴图，游戏里直接画出来，会整体呼吸、浮动、摇摆。另一份是**小方块版**：几百个彩色小方块拼成的像素风，游戏里画不了高清版时自动退回用它。
- **想让手、头、翅膀单独动**：游戏里不能给模型套骨骼，但可以“拆块动”。用免费的 Blender 打开模型，按下面的步骤拆好再导出 `.glb`：
  1. 进入编辑模式，选中一只手的面，按 `P` →“选中项”，把它分成单独的物体。头、另一只手、翅膀、裙摆、尾巴也照这样分出来，剩下的就是身子。
  2. 在右上角的大纲里给每块改名，名字里带这些词就行（中英文都可以）：头 `head`、手 `arm`/`hand`、腿 `leg`、翅膀 `wing`、裙摆 `skirt`、尾巴 `tail`、耳朵 `ear`、头发 `hair`。分左右的，名字里带 `L`/`R` 或“左”/“右”，比如 `Arm.L`、`右翅膀`。
  3. （可选，效果更好）给每块设关节：选中这块，把 3D 游标放到肩膀、翅根或脖子的位置，然后“物体 → 设置原点 → 原点到 3D 游标”。不设的话，程序会自己猜：手取最上面，头取最下面，翅膀取离身子最近的地方。
  4. “文件 → 导出 → glTF 2.0”存成 `.glb`，再在设置页导入。游戏里手会一前一后地摆，翅膀跟着扇，头会点头、左右看，裙摆和尾巴会晃。最多 6 块单独动，在 config.lua 的 `HDMaxParts` 里改。
- **颜色发白、没颜色、不会动、看不见**：照 [docs/模型调试手册.md](docs/模型调试手册.md) 排查，里面有现象对参数的对照表和踩过的坑。
- **转出来侧着或背对你**：导入前选“转 90° / 180° / 270°”再导一次。想要更精细就选“精细”（方块更多更小）。
- **去哪找模型**：[Sketchfab](https://sketchfab.com/)（筛选“可下载”和 CC 许可）、[Poly Pizza](https://poly.pizza/)（低多边形，大多 CC0）、[VRoid Hub](https://hub.vroid.com/)（看作者允许的用途）。小巧、颜色分明的低多边形模型转出来最好看；几十万面的写实模型会糊成一团。
- **版权**：自己玩随意，但只用你有权使用的模型。要把形象分享给别人，请选 CC0 / CC-BY 这类允许再分发的模型并注明原作者；不要分享从其他游戏里扒出来的角色模型。
- 形象文件（`.skin`）是纯文本数据，不含任何程序代码，在 `<游戏>\platform\steam\ue4ss\Mods\SpiritPal\runtime\skins\`。想分享就把这个文件发给朋友，让对方放进同一个文件夹。
- **让 AI 助手给你做新形象**：把 [skills/aigamepal-skin/SKILL.md](skills/aigamepal-skin/SKILL.md) 交给你电脑上的 AI 助手（Claude Code、Codex、Cursor 等），说一句“给我做一只会飞的小橘猫”。它会用球、圆锥、圆柱、方块拼出形象，自己渲染预览图检查，满意了放进游戏。

### 换角色（名字/性格/立绘/声音/颜色）

1. 复制 `companion\personas\ayin` 整个文件夹，改个名，比如 `mychar`
2. 改 `persona.toml`：
   - `name`：名字（也会显示在游戏里她头顶）
   - `system_prompt`：性格和说话方式，用大白话写就行
   - `[colors]`：游戏里小精灵的身体/翅膀/点缀颜色（0~1 的 RGB）
   - `[voice] kokoro_voice`：声音。双击 `companion\voices.bat` 可以把 55 个中文女声挨个试听（编号不连续，比如没有 `zf_020`），或者在设置页面“声音”里点“试听”
   - `[events]`：各种游戏事件下想让她吐槽什么，删掉某行就不吐槽那件事
   - `[map_names]`：地图代号对应的中文名，填了她就能叫出地名
3. 换立绘：替换 `avatar.svg`（SVG 里用 `eyes_open/eyes_closed/mouth_closed/mouth_open/mouth_smile` 这几个分组 id 就会自动眨眼和动嘴），或者直接用一张 PNG（改 `[avatar] file = "xxx.png"`，就是没有眨眼动嘴）
4. `companion\config.toml` 里 `[persona] name = "mychar"`，重启程序

自己用的角色可以按自己喜好来写；如果要公开发布，请用原创或你有授权的形象和声音。

### 换声音引擎

`config.toml` 的 `[tts] engine`：

| 引擎 | 说明 |
|---|---|
| `kokoro`（默认） | 本地，中文自然，CPU 就能跑，55 个中文女声 + 45 个中文男声可选 |
| `qwen3tts` | 阿里 Qwen3-TTS，音质明显更好（预置少女音 Vivian），但要用显卡；先 `.venv\Scripts\pip install qwen-tts` |
| `sapi` | Windows 自带语音（如 Huihui），零下载，音色普通 |
| `piper` | 本地，很轻量；需要自己下载中文模型并填 `model_path` |
| `gptsovits` | 接你自己部署的 GPT-SoVITS，可以做定制音色（请只用你有权使用的声音素材） |
| `none` | 不出声，只显示字幕 |

### 游戏内精灵

改 `<游戏>\platform\steam\ue4ss\Mods\SpiritPal\Scripts\config.lua`（重启游戏生效）：位置、跟随松紧、巡游半径、扇翅速度、大小 `Scale`、发光亮度、战斗中是否隐藏、字幕字号等，每项都有中文注释。

**换游戏内模型**：形象见上面“换形象”。所有自带形象都是用引擎自带的基础形状拼出来的，不依赖任何第三方模型，所以游戏更新也不容易坏。
进阶：会用 UE 5.7 编辑器的话，可以把 `BodyMeshOverride` 填成一个 StaticMesh 的资源路径（游戏里已有的物件，或你自己打包成 pak 的模型），效果最精致，但门槛高。

![游戏内造型预览](docs/ingame_preview.png)

### 攻略库

把攻略（.md / .txt）丢进 `companion\guides\`，用 `#` 标题分段效果最好。她会优先从这里找；没找到再联网搜（国内网络下联网搜索经常连不上，这时她会直接说不知道）。
不想联网：`config.toml` 里 `[guides] web_search = false`。联网时只把搜索关键词发给搜索引擎，AI 本身仍然在本地。

### 话痨程度

`[banter] chattiness`：0 = 只回答你；0.6 = 默认；1 = 有事就叨叨。`min_gap_seconds` 控制两次主动发言的最小间隔。

设置页“性子”里还有：**毒舌程度**（低 = 温柔陪伴多鼓励，高 = 嘴毒梗多）、**急事秒喊**、**卡关递攻略**，对应 `[banter]` 里的 `roast`、`quick_urgent`、`auto_tips`。
“提醒与吐槽”卡片里八类事件（危险提醒、喝药点评、摔落/撞墙/迷路、死亡与 Boss、江湖称号、发呆、休息、小结）各自能关，对应 `[banter] off`。
自带两个角色：`ayin` 阿萤（萤火小妖）和 `maozhu` 猫主子（傲娇橘猫，适合配你家宠物的模型），在 `[persona] name` 里切换。完整的机制说明见 [docs/机制与理念.md](docs/机制与理念.md)。
紧急时喊的短句写在人设文件的 `[quick_lines]` 里，可以改成你角色的口吻。

### 把一张图 / 自己画的角色变成游戏里的宠物（不用 Blender、不用虚幻引擎）

1. 用“图片变 3D”网站（比如 [Tripo](https://www.tripo3d.ai/)、[Meshy](https://www.meshy.ai/)、[腾讯混元 3D](https://3d.hunyuan.tencent.com/)）把图变成带贴图的 `.glb`，面数选 1 万～2 万。图最好是正面、全身、A 字站姿、白底。
2. 用自带的小工具检查、摆正朝向、把头手腿翅膀拆开（拆开后游戏里会单独摆动），每一步都能出四个角度的预览图：
   ```
   cd companion
   .venv\Scripts\python -m spiritpal.model_kit check   模型.glb
   .venv\Scripts\python -m spiritpal.model_kit split   模型.glb 拆好.glb
   .venv\Scripts\python -m spiritpal.model_kit preview 拆好.glb 分块.png --parts
   .venv\Scripts\python -m spiritpal.model_kit import  拆好.glb --name 小橘 --use
   ```
3. 游戏里 2 秒内换上。

整套步骤（怎么整理设定图、怎么看预览图、拆得不对怎么调）写成了 AI 助手能照着做的说明：[skills/aigamepal-pet-from-image/SKILL.md](skills/aigamepal-pet-from-image/SKILL.md)。把图交给你的 AI 助手，说一句“照这张图做个宠物放进游戏”就行。

项目自带的金发女王、yolumo 走的是另一条开发者路线（Blender 绑真骨骼 + 虚幻打包，动作更柔和），见 [docs/宠物模型制作规范.md](docs/宠物模型制作规范.md)。想自己做一只（或让别的建模 AI 照着做），先看 [docs/宠物建模指南.md](docs/宠物建模指南.md)：模型、材质槽、贴图规格、各个脚本和配置管什么、进游戏怎么验收。

---

## 性能建议

| 配置 | 建议 |
|---|---|
| 显存 ≥ 16GB | `qwen3.5:9b` + SenseVoice（CPU）+ 可以试 `qwen3tts` |
| 显存 12GB | `qwen3.5:4b`（默认）+ SenseVoice（CPU）+ Kokoro（CPU）。不开游戏、只聊天时可以换 9b |
| 显存 8GB | `qwen3.5:4b` |
| 显存 ≤ 6GB | `qwen3.5:2b`；或者把大模型放另一台电脑，`base_url` 填那台的地址 |
| CPU 一般 | 语音改 `sapi` |

语音识别和语音合成默认放 CPU，就是为了把显存留给游戏和大模型。

### 英特尔 NPU 加速（可选，Core Ultra 处理器）

英特尔 Core Ultra 处理器里有个 NPU（任务管理器 → 性能 里叫“NPU”）。它不占显卡、也不占 CPU 核心，可以把一部分 AI 活交给它：

| 开关（设置 → 灵智） | 作用 | 代价 |
|---|---|---|
| 用哪里的模型 → 英特尔 NPU | 大模型（Qwen3 4B）跑在 NPU 上，一点显存都不占，腾出约 4GB | 开口慢一两秒；看不了截图；第一次启动要编译一两分钟 |
| 语音识别用 NPU | SenseVoice 改在 NPU 上听，照样听得出情绪 | 改完陪伴程序会自动重启 |
| 攻略语义搜索 | 按“意思”找攻略，换个说法问也能找到 | 多一个约 600MB 的小模型；没有 NPU 时跑 CPU |

怎么开：先正常用过一次（让 SenseVoice 下载好），然后设置 → 灵智 → NPU 加速，点“准备模型”（或关掉陪伴程序后双击 `companion\npu.bat`）。它会自己装 OpenVINO、下载/转换模型（10~30 分钟），准备好的几项开关自动打开。大模型改动大，不自动换，想用就在“用哪里的模型”选“英特尔 NPU”。
没有 NPU、模型没准备好、NPU 出错时，这些开关自动不起作用，照常用原来的方式，日志里会说一声。
OpenVINO 的使用统计默认关掉，不往外发东西。
念台词不放 NPU：试过 Kokoro 在 NPU 上念、以及从 GPT-SoVITS 声音包仿出的 Kokoro 音色，音质都太差，已经删掉（GPT-SoVITS 本身上不了 NPU）。

---

## 常见问题

**游戏里没看到精灵**
1. 看 `<游戏>\platform\steam\ue4ss\UE4SS.log` 里有没有 `[SpiritPal] v… 已加载`。没有 = UE4SS 没装好或 mod 没启用
2. 有“已加载”但没有“精灵已生成” → 看 `ue4ss\Mods\SpiritPal\runtime\spiritpal.log`；看不懂就把它和 `UE4SS.log` 一起发到 [GitHub Issues](https://github.com/ifai-rd/AIGamePal/issues)
3. 在游戏里按 `Ctrl+Shift+F10`，再看 `spiritpal.log` 的“诊断”行

**她不说话/没反应**
- 立绘下方的状态会提示哪里出问题；`companion\spiritpal.log` 有详细日志
- 双击 `setup.bat` 最后的环境检查，或运行 `.venv\Scripts\python -m spiritpal --check`
- “连不上本地大模型” → Ollama 没开，或模型没下载
- 用远程接口时：“API Key 不对” → 重新复制 Key；“余额不足” → 去服务商那里充值；“连不上” → 检查网络或代理

**按 `` ` `` 没反应**：输入法可能吞了这个键，换成英文输入，或者在 `config.toml` 把 `push_to_talk` 改成别的键（如 `"caps_lock"`、`"f9"`、鼠标侧键 `"mouse_x1"`）。

**语音识别成繁体/认错游戏词**：装了 `opencc` 会自动转简体；游戏专有名词可以加到 `stt.py` 的 `GAME_HINT` 里。

**游戏更新后 mod 失效**：通常是 UE4SS 需要更新；本 mod 每一步都有容错，最坏情况是精灵不出现，不会影响游戏和存档。

---

## 当前状态（请先看）

- 已在真机上跑通（Windows 11 + 4K，游戏 UE5.7.4 + UE4SS）：阿萤能生成、跟随、四种飞行姿态、战斗时让开视野、显示字幕，语音对话和吐槽都实测可用。遇到问题请把 `spiritpal.log` 和 `UE4SS.log` 发到 Issues。
- 实测资源占用：默认模型 qwen3.5:4b 约占 3.8GB 显存、首字约 0.35 秒；语音识别和合成都在 CPU 上，不占显卡。
- 陪伴程序的对话、找攻略、事件吐槽、和游戏通信这几部分有自动化测试（用模拟的大模型）；真实的 SenseVoice / Kokoro / Ollama 需要在你电脑上第一次运行时下载模型。
- 血量和 Boss 识别依赖游戏内部字段（`AttributeSetBase.Health`、`WB_BossHPBar`），游戏大版本更新后可能需要调整。
- 地图名目前是游戏内部代号，可以在 `persona.toml` 的 `[map_names]` 里自己补中文名。

## 技术说明

- 游戏内：UE4SS Lua。用 `GameplayStatics.BeginDeferredActorSpawnFromClass` 生成无碰撞的 `StaticMeshActor`，`AddComponentByClass` 挂引擎基础形状、点光源和可选 Niagara；跟随用临界阻尼弹簧（帧率无关，30 和 144 帧下轨迹基本一致）+ 镜头相对锚点 + 待机椭圆巡游；字幕用 `GameViewportSubsystem` 挂一个不接收输入的 `CanvasPanel`，字体借用游戏里正在显示中文的字体。
- 通信：`runtime/state.json`（状态快照）、`events.jsonl`（事件）、`inbox.txt` + `ack.txt`（指令，带 epoch 防重放）。只读写这几个固定文件。
- 陪伴程序：SenseVoice Small（本地 STT，带情绪识别；faster-whisper 备用）→ Ollama / OpenAI 兼容接口（流式，按句子切分边生成边念）→ Kokoro v1.1-zh（本地 TTS，合成和播放双线程流水线）。攻略检索：本地中文 BM25 + 可选联网（ddgs）。
- 形象：`.skin` 纯文本形象文件（部件用引擎基础形状拼，可标记扇动/铰链/发光）；导入的 3D 模型用 trimesh 体素化 + 按贴图取色 + 聚成 8 种颜色，游戏里每种颜色一个实例化网格组件（InstancedStaticMesh），几百个方块每帧也不多一次引擎调用。
- 测试：`tests/` 下有 Lua 模块测试、模拟 UE4SS 环境的整链路测试、Python↔Lua 通信测试、陪伴程序端到端测试、形象解析与模型转换测试。

### 模型选型依据（2026-12 复核）

| 环节 | 选用 | 为什么 | 备选 |
|---|---|---|---|
| 大模型 | Qwen3.5 4B（Ollama `qwen3.5:4b`，默认） | 和游戏同时跑显存够：实测游戏 5.7GB + 4b 4.0GB ≈ 9.7GB（12GB 卡），每秒约 70 字，首字 0.3 秒 | 16GB 以上显存用 `qwen3.5:9b`（中文 C-Eval 88.2、IFEval 91.5，人设更稳；和游戏一起要约 12.1GB） |
| 语音识别 | SenseVoice Small | 10 秒语音约 70ms，比 Whisper-Large 快约 15 倍；中文准；能识别开心/生气等情绪；CPU 可跑，MIT 协议 | Qwen3-ASR-0.6B（中文更准，AISHELL-2 错误率 3.15% vs Whisper-large-v3 5.06%，但要显卡） |
| 语音合成 | Kokoro v1.1-zh | CPU 2–3 倍实时，首包约 300ms，不抢游戏显存 | Qwen3-TTS 0.6B（中文错误率 0.92%，首包 97ms，要显卡） |

出处：[Ollama qwen3.5](https://ollama.com/library/qwen3.5)、[Qwen3.5-9B 模型卡](https://huggingface.co/Qwen/Qwen3.5-9B)、[binmage 本地大模型推荐](https://binmage.com/best-local-llm)、[Qwen3-ASR 模型卡](https://huggingface.co/Qwen/Qwen3-ASR-0.6B)、[voconly 本地语音识别对比](https://voconly.com)、[Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS)、[Qwen3-TTS 技术报告](https://arxiv.org/abs/2601.15621)、[声网 2026 TTS 评测](https://www.shengwang.cn)。

### 参考与致谢

- 「龙伙伴」Dragon Companion（Nexus #1314）：参考了它“跟在肩膀/头顶、站着时绕圈、过场和暂停时隐藏”的玩法思路。它的作者不允许修改或衍生其文件，所以本项目**没有使用它的任何代码或资源**，跟随算法是重新写的。
- [PhantomGladiator](https://github.com/LingYi-Liang/PhantomGladiator)（MIT）和 [PBZ Item Beacon](https://github.com/han088693-debug/phantom-blade-zero-mods)（MIT）：从它们的开源代码里学习了影之刃零上 UE4SS 的接口用法（生成 Actor、屏幕 UI、中文字体、血量字段、文件桥思路）。
- [PBZModLoader](https://github.com/zoneoflkf/PBZModLoader) 的 SDK 用于查阅游戏反射类型。
- [ModCraft](https://www.modcraft.games/editor)：可以用它的桌面端一键安装 UE4SS。

## 许可证

[MIT](LICENSE)。默认角色“阿萤”为原创角色，可随意使用和修改。
