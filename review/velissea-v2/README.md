# 薇莉瑟 v2 实机截图（2026-12-18）

包：42d779a 的 velissea.glb，用 f92b6ec 的 rig_humanoid.py 绑骨，全部 --tex-vivid 0 --warm-whites 0.5；不受光分档 --tex-morandi <档>,0.88,0.10。
01～04 是材质对比，拍于穿模修复之前的包（材质参数相同，只差绑骨）；05～13 用 f92b6ec 的新包。
地点：存档点竹林栈道（白天，最亮的户外）；04 是同一地方往竹林深处的林荫。游戏里调不了时间，室内和夜晚没拍。

- 01 不受光 80/100 档 × 亮度 0.75/0.85（PetLooks 0.75 × PetBrightness 1.0 / 1.133）
- 02、03 不受光对受光（HumanMaterial auto，借 MI_Hero_Hun_Young_Arms），PetMatScalars Roughness_Min 0.85 / 0.95
- 04 林荫下同样四种
- 05～07 1.2 米（PetScale 4.6）正脸、侧脸、衣服
- 08～11 挥手、挠头、伸懒腰、快飞（PoseForce 定住，1.2 米），11 是冲刺时拍的背面
- 12、13 常态 43 厘米和 1.2 米与主角同框
- 14 受光版 Mix 槽换纯色对照（PetCharFill，PetScale 2.0，林荫阳光斑驳处，日志确认 Mix 槽已换）：不受光 80/0.75、受光不换、Mix 0.9、Mix 0.75、Mix 0.9 加 Albedo Controls 1.1,1.05,1.1
