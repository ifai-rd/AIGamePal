# 她看起来比周围亮、像贴上去：光照检查，2026-12-19

代码 8e708e6 + 模型 v3.6，PetScale 3.5。

当前材质相关的值
- settings：PetBrightness 1.0，PetContrast 1.0，PetSaturation 0.8，HumanMaterial keep，PetCharMaterialSkip 0。没有设置 PetUnlit*。
- 加载日志：“材质选择：PetMaterial=auto，HumanMaterial=keep … 用 keep”，用的是包里自带的材质，日志列出的槽是 MI_Velissea_Skin、Hair、Cloth、Metal（SkinBody 没出现在这一行）。
- 打包日志：5 个槽都是受光材质实例（日志写“受光材质实例”），各槽父材质如下：
  - Skin：父材质是英雄皮肤 MI_Hero_Hun_Young_Skin，Albedo Controls = 1.3, 0.85, 1, 0
  - SkinBody：父材质是 MI_Monster_FemaleThug_Body，Albedo Controls = 1.15, 0.9, 0.95, 0
  - Hair、Cloth、Metal：父材质都是 MI_Monster_FemaleThug_Body，Albedo Controls = 1, 1, 1, 0
  - 包里另外还有 M_Velissea_Unlit，但 HumanMaterial=keep，这个不受光材质没被使用。

图片
- 01：同一张截图里，英雄在左，她在右，两人都站在竹林的阴影里。
- 02：英雄手臂和脸，对比她的脸、手臂和腿，都取自同一张截图。
- 03：PetBrightness 分别为 1.0、0.85、0.7、1.0，机位相同（她自己会轻微晃动）。
- 04：侧向快飞时，她身上有明暗分界：后脑和衬衫一侧明显更暗。

结论
- 她受光，也能接收阴影（04 里看得到明暗）。5 个槽里没有不受光的。
- 显得亮、发灰主要有三个原因：
  1. 皮肤颜色偏白、饱和度低。英雄皮肤是暖棕色、有明暗；她的皮肤接近灰白，而且 Skin 的 Albedo Controls 第一项是 1.3、SkinBody 是 1.15，把底色又提亮了。同一片阴影里，她手臂的亮度和英雄被光照到的上臂差不多，脸也比英雄的脸亮。
  2. 布料和头发的底色本身就是高亮的白衬衫和浅金色，这里的竹林阴影里环境很暗，所以看起来像发光。
  3. 靴子是纯玫红，饱和度高，阴影里也很跳。
- PetBrightness 0.85、0.7 都没有效果，因为它只作用在不受光材质上，现在用的是受光材质。要整体压暗，得改受光材质里的 Albedo Controls（Skin 1.3→1.0 左右，SkinBody 1.15→1.0 左右，其他槽 1→0.8 左右），或者在贴图里把皮肤调暖、降低亮度，再降低靴子的饱和度。
- 没能确认她在地面有没有投影：她浮在空中，脚下本来就在阴影里，看不出来。
