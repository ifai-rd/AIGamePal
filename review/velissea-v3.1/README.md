# 薇莉瑟 v3.1 实机验收（2026-12-18，PR 100 cd7c733）

工具：claude/lit-slots-pack ed0022e。绑骨 `--tex-vivid 0 --warm-whites 0`；腿 399/399、眼睛 375/375；5 个材质 Cloth、Hair、Metal、Skin、SkinBody；进包颜色图和 GPT 原图一致。打包 0 error。

## 材质参数（打包日志）
| 槽 | 父 | 贴图 | 数值 |
|---|---|---|---|
| Skin | MI_Hero_Hun_Young_Skin | Albedo Normal Mix SCMT_Map SkinNormal_MICRO | 湿润四项 0，SkinMicroNormalIntensity 0，Albedo Controls 1.3,0.85,1,0 |
| SkinBody | MI_Monster_FemaleThug_Body | Albedo Normal Mix | 湿润四项 0，Albedo Controls 1.15,0.9,0.95,0 |
| Hair / Cloth / Metal | MI_Monster_FemaleThug_Body | Albedo Normal Mix | 湿润四项 0，Albedo Controls 1,1,1,0 |

## 结果（竹林栈道白天，HumanMaterial keep，PetScale 2.8 / 3.2）
- 手臂、手、大腿：不青，浅粉白，和脸接近。脖子归 Skin，和下巴同色；手臂和肩袖交界没有色差。
- 脸：腮红在，不黄不灰不绿。
- 眼睛：紫色清楚，有高光。
- 皇冠亮金、有反光；金发是柔和浅金，能分开。
- 衣服：哑光、有褶和布纹，不油；裙摆金色花边有光泽。
- 挥手（wave）、挠头（scratch）、伸懒腰（stretch）用 PoseForce 摆出：马尾在身后，没穿进身体或手臂；肩袖接缝没露缝。01_poses.jpg。
- 亮处暗处：拍到的都在竹影里，有一张大图偏日光（full_big），镜头不能动，没拍到完全对等的同机位一组。

文件：01_poses.jpg（8 张）、02_closeups.jpg（脸脖子手臂、马尾肩袖、裙子）、full_*.jpg 整屏。另 ../velissea-v3-probe/round3_sp1_poses.jpg 是 v3.1 前用测试包 sp1 拍的挥手、挠头。
