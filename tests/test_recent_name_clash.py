"""回看截图不能覆盖“最近说过的台词”（12-12 实测：self.recent 被 RecentScreens 占了，事件反应全挂）。"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "companion"))
import inspect
from spiritpal import brain


def main():
    src = inspect.getsource(brain.Brain.start_recent) + inspect.getsource(brain.Brain._talk_shot_now)
    assert "self.recent" not in src and '"recent", None' not in src, "回看截图又用了 self.recent 这个名字"
    import tomllib
    cfg = tomllib.loads((pathlib.Path(__file__).resolve().parents[1] / "companion" / "config.toml").read_text(encoding="utf-8"))
    assert cfg["vision"]["recent"] is False, "回看截图默认要关（省显存）"
    print("PASS recent name clash")


if __name__ == "__main__":
    main()
