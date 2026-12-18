# 薇莉瑟分材质槽受光版（PR 98 试打，2026-12-18 实机）

模型：review/velissea-litslot-test/Velissea.glb（a6cf2ff，4 个材质粗分，平法线、常数粗糙度，只测流程）。
绑骨：c8b37f3 的 rig_humanoid.py `--tex-vivid 0 --warm-whites 0.5`；打包：c8b37f3 的 import_pet_ue.py，`-WithMaterial -ExtraArgs "--lit-dir=D:/AI/pets/vel5_litslot"`。
游戏：HumanMaterial keep（包里 4 个材质实例）对比 HumanMaterial unlit（S80）。存档点竹林栈道，白天，同一机位。画质没改。

- 01：PetScale 2.0 全身。
- 02：PetScale 3.0 脸和上身（她待机时转向镜头的角度每次不同，受光版接近正面，不受光版是侧脸）。
- 03：PetScale 3.0 全身。
- full_*.jpg：整屏缩到 1920×1080。
- 林荫暗处没拍成：这次按键移动没生效，人物没走动。室内、夜晚也没拍。
