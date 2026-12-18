# 薇莉瑟受光材质对照（2026-12-18 实机）

地点：存档点竹林栈道，白天，同一机位，PetScale 2.0（测完已恢复 1.65）。游戏画质沿用站长的设置，没有改动，也没有改全局光照和后处理。
主角当前是少年魂（Hun_Young），身上只有 `MI_Hero_Hun_Young_Skin`（MAI_Skin 链）和 `MI_Hero_Hun_Young_Cloths`（MAI_Equipment_Mask → MAI_Equipment 链）两种材质，
没有 Karin 用的成年魂 `MI_ZeroHun_Head_b` / `MI_ZeroHun_Cloth_02_b`，所以 D 借的是少年魂的衣服材质。

| 方案 | settings.txt |
|---|---|
| A 不受光 S80（现状、回退版） | HumanMaterial unlit |
| B 受光现状 | HumanMaterial char，PetCharSource player，PetCharFill `Mix=1,0.9,0,1`（自动挑中 Hun_Young_Skin） |
| C B + 关湿润 | PetCharScalar `Wetness Min=0;Wetness Max=0;RainDrops \| StaticDrops Intensity=0;RainDrops \| DrippingDrop Intensity=0`（读回都是 0） |
| D0 借衣服材质，湿润开 | PetCharMaterialMatch Cloths，PetCharFill `Mix=1,1,0,1;DetailColor=0.5,0.5,0.5,1`，PetCharScalar `Roughness Min=1;NormalIntensity=0` |
| D 借衣服材质，关湿润 | D0 + 湿润四项 0；PetCharVector `Albedo Controls=1,0.78,1,0`（D 1.0 是 `1,1,1,0`） |
| E D + 照抄主角渲染设置 | PetCopyCharRender true（光照通道 100 → 110，模板值 0 → 1） |
| F 借皮肤材质，SCMT 换纯色 | PetCharMaterialMatch Skin，PetCharFill `Mix=1,1,0,1;SCMT_Map=<0/1/0.5>`，湿润四项 0，`Roughness Min=1;SkinMicroNormalIntensity=0`，`Albedo Controls=1,0.9,1,0` |

- 01：A / B / C。02：D0 / D / D 1.0 / E。03：F 三档 SCMT 和 A。
- full_*.jpg 是整屏缩到 1920×1080。
- 只拍了白天竹林。林荫暗处、室内、夜晚没拍。
| G 包里自带的 MI_Velissea | HumanMaterial keep（打包时以女匪身体材质为父、第 0 层写我们的 VT 底色、平法线、Mix 0.6,1,0；湿润没关） |

04：G 和 D 1.0。
