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
