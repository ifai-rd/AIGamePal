"""把训练存档的 VITS 模型瘦身：去掉优化器状态和训练专用的部分，存成半精度。约 450MB → 约 70MB，听感不变。

用法（在 companion 目录，用陪伴程序的 Python）：
    .venv\\Scripts\\python.exe ..\\tools\\vits_slim.py 原模型.pth [更多.pth ...] [--out 输出文件夹]
输出文件名不变，默认放进 companion/my_voices/vits/，配套的 .json 会一起拷过去。
"""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))

from spiritpal.vits import model_config, slim_checkpoint  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "companion" / "my_voices" / "vits")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for src in a.models:
        cfg = model_config(src)
        if not cfg:
            print(f"跳过 {src.name}：旁边没有配套的 .json")
            continue
        dst = a.out / src.name
        if dst.resolve() == src.resolve():
            print(f"跳过 {src.name}：输出和原文件是同一个，换个 --out")
            continue
        size = slim_checkpoint(src, dst)
        if not (a.out / cfg.name).exists():
            shutil.copy2(cfg, a.out / cfg.name)
        print(f"{src.name}：{src.stat().st_size / 1e6:.0f}MB → {size / 1e6:.0f}MB")


if __name__ == "__main__":
    main()
