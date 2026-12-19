"""设置页面背后的读写层。

三个地方存东西，都只写“改过的部分”，原始文件不动，删掉对应文件就是恢复默认：
- companion/config.local.toml            陪伴程序设置（模型、声音引擎、按键……），覆盖 config.toml
- personas/<角色>/persona.local.toml      角色设置（名字、性格、音色、颜色），覆盖 persona.toml
- <游戏>/…/SpiritPal/runtime/settings.txt 游戏内精灵的实时设置（大小、位置、颜色、战斗行为），游戏每 2 秒读一次
"""
from __future__ import annotations

import copy
import os
import re
import shutil
from pathlib import Path

from .config import APP_DIR, _deep_merge, load_toml, resolve_runtime_dir

PERSONA_DIR = APP_DIR / "personas"


# ---------------------------------------------------------------- 简单的 TOML 写出（够本项目用）
def _key(k: str) -> str:
    return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else '"' + k.replace('"', '\\"') + '"'


def _val(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(round(v, 4))
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_val(x) for x in v) + "]"
    s = str(v)
    if "\n" in s:
        return '"""\n' + s.replace("\\", "\\\\").replace('"""', '\\"\\"\\"') + '"""'
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def dump_toml(data: dict) -> str:
    lines: list[str] = []

    def emit(table: dict, prefix: str):
        scalars = {k: v for k, v in table.items() if not isinstance(v, dict)}
        subs = {k: v for k, v in table.items() if isinstance(v, dict)}
        if prefix and scalars:
            lines.append(f"\n[{prefix}]")
        for k, v in scalars.items():
            lines.append(f"{_key(k)} = {_val(v)}")
        for k, v in subs.items():
            emit(v, f"{prefix}.{_key(k)}" if prefix else _key(k))

    emit(data, "")
    return "# 由“零伴设置”页面生成。删掉这个文件 = 恢复默认。\n" + "\n".join(lines).lstrip("\n") + "\n"


def _atomic_write(path: Path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _get(d: dict, path: str, default=None):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _set(d: dict, path: str, value):
    parts = path.split(".")
    cur = d
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


# ---------------------------------------------------------------- 游戏内实时设置
# 换了新键的老设置：存盘时丢掉（ShowNameTag → ShowName，CombatBehavior → CombatMode）
LEGACY_GAME_KEYS = {"ShowNameTag", "CombatBehavior"}
GAME_DEFAULTS = {
    "Scale": 1.0,
    "Mode": "shoulder_right",
    "SideOffset": 110,
    "HeightOffset": 60,
    "WingAmplitude": 1.0,
    "LightIntensity": 900,
    "PetScale": 1.0,            # 模型宠物放大倍数；设置页按“模型身高”（厘米）显示，见 pet_height_cm
    "PetBrightness": 1.0,       # 虚幻模型宠物（金发女王）的明暗，游戏里乘到材质亮度上
    "PetContrast": 1.0,         # 模型对比度（不受光材质 Tex_Color_Pow 的倍数）
    "PetSaturation": 0.7,       # 模型饱和度（按档换贴图；0.7 = 站长 12-17 定的 C 档莫兰迪）
    "CombatMode": "hide",       # 战斗时飞走（站长：进战斗一定要飞走）。老键 CombatBehavior=dodge 不再认，免得旧设置把她留在画面里
    "BossBehavior": "hide",
    "IdleStyle": "float",
    "Skin": "ayin",
    "ShowBubble": True,
    "ShowName": False,          # 头顶名字（老键 ShowNameTag 不再认：站长要默认不显示）
    "BubbleFontSize": 20,
    "HairColor": [0.10, 0.16, 0.26],
    "LightColor": [1.0, 0.84, 0.55],
}


def _game_val(v) -> str:
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (list, tuple)):
        return ",".join(f"{float(x):.3f}" for x in v)
    return str(v)


