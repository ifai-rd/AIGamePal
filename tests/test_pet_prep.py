"""Blender 精修脚本测试：捏示例宠物 → 精修（带骨骼和 FBX）→ 检查结果。
需要 Blender 的 Python 模块（pip install bpy，约 400MB）；没装就跳过，CI 不装。"""
import importlib.util, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "blender"


def test_pet_prep():
    if importlib.util.find_spec("bpy") is None:
        print("SKIP test_pet_prep（没装 bpy）")
        return
    d = pathlib.Path(tempfile.mkdtemp())
    raw, out, fbx, png = d / "raw.glb", d / "pet.glb", d / "pet.fbx", d / "pet.png"
    subprocess.run([sys.executable, str(TOOLS / "make_demo_pet.py"), "--", str(raw)], check=True, capture_output=True)
    r = subprocess.run([sys.executable, str(TOOLS / "pet_prep.py"), "--", str(raw), str(out), "--height", "34",
                        "--rig", "--fbx", str(fbx), "--preview", str(png)], check=True, capture_output=True, text=True)
    log = r.stdout
    print(log)
    assert "删掉" in log and "Wing_L" in log and "tail_1" in log
    assert out.stat().st_size > 10000 and fbx.stat().st_size > 10000 and png.stat().st_size > 10000
    import trimesh
    s = trimesh.load(out)
    names = set(s.geometry)
    assert {"Wing_L", "Wing_R"} <= names, names
    tris = sum(len(g.faces) for g in s.geometry.values())
    assert tris <= 6000, tris
    lo, hi = s.bounds
    assert abs((hi[1] - lo[1]) - 0.34) < 0.01, (lo, hi)   # glTF 里 Y 朝上，高 34 厘米
    print("PASS test_pet_prep", tris, "个三角形")


if __name__ == "__main__":
    test_pet_prep()
