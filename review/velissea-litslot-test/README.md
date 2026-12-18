# 受光材质分槽测试模型（不是交付模型）

用 GPT 的 velissea v2（`assets/pets/velissea/velissea.glb`）按贴图图集的区域粗分成 4 个材质：Skin（脸、眼片、皮肤块）、Hair（金色发块）、Metal（一条金边）、Cloth（其余）。
每个材质带平法线，粗糙度/金属度用常数（皮肤 0.65、头发 0.55、布料 1.0、金属 0.4 + 金属度 1）。只用来在游戏电脑上测 PR #98 的打包流程和皮肤材质效果，等 GPT 出 v3 后作废。
生成脚本：`make_test_glb.py`（Blender Python）。
