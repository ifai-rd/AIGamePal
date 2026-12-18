# 薇莉瑟 v3 实机结果（给 GPT 下一轮用，2026-12-18）

GPT 交付的原始贴图（PR 99 858f735）没改；绑骨 `--warm-whites 0 --tex-vivid 0`，进包的颜色图和原图逐像素一致，ORM 一致，法线只翻了一次绿色通道。

## 绑骨
- 不用 merge_vertices：a227279 的 rig_humanoid.py 已能在材质交界处把腿接回去。部件分类 leg.L / leg.R 各 399，眼睛 L/R 各 375，四个材质槽、一套骨骼。
- 模型里没有单独的衬裤部件（这版 GLB 里没看到），所以“衬裤用 Cloth”没有可测的东西。
- 眨眼：日志「会眨眼」，近景截图里拍到过闭眼帧（01_face_hands_lit_vs_unlit.jpg 左图），眼睑合上没有残线。

## 材质参数（打包进游戏用的）
| 槽 | 父材质实例 | 图层 0 贴图 | 数值 / 颜色 |
|---|---|---|---|
| Skin | MI_Hero_Hun_Young_Skin（MAI_Skin 链） | Albedo、Normal、Mix(=ORM)、SCMT_Map 纯色 1,0,0、SkinNormal_MICRO 平法线 | 湿润四项 0，SkinMicroNormalIntensity 0，Albedo Controls 1.3,0.85,1,0 |
| Hair / Cloth / Metal | MI_Monster_FemaleThug_Body | Albedo、Normal、Mix(=ORM) | 湿润四项 0，Albedo Controls 1,1,1,0 |

Albedo Controls：R 饱和度、G 亮度、B 对比度。SCMT_Map 1,0,0 是第三轮实测：1,1,1 灰白没血色，1,0,0 腮红最清楚。

## 实机结论（竹林白天，PetScale 2.8～3）
1. 脸：不黄、不灰、不绿，脸颊、鼻尖红晕保留。
2. 手臂、手、大腿：用主角皮肤材质时发青白（review/velissea-v3/01、02）。原因已查清：主角皮肤材质对 v3 这几处原来的 UV（像素 x 1220～1324、y 1554～1662 一带）有隐藏取样。
   - 把这些皮肤的 UV 挪到脸那块肤色区域后，不青，和脸一样浅粉白（review/velissea-v3-probe/01 的 A）。
   - 或者身体皮肤拆第 5 个材质 SkinBody 接女匪材质，Albedo Controls 1.15,0.9,0.95 最接近脸（同图 B）。
   - **请 GPT 下一版：身体露出的皮肤（手臂、手、大腿、脖子）UV 放回和脸同一块大皮肤区域，不要放在图集右下的小色块区。**
3. 眼睛：紫色清楚，有高光；近景不浑。
4. 皇冠和金发：皇冠是亮金、有金属反光，头发是柔光的浅金，能分开。
5. 衣服：哑光、有褶和布纹，不油；白衬衫是布的质感，金边有光泽。
6. 挥手、挠头的马尾穿模和肩袖接缝：游戏里这次没拍到挥手、挠头（人物和镜头动不了）。
7. 室内、夜晚、单独的亮处/暗处对比也没拍成，同一原因。

不受光回退：velissea_unlit.png 已按旧 S80 同一套参数打成 VelisseaV3S80 包，留在游戏电脑备份里，还没在游戏里切过（专属配置压过了测试设置）。
