# 参与开发

欢迎提 issue 和 PR。下面几条规矩先看一眼。

## 跑测试

```
pip install -r tests/requirements-ci.txt
python tests/run_all.py
```

不需要游戏、显卡、Blender：Lua 部分用 `lupa` 模拟 UE4SS 跑，大模型和语音都用假的。
加新测试只要新建 `tests/test_xxx.py`，CI 会自动发现，不用改 CI 配置。

只想跑一部分：`python tests/run_all.py lua model_kit`（文件名里带这些字的）。

## 提交规矩

- **界面文字、日志、文档都用简体中文**，写给普通玩家能看懂。
- **一个 PR 一件事**，尽量小。
- **更新说明写在 `changelog.d/<分支名>.md`**，不要改 `CHANGELOG.md`（发版时由 `tools/changelog.py` 合并，避免大家同时改一个文件冲突）。
- **性能红线**：游戏内 mod 每帧的引擎调用要少（现在约 7 次）；陪伴程序默认不占显卡（语音识别和合成都在 CPU 上）。加功能前先想想每帧多调了几次引擎。
- 改 Lua 后至少跑 `python tests/run_all.py lua main_mock livecfg`。
- 不要提交 `config.local.toml`、`persona.local.toml`、`memory_*.json`、`my_voices\`、`runtime\` 里的东西（已在 `.gitignore`）。提交前可以跑 `python tools/open_source_check.py` 查一遍。

## 原创和版权

- **只做原创角色。** 不加入任何现有游戏、动漫、影视角色的名字、外观、声音，“像某某”的仿制也不行。
- 不提交别人的声音、声音模型（社区声音模型一般只许个人使用）。
- 3D 模型、图片只提交你有权公开分发的（自己做的、CC0、CC-BY 并注明作者）。AI 生成的，确认生成工具的条款允许公开分发。
- 不从游戏里提取资源放进仓库。

## 目录

| 目录 | 是什么 |
|---|---|
| `game-mod/` | 游戏内 UE4SS Lua mod（生成精灵、跟随、字幕、导出游戏状态） |
| `companion/` | Python 陪伴程序（语音识别、大模型、语音合成、设置页面） |
| `skills/` | 给 AI 助手看的操作说明（安装排错、做形象、照图做宠物） |
| `tools/` | 一键安装、发版、开源自查、虚幻打包等脚本 |
| `assets/pets/` | 自带宠物的模型 |
| `docs/` | 机制说明、模型制作规范和踩坑记录 |

两部分怎么通信、为什么这样设计，见 [docs/机制与理念.md](docs/机制与理念.md)。
