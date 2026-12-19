# 维护说明（给参与开发的人和 AI）

- 项目：《影之刃零》AI 飞行陪伴精灵。`game-mod/` 是 UE4SS Lua mod，`companion/` 是 Python 桌面陪伴程序，二者通过 mod 的 `runtime/` 目录下的文件通信（state.json / events.jsonl / inbox.txt / ack.txt / settings.txt）。
- 用户面向中文玩家：界面文字、日志、文档都用简体中文，写给普通玩家能看懂。
- 默认角色“阿萤”是原创角色。不要加入任何现有游戏或动漫角色的名字、形象、声音。
- 跑测试：`pip install -r tests/requirements-ci.txt`，然后 `python tests/run_all.py`（CI 同样配置；加新测试只要新建 tests/test_xxx.py，不用改 CI）。改 Lua 先跑 test_lua、test_main_mock、test_livecfg。
- 做新宠物模型（设定图、生成、绑骨、打包、实测）前，先读 `docs/宠物模型制作规范.md`，按里面的规则和检查清单走。
- 性能红线：mod 每帧的引擎调用要少（身体约 7 次，头发裙摆飘荡平均约 10～12 次）；陪伴程序默认不占显卡（语音识别和合成都在 CPU）。
- **会动的部位不许一卡一卡**（站长 2026-12-19 定）：刘海、嘴、马尾先后都卡过，都是骨头隔几帧才设一次、或角度硬夹/过门槛一下跳过去。改任何会动的部位（头发、裙摆、嘴、眨眼、新加的骨头）都要过 `tests/test_motion_smooth.py`，规则见 `docs/宠物模型制作规范.md` 第 11 条。
- 发版：先运行 `python tools/changelog.py X.Y.Z` 把 changelog.d/ 的碎片合进 CHANGELOG.md，main.lua 的 VERSION 改成同一个号，合并后在 GitHub Actions 里手动运行 release（填 X.Y.Z）。它会跑测试、检查版本号一致、打包 `AIGamePal-vX.Y.Z.zip` 并创建 Release。
- 实机测试机连不上 github.com，代码由 Mac 拉取后同步过去。
- **所有改动先进仓库，再从仓库同步到实机**（站长 2026-12-10 定）。不要直接改实机上的文件；在实机上调出来的东西（比如参数），写进 issue 或 PR 说明，由云端改进仓库。
  - 同步：`git archive` 打包 → 拷到实机 `D:\SpiritPal\downloads` → 覆盖到 `D:\SpiritPal` 和游戏目录的 `ue4ss\Mods\SpiritPal\Scripts`。不动 `.venv`、`config.local.toml`、`persona.local.toml`、`memory_*.json`、`my_voices\`、`runtime\`、日志。
  - 同步前确认游戏和陪伴程序都没在运行，先把要覆盖的旧文件备份到 `D:\SpiritPal\backup\<日期>`。
  - 同步后在 `D:\SpiritPal\DEPLOYED_FROM.txt` 写上部署的是哪个提交。
- 提交作者用 `ifai-rd <ifai-rd@users.noreply.github.com>`，不要用电脑上默认的个人邮箱（仓库以后可能公开）。

## 多个 AI 会话同时开发（防冲突，站长 2026-12-10 定）

本仓库同时有好几个 AI 会话在改（云端会话、连着实机的 Mac 会话等）。

**分工（站长 2026-12-10 定）**：
- 连着游戏 PC 的 Claude（Remote Control 会话）只做必须在 PC 上做的事：进游戏实测、Blender 和 UE 实测、同步部署、下载。发现要改代码，就提 issue 或在对应 PR 里写清楚（现象、日志、建议改法），**不自己写新功能**。
- 云端的 Claude 负责仓库里的代码、文档和 PR。
- **建模交给 GPT（站长 2026-12-17 定）**：设定图、建模、贴图、摆姿势这些“好不好看”的活，由站长 Mac 上的 GPT 做，只提交 `assets/pets/<名字>/`。Claude 不改那里的模型和贴图，不合格就在 PR 里写清楚退回。交接规则见 `docs/建模AI交接说明.md`。
- 站长没指定谁做的任务，默认归云端。

以前老冲突的原因有两类：
1. **大家都要改的公共文件**：CHANGELOG.md、tests.yml。已改成不用碰它们：
   - 更新说明写进 `changelog.d/<分支名>.md`，**不要改 CHANGELOG.md**（发版时由 tools/changelog.py 合并）。
   - 新测试直接新建 `tests/test_xxx.py`，CI 自动发现，**不要改 tests.yml**；缺的包加到 `tests/requirements-ci.txt`。
2. **两边做了同一件事**（比如两边各写了一套“宠物精修”）。所以开工前必须先看别人在做什么：

开工前：
- `git fetch` 后运行 `gh pr list --state open`，看每个打开的 PR 改了哪些文件（`gh pr view <号> --json files`）和标题。
- 要做的功能已经有人在做 → 不另起炉灶，在那个 PR 下留言补充，或者等它合并后在它的基础上改。
- 一开工就先推一个空提交、开草稿 PR，标题写清楚要做什么，相当于“占位”，别人一看就知道。
- 别人打开的 PR 正在改的文件，尽量不动；非动不可，在 PR 描述里写明“和 #N 改了同一个文件”。

做的过程中：
- PR 尽量小，一个 PR 一件事；做完尽快让站长合并，别攒着。
- 不要在另一个没合并的 PR 分支上叠新分支（叠了以后下面的一合并，上面的就冲突）。
- main 有新合并时当天 rebase 到最新 main 再推。
