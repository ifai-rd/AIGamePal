# 精致版：把模型打成游戏能读的 pak（UE 5.7）——暂不支持

> **暂不支持**：这套脚本没有实测过（UE 没装）。目前视频和粉丝都只走“Blender 精修 → 游戏内导入”，见 `skills/aigamepal-model/SKILL.md`。

给我们自己做视频用的“精致版”外形：带贴图/顶点色、用自己的材质，效果比运行时导入好。粉丝不需要这条路。

前提：装了 UE 5.7（和游戏同为 5.7.x，只装 Windows 平台）。不需要 Visual Studio：工程是纯内容工程。

```
# 1. Blender 收拾模型、导出 fbx（见 ../blender_refine.py）
blender -b -P tools\blender_refine.py -- cat.glb D:\AI\pets\cat.fbx --clean --faces 40000 --size 30 --preview D:\AI\pets\cat

# 2. 导进 UE、做材质、烹饪、打包成 ~mods 三件套
powershell -File tools\ue\build_pet_pak.ps1 -UnrealRoot "D:\Epic Games\UE_5.7" -Fbx D:\AI\pets\cat.fbx -Name Cat

# 3. 产物在 D:\AI\ue\out\~mods\zzz_AIGamePal_Cat_P.{pak,utoc,ucas}
#    复制到 <游戏>\ProjectPBZ\Content\Paks\~mods\，然后 config.lua：
#    BodyMeshOverride = "/Game/AIGamePal/Cat/SM_Cat.SM_Cat"
```

原理（参考了社区 2B 换装 mod 公开的做法）：
- 工程必须叫 `ProjectPBZ`，资源路径才会和游戏的 `/Game/...` 对上。
- 游戏用 IoStore（.utoc/.ucas），所以用 UnrealPak 按“烹饪后的文件清单”生成容器，名字以 `_P` 结尾放进 `~mods` 才会被优先加载。
- 只打包我们自己的资源（`/Game/AIGamePal/...`），不碰游戏原有文件。
