---
name: aigamepal-model
description: 给 AIGamePal（影之刃零 AI 伴侣“阿萤”）换外形：找现成的 3D 模型、或者用脚本/AI 生成一个，导入游戏并检查效果。玩家说“换个模型”“把她做成猫/龙/灯笼”“导入我下的模型”“模型导不进去/朝向不对/太大”时用。
---

# 给阿萤换外形（给 Agent 看的说明）

玩家多半不懂 3D。你替他把模型弄到手、转好、导进去、检查好，只在需要他自己看一眼或挑选时才问他。

## 先搞清楚原理（别走弯路）

- 游戏 mod 不能直接读网上的模型文件。正规做法是用 UE 5.7 编辑器打包 pak：效果最好，但要装 UE（约 60GB）、登录 Epic，普通玩家**默认不走这条路**；文末“精致版”目前**暂不支持**，不要推荐。
- 本项目的做法：陪伴程序把 `.glb` / `.gltf` / `.obj` 读成“顶点 + 三角形 + 颜色”，写到游戏的 `runtime/model.txt`；游戏里的 mod 用引擎自带的 ProceduralMeshComponent 当场拼出来。
- 所以模型只保留**形状和纯色**：没有骨骼动画、没有贴图细节（贴图会按顶点取平均色）、颜色最多 8 种、三角形最多 6000（多了自动简化）。
- 会动的只有翅膀：部件名里有 `wing` 且带 `L`/`R`（如 `Wing_L`、`wing.R`、`LeftWing`）的会绕根部扇动；其余部件跟着身体整体飞、上下浮动。
- 默认的小精灵不是模型文件，是 `game-mod/.../Scripts/body.lua` 里 `PARTS` 表用引擎基础球体、圆锥、圆柱拼出来的；恢复默认就是清掉自定义模型。

## 模型从哪来

玩家多半会用第三方的“图片转 3D”网站或工具（混元 3D、Tripo、Meshy 等）把一张照片或 AI 画的图变成 `.glb`，再交给你。你不用管怎么生成，你的活是**精修 + 导进游戏**（见下面“精修”）。玩家手上什么都没有时，再按下面三条路帮他找。

### 三条路，按这个顺序选

