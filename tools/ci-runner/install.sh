#!/bin/zsh
# 在 Mac Studio 上给本仓库（ifai-rd/aigamepal）装 GitHub Actions 自托管 runner：一台 Lima 的 Ubuntu 24.04 虚拟机。
# 照 IFAI OS 项目 scripts/ci-runner/ 的做法改的，但单独一台：那边的 runner 注册在 ifai-os/ifai，
# 别的账号的仓库用不了，所以这里另建一台，标签 aigamepal-studio。本仓库的测试很轻（Python + Lua，不要 Docker），
# 2 核 4 GiB 就够。用法见 docs/ci-runner.md。可以重复运行：虚拟机和已注册的 runner 都会沿用。
#
#   RUNNER_TOKEN=… zsh tools/ci-runner/install.sh
#
# RUNNER_TOKEN：仓库 Settings → Actions → Runners → New self-hosted runner（Linux、ARM64）页面上
#               ./config.sh 那行 --token 后面的值，一小时内有效；已经注册过可以不填。
# 可选环境变量：CPUS=2、MEMORY=4（GiB）、DISK=20（GiB，按需占用）
set -euo pipefail

CPUS=${CPUS:-2}
MEMORY=${MEMORY:-4}
DISK=${DISK:-20}
RUNNER_TOKEN=${RUNNER_TOKEN:-}
HERE=${0:A:h}
vm=aigamepal-runner-1

[[ "$(uname)" == Darwin ]] || { echo "只支持 macOS。" >&2; exit 1 }
command -v limactl >/dev/null || { echo "缺 Lima：先运行 brew install lima。" >&2; exit 1 }

# 不用 grep -q：它读到第一行就退出，limactl 收到 SIGPIPE，pipefail 下会误判为不存在
if ! limactl list --format '{{.Name}}' | grep -x "$vm" >/dev/null; then
  echo "→ 建虚拟机 $vm（${CPUS} 核、${MEMORY} GiB 内存、${DISK} GiB 磁盘，不挂载 Mac 上的任何目录）"
  limactl create --name="$vm" --tty=false --cpus="$CPUS" --memory="$MEMORY" --disk="$DISK" \
    --set '.mounts = [] | .propagateProxyEnv = false | .timezone = "Etc/UTC"' template:ubuntu-24.04
fi
if [[ "$(limactl list --format '{{.Status}}' "$vm")" != Running ]]; then
  echo "→ 启动 $vm"
  limactl start --tty=false "$vm"
fi
limactl autostart enable "$vm" >/dev/null   # 开机（登录）后自动启动

echo "→ 配置 $vm"
limactl copy "$HERE/vm-setup.sh" "$vm:/tmp/vm-setup.sh"
# 令牌走标准输入，不出现在命令行里
print -r -- "$RUNNER_TOKEN" | limactl shell "$vm" sudo RUNNER_NAME="aigamepal-studio-1" bash /tmp/vm-setup.sh

echo
echo "装好了。仓库 Settings → Actions → Runners 里应该看到 aigamepal-studio-1（Idle，标签 aigamepal-studio）。"
echo "切过去：仓库 Settings → Secrets and variables → Actions → Variables 加 CI_RUNNER=aigamepal-studio；删掉就切回 GitHub。"
