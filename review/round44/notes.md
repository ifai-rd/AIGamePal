# 第四十四轮：女王贴图调鲜艳 + 停步修复（2026-12-17 实机）

脚本：02e6fa5（PR 61 claude/aurelia-poses）。三个包都借 MI_Hero_Hun_Young_Skin（PetCharMaterialMatch=Hun_Young_Skin），同一位置、同一时刻连拍。

## 颜色对比（00_r25_vs_r44v1_vs_r44v2.jpg，上排竹林小路，下排竹荫）

| 问题 | R25V1 | R44V1（--tex-vivid 1） | R44V2（--tex-vivid 1.6） |
|---|---|---|---|
| 头发金色 | 偏淡黄、发白 | 金色明显 | 金色最浓，发梢偏橙 |
| 皮肤发灰 | 灰白 | 灰感减轻，偏暖 | 不灰，但竹荫下偏黄绿 |
| 白裙死白 | 灰白 | 米白，有层次 | 米黄，像旧布 |
| 过饱和 / 脏 | 无 | 无 | 有：脸和腿发黄，头发过亮 |

结论：推荐 R44V1，已装好并切过去（PetAsset=AureliaR44V1）。R44V2 鲜艳度过头。

## 停步验证（FollowDebug=1，先跑再停、原地转镜头）

- 目标高 − 锚点高：全程 −11 ~ +14 cm，≤15 cm，达标。
- 最大的 +14 出现在停下后约 4 秒、侧移归位时（锚点高 41，目标高 55），1 秒内回到 0。
- 她实际高度跟着目标走，没有再往上冲出画面。

## 不受光 / 自发光材质候选（游戏内只读扫描，299 个母材质）

只列能贴骨骼模型（bUsedWithSkeletalMesh=true）、不透明或遮罩的：

1. `/PBZVFXPack/VFX/A_Materials/Template/Original/M_FX_ClipMaster_001`：Unlit + Masked，骨骼可用。
   - 贴图参数：`MainTex`（主图）、`MaskTex`
   - 颜色参数：`Main_Color_0/1/2`、`ChannelPicker`、`MaskChannel`、`MainTex_ST`、`Mask_ST`、`EdgeColor`
   - 数值参数：`Tex_Color_Pow`、`UseSingleChannel`、`UseFresnel`、`UseDither`、`DepthFade`、`Dissolve_*`、`Posterize_*`
   - 已加载实例 16 个，例如 `MT_FX_ClipMaster_001_Basic`
   - 最像能直接用的：MainTex 换成我们的贴图，UseSingleChannel=0。
2. `/AkashaEffects/MaterialLibrary/Material/PlaceHolders/M_EmptyPlaceHolder`：Unlit + Masked，骨骼可用。场景里没有它的实例，参数名还不知道。
3. `/PBZVFXPack/.../M_FX_AddMaster_001`：Unlit，骨骼可用，但是叠加混合（Additive），会半透明发光，只适合做光晕层。参数同 ClipMaster（MainTex、MaskTex、Main_Color_1/2）。

另有 `/AkashaEffects/BranchingRiverTool/Materials/M_EmissiveText`（遮罩）、`/AkashaEffects/FakeShadow/Material/M_EmssiveOnly`（不透明）两个不受光材质，但没勾骨骼网格，贴上去会变默认材质，不推荐。