### 1. 用现成的免费模型（最快，推荐）
- 去 [Poly Pizza](https://poly.pizza)、[Quaternius](https://quaternius.com)、[Kenney](https://kenney.nl/assets) 搜（多为 CC0，可随意用）；[Sketchfab](https://sketchfab.com) 勾“Downloadable”，看清授权。
- 挑：low-poly、纯色块风格、单个物体（小动物、精灵、灯笼、鸟、龙宝宝）。避开：写实扫描模型、整个场景、角色合集。
- 只有 `.fbx` / `.blend` / `.dae` / `.stl`：装了 [Blender](https://www.blender.org) 的话用命令行转（不用开界面）：
  `blender -b -P tools\blender_to_glb.py -- 输入.fbx 输出.glb`；`.blend` 用 `blender -b 输入.blend -P tools\blender_to_glb.py -- - 输出.glb`。
  `.pmx`（MMD）/ `.vrm` 要先在 Blender 装对应插件，通常不值得，换个模型更快。
- 别用别家游戏/动漫的角色模型：玩家自己玩无所谓，公开发截图视频有版权风险，提醒一句。

### 2. 用脚本生成（玩家想要“做一个某某样子的”，又找不到现成的）
- 照着 `tools/make_model_example.py` 改：它用椭球、圆锥、平面拼了一个和默认差不多的小精灵，输出 `.obj + .mtl`。
- 坐标：Y 朝上，+Z 是正面，+X 是她的右边；单位随意（导入时统一缩放到“模型大小”）。
- 每个部件一个 `o 名字`，一个 `usemtl 材质`，材质在 `.mtl` 里写 `Kd r g b`。
- 要会扇的翅膀就命名 `Wing_..._L` / `Wing_..._R`，并让翅膀根部靠近身体中线。
- 改完先跑预览（见下面“检查”），看图对了再导入游戏。

### 3. 用 AI 文生 3D / 图生 3D（玩家给了一张图或一段描述，要像一点）
- 可选：混元 3D（Hunyuan3D，开源可本地跑，也有网页版）、Tripo、Meshy 等，导出 `.glb`。
- 网页服务要注册、有额度，**让玩家自己登录、自己点生成**，你负责拿到 `.glb` 以后的所有步骤。
- 这类模型通常面数很高、颜色在贴图里：导入会自动简化和取色，细节会糊，属于正常。生成时选“低面数 / stylized / 卡通”风格效果好。
- **出图建议（告诉玩家）**：一只、全身、正面或 3/4 侧面、背景干净、光线均匀；宠物别蜷成一团。照片太写实时，先用 AI 画图转成“Q 版、圆滚滚、大头、卡通”风格再变 3D，更可爱、面数也少。原图没翅膀没关系，精修时 `--add-wings auto` 会加一对。
- 版权：自家宠物照片、自己画的图、自己生成的原创图都可以；不要做现有游戏、动漫、影视角色。分享出去时提醒玩家，导入的模型由玩家自己负责。
- 想先试流程、手上没模型：`blender -b -P tools\make_demo_pet.py -- 团团.glb` 用脚本捏一只原创灯笼猫“团团”，格式和 AI 工具输出的一样（一整块高面数网格 + 一张贴图，还故意带了碎片）。

## 精修（拿到模型后，导进游戏之前）

AI 生成的模型常见毛病：躺着或背对人、表面坑坑洼洼、带漂浮碎片、几十万面、翅膀和身体长在一起、颜色全在贴图里。
用 `tools/blender_refine.py` 一条命令修，不用开 Blender 界面。玩家电脑没有 Blender：下载免安装版（国内用阿里云镜像 `mirrors.aliyun.com/blender/release/`，解压即用）。

### 第 1 步：体检
```
blender -b -P tools\blender_refine.py -- 输入.glb - --info --preview check
```
- `INFO` 那一行是 JSON：部件名、三角形数、尺寸、有没有贴图/顶点色、哪些部件会被当成翅膀。
- 打开 `check_front.png`、`check_side.png`、`check_34.png` 三张图**自己看**（正面、侧面、斜 45°），判断下面表里的问题。

### 第 2 步：对症下药（可以一次写多个操作）
| 看到的问题 | 加这个 |
|---|---|
| 躺着、头朝前或朝后 | `--up z`（不对再试 `-z`、`x`、`-x`） |
| 正面图里看到的是屁股或侧面 | `--yaw 180` / `--yaw 90` / `--yaw 270` |
| 周围飘着小碎块 | `--keep-largest`（只留最大一块）或 `--clean`（删小碎块、补洞、修法线） |
| 表面坑坑洼洼、像融化的蜡 | `--smooth 2`（最多 5，越大越圆、细节越少） |
| 面数几万以上 | `--faces 20000`（运行时导入还会再简化到 6000） |
| 有翅膀但和身体连成一块 | `--cut "Wing_L:x<-0.5,z>0" --cut "Wing_R:x>0.5,z>0"`：坐标是归一化的（包围盒中心 0，边缘 ±1；x 右、y 前、z 上）。按检查图估翅膀在哪，拆完再出图看拆得对不对 |
| 翅膀是单独部件但名字不对 | `--rename Object_3=Wing_L` |
| 颜色在贴图里 | `--bake-colors --palette 8`：烘成顶点色并合并成 8 种，检查图就是游戏里大概的样子 |
| 某块颜色不好看 | `--color Wing_L=0.6,0.9,1 --color Wing_R=0.6,0.9,1`；整体偏色用 `--tint 1,0.95,0.9` |
| 大小 | `--size 30`（最长边厘米；巴掌大 25~35，大型宠物 50~70） |
| 根本没有翅膀（猫、狗、自家宠物） | `--add-wings auto`：在背上加一对半透明小翅膀 Wing_L / Wing_R，游戏里会扇；颜色可以写 `--add-wings 1,0.8,0.9`。`--faces` 会自动给翅膀留 720 个三角形 |

### 第 3 步：出成品
```
blender -b -P tools\blender_refine.py -- 输入.glb 成品.glb --up z --keep-largest --smooth 2 --faces 20000 ^
    --cut "Wing_L:x<-0.5,z>0" --cut "Wing_R:x>0.5,z>0" --bake-colors --palette 8 --size 30 --info --preview check
```
再看一遍三张检查图，**把正面图给玩家看一眼**，他点头再导入。改不满意就调参数重跑：每次都从原始文件开始，不要在成品上反复修。

## 导入

```
cd <安装目录>\companion
.venv\Scripts\python -m spiritpal --import-model D:\路径\模型.glb --model-size 30 --model-yaw 0
```
- 打印出的顶点数、三角形数、部件（`body` / `wingL` / `wingR`）、颜色数就是导入结果；报错会说原因（格式不支持会提示用 Blender 转）。
- `--model-size`：最长边多少厘米，默认 30（大约一个巴掌大）；10~80 合理。
- `--model-yaw`：0 / 90 / 180 / 270，修正“背对人”或“侧着飞”。
- 游戏开着的话 2 秒内换上，不用重启。换回默认：`--reset-model`。
- 玩家也可以自己点：设置页面 → 形象 → 换模型。

## 检查（不开游戏）

```
.venv\Scripts\python ..\tools\preview_model.py <游戏目录>\...\Mods\SpiritPal\runtime\model.txt preview.png
```
看 `preview.png`：左边侧面（正面应朝右）、右边正面。常见问题：
| 现象 | 处理 |
|---|---|
| 侧面图里正面朝左 | `--model-yaw 180` 重导 |
| 正面图看到的是侧面 | `--model-yaw 90` 或 `270` |
| 躺着（头朝前/后） | 原模型是 Z 朝上导出的：Blender 转 glb 时默认会修正，用上面的 Blender 命令转一次 |
| 颜色全白/全灰 | 模型颜色在外部贴图里而贴图没一起下载：把贴图放到模型旁边再导，或在 `.mtl` / 材质里设纯色 |
| 翅膀不动 | 部件名不含 wing+L/R；在 Blender 里改名，或在 `.obj` 的 `o` 行改名 |
| 糊成一团 | 原模型太精细，被简化到 6000 三角形；换 low-poly 模型 |

## 游戏里精修（导入以后）

模型进游戏后，下面这些都能实时调，改完 2 秒内生效，不用重启：
| 想调 | 在哪 |
|---|---|
| 大小 | 设置页“形象”的整体大小（`Scale`，0.4~2.5）；要改模型本身的尺寸，用“换模型 → 模型大小”重新导入 |
| 朝向 | “换模型 → 朝向修正”0/90/180/270 后重新导入 |
| 离你多远、多高 | 设置页“形象”：横向距离 `SideOffset`、高度 `HeightOffset`；`Ctrl+F10` 切右肩/左肩/头顶 |
| 翅膀扇多大 | 设置页“形象”：`WingAmplitude`（0.3~1.8） |
| 灯光亮度 | 设置页“形象”：`LightIntensity` |
| 前后位置、停肩位置、灯光范围 | 设置页没有，直接写进 settings.txt：`BackOffset`（-60~120）、`PerchSide`（0~80）、`PerchHeight`（20~140）、`LightRadius`（50~800） |
| 战斗时躲开还是隐身 | 设置页“战斗” |

settings.txt 在游戏目录 `ue4ss\Mods\SpiritPal\runtime\` 下，一行一个“键<Tab>值”。让玩家进游戏看着说“再大一点”“往左一点”，你改对应的值就行。

## 精致版（UE 5.7 打包）——暂不支持

> **暂不支持（站长 2026-12-10 定）**：视频和粉丝都只走“Blender 精修 → 游戏内导入”。下面的步骤没有实测过（UE 没装），玩家问起就说暂不支持，别引导他去装 UE。留着是给以后参考。


运行时导入只有形状和最多 8 种颜色。要贴图、自己的材质、游戏同档次的质感，就把模型打成 pak：
1. 玩家装 Epic 启动器、登录、装 UE 5.7（只勾 Windows 平台）——这一步只能他自己做。
2. `blender_refine.py` 出 `.fbx`：`... 成品.fbx --clean --faces 40000 --size 30 --add-wings auto --rig --preview check`（不要 `--palette`，保留贴图）。
   `--rig` 自动绑骨骼（root / body / head / tail_1 / tail_2 / wing_l / wing_r，自动刷权重），并做三段动作：Idle 悬浮呼吸、Flap 扇翅膀、Happy 开心蹦一下，一起写进 fbx。日志里会列出骨骼名；找不到尾巴就不做尾巴骨。
   （带骨骼的 fbx 要按骨骼网格体导入 UE，`tools/ue` 的脚本还在实测这一步。）
3. `powershell -File tools\ue\build_pet_pak.ps1 -UnrealRoot "D:\Epic Games\UE_5.7" -Fbx 成品.fbx -Name Cat`：导入 UE、做材质、烹饪、打成 `~mods` 三件套。详细见 `tools/ue/README.md`。
4. 三件套复制到 `<游戏>\ProjectPBZ\Content\Paks\~mods\`，`config.lua` 的 `BodyMeshOverride` 填脚本最后打印的路径，大小用 `BodyOverrideScale`（这两项改完要重启游戏）。

## 游戏里没变 / 变回默认小精灵
看 `<游戏目录>\...\Mods\SpiritPal\runtime\spiritpal.log` 里“模型”相关的行：
- “读模型失败” → model.txt 坏了，重新导入
- “生成模型失败” → 游戏版本不支持运行时网格；`--reset-model` 换回默认，把日志发到 https://github.com/ifai-rd/AIGamePal/issues
