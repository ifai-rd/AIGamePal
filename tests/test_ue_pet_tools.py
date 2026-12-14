"""虚幻打包宠物的工具：UE 导入脚本语法要对；装了 bpy 的话，真跑一遍 Blender 加骨骼、做动作、导出 fbx。"""
import ast
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools/ue_pet"


def test_scripts_parse():
    for f in ("import_pet_ue.py", "rig_pet.py"):
        ast.parse((TOOLS / f).read_text(encoding="utf-8"))
    ps = (TOOLS / "build_pet_pak.ps1").read_text(encoding="utf-8")
    assert "ProjectPBZ" in ps and "~mods" in ps and "_P" in ps


def test_rig_with_bpy():
    try:
        import bpy  # noqa: F401
    except Exception:  # noqa: BLE001
        print("SKIP 没装 bpy（pip install bpy），不跑 Blender")
        return
    import numpy as np
    import trimesh
    tmp = pathlib.Path(tempfile.mkdtemp())
    sc = trimesh.Scene()
    R = trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])
    for name, m, t in [("Body", trimesh.creation.icosphere(radius=0.5), [0, 0, 0.6]),
                       ("Head", trimesh.creation.icosphere(radius=0.35), [0, 0, 1.45]),
                       ("Arm.L", trimesh.creation.cylinder(radius=0.08, height=0.6), [0.55, 0, 0.65]),
                       ("Arm.R", trimesh.creation.cylinder(radius=0.08, height=0.6), [-0.55, 0, 0.65])]:
        m.apply_translation(t)
        m.apply_transform(R)
        sc.add_geometry(m, node_name=name, geom_name=name)
    sc.export(tmp / "p.glb")
    r = subprocess.run([sys.executable, str(TOOLS / "rig_pet.py"), "--", str(tmp / "p.glb"), str(tmp / "p.fbx")],
                       capture_output=True, text=True, timeout=300)
    print(r.stdout[-600:])
    assert r.returncode == 0, r.stderr[-2000:]
    assert "OK" in r.stdout and "arm_l" in r.stdout and "wave" in r.stdout
    assert (tmp / "p.fbx").stat().st_size > 10000


if __name__ == "__main__":
    test_scripts_parse()
    test_rig_with_bpy()
    print("PASS ue pet tools")
