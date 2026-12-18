"""开源前自查：仓库里有没有不该公开的东西。只读，不改任何文件。

    python tools/open_source_check.py            查现在的文件（git 里跟踪的）
    python tools/open_source_check.py --history  连 git 历史一起查（提交作者邮箱、历史里删掉的大文件和密钥）

查这几类（✗ = 必须处理，· = 看一眼）：
  ✗ 密钥：API Key、GitHub/云服务的令牌、私钥
  ✗ 个人路径：C:\\Users\\某人、/Users/某人、/home/某人（会暴露电脑用户名）
  ✗ 声音和模型权重：.wav .mp3 .pth .ckpt .onnx .safetensors 等。社区声音模型只许个人使用，不能进仓库和发布包
  ✗ 现有游戏/动漫角色名（项目只做原创角色）
  · 个人邮箱（noreply 和示例邮箱不算）、超过 5MB 的文件
见 docs/开源发布清单.md。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = "tools/open_source_check.py"

SECRET = re.compile(
    r"(sk-[A-Za-z0-9_\-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gho_[A-Za-z0-9]{30,}"
    r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{35}|xox[baprs]-[A-Za-z0-9\-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|(?:api_key|apikey|secret|token|password)\s*=\s*[\"'][A-Za-z0-9_\-]{16,}[\"'])")
# 用户名是这些的不算（文档里的示例路径）
PATH_OK = {"user", "users", "public", "default", "username", "you", "yourname", "xxx", "me", "runner", "<you>", "name"}
PERSONAL_PATH = re.compile(r"(?:[A-Za-z]:\\\\?Users\\\\?|/Users/|/home/)([A-Za-z0-9_.\-]+)")
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
EMAIL_OK = re.compile(r"(noreply|no-reply|example\.(com|org)|@users\.noreply\.github\.com|anthropic\.com$)", re.I)
MEDIA = re.compile(r"\.(wav|mp3|ogg|flac|m4a|pth|ckpt|onnx|safetensors|pt|bin|gguf|npz)$", re.I)
# 现有游戏、动漫角色和公司名（项目只做原创角色，文档里也不提，免得被当成仿制）
IP_NAMES = ["派蒙", "Paimon", "米哈游", "miHoYo", "原神", "Genshin", "皮卡丘", "Pikachu", "初音", "Hatsune"]
BIG = 5 * 1024 * 1024


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True).stdout
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def scan_text(rel: str, text: str) -> tuple[list[str], list[str]]:
    bad, warn = [], []
    for i, line in enumerate(text.splitlines(), 1):
        if SECRET.search(line):
            bad.append(f"{rel}:{i} 像是密钥：{line.strip()[:80]}")
        for m in PERSONAL_PATH.finditer(line):
            if m.group(1).lower() not in PATH_OK:
                bad.append(f"{rel}:{i} 个人路径：{m.group(0)}")
        for e in EMAIL.findall(line):
            if not EMAIL_OK.search(e):
                warn.append(f"{rel}:{i} 邮箱：{e}")
        for n in IP_NAMES:
            if n in line:
                bad.append(f"{rel}:{i} 现有角色/公司名“{n}”")
    return bad, warn


def check_tree() -> tuple[list[str], list[str]]:
    bad, warn = [], []
    for rel in tracked():
        p = ROOT / rel
        if not p.is_file():
            continue
        if MEDIA.search(rel):
            bad.append(f"{rel} 声音或模型权重文件，不能进仓库（社区声音模型只许个人使用）")
        size = p.stat().st_size
        if size > BIG:
            warn.append(f"{rel} 有 {size / 1048576:.1f} MB，确认需要放进仓库")
        if rel == SELF or size > 2 * 1024 * 1024:
            continue
        data = p.read_bytes()
        if b"\0" in data[:4096]:
            continue
        b, w = scan_text(rel, data.decode("utf-8", "replace"))
        bad += b
        warn += w
    return bad, warn


def check_history() -> tuple[list[str], list[str]]:
    bad, warn = [], []
    emails = {}
    for line in git("log", "--all", "--format=%ae%x09%ce").splitlines():
        for e in line.split("\t"):
            if e:
                emails[e] = emails.get(e, 0) + 1
    for e, n in sorted(emails.items(), key=lambda x: -x[1]):
        if not EMAIL_OK.search(e):
            warn.append(f"历史提交里的作者邮箱：{e}（{n} 次）。公开后所有人都能看到")
    blobs = git("rev-list", "--objects", "--all")
    paths = {}
    for line in blobs.splitlines():
        sha, _, path = line.partition(" ")
        if path:
            paths[sha] = path
    info = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype) %(objectname) %(objectsize)"], cwd=ROOT,
                          input="\n".join(paths), capture_output=True, text=True).stdout
    for line in info.splitlines():
        t, sha, size = line.split()
        if t == "blob" and (MEDIA.search(paths[sha]) or int(size) > BIG):
            bad.append(f"历史里有 {paths[sha]}（{int(size) / 1048576:.1f} MB）") if MEDIA.search(paths[sha]) else \
                warn.append(f"历史里有大文件 {paths[sha]}（{int(size) / 1048576:.1f} MB）")
    for line in git("log", "--all", "-p", "--format=commit %h").splitlines():
        if line.startswith("+") and SECRET.search(line):
            bad.append(f"历史里出现过像密钥的内容：{line[:80]}")
    return bad, warn


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    argv = sys.argv[1:] if argv is None else argv
    bad, warn = check_tree()
    if "--history" in argv:
        b, w = check_history()
        bad += b
        warn += w
    for x in bad:
        print("✗ " + x)
    for x in warn:
        print("· " + x)
    print(f"\n{len(bad)} 个必须处理，{len(warn)} 个看一眼。" if bad or warn else "没发现问题。")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