class SettingsStore:
    def __init__(self, app_dir: Path = APP_DIR):
        self.app_dir = app_dir
        self.base = load_toml(app_dir / "config.toml")
        self.local_path = app_dir / "config.local.toml"
        self.local = load_toml(self.local_path) if self.local_path.exists() else {}
        self.cfg = _deep_merge(self.base, self.local)

    # ---- 陪伴程序设置
    def get(self, path: str, default=None):
        return _get(self.cfg, path, default)

    def set(self, path: str, value):
        _set(self.local, path, value)
        _set(self.cfg, path, value)

    def save_app(self):
        _atomic_write(self.local_path, dump_toml(self.local))

    # ---- 角色
    def persona_key(self) -> str:
        return self.get("persona.name", "ayin")

    @staticmethod
    def list_personas() -> list[tuple[str, str]]:
        out = []
        if PERSONA_DIR.exists():
            for d in sorted(PERSONA_DIR.iterdir()):
                if (d / "persona.toml").exists():
                    data = load_toml(d / "persona.toml")
                    if (d / "persona.local.toml").exists():
                        data = _deep_merge(data, load_toml(d / "persona.local.toml"))
                    out.append((d.name, data.get("name", d.name)))
        return out

    @staticmethod
    def load_persona_data(key: str) -> tuple[dict, dict]:
        """返回 (合并后的数据, 只含改动的 local 数据)"""
        d = PERSONA_DIR / key
        base = load_toml(d / "persona.toml")
        local = load_toml(d / "persona.local.toml") if (d / "persona.local.toml").exists() else {}
        return _deep_merge(base, local), local

    @staticmethod
    def save_persona_local(key: str, local: dict):
        _atomic_write(PERSONA_DIR / key / "persona.local.toml", dump_toml(local))

    @staticmethod
    def reset_persona(key: str):
        p = PERSONA_DIR / key / "persona.local.toml"
        if p.exists():
            p.unlink()

    @staticmethod
    def create_persona(from_key: str, name: str) -> str:
        """复制一个现有角色作为新角色的起点，返回新文件夹名。"""
        base = re.sub(r"[^A-Za-z0-9_]+", "", name.encode("ascii", "ignore").decode()) or "custom"
        key, i = base.lower(), 1
        while (PERSONA_DIR / key).exists():
            i += 1
            key = f"{base.lower()}{i}"
        src, dst = PERSONA_DIR / from_key, PERSONA_DIR / key
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("persona.local.toml", "memory_*", "*.tmp"))
        # 把来源角色改过的内容也带上，并改名
        merged, _ = SettingsStore.load_persona_data(from_key)
        merged = copy.deepcopy(merged)
        # 原文件保留来源角色的名字和称呼，新名字写进 local：
        # 这样人设、事件提示里写死的“阿萤”“本萤”会被自动换成新角色的名字和自称
        merged.pop("prompt_from_traits", None)
        _atomic_write(dst / "persona.toml", dump_toml(merged))
        _atomic_write(dst / "persona.local.toml", dump_toml({"name": name}))
        return key

    # ---- 游戏内实时设置
    def runtime_dir(self) -> Path | None:
        try:
            return resolve_runtime_dir(self.get("game", {}) or {})
        except Exception:  # noqa: BLE001
            return None

    def _read_game_raw(self) -> dict:
        """settings.txt 现在的内容（键 → 原样的字符串），按文件里的顺序"""
        rd = self.runtime_dir()
        p = rd / "settings.txt" if rd else None
        raw = {}
        if p and p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("#") or "\t" not in line:
                    continue
                k, v = line.split("\t", 1)
                raw[k] = v
        return raw

    def load_game(self) -> dict:
        vals = dict(GAME_DEFAULTS)
        raw = self._read_game_raw()
        if raw:
            for k, v in raw.items():
                d = GAME_DEFAULTS.get(k)
                try:
                    if isinstance(d, bool):
                        vals[k] = v.strip() in ("1", "true")
                    elif isinstance(d, (int, float)) and not isinstance(d, bool):
                        vals[k] = type(d)(float(v))
                    elif isinstance(d, list) or k.endswith("Color"):
                        vals[k] = [float(x) for x in v.split(",")[:3]]
                    else:
                        vals[k] = v.strip()
                except ValueError:
                    pass
        # 记下读进来时的样子：保存时只写这次真改了的键（见 save_game）
        self._game_loaded = copy.deepcopy(vals)
        return vals

    def save_game(self, vals: dict, persona_colors: dict | None = None, name: str | None = None) -> Path | None:
        rd = self.runtime_dir()
        if not rd or not rd.parent.exists():
            return None
        rd.mkdir(exist_ok=True)
        # 12-19 实机：设置页面开了几个小时，这期间实测改过的设置（模型、头发参数、肤色）在页面点保存时被整份冲掉了。
        # 现在保存前先读一遍文件现在的内容，只把这次在页面里真改了的键写上去；没改的键保留文件里现在的值，
        # 页面不认识的键也原样保留
        snap = getattr(self, "_game_loaded", None)
        out = {k: v for k, v in self._read_game_raw().items()}
        for k, v in vals.items():
            changed = snap is None or k not in snap or snap[k] != v
            if changed or k not in out:
                out[k] = v
        # 每个键只写一次（实机 settings.txt 里颜色和名字各出现了两遍：读回来的旧值 + 这次又追加一遍）
        out = {k: v for k, v in out.items() if k not in LEGACY_GAME_KEYS}
        if persona_colors:
            for key, gk in (("body", "BodyColor"), ("wing", "WingColor"), ("accent", "AccentColor")):
                if persona_colors.get(key):
                    out[gk] = persona_colors[key]
        if name:
            out["NameTag"] = name
        lines = ["# 零伴设置页面写入，游戏每 2 秒自动读取。删掉 = 用 config.lua 默认值。"]
        lines += [f"{k}\t{v if isinstance(v, str) else _game_val(v)}" for k, v in out.items()]
        _atomic_write(rd / "settings.txt", "\n".join(lines) + "\n")
        self._game_loaded = copy.deepcopy(vals)
        return rd / "settings.txt"


# 金发女王这类人形模型按 43 厘米导出，游戏里身高 ≈ 43 × Scale × PetScale（12-17 实机量过：Scale 0.85、PetScale 1 约 37 厘米）
PET_MODEL_CM = 43.0
PET_HEIGHT_MIN, PET_HEIGHT_MAX = 30.0, 120.0   # 12-17 站长：最大 1.2 米


def pet_height_cm(pet_scale, scale) -> float:
    return PET_MODEL_CM * float(scale or 1.0) * float(pet_scale or 1.0)


def pet_scale_for_height(cm, scale) -> float:
    cm = max(PET_HEIGHT_MIN, min(PET_HEIGHT_MAX, float(cm)))
    ps = cm / (PET_MODEL_CM * max(0.05, float(scale or 1.0)))
    # 滑条按整厘米走，拖回默认那一格时差 1～2%（36 厘米 0.985、37 厘米 1.012），就近对齐到 1
    return 1.0 if abs(ps - 1.0) < 0.02 else ps
