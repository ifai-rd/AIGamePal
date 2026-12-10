"""读取 config.toml 和角色配置，自动寻找游戏目录。"""
from __future__ import annotations

import logging
import os
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("spiritpal")

APP_DIR = Path(__file__).resolve().parents[1]

MOD_RUNTIME_REL = Path("platform/steam/ue4ss/Mods/SpiritPal/runtime")
MOD_RUNTIME_ALT = [
    Path("platform/wegame/ue4ss/Mods/SpiritPal/runtime"),
]


def _deep_merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_toml(path: Path) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


def steam_libraries() -> list[Path]:
    """从注册表/常见位置找 Steam 库目录。"""
    roots: list[Path] = []
    if sys.platform == "win32":
        try:
            import winreg

            for hive, key in [
                (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
            ]:
                try:
                    with winreg.OpenKey(hive, key) as k:
                        for name in ("SteamPath", "InstallPath"):
                            try:
                                roots.append(Path(winreg.QueryValueEx(k, name)[0]))
                            except OSError:
                                pass
                except OSError:
                    pass
        except ImportError:
            pass
        for drive in "CDEFGH":
            roots += [Path(f"{drive}:/Program Files (x86)/Steam"), Path(f"{drive}:/Steam"), Path(f"{drive}:/SteamLibrary")]
    else:
        roots += [Path.home() / ".steam/steam", Path.home() / ".local/share/Steam"]
    libs: list[Path] = []
    for r in roots:
        vdf = r / "steamapps/libraryfolders.vdf"
        if vdf.exists():
            try:
                text = vdf.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(r'"path"\s+"([^"]+)"', text):
                    libs.append(Path(m.group(1).replace("\\\\", "\\")))
            except OSError:
                pass
        if (r / "steamapps").exists():
            libs.append(r)
    seen, out = set(), []
    for p in libs:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def find_game_dir() -> Path | None:
    for lib in steam_libraries():
        common = lib / "steamapps/common"
        if not common.exists():
            continue
        for name in ("PBZ", "Phantom Blade Zero", "PhantomBladeZero"):
            cand = common / name
            if (cand / "ProjectPBZ").exists():
                return cand
        # 兜底：任何含 ProjectPBZ 的目录
        try:
            for cand in common.iterdir():
                if (cand / "ProjectPBZ").exists():
                    return cand
        except OSError:
            pass
    return None


def resolve_runtime_dir(game_cfg: dict) -> Path | None:
    if game_cfg.get("runtime_dir"):
        return Path(game_cfg["runtime_dir"])
    gd = game_cfg.get("game_dir") or ""
    game = Path(gd) if gd else find_game_dir()
    if not game:
        return None
    for rel in [MOD_RUNTIME_REL, *MOD_RUNTIME_ALT]:
        if (game / rel).parent.exists():
            return game / rel
    return game / MOD_RUNTIME_REL


@dataclass
class Persona:
    key: str
    dir: Path
    name: str
    data: dict = field(default_factory=dict)

    @property
    def system_prompt(self) -> str:
        p = self.data.get("system_prompt", "")
        return p.replace("{name}", self.name).replace("{call}", str(self.data.get("player_call", "大侠")))

    def get(self, *keys, default=None):
        d = self.data
        for k in keys:
            if not isinstance(d, dict) or k not in d:
                return default
            d = d[k]
        return d


def load_persona(key: str) -> Persona:
    """persona.toml 是角色原版；设置页面改过的内容存在同目录 persona.local.toml，叠加在上面（删掉它 = 恢复原版）。"""
    pdir = APP_DIR / "personas" / key
    if not (pdir / "persona.toml").exists():
        raise FileNotFoundError(f"找不到角色配置 {pdir / 'persona.toml'}")
    data = load_toml(pdir / "persona.toml")
    local = pdir / "persona.local.toml"
    if local.exists():
        try:
            data = _deep_merge(data, load_toml(local))
        except Exception as e:
            log.warning("角色自定义文件读不了，先用原版：%s（%s）", local, e)
    return Persona(key=key, dir=pdir, name=data.get("name", key), data=data)


def list_personas() -> list[dict]:
    out = []
    for p in sorted((APP_DIR / "personas").glob("*/persona.toml")):
        try:
            d = load_persona(p.parent.name)
            out.append({"key": d.key, "name": d.name, "custom": (p.parent / "persona.local.toml").exists()})
        except Exception:
            continue
    return out


def _tk_merge(table, updates: dict):
    import tomlkit

    for k, v in updates.items():
        if isinstance(v, dict):
            if k not in table or not isinstance(table[k], dict):
                table[k] = tomlkit.table()
            _tk_merge(table[k], v)
        else:
            table[k] = v


def write_toml(path: Path, updates: dict, header: str = "", replace: bool = False):
    """把 updates 合并进 TOML 文件（保留文件里原有的注释）；先写临时文件再替换，写到一半断电也不会把配置弄坏。"""
    import tomlkit

    if path.exists() and not replace:
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
    else:
        doc = tomlkit.document()
        for line in header.strip().splitlines():
            doc.add(tomlkit.comment(line.lstrip("# ")))
    _tk_merge(doc, updates)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(tomlkit.dumps(doc), encoding="utf-8")
    os.replace(tmp, path)


def load_config(path: Path | None = None) -> dict:
    path = path or (APP_DIR / "config.toml")
    cfg = load_toml(path)
    local = path.with_name("config.local.toml")
    if local.exists():
        try:
            cfg = _deep_merge(cfg, load_toml(local))
        except Exception as e:
            log.warning("config.local.toml 读不了，先用默认配置：%s", e)
    return cfg


def save_local_config(updates: dict, path: Path | None = None):
    """把设置页面改的项合并进 config.local.toml（config.toml 保持原样，方便以后升级覆盖）。"""
    path = path or (APP_DIR / "config.local.toml")
    write_toml(path, updates,
               "本机自定义设置（设置页面自动写入，会覆盖 config.toml 里的同名项）。删掉这个文件 = 全部恢复默认。")
