# 维护说明（给参与开发的人和 AI）

- 项目：《影之刃零》AI 飞行陪伴精灵。`game-mod/` 是 UE4SS Lua mod，`companion/` 是 Python 桌面陪伴程序，二者通过 mod 的 `runtime/` 目录下的文件通信（state.json / events.jsonl / inbox.txt / ack.txt / settings.txt）。
- 用户面向中文玩家：界面文字、日志、文档都用简体中文，写给普通玩家能看懂。
- 默认角色“阿萤”是原创角色。不要加入任何现有游戏或动漫角色的名字、形象、声音。
- 跑测试：`pip install lupa numpy httpx`，然后运行 tests/ 下的 test_*.py（CI 同样配置）。改 Lua 先跑 test_lua、test_main_mock、test_livecfg。
- 性能红线：mod 每帧的引擎调用要少（现在约 7 次）；陪伴程序默认不占显卡（语音识别和合成都在 CPU）。
- 发版：把 CHANGELOG.md 的“未发布”改成 `## X.Y.Z`，main.lua 的 VERSION 改成同一个号，合并后在 GitHub Actions 里手动运行 release（填 X.Y.Z）。它会跑测试、检查版本号一致、打包 `AIGamePal-vX.Y.Z.zip` 并创建 Release。
- 实机测试机连不上 github.com，代码由 Mac 拉取后同步过去。
