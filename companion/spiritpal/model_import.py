"""把玩家自己的 3D 模型（.glb / .gltf / .obj）转成游戏内精灵能直接用的小文件。

为什么要转：游戏里的 mod 只能用游戏里“打包好”的资源，网上下载的模型要用 UE 5.7 编辑器重新打包才行，
对新手太难。这里改成：陪伴程序把模型读成一串顶点和三角形（颜色烤进顶点），写成 model.txt，
游戏内 mod 用引擎自带的 ProceduralMeshComponent 当场拼出来。不用装 UE，不改游戏文件。

限制（写给玩家看的说明在 README）：
- 只要形状和颜色；贴图会按顶点取色，细节花纹会变糊。低多边形（low-poly）风格的模型效果最好。
- 不带骨骼动画。模型里名字带 wing 和 L/R（如 Wing_L、wingR、左翅）的部件会单独拆出来，跟着扇动。
- 三角形太多会自动简化（默认上限 6000 个）。

命令行：python -m spiritpal --import-model 文件路径 [--model-size 30] [--model-yaw 0]
"""
from __future__ import annotations

import base64
import io
import json
import logging
import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

FORMAT_HEADER = "SPMODEL 1"
MAX_TRIS = 6000


@dataclass
class Group:
    name: str
    pos: list = field(default_factory=list)   # (n,3) float，UE 坐标，单位 cm
    col: list = field(default_factory=list)   # (n,3) 0..1
    tri: list = field(default_factory=list)   # (m,3) int


class ModelError(Exception):
    pass


# ---------------------------------------------------------------- 分组：翅膀单独拆出来

_WING = re.compile(r"wing|翅|翼", re.I)
_LEFT = re.compile(r"(^|[^a-z])(l|left)([^a-z]|$)|左|_l\b|\.l\b|wingl", re.I)
_RIGHT = re.compile(r"(^|[^a-z])(r|right)([^a-z]|$)|右|_r\b|\.r\b|wingr", re.I)


def group_of(name: str) -> str:
    n = name or ""
    if _WING.search(n):
        if _LEFT.search(n):
            return "wingL"
        if _RIGHT.search(n):
            return "wingR"
    return "body"


# ---------------------------------------------------------------- glTF

_COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _read_gltf(path: Path):
    data = path.read_bytes()
    if data[:4] == b"glTF":
        _, _, length = struct.unpack_from("<III", data, 0)
        off, doc, bin_chunk = 12, None, b""
        while off < length:
            clen, ctype = struct.unpack_from("<II", data, off)
            chunk = data[off + 8: off + 8 + clen]
            if ctype == 0x4E4F534A:
                doc = json.loads(chunk.decode("utf-8"))
            elif ctype == 0x004E4942:
                bin_chunk = chunk
            off += 8 + clen
        if doc is None:
            raise ModelError("glb 文件里没有 JSON 部分")
    else:
        doc, bin_chunk = json.loads(data.decode("utf-8")), b""

    buffers = []
    for b in doc.get("buffers", []):
        uri = b.get("uri")
        if uri is None:
            buffers.append(bin_chunk)
        elif uri.startswith("data:"):
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            buffers.append((path.parent / uri).read_bytes())
    return doc, buffers


def _accessor(doc, buffers, idx):
    a = doc["accessors"][idx]
    n, k = a["count"], _NCOMP[a["type"]]
    dt = np.dtype(_COMP[a["componentType"]])
    if "bufferView" not in a:
        return np.zeros((n, k), dtype=np.float32)
    bv = doc["bufferViews"][a["bufferView"]]
    buf = buffers[bv["buffer"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride") or dt.itemsize * k
    if stride == dt.itemsize * k:
        arr = np.frombuffer(buf, dtype=dt, count=n * k, offset=start).reshape(n, k)
    else:
        raw = np.frombuffer(buf, dtype=np.uint8, count=stride * (n - 1) + dt.itemsize * k, offset=start)
        arr = np.lib.stride_tricks.as_strided(raw, shape=(n, dt.itemsize * k), strides=(stride, 1)).copy()
        arr = arr.view(dt).reshape(n, k)
    arr = arr.astype(np.float64)
    if a.get("normalized") and dt.kind in "iu":
        arr = arr / float(np.iinfo(dt).max)
    return arr


def _node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    t = np.array(node.get("translation", [0, 0, 0]), dtype=np.float64)
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    s = np.array(node.get("scale", [1, 1, 1]), dtype=np.float64)
    r = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    m = np.eye(4)
    m[:3, :3] = r * s
    m[:3, 3] = t
    return m


def _texture_image(doc, buffers, base: Path, tex_index):
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        tex = doc["textures"][tex_index]
        img = doc["images"][tex["source"]]
        if "bufferView" in img:
            bv = doc["bufferViews"][img["bufferView"]]
            raw = buffers[bv["buffer"]][bv.get("byteOffset", 0): bv.get("byteOffset", 0) + bv["byteLength"]]
        elif img.get("uri", "").startswith("data:"):
            raw = base64.b64decode(img["uri"].split(",", 1)[1])
        else:
            raw = (base / img["uri"]).read_bytes()
        return np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), dtype=np.float64) / 255.0
    except Exception as e:  # 贴图坏了就只用材质颜色
        log.warning("贴图读取失败，只用材质颜色：%s", e)
        return None


