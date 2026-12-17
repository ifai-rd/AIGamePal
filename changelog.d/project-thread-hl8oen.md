### 新增
- 一键安装：双击 `install.bat`，先给电脑体检（显卡和显存、内存、硬盘、麦克风、网络、游戏和 UE4SS），按显卡挑大模型，再一步步装好，每一步都先问你。只想体检双击 `check_pc.bat`，结果存在 `install-report.txt`，求助时发给别人看。
- 照着一张图做宠物，不用 Blender、不用虚幻引擎：`python -m spiritpal.model_kit` 能检查模型、出四个角度的预览图、自动把头手腿拆开（游戏里会单独摆动）、导入游戏。给 AI 助手的一步一步说明在 `skills/aigamepal-pet-from-image`。
- 开源准备：开源自查工具 `tools/open_source_check.py`、发布清单 `docs/开源发布清单.md`、参与开发说明 `CONTRIBUTING.md`、第三方组件说明、issue 模板。

### 修复
- README 里“把一张图变成宠物”那一节指向不存在的脚本，改成新的流程。
