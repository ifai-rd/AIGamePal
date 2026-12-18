# 薇莉瑟 v3 受光材质版实机（PR 99 858f735，2026-12-18）

绑骨：a227279 的 rig_humanoid.py `--tex-vivid 0 --warm-whites 0`（腿 399/399、眼睛 375/375、受光材质贴图 Cloth/Hair/Metal/Skin）。
打包：a227279 的 import_pet_ue.py `-WithMaterial --lit-dir`（SCMT 1,0,0、Skin Albedo Controls 1.3,0.85,1 是默认）。
游戏：HumanMaterial keep，存档点竹林栈道白天，同一机位。画质没改。

- 01：脸和手同框。左：受光版 PetScale 3（她正好在眨眼）；中：Skin Albedo Controls 改 1,1,1 也一样；右：同一 v3 模型配旧的不受光 S80 贴图作参照。
- 02：受光版全身（第二次截图，她转了个角度）。
- full_k043：PetScale 1.0；full_k120：PetScale 2.8。
- 现象：脸颊、鼻尖的粉色留住了；手臂、手、大腿露出的皮肤是青白色（同一张颜色图上这几处和脸底色一样，255,222,217 左右）。
- 室内、夜晚没拍：这次人物和镜头都动不了。
