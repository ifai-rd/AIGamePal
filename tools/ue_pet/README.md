# 虚幻打包宠物（带骨骼动作、自己的受光照材质）

站长 12-14 选的方案：宠物在虚幻编辑器里做成骨骼模型 + 一套动作 + 受光照材质，打成 pak 放进游戏。
游戏的光、影子、雾都会照在它身上，和场景是同一个图层；动作是真骨骼动画。

需要：游戏电脑装 **虚幻 5.7**（只装 Windows 平台，约 40GB，要登录 Epic）和 Blender。

## 三步

```
# 1. Blender：自动加骨骼、做 14 段动作，导出 fbx（模型要先拆块并命名：Head、Arm.L、Arm.R、Tail……）
blender -b -P tools\ue_pet\rig_pet.py -- D:\AI\pets\大肥鱼.glb D:\AI\pets\fish.fbx --height 42 --preview D:\AI\pets\fish_preview
#    大肥鱼要先改成飞行姿势（放下手、压回被拎起的裙角、尾巴转到身后），在上面这行末尾加：
#    --turn arm.L:Y:85 --turn arm.R:Y:-28 --turn tail:Z:62 --turn tail:X:-10 --unlift -x,0.125,0.4

# 2. 虚幻：导入、建材质、烹饪、打包
powershell -File tools\ue_pet\build_pet_pak.ps1 -UnrealRoot "D:\Epic Games\UE_5.7" -Fbx D:\AI\pets\fish.fbx -Name BigFatFish -WithMaterial

# 3. 产物 D:\AI\ue\out\~mods\zzz_AIGamePal_BigFatFish_P.{pak,utoc,ucas} 复制到
#    <游戏>\ProjectPBZ\Content\Paks\~mods\（没有就新建），把脚本最后打印的两行填进 config.lua：
#    PetAsset = "/Game/AIGamePal/BigFatFish/SK_BigFatFish.SK_BigFatFish",
#    PetAnims = { idle = "...", walk = "...", ... },
```

进游戏后日志里有一行“虚幻模型 …：动作 …”。加载不了会写原因，并自动退回导入的模型。
朝向不对就调 config 的 `PetYaw`（90 / -90 / 180），脚陷进地里或悬空就调 `PetFootOffset`。

## 材质（12-15 实机调通）

游戏不认我们自己烹的着色器，所以宠物的材质用 Mod 圈通用的“替身母材质”：

- 加 `-WithMaterial` 打包时，脚本在虚幻工程里按游戏女匪身体材质的路径建一个空壳（工程 Plugins 下要有一个空内容插件
  `AkashaEffects`，`"CanContainContent": true`），以它为父建 `MI_<名字>`，把宠物贴图写进去。空壳不进包，
  游戏加载时 `MI_<名字>` 接到游戏真正的角色材质上，用游戏现成的着色器，所以有光照、有影子。
- 游戏角色材质的贴图参数挂在 **材质图层 0** 上（只写全局参数游戏不读），底色取样器是 **虚拟贴图**
  （给普通贴图宠物会整个看不见）。脚本默认都处理好了。
- 可调：`-ExtraArgs "--mix=0.6,1,0"`（混合图颜色，默认 0.6,1,0）、`--vec="Albedo_Controls=0.7,1.1,1.5,0"`（游戏材质的调色：饱和度、亮度、对比度；这是默认值，名字里的空格写成下划线，`--vec=none` 关掉）、`--dummy-parent=… --dummy-base=…`（换别的游戏材质当父）。
- 游戏里 `PetMaterial` 默认 `auto`：包里有 `MI_<名字>` 就用它。

## 动作

| 名字 | 什么时候放 |
|---|---|
| idle | 在地上站着 |
| walk | 在地上走 |
| hover / fly / flyfast | 悬停、跟着飞、快飞 |
| talk | 说话 |
| stretch look spin hop wag wave scratch doze | 平静时隔一阵随机放一个（伸懒腰、东张西望、转圈、蹦、甩尾、挥手、挠头、打瞌睡） |

没有的动作会退回待机。动作的样子在 `rig_pet.py` 里按部位写的，想改哪个就改对应的函数，`--preview` 出截图先看。

## 原理