def _sample(img, uv):
    h, w = img.shape[:2]
    u = np.mod(uv[:, 0], 1.0)
    v = np.mod(uv[:, 1], 1.0)
    x = np.clip((u * (w - 1)).round().astype(int), 0, w - 1)
    y = np.clip((v * (h - 1)).round().astype(int), 0, h - 1)
    return img[y, x]


def load_gltf(path: Path) -> dict[str, Group]:
    doc, buffers = _read_gltf(path)
    groups: dict[str, Group] = {}
    tex_cache = {}

    def material_color(prim, n, uv):
        col = np.ones((n, 3))
        mi = prim.get("material")
        if mi is None:
            return col
        pbr = doc["materials"][mi].get("pbrMetallicRoughness", {})
        col = col * np.array(pbr.get("baseColorFactor", [1, 1, 1, 1])[:3])
        bt = pbr.get("baseColorTexture")
        if bt is not None and uv is not None:
            ti = bt["index"]
            if ti not in tex_cache:
                tex_cache[ti] = _texture_image(doc, buffers, path.parent, ti)
            if tex_cache[ti] is not None:
                col = col * _sample(tex_cache[ti], uv)
        return col

    def walk(ni, parent, inherited_name):
        node = doc["nodes"][ni]
        m = parent @ _node_matrix(node)
        name = node.get("name") or ""
        gname = group_of(name) if group_of(name) != "body" else inherited_name
        if "mesh" in node:
            mesh = doc["meshes"][node["mesh"]]
            g2 = group_of(mesh.get("name", "")) if gname == "body" else gname
            for prim in mesh.get("primitives", []):
                if prim.get("mode", 4) != 4:
                    continue
                at = prim["attributes"]
                pos = _accessor(doc, buffers, at["POSITION"])[:, :3]
                n = len(pos)
                idx = _accessor(doc, buffers, prim["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in prim \
                    else np.arange(n).reshape(-1, 3)
                uv = _accessor(doc, buffers, at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
                col = material_color(prim, n, uv)
                if "COLOR_0" in at:
                    col = col * _accessor(doc, buffers, at["COLOR_0"])[:, :3]
                world = (np.c_[pos, np.ones(n)] @ m.T)[:, :3]
                _add(groups, g2, world, col, idx)
        for c in node.get("children", []):
            walk(c, m, gname)

    scene = doc["scenes"][doc.get("scene", 0)] if doc.get("scenes") else {"nodes": list(range(len(doc.get("nodes", []))))}
    for ni in scene.get("nodes", []):
        walk(ni, np.eye(4), "body")
    if not groups:
        raise ModelError("模型里没有可用的三角形网格")
    # glTF：Y 朝上、模型正面朝 +Z、单位米 → UE：Z 朝上、正面朝 +X、单位厘米
    for g in groups.values():
        p = g.pos
        g.pos = np.c_[p[:, 2], p[:, 0], p[:, 1]] * 100.0
    return groups


# ---------------------------------------------------------------- OBJ

def _read_mtl(path: Path):
    mats, cur = {}, None
    if not path.exists():
        return mats
    for line in path.read_text(errors="ignore").splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        if parts[0] == "newmtl":
            cur = " ".join(parts[1:])
            mats[cur] = {"kd": np.ones(3), "map": None}
        elif cur and parts[0] == "Kd" and len(parts) >= 4:
            mats[cur]["kd"] = np.array([float(x) for x in parts[1:4]])
        elif cur and parts[0] == "map_Kd":
            mats[cur]["map"] = path.parent / " ".join(parts[1:])
    return mats


def load_obj(path: Path) -> dict[str, Group]:
    vs, vts, vcs = [], [], []
    mats, cur_mat, cur_name = {}, None, ""
    faces = []  # (group, mat, [(vi, ti)])
    for line in path.read_text(errors="ignore").splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        k = parts[0]
        if k == "v":
            vs.append([float(x) for x in parts[1:4]])
            vcs.append([float(x) for x in parts[4:7]] if len(parts) >= 7 else None)
        elif k == "vt":
            vts.append([float(x) for x in parts[1:3]])
        elif k == "mtllib":
            mats.update(_read_mtl(path.parent / " ".join(parts[1:])))
        elif k == "usemtl":
            cur_mat = " ".join(parts[1:])
        elif k in ("o", "g"):
            cur_name = " ".join(parts[1:])
        elif k == "f":
            refs = []
            for p in parts[1:]:
                a = p.split("/")
                vi = int(a[0])
                ti = int(a[1]) if len(a) > 1 and a[1] else None
                refs.append((vi - 1 if vi > 0 else len(vs) + vi, (ti - 1 if ti > 0 else len(vts) + ti) if ti else None))
            for i in range(1, len(refs) - 1):  # 多边形拆三角
                faces.append((group_of(cur_name), cur_mat, [refs[0], refs[i], refs[i + 1]]))
    if not faces:
        raise ModelError("OBJ 里没有面")
    images = {}
    groups: dict[str, Group] = {}
    for gname, mname, tri in faces:
        pos = np.array([vs[vi] for vi, _ in tri], dtype=np.float64)
        col = np.ones((3, 3))
        m = mats.get(mname)
        if m:
            col = col * m["kd"]
            if m["map"] is not None:
                if m["map"] not in images:
                    try:
                        from PIL import Image
                        images[m["map"]] = np.asarray(Image.open(m["map"]).convert("RGB"), dtype=np.float64) / 255.0
                    except Exception:
                        images[m["map"]] = None
                img = images[m["map"]]
                if img is not None and all(t is not None for _, t in tri):
                    uv = np.array([vts[t] for _, t in tri])
                    uv[:, 1] = 1.0 - uv[:, 1]  # OBJ 的 v 从下往上
                    col = col * _sample(img, uv)
        if all(vcs[vi] is not None for vi, _ in tri):
            col = col * np.array([vcs[vi] for vi, _ in tri])
        _add(groups, gname, pos, col, np.array([[0, 1, 2]]))
    # OBJ 一般 Y 朝上、正面朝 +Z（和 glTF 一样），单位不定，后面会统一缩放
    for g in groups.values():
        p = g.pos
        g.pos = np.c_[p[:, 2], p[:, 0], p[:, 1]]
    return groups


# ---------------------------------------------------------------- 公共处理

def _add(groups, name, pos, col, tri):
    g = groups.setdefault(name, Group(name, np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)))
    base = len(g.pos)
    g.pos = np.vstack([g.pos, pos])
    g.col = np.vstack([g.col, np.clip(col, 0, 1)])
    g.tri = np.vstack([g.tri, tri + base])


def _simplify(g: Group, max_tris: int) -> Group:
    """顶点聚类简化：把模型切成小格子，同一格里的顶点合成一个。够用、快、不依赖别的库。"""
    if len(g.tri) <= max_tris:
        return g
    lo, hi = g.pos.min(0), g.pos.max(0)
    size = float((hi - lo).max()) or 1.0
    cells = 64
    for _ in range(12):
        key = np.floor((g.pos - lo) / (size / cells)).astype(np.int64)
        uniq, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        tri = inv[g.tri]
        tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
        tri = np.unique(np.sort(tri, axis=1), axis=0) if len(tri) > max_tris * 4 else tri
        if len(tri) <= max_tris or cells <= 4:
            break
        cells = int(cells * 0.8)
    n = len(uniq)
    pos = np.zeros((n, 3)); col = np.zeros((n, 3)); cnt = np.zeros(n)
    np.add.at(pos, inv, g.pos); np.add.at(col, inv, g.col); np.add.at(cnt, inv, 1)
    cnt[cnt == 0] = 1
    return Group(g.name, pos / cnt[:, None], col / cnt[:, None], tri)


def normalize(groups: dict[str, Group], size_cm: float = 30.0, yaw_deg: float = 0.0, max_tris: int = MAX_TRIS):
    """转正、居中、缩放到最大边 size_cm，三角形超了就简化。返回 {name: Group}，每组带 pivot。"""
    allp = np.vstack([g.pos for g in groups.values()])
    lo, hi = allp.min(0), allp.max(0)
    center = (lo + hi) / 2
    extent = float((hi - lo).max())
    if extent <= 0:
        raise ModelError("模型大小是 0")
    k = size_cm / extent
    yaw = math.radians(yaw_deg)
    rot = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    total = sum(len(g.tri) for g in groups.values())
    out = {}
    for name, g in groups.items():
        p = ((g.pos - center) * k) @ rot.T
        g2 = Group(name, p, g.col, g.tri)
        budget = max(200, int(max_tris * len(g.tri) / max(1, total)))
        g2 = _simplify(g2, budget)
        if name.startswith("wing"):
            # 翅膀绕“靠近身体的那条边”扇动
            inner = g2.pos[np.argmin(np.abs(g2.pos[:, 1]))]
            pivot = np.array([g2.pos[:, 0].mean(), inner[1], g2.pos[:, 2].mean()])
        else:
            pivot = np.zeros(3)
        g2.pivot = pivot
        g2.pos = g2.pos - pivot
        out[name] = g2
    return out


def palette(groups: dict[str, Group], k: int = 8, iters: int = 12):
    """把所有三角形的颜色聚成最多 k 种。游戏里每种颜色一块，用引擎自带材质上色（不依赖顶点色材质）。"""
    tc = np.vstack([g.col[g.tri].mean(1) for g in groups.values() if len(g.tri)])
    uniq = np.unique(np.round(tc, 2), axis=0)
    if len(uniq) <= k:
        centers = uniq
    else:
        # 最远点初始化：眼睛、腮红这种面积小但显眼的颜色不会被大面积颜色吞掉
        centers = [uniq[np.argmax(np.bincount(np.unique(np.round(tc, 2), axis=0, return_inverse=True)[1].ravel()))]]
        for _ in range(k - 1):
            d = np.min(((uniq[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), 1)
            centers.append(uniq[int(np.argmax(d))])
        centers = np.array(centers, dtype=np.float64)
        for _ in range(iters):
            lab = np.argmin(((tc[:, None, :] - centers[None]) ** 2).sum(-1), 1)
            for i in range(len(centers)):
                m = lab == i
                if m.any():
                    centers[i] = tc[m].mean(0)
    return centers


def write_model(groups: dict[str, Group], path: Path, source: str = "") -> dict:
    lines = [FORMAT_HEADER, f"# source {Path(source).name}" if source else "# source ?"]
    stats = {"vertices": 0, "triangles": 0, "groups": [], "colors": 0}
    centers = palette(groups)
    stats["colors"] = len(centers)
    for i, (r, g_, b) in enumerate(centers):
        lines.append(f"p {i} {r:.3f} {g_:.3f} {b:.3f}")
    for name in sorted(groups, key=lambda n: (n != "body", n)):
        g = groups[name]
        px, py, pz = (float(x) for x in getattr(g, "pivot", np.zeros(3)))
        lines.append(f"g {name} {px:.2f} {py:.2f} {pz:.2f}")
        for (x, y, z), (r, gg, b) in zip(g.pos, g.col):
            lines.append(f"v {x:.2f} {y:.2f} {z:.2f} {r:.3f} {gg:.3f} {b:.3f}")
        tc = g.col[g.tri].mean(1) if len(g.tri) else np.zeros((0, 3))
        lab = np.argmin(((tc[:, None, :] - centers[None]) ** 2).sum(-1), 1) if len(tc) else []
        for (a, b, c), li in zip(g.tri, lab):
            lines.append(f"t {int(a)} {int(b)} {int(c)} {int(li)}")
        stats["vertices"] += len(g.pos)
        stats["triangles"] += len(g.tri)
        stats["groups"].append(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(path)
    return stats


def import_model(src: str | Path, dst: str | Path, size_cm: float = 30.0, yaw_deg: float = 0.0,
                 max_tris: int = MAX_TRIS) -> dict:
    src = Path(src)
    ext = src.suffix.lower()
    if ext in (".glb", ".gltf"):
        groups = load_gltf(src)
    elif ext == ".obj":
        groups = load_obj(src)
    elif ext in (".fbx", ".blend", ".pmx", ".vrm", ".uasset"):
        raise ModelError(f"不支持 {ext}。请先用 Blender 打开，导出成 .glb（文件 → 导出 → glTF 2.0）再导入")
    else:
        raise ModelError(f"不认识的文件类型 {ext}，支持 .glb / .gltf / .obj")
    groups = normalize(groups, size_cm, yaw_deg, max_tris)
    stats = write_model(groups, Path(dst), str(src))
    log.info("模型已转换：%s → %s（%d 顶点，%d 三角形，部件 %s）", src.name, dst, stats["vertices"],
             stats["triangles"], ",".join(stats["groups"]))
    return stats
