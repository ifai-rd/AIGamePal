# 更新日志碎片

每个 PR 在这里新建一个自己的文件写更新说明，**不要直接改 CHANGELOG.md**（两个 PR 同时往“未发布”下面加行，必然冲突）。

- 文件名用分支名，比如 `custom-model.md`
- 内容就是几行 `- ` 开头的说明，写给玩家看
- 发版时运行 `python tools/changelog.py 1.5.0`：把所有碎片按文件名排序合进 CHANGELOG.md 的 `## 1.5.0`，再删掉碎片
