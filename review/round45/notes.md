# 第四十五轮：不受光材质 unlit（2026-12-17 实机）

脚本：0b95d5b（PR 61 claude/aurelia-poses）。包：R44V1。
- 写实：PetMaterial=auto，借 MI_Hero_Hun_Young_Skin
- 不受光：PetMaterial=unlit，借 M_FX_ClipMaster_001，贴图 T_AureliaR44V1 贴到 MainTex

日志：`材质：不受光材质 1 槽，贴图 T_AureliaR44V1`，一次加载成功，没调任何参数就显示正常。

## 结果

| 问题 | 写实借材质 | 不受光 unlit |
|---|---|---|
| 颜色 | 发灰发绿，皮肤黄绿，白裙像旧布 | 和原模型一致：金发、白裙、粉肤 |
| 暗处 | 跟着环境变暗，融入但脏 | 亮度不随环境变，竹荫下比周围亮，有点像贴纸；贴图里烘好的明暗还在，看着仍有体积 |
| 遮罩边缘（头发、裙摆） | 正常 | 正常，没有锯齿和黑边 |
| 影子 | 她飘在半空，两种都看不出地面影子 | 同左，没法判断 |
| 远处闪烁 | — | 拉远连拍 12 帧，没有闪烁和消失 |

## 推荐 unlit

颜色问题彻底解决，是这几轮里第一次和原模型一个样。代价是暗处偏亮。这是二次元角色常见的效果，比灰绿色好得多。已留在游戏里：PetAsset=AureliaR44V1、PetMaterial=unlit、PetCharMaterialMatch=Hun_Young_Skin（unlit 下用不到）。

## 代码问题（给协调）

PetUnlitScalars / PetUnlitVectors 把下划线换成空格。但 ClipMaster 的参数名本身带下划线（Main_Color_0、Tex_Color_Pow、MainTex_ST），换完后名字对不上，等于没设。默认的 Main_Color_0=1,1,1,1 目前不生效；不设也显示正常。

## ClipMaster 参数（从游戏里已加载的实例读到，母材质默认值没读出来）

- 贴图：MainTex、MaskTex
- 颜色：Main_Color_0、Main_Color_1、Main_Color_2、ChannelPicker、MaskChannel、MainTex_ST、Mask_ST、EdgeColor
- 数值：UseSingleChannel、Tex_Color_Pow、UseFresnel、UseDither、DepthFade、Dissolve_Position、Dissolve_AlphaSoftness、Dissolve_EdgeSoftness、Dissove_EdgeWidth（原名拼错）、Posterize_Level、Posterize_Lerp、RefractionDepthBias
- 实例 MT_FX_ClipMaster_001_Basic：UseFresnel=0，Main_Color_0=(0,0,0,0)，Main_Color_1=(0.5,0.5,0.5,0.5)，Main_Color_2=(1,1,1,1)
