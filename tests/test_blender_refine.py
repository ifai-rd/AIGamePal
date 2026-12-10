"""Blender 精修工具测试：捏示例宠物团团 → 清理、减面、烘色、加翅膀、出检查图；再绑骨骼导出 fbx。
需要 Blender 的 Python 模块（pip install bpy，约 400MB）；没装就跳过，CI 不装。"""
import importlib.util, json, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(*args):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return r.stdout


def test_blender_refine():
    if importlib.util.find_spec("bpy") is None:
        print("SKIP test_blender_refine（没装 bpy）")
        return
    d = pathlib.Path(tempfile.mkdtemp())
    run(ROOT / "tools/make_demo_pet.py", "--", d / "raw.glb")
    out = run(ROOT / "tools/blender_refine.py", "--", d / "raw.glb", d / "pet.glb", "--keep-largest", "--clean",
              "--faces", "6000", "--bake-colors", "--palette", "8", "--size", "34", "--add-wings", "auto",
              "--info", "--preview", d / "chk")
    info = json.loads(next(l for l in out.splitlines() if l.startswith("INFO "))[5:])
    print(info)
    assert info["wings"] == ["Wing_L", "Wing_R"] and info["triangles"] <= 6000, info
    assert all((d / f"chk_{t}.png").exists() for t in ("front", "side", "34"))
    out = run(ROOT / "tools/blender_refine.py", "--", d / "raw.glb", d / "pet.fbx", "--keep-largest",
              "--faces", "20000", "--size", "34", "--add-wings", "auto", "--rig")
    assert "tail_1" in out and "wing_l" in out and "Idle" in out, out[-800:]
    assert (d / "pet.fbx").stat().st_size > 50000
    print("PASS test_blender_refine")


if __name__ == "__main__":
    test_blender_refine()
