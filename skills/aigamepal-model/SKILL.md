---
name: aigamepal-model
description: 给 AIGamePal（影之刃零 AI 伴侣“阿萤”）换外形：找现成的 3D 模型、或者用脚本/AI 生成一个，导入游戏并检查效果。玩家说“换个模型”“把她做成猫/龙/灯笼”“导入我下的模型”“模型导不进去/朝向不对/太大”时用。
---

# 给阿萤换外形（给 Agent 看的说明）

玩家多半不懂 3D。你替他把模型弄到手、转好、导进去、检查好，只在需要他自己看一眼或挑选时才问他。

## 先搞清楚原理（别走弯路）

- 游戏 mod 不能直接读网上的模型文件。正规做法是用 UE 5.7 编辑器打包 pak，太难，**不要走这条路**。
- 本项目的做法：陪伴程序把 `.glb` / `.gltf` / `.obj` 读成“顶点 + 三角形 + 颜色”，写到游戏的 `runtime/model.txt`；游戏里的 mod 用引擎自带的 ProceduralMeshComponent 当场拼出来。
- 所以模型只保留**形状和纯色**：没有骨骼动画、没有贴图细节（贴图会按顶点取平均色）、颜色最多 8 种、三角形最多 6000（多了自动简化）。
- 会动的只有翅膀：部件名里有 `wing` 且带 `L`/`R`（如 `Wing_L`、`wing.R`、`LeftWing`）的会绕根部扇动；其余部件跟着身体整体飞、上下浮动。
- 默认的小精灵不是模型文件，是 `game-mod/.../Scripts/body.lua` 里 `PARTS` 表用引擎基础球体、圆锥、圆柱拼出来的；恢复默认就是清掉自定义模型。

## 三条路，按这个顺序选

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

## 游戏里没变 / 变回默认小精灵
看 `<游戏目录>\...\Mods\SpiritPal\runtime\spiritpal.log` 里“模型”相关的行：
- “读模型失败” → model.txt 坏了，重新导入
- “生成模型失败” → 游戏版本不支持运行时网格；`--reset-model` 换回默认，把日志发到 https://github.com/ifai-rd/AIGamePal/issues
