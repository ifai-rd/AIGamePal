# 虚幻打包宠物（带骨骼动作、自己的受光照材质）

站长 12-14 选的方案：宠物在虚幻编辑器里做成骨骼模型 + 一套动作 + 受光照材质，打成 pak 放进游戏。
游戏的光、影子、雾都会照在它身上，和场景是同一个图层；动作是真骨骼动画。

需要：游戏电脑装 **虚幻 5.7**（只装 Windows 平台，约 40GB，要登录 Epic）和 Blender。

## 三步

```
# 1. Blender：自动加骨骼、做 14 段动作，导出 fbx（模型要先拆块并命名：Head、Arm.L、Arm.R、Tail……）
blender -b -P tools\ue_pet\rig_pet.py -- D:\AI\pets\大肥鱼.glb D:\AI\pets\fish.fbx --height 42 --preview D:\AI\pets\fish_preview

# 2. 虚幻：导入、建材质、烹饪、打包
powershell -File tools\ue_pet\build_pet_pak.ps1 -UnrealRoot "D:\Epic Games\UE_5.7" -Fbx D:\AI\pets\fish.fbx -Name BigFatFish

# 3. 产物 D:\AI\ue\out\~mods\zzz_AIGamePal_BigFatFish_P.{pak,utoc,ucas} 复制到
#    <游戏>\ProjectPBZ\Content\Paks\~mods\（没有就新建），把脚本最后打印的两行填进 config.lua：
#    PetAsset = "/Game/AIGamePal/BigFatFish/SK_BigFatFish.SK_BigFatFish",
#    PetAnims = { idle = "...", walk = "...", ... },
```

进游戏后日志里有一行“虚幻模型 …：动作 …”。加载不了会写原因，并自动退回导入的模型。
朝向不对就调 config 的 `PetYaw`（90 / -90 / 180），脚陷进地里或悬空就调 `PetFootOffset`。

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
