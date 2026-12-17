# 测试放到 Mac Studio 上跑（自托管 runner）

GitHub 自带的机器要按分钟计费，账号付款出问题时任务根本不会开始（2026-12-17 遇到过：“recent account payments have failed”）。所以和 IFAI OS 项目一样，可以改到 Mac Studio 上跑：一台 Lima 的 Ubuntu 24.04 虚拟机，装 GitHub 的 runner，自托管的 runner 不收费。

IFAI OS 已经有 4 台 runner，但它们注册在 `ifai-os/ifai` 这个仓库上，别的账号的仓库派不过去，所以本仓库单独建一台（`aigamepal-runner-1`，2 核、4 GiB 内存）。本仓库的测试只有 Python 和 Lua，不要 Docker，一次几分钟，一台够用，常开也不占多少内存。

## 装（在 Mac Studio 上，一次就好）

1. 拿注册令牌：GitHub 上 ifai-rd/aigamepal → Settings → Actions → Runners → New self-hosted runner，选 Linux、ARM64，复制页面上 `./config.sh` 那行 `--token` 后面的值（一小时内有效）。
2. Mac Studio 的终端里（没装 Lima 先 `brew install lima`），在仓库目录运行：
   ```
   RUNNER_TOKEN=粘贴令牌 zsh tools/ci-runner/install.sh
   ```
   它会建虚拟机（不挂载 Mac 上的任何目录）、改用加密 DNS、装 Python 编译工具、gh、zip，注册 runner `aigamepal-studio-1`（标签 `aigamepal-studio`）并设成开机自启。可以重复运行。
3. 回到 Runners 页面，能看到 `aigamepal-studio-1` 是 Idle。
4. 切过去：Settings → Secrets and variables → Actions → Variables → New repository variable，名字 `CI_RUNNER`，值 `aigamepal-studio`。之后 tests 和 release 都在 Mac Studio 上跑。删掉这个变量就切回 GitHub 自带的机器。
5. 在没跑起来的 PR 页面点 Re-run jobs 试一次。

## 排查

- `limactl list` 看虚拟机在不在跑。
- `limactl shell aigamepal-runner-1 sudo journalctl -u 'actions.runner.*' -n 50` 看 runner 日志。
- Mac Studio 关机或睡眠时任务会一直排队，开机后自动接上。
- 删掉：先在 Runners 页面 Remove，再 `limactl delete -f aigamepal-runner-1`。
