# yolumo 交付说明

**v1（2026-12-17）**　双足小动物，项目内暂名 `yolumo`。外形按站长提供的[三视图原图](concept/reference.jpeg)制作。保留圆腹、短腿、手臂自然下垂、脚尖外撇的站姿。每只手四指，每只脚三趾。

| 文件 | 用途 | 三角形 |
| --- | --- | ---: |
| [yolumo.glb](yolumo.glb) | 主模型。一个网格对象，头、躯干、四肢连续，左右眼片各自独立。建议以此版做近景和柔性蒙皮 | 28,634 |
| [concept/parts.glb](concept/parts.glb) | 给现有小动物脚本用的拆件版。头、身体、左右手臂、左右腿共六件，眼片在头部对象内 | 26,742 |

两版身高均为 1.600 米，脚底在 z=0，面朝 Blender 的 -Y，头朝 +Z。游戏目标身高 43 厘米，最大 1.2 米。各含一张 2048 × 2048 的 sRGB 基色 PNG，无骨骼、无动作。黄色到棕色的过渡和浅色腹斑按原图绘制，未做打包调色。两版各自展开 UV，只有眼片区域相同。

[正面](preview/front.jpg) · [侧面](preview/side.jpg) · [背面](preview/back.jpg) · [斜前方](preview/quarter.jpg) · [脸部](preview/face.jpg)

## 交给 Claude 的检查结果

- **单网格版需要适配。** Blender 5.3.1 执行原版 `rig_humanoid.py --preview` 时，部件分类没有找到 `leg.L`，在第 239 行 `add_hips` 取列表首项时抛出 `IndexError`。脚本在眼睛检查之前停止，未生成 `preview_poses.png`。角色没有裙子、头发或空心髋部。建议跳过补髋和 Aurelia 的贴图修补，按下表划分连续体表的权重。仅调整关节表仍不能解决部件分类问题。
- **拆件版已跑通原版 `rig_pet.py`。** [动作总图](preview/parts_actions.png)从上到下为待机、走路、飞行、快飞、悬停、说话、伸懒腰、张望、转圈、跳跃、摇摆、挥手、挠头、打瞌睡。每行四帧。可见颈部接缝，尤其是转头和低头时。伸懒腰和挠头时肩部有凸起。抽查帧中手脚未脱落。此脚本只生成头、身体和四肢等骨骼，未生成眼骨。
- **动作建议。** 悬停时让手垂在肚子两侧，脚尖略向下，起伏时手脚晚半拍跟上。快飞时身体轻微前倾，双臂略向后，短腿自然收起。现有预览里悬停时双臂接近水平，建议减小抬臂角度。说话时只轻轻转头。
- 预览均来自 Blender。未改绑骨、打包或游戏脚本，未做虚幻打包和实机检查。

### 拆件原点及关节建议

单位为米，顺序为 (x, y, z)。左右以角色自身为准，左为 +X，右为 -X。前六个对象的原点已写入拆件版。肘、腕、膝、踝是单网格版做柔性蒙皮时的参考点。

| 对象或关节 | 位置 | 坐标 |
| --- | --- | --- |
| Body | 腹部 | (0, 0, 0.791) |
| Head | 颈部 | (0, 0.015, 1.293) |
| Arm.L / Arm.R | 肩 | (±0.256, 0.028, 1.159) |
| Leg.L / Leg.R | 髋 | (±0.205, 0.007, 0.526) |
| 肘 | 上臂转向前臂处 | (±0.452, 0.056, 0.904) |
| 腕 | 手掌上缘 | (±0.501, 0.009, 0.670) |
| 膝 | 短腿中段 | (±0.195, 0.024, 0.300) |
| 踝 | 脚掌上方 | (±0.197, 0.057, 0.120) |

### 眨眼

重新导入两份 GLB 后，按 `EYE_UV` 范围筛选，左右眼片各 573 个顶点，无边与脸相连。脸上已画闭眼线。以下是 Blender 左下角为原点的 UV。

| 眼片 | u 左 | u 右 | v 下 | v 上 |
| --- | ---: | ---: | ---: | ---: |
| 左眼（+X） | 0.190 | 0.274 | 0.051 | 0.179 |
| 右眼（-X） | 0.286 | 0.370 | 0.051 | 0.179 |

在 Blender 内存中模拟沿 Z 轴压扁，中心取眼片下沿往上 15%。[剩余高度 10%](preview/blink_default.jpg) 时还露绿边，[剩余高度 2%](preview/blink.jpg) 时更接近闭眼。建议为这个角色单独试用 2%。两张图仅检查眼片形状，游戏里的眼骨和过渡还需验证。

## 复现

[建模脚本](concept/build.py)用原图截面曲线构造体表，融合手指和脚趾，提取等值面并减面，展开 UV 后按空间位置绘制颜色和明暗。原图保留不动。使用 Python 3.13、NumPy 2.5.5、SciPy 1.17.1、scikit-image 0.26.0、fast_simplification 0.2.0、trimesh 5.2.5、xatlas 0.0.11、Pillow 13.0.0。以下命令在角色目录执行，会重建相应文件。

```sh
python concept/build.py
python concept/build.py --parts
blender -b -P concept/render.py
```

在仓库根目录复查原版脚本。第二条命令的总图为 `/tmp/yolumo_parts/_sheet.png`，随交付保存为 `preview/parts_actions.png`。

```sh
blender -b -P tools/ue_pet/rig_humanoid.py -- assets/pets/yolumo/yolumo.glb /tmp/yolumo --preview
blender -b -P tools/ue_pet/rig_pet.py -- assets/pets/yolumo/concept/parts.glb /tmp/yolumo_parts/yolumo.fbx --height 43 --preview /tmp/yolumo_parts --preview-size 288
```
