"""用几何体拼一个小精灵，输出 .obj + .mtl —— 给 Agent 照着改的范例。

坐标（和 glTF 一样）：Y 朝上，+Z 是她的正面，+X 是她的右手边；单位随意（导入时会按“模型大小”缩放）。
部件命名规则：名字里有 wing 且带 L / R 的部件会被当成左右翅膀扇动，其他都算身体。
颜色：每个材质一个 Kd 颜色；全模型最多 8 种颜色（多了会被合并）。

用法：
    python tools/make_model_example.py 输出.obj
    companion\\.venv\\Scripts\\python -m spiritpal --import-model 输出.obj
"""
import math
import sys
from pathlib import Path

COLORS = {  # 材质名: (r, g, b) 0~1
    "skin": (1.0, 0.86, 0.74), "hair": (0.10, 0.16, 0.26), "dress": (0.96, 0.55, 0.30),
    "lamp": (1.0, 0.92, 0.55), "eye": (0.08, 0.06, 0.08), "wing": (0.62, 0.86, 1.0),
}


class Obj:
    def __init__(self):
        self.lines, self.nv = [], 0

    def part(self, name, mat, verts, faces):
        self.lines += [f"o {name}", f"usemtl {mat}"]
        self.lines += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in verts]
        self.lines += ["f " + " ".join(str(self.nv + i + 1) for i in f) for f in faces]
        self.nv += len(verts)

    def ellipsoid(self, name, mat, c, r, seg=12, ring=8):
        verts, faces = [], []
        for i in range(ring + 1):
            th = math.pi * i / ring
            for j in range(seg):
                ph = 2 * math.pi * j / seg
                verts.append((c[0] + r[0] * math.sin(th) * math.cos(ph), c[1] + r[1] * math.cos(th),
                              c[2] + r[2] * math.sin(th) * math.sin(ph)))
        for i in range(ring):
            for j in range(seg):
                a, b = i * seg + j, i * seg + (j + 1) % seg
                faces.append((a, b, b + seg, a + seg))
        self.part(name, mat, verts, faces)

    def cone(self, name, mat, base, top_y, r, seg=14):
        verts = [(base[0] + r * math.cos(2 * math.pi * j / seg), base[1], base[2] + r * math.sin(2 * math.pi * j / seg)) for j in range(seg)]
        verts += [(base[0], top_y, base[2]), (base[0], base[1], base[2])]
        faces = [(j, (j + 1) % seg, seg) for j in range(seg)] + [((j + 1) % seg, j, seg + 1) for j in range(seg)]
        self.part(name, mat, verts, faces)

    def wing(self, name, side, y, size):
        # 一片扁平的水滴形翅膀，根部贴着背（-Z），向左右（±X）展开
        pts = [(0, 0)] + [(size[0] * math.sin(math.pi * t / 8), size[1] * math.sin(2 * math.pi * t / 8) * 0.6) for t in range(1, 8)]
        verts = [(side * (1.5 + px), y + py, -2.5 - 0.3 * px) for px, py in pts]
        faces = [tuple(range(len(verts)))]
        self.part(name, "wing", verts, faces)


def build() -> Obj:
    m = Obj()
    m.ellipsoid("Head", "skin", (0, 6, 0), (5, 5, 5))
    m.ellipsoid("Hair", "hair", (0, 8.2, -1.6), (5.3, 4.2, 5.0))
    m.ellipsoid("EyeL", "eye", (-1.8, 6.3, 4.6), (0.6, 1.0, 0.5), 6, 4)
    m.ellipsoid("EyeR", "eye", (1.8, 6.3, 4.6), (0.6, 1.0, 0.5), 6, 4)
    m.cone("Dress", "dress", (0, -6, 0), 2.5, 4.5)
    m.ellipsoid("Lamp", "lamp", (0, -8, 0), (1.8, 1.8, 1.8), 8, 6)
    for side, tag in ((-1, "L"), (1, "R")):
        m.wing(f"Wing_Upper_{tag}", side, 4, (7, 6))
        m.wing(f"Wing_Lower_{tag}", side, -1, (4.5, 3.5))
    return m


def main(out: str):
    out = Path(out)
    mtl = out.with_suffix(".mtl")
    m = build()
    out.write_text(f"mtllib {mtl.name}\n" + "\n".join(m.lines) + "\n", encoding="utf-8")
    mtl.write_text("".join(f"newmtl {k}\nKd {r} {g} {b}\n" for k, (r, g, b) in COLORS.items()), encoding="utf-8")
    print(f"写好了 {out}（{m.nv} 个顶点）和 {mtl}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "my_spirit.obj")
