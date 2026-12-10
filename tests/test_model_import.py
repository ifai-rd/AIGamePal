"""玩家模型导入：glb（含贴图取色、翅膀拆分）、obj+mtl、简化、格式错误提示，以及 Lua 端解析和分段。"""
import json
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
from spiritpal import model_import as mi  # noqa: E402


def make_glb(path: Path):
    """一个身体方块 + 名为 Wing_L / Wing_R 的两片翅膀，米为单位、Y 朝上、正面朝 +Z。"""
    def quad(cx, cy, cz, sx, sy):
        p = np.array([[cx - sx, cy - sy, cz], [cx + sx, cy - sy, cz], [cx + sx, cy + sy, cz], [cx - sx, cy + sy, cz]], np.float32)
        return p, np.array([0, 1, 2, 0, 2, 3], np.uint16)
    meshes = [("Body", quad(0, 0, 0.1, 0.05, 0.1), [1, 0, 0, 1]),
              ("Wing_L", quad(-0.15, 0.05, 0, 0.1, 0.05), [0, 0, 1, 1]),
              ("Wing_R", quad(0.15, 0.05, 0, 0.1, 0.05), [0, 1, 0, 1])]
    blob, views, accs, gmeshes, nodes, mats = b"", [], [], [], [], []
    for i, (name, (pos, idx), color) in enumerate(meshes):
        for arr, ctype, typ, target in ((pos, 5126, "VEC3", 34962), (idx, 5123, "SCALAR", 34963)):
            while len(blob) % 4:
                blob += b"\0"
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": arr.nbytes, "target": target})
            blob += arr.tobytes()
            acc = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(arr), "type": typ}
            if typ == "VEC3":
                acc["min"], acc["max"] = pos.min(0).tolist(), pos.max(0).tolist()
            accs.append(acc)
        mats.append({"pbrMetallicRoughness": {"baseColorFactor": color}})
        gmeshes.append({"name": name, "primitives": [{"attributes": {"POSITION": len(accs) - 2}, "indices": len(accs) - 1, "material": i}]})
        nodes.append({"name": name, "mesh": i})
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0, 1, 2]}], "nodes": nodes, "meshes": gmeshes,
           "materials": mats, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    blob += b"\0" * (-len(blob) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob
    path.write_bytes(out)


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    # glb：三个部件、颜色、朝向
    make_glb(d / "pet.glb")
    st = mi.import_model(d / "pet.glb", d / "model.txt", size_cm=30)
    assert st["groups"] == ["body", "wingL", "wingR"], st
    assert st["triangles"] == 6 and st["colors"] == 3, st
    text = (d / "model.txt").read_text(encoding="utf-8")
    assert text.startswith("SPMODEL 1")
    # 左翅（glTF -X → UE -Y）转轴在靠身体一侧
    g = [l for l in text.splitlines() if l.startswith("g wingL")][0].split()
    assert float(g[3]) < 0, g

    # obj + mtl + 多边形面
    (d / "m.mtl").write_text("newmtl red\nKd 1 0 0\nnewmtl blue\nKd 0 0 1\n")
    (d / "m.obj").write_text("mtllib m.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\n"
                             "o body\nusemtl red\nf 1 2 3 4\no wing_r\nusemtl blue\nf 1 2 5\n")
    st = mi.import_model(d / "m.obj", d / "m.txt")
    assert st["triangles"] == 3 and st["groups"] == ["body", "wingR"], st

    # 不支持的格式给出能照着做的提示
    (d / "x.fbx").write_bytes(b"x")
    try:
        mi.import_model(d / "x.fbx", d / "x.txt")
        raise AssertionError("fbx 应该报错")
    except mi.ModelError as e:
        assert "Blender" in str(e)

    # 简化：一万多个三角形的网格压到上限以内
    n = 80
    xs, ys = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    pos = np.c_[xs.ravel(), ys.ravel(), np.sin(xs.ravel() * 6) * 0.1]
    tris = []
    for i in range(n - 1):
        for j in range(n - 1):
            a = i * n + j
            tris += [[a, a + 1, a + n], [a + 1, a + n + 1, a + n]]
    g = mi.Group("body", pos, np.ones_like(pos), np.array(tris))
    out = mi.normalize({"body": g}, max_tris=2000)
    assert len(out["body"].tri) <= 2000 and len(out["body"].tri) > 100, len(out["body"].tri)

    # Lua 端：解析、按颜色分段、双面三角形、坏文件报错
    from lupa import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    scripts = ROOT / "game-mod" / "ue4ss" / "Mods" / "SpiritPal" / "Scripts"
    lua.execute(f'package.path = "{scripts.as_posix()}/?.lua;" .. package.path')
    lua.execute("function StaticFindObject() return nil end; function FName(s) return s end")
    Model = lua.eval('(require("model"))')

    def call(f, *a):
        r = f(*a)
        return r if isinstance(r, tuple) else (r, None)
    m, err = call(Model.parse, text)
    assert m is not None, err
    assert len(list(m.groups.values())) == 3
    secs = Model.sections(m.groups[1])
    assert len(list(secs.values())) == 1
    s = secs[1]
    assert len(list(s.T.values())) == 12 and len(list(s.V.values())) == 4  # 2 个三角形 × 正反两面
    bad, err = call(Model.parse, "SPMODEL 1\ng body 0 0 0\nv 0 0 0 1 1 1\nt 0 1 2 0\n")
    assert bad is None and "不存在的顶点" in err, err
    bad, err = call(Model.parse, "hello")
    assert bad is None

print("test_model_import OK")
