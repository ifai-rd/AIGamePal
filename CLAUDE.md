# 维护说明（给参与开发的人和 AI）

- 项目：《影之刃零》AI 飞行陪伴精灵。`game-mod/` 是 UE4SS Lua mod，`companion/` 是 Python 桌面陪伴程序，二者通过 mod 的 `runtime/` 目录下的文件通信（state.json / events.jsonl / inbox.txt / ack.txt / settings.txt）。
- 用户面向中文玩家：界面文字、日志、文档都用简体中文，写给普通玩家能看懂。
- 默认角色“阿萤”是原创角色。不要加入任何现有游戏或动漫角色的名字、形象、声音。
- 跑测试：`pip install lupa numpy httpx trimesh scipy pillow`，然后运行 tests/ 下的 test_*.py（CI 同样配置）。改 Lua 先跑 test_lua、test_main_mock、test_livecfg。
- 性能红线：mod 每帧的引擎调用要少（现在约 7 次）；陪伴程序默认不占显卡（语音识别和合成都在 CPU）。
- 发版：把 CHANGELOG.md 的“未发布”改成 `## X.Y.Z`，main.lua 的 VERSION 改成同一个号，合并后在 GitHub Actions 里手动运行 release（填 X.Y.Z）。它会跑测试、检查版本号一致、打包 `AIGamePal-vX.Y.Z.zip` 并创建 Release。
- 实机测试机连不上 github.com，代码由 Mac 拉取后同步过去。
- **所有改动先进仓库，再从仓库同步到实机**（站长 2026-12-10 定）。不要直接改实机上的文件；在实机上调出来的东西，先提 PR。
  - 同步：`git archive` 打包 → 拷到实机 `D:\SpiritPal\downloads` → 覆盖到 `D:\SpiritPal` 和游戏目录的 `ue4ss\Mods\SpiritPal\Scripts`。不动 `.venv`、`config.local.toml`、`persona.local.toml`、`memory_*.json`、`runtime\`、日志。
  - 同步前确认游戏和陪伴程序都没在运行，先把要覆盖的旧文件备份到 `D:\SpiritPal\backup\<日期>`。
  - 同步后在 `D:\SpiritPal\DEPLOYED_FROM.txt` 写上部署的是哪个提交。
- 提交作者用 `ifai-rd <ifai-rd@users.noreply.github.com>`，不要用电脑上默认的个人邮箱（仓库以后可能公开）。
