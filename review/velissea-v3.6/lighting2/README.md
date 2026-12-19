# 实时改材质颜色（PetMatVectors），2026-12-19

结果：带 @槽名 的写法全部没有生效。日志每一项都是“材质参数：没有槽 Skin/SkinBody/Hair/Cloth/Metal，跳过 …”，B、C、D 三组都一样。
原因推测：uepet.lua 的 slotIndex 按材质名字结尾的 _<槽名> 找槽，但到这一步时，宠物的材质已经被换成了动态材质实例，名字里不再有 _Skin 这类后缀。
所以退一步，只试了不带槽名的写法，它只作用在第 0 个槽上（01，从左到右）：
- A：当前，不设 PetMatVectors
- B：Albedo_Controls=1.45,0.68,1.05,0
- C：Albedo_Controls=1.5,0.6,1.1,0
- D：Albedo_Controls=1.35,0.75,1,0
- E：Albedo_Controls=1.0,0.75,1,0
观感：五张之间差别很小，看不出明显变暗或变暖，E 的脸稍微更灰一点。她自己在晃、镜头也动了，同机位不严格。
测完已经删掉 PetMatVectors，回到 A。
