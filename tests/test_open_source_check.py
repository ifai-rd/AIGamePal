"""开源自查（tools/open_source_check.py）：现在的仓库里没有密钥、个人路径、声音/模型权重、现有角色名；
检测规则本身也能抓到这些东西。以后有人不小心提交了，CI 会挂。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import open_source_check as osc  # noqa: E402


def test_repo_is_clean():
    bad, _warn = osc.check_tree()
    assert not bad, "\n".join(bad)


def test_rules_catch_things():
    # 拼出来的样例（源码里不直接写，免得这个测试文件自己被查出来）
    sk = "sk-" + "abcdefghijklmnopqrstuvwxyz123456"
    users = "C:" + "\\Users\\" + "zhangsan"
    mac = "/Us" + "ers/xiaoming"
    pem = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"
    samples = {
        f'api_key = "{sk}"': "密钥",
        f"放在 {users}\\Desktop\\a.glb": "个人路径",
        f"open {mac}/Downloads/a.png": "个人路径",
        pem: "密钥",
    }
    for line, kind in samples.items():
        bad, _ = osc.scan_text("x.md", line)
        assert bad and kind in bad[0], (line, bad)
    for ok in ("C:\\Users\\<you>\\.cache", "/home/user/aigamepal", 'api_key = ""', "D:\\SpiritPal\\backup"):
        bad, _ = osc.scan_text("x.md", ok)
        assert not bad, (ok, bad)
    _, warn = osc.scan_text("x.md", "联系 someone@qq.com 或 ifai-rd@users.noreply.github.com")
    assert len(warn) == 1 and "qq.com" in warn[0]
    assert osc.MEDIA.search("my_voices/a.wav") and osc.MEDIA.search("x/model.safetensors")
    assert not osc.MEDIA.search("companion/spiritpal/tts.py")


if __name__ == "__main__":
    test_repo_is_clean()
    test_rules_catch_things()
    print("ok")
