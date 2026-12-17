# 第四十八轮实机（4a1f9be，模型包 AureliaR48）

- 模型包：rig_humanoid 4a1f9be，--tex-vivid 1，Albedo_Controls 1.45,0.95,1.35,0。虚幻导入后骨头名是 eye_L / eye_R，日志有“会眨眼”。
- 眨眼：打开后眼睛一直是闭着的（03：150 帧、每帧约 50 毫秒，没有一帧睁眼）。HumanBlink=0 重新生成后眼睛正常（00 右）。
  原因（临时探针读出）：这个模型所有骨头在组件空间的缩放都是 26.875（root 带着导入缩放）。uepet.blinkStep 用 SetBoneScaleByName(..., 组件空间) 设 1 / 0.5 / 0.1，
  “睁眼”设的 1 等于缩到原来的 1/27，眼睛一直看不见，只剩脸上画的闭眼线。改法：findEyes 时读 GetBoneScaleByName(名字, 1) 存成 rest，设缩放时乘上 rest。
- 落停（02）：4.8 秒腿还是飞行姿势，5.0 秒身子已经转正、后腿还在后面，5.3 秒腿才垂下。和第四十七轮差不多，腿先垂的效果看不出来。
- 起步（01）：平滑，腿 2.0–3.2 秒慢慢收起。
- 回归：站立腿垂下、不受光材质、大小正常。现在 settings：PetAsset=AureliaR48，HumanBlink=0（防止眼睛消失），PetScale=1，PoseBlend 已删（回默认 0.9，进出飞行 1.4 秒）。
