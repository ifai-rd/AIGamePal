#!/bin/bash
# 在 runner 虚拟机里以 root 运行（由 install.sh 调用）：DNS、Python、gh、runner 用户和 runner 服务。
# 标准输入是注册令牌（已注册过就可以是空的）。可以重复运行。照 IFAI OS 的 scripts/ci-runner/vm-setup.sh 精简。
set -euo pipefail

REPO_URL=https://github.com/ifai-rd/aigamepal
LABEL=aigamepal-studio
RUNNER_NAME=${RUNNER_NAME:?}
TOKEN=$(cat)
DIR=/home/runner/actions-runner

# 1. DNS：Mac Studio 所在网络的 DNS 会把一些域名解析到错误地址（IFAI OS 那边踩过）。
#    虚拟机改走加密 DNS（DoT），流量照常经过 Mac 上的 Clash TUN。
mkdir -p /etc/systemd/resolved.conf.d
cat > /etc/systemd/resolved.conf.d/aigamepal.conf <<'CONF'
[Resolve]
DNS=1.1.1.1#cloudflare-dns.com 1.0.0.1#cloudflare-dns.com 8.8.8.8#dns.google
DNSOverTLS=yes
Domains=~.
CONF
for f in /run/systemd/network/*.network; do
  [[ -e "$f" ]] || continue
  d=/etc/systemd/network/$(basename "$f").d
  mkdir -p "$d"
  printf '[Network]\nDNS=\n[DHCPv4]\nUseDNS=no\n[DHCPv6]\nUseDNS=no\n[IPv6AcceptRA]\nUseDNS=no\n' > "$d/aigamepal-no-dhcp-dns.conf"
done
systemctl restart systemd-networkd systemd-resolved
for _ in $(seq 1 12); do   # 刚重启的 resolved 头几次查询偶尔失败，重试最多约 1 分钟
  sleep 5
  code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 20 https://api.github.com/ || true)
  [[ "$code" == 200 ]] && break
done
[[ "$code" == 200 ]] || { echo "DNS 还不对：api.github.com 返回 $code（应为 200）。" >&2; resolvectl status >&2; exit 1; }

# 2. 不走 Mac 的代理（Lima 默认把 Clash 7897 写进 /etc/environment，apt 经它下载会整批超时）
sed -i -E '/^(http|https|ftp|all|no)_proxy=/Id' /etc/environment
rm -f /etc/apt/apt.conf.d/*proxy* 2>/dev/null || true
unset http_proxy https_proxy ftp_proxy all_proxy no_proxy HTTP_PROXY HTTPS_PROXY FTP_PROXY ALL_PROXY NO_PROXY

# 3. 软件：gh 和 zip（发版用）、编译 Python 扩展要的工具；设置页测试用的 Qt 库（装了 PySide6 时才用得上）
export DEBIAN_FRONTEND=noninteractive
PACKAGES=(gh jq unzip zip git curl ca-certificates build-essential python3 python3-venv
  libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3 fonts-wqy-zenhei)
if ! dpkg -s "${PACKAGES[@]}" >/dev/null 2>&1; then
  apt-get update -q
  apt-get install -yq "${PACKAGES[@]}"
fi

# 4. runner 用户（不给 sudo：本仓库的任务用不到）
id runner >/dev/null 2>&1 || useradd -m -s /bin/bash runner

# 5. runner 本体（最新版；之后它自己升级）
if [[ ! -x "$DIR/config.sh" ]]; then
  ver=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | jq -r .tag_name | sed 's/^v//')
  sudo -u runner mkdir -p "$DIR"
  curl -fsSL "https://github.com/actions/runner/releases/download/v$ver/actions-runner-linux-arm64-$ver.tar.gz" \
    | sudo -u runner tar xz -C "$DIR"
  "$DIR/bin/installdependencies.sh"
fi

# 6. 注册并装成 systemd 服务
if [[ ! -f "$DIR/.runner" ]]; then
  [[ -n "$TOKEN" ]] || { echo "$RUNNER_NAME 还没注册，需要 RUNNER_TOKEN。" >&2; exit 1; }
  (cd "$DIR" && sudo -u runner ./config.sh --unattended --url "$REPO_URL" --token "$TOKEN" \
    --name "$RUNNER_NAME" --labels "$LABEL" --work _work --replace)
fi
cd "$DIR"
timedatectl set-timezone Etc/UTC   # 跟 GitHub 自带的机器一样用 UTC
touch .env && chown runner:runner .env
grep -q '^TZ=' .env || echo 'TZ=Etc/UTC' >> .env
systemctl list-unit-files 'actions.runner.*' | grep -q '^actions\.runner\.' || ./svc.sh install runner
# runner 自己退出时 systemd 30 秒后拉起来（svc.sh 生成的服务默认不重启）
UNIT=$(systemctl list-unit-files 'actions.runner.*' --no-legend | awk 'NR==1{print $1}')
mkdir -p "/etc/systemd/system/$UNIT.d"
printf '[Service]\nRestart=always\nRestartSec=30\n' > "/etc/systemd/system/$UNIT.d/restart.conf"
systemctl daemon-reload
./svc.sh stop >/dev/null 2>&1 || true
./svc.sh start >/dev/null || true

echo "$RUNNER_NAME：$(./svc.sh status | grep -m1 -o 'active (running)' || echo '服务没在跑，看 journalctl -u actions.runner.*')"