- 工程必须叫 `ProjectPBZ`，资源路径 `/Game/AIGamePal/...` 才和游戏对上；只打包我们自己的资源，不碰游戏原有文件。
- 游戏用 IoStore（.utoc/.ucas），容器名以 `_P` 结尾放进 `~mods` 才会被优先加载，旁边要有一个同名的小 .pak。
- 参考了社区给这个游戏做换装 mod 的公开做法。还没在实机跑通过，第一次跑通后把踩的坑补在这里。

## 人形宠物实机踩坑（金发女王 Aurelia，12-16 游戏电脑实测）

### 打包
- `-UnrealRoot` 要写引擎的实际位置。游戏电脑上是 `D:\UnrealEngine\UE_5.7`，上面示例里的 `D:\Epic Games\UE_5.7` 在这台机器上不存在。
- 带 `-WithMaterial` 第二次打包会失败。先报 `The asset 'MAI_Character' already exists … CanCreateAsset … return false`，再报 `AttributeError: 'NoneType' object has no attribute 'set_editor_property'`。原因是命令行模式下 `does_asset_exist` 返回 false，但文件其实已经在了。目前的绕法：每次打包前，把 `ProjectPBZ\Plugins\AkashaEffects\Content\MaterialLibrary\Template\Character\MAI_Character.uasset` 挪到别的目录。
- 游戏里颜色发灰发白，用 `-ExtraArgs "--vec=Albedo_Controls=R,G,B,A"` 调。试过三组：1.0,1.0,1.2,0、1.2,0.9,1.3,0、1.0,1.1,1.0,0，最后选了 1.2,0.9,1.3,0。
- 朝向：glb 的正面是 +Z。导出时不转 90 度，游戏里 PetYaw 0 是侧着的（导出已在 73f5e1c 修正）。换模型后先拍一张看朝向，再调别的。

### 动作
- 不要用 `PetAnimMode anim`（直接在模型上播放动作）。14 段动作都能加载，但游戏随后就会崩：崩溃转储里是 KERNELBASE 的 RaiseException。人形宠物改用 bones 模式加关键姿势表（pose_*.lua）。
- 别用“头部挤压”判断是否在说话：这个值一跳一跳的，说话姿势每 0.1 秒切一次，根本摆不出来。要用整句话期间一直为真的说话标记。
- 关键姿势里手臂的转向容易错：
  - 转角带不带取反，第四轮手往身体里面抬，第五轮又变成往身后伸。
  - 改完先在 Blender 里出每个姿势的正面对照图，确认左右手和方向，再进游戏验证。

### 在游戏里验证姿势
- 她默认落在主角右肩，脸和镜头朝同一个方向，主角背的长枪又正好竖在她头顶，举起的手会被挡住，看不到正脸。
- 看手的时候，先在 settings.txt 临时加这几行，再到开阔处站定：
  - `PerchDelay 60`（不落肩）、`SideOffset 150`、`HeightOffset 120`、`PetYaw 90`（她停在主角旁边时身子跟着主角转，镜头在主角身后时 90 才是正脸；180 只在落肩时朝镜头，停在旁边会变成侧身）、`PetScale 2`（放大一倍）
  - 用 `PoseForce <姿势名>` 让她一直摆这个姿势，测完删掉
- 判断左右手只认看得见两只眼睛的正面图：她的右手在画面左边。
  - 侧身时两只手会叠在一起，只看得到一只。第四轮就因此误判成“只举一只手、用错了手”，代码还被改错了一次（第五轮）。
- settings.txt 里改 Pet 开头的设置会重建宠物，约 2 秒后生效。重建后，日志里会重新打一行“虚幻模型 …关键姿势 …”。
- 小动作大约每 20～30 秒换一次，切回去也快。要等日志出现“小动作：…”那一行，再在 1～2 秒内截图。
- 帧率看 `runtime\state.json` 的 gameFps。这次换姿势前后一直是 99～101。

### 测试纪律
- 测试时陪伴程序要用本地模型：`config.local.toml` 的 `[llm] provider = "ollama"`（千问），不要用远程的 DeepSeek。
- 往游戏电脑部署前，核对装上去的文件和目标提交逐字节一致。`git fetch` 可能中途断开（curl 18），不报错时本地仍是旧提交，容易把旧文件当新文件装上去。
- 先确认游戏没在运行再开测。测完要关掉自己开的游戏和陪伴程序，并把临时改的 settings.txt 恢复成原文件。
