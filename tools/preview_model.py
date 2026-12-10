"""把导入后的 runtime/model.txt 渲染成 PNG（侧面+正面），不开游戏就能检查朝向、比例、颜色。
用法：python tools/preview_model.py model.txt 预览.png"""
import sys
from PIL import Image, ImageDraw
def load(p):
    pal, groups, g = {}, [], None
    for line in open(p, encoding="utf-8"):
        a = line.split()
        if not a: continue
        if a[0] == "p": pal[int(a[1])] = tuple(float(x) for x in a[2:5])
        elif a[0] == "g": g = {"pivot": [float(x) for x in a[2:5]], "v": [], "t": []}; groups.append(g)
        elif a[0] == "v": g["v"].append([float(x) for x in a[1:4]])
        elif a[0] == "t": g["t"].append([int(x) for x in a[1:5]])
    return pal, groups
def render(p, out):
    pal, groups = load(p)
    tris = []
    for g in groups:
        px, py, pz = g["pivot"]
        V = [(x + px, y + py, z + pz) for x, y, z in g["v"]]
        for a, b, c, k in g["t"]: tris.append((V[a], V[b], V[c], pal.get(k, (1, 1, 1))))
    img = Image.new("RGB", (640, 320), (30, 30, 36)); d = ImageDraw.Draw(img)
    for view, ox in (("side", 160), ("front", 480)):
        def proj(v):
            x, y, z = v
            u = x if view == "side" else y
            return (ox + u * 7, 160 - z * 7), (y if view == "side" else -x)
        items = []
        for a, b, c, col in tris:
            pa, da = proj(a); pb, db = proj(b); pc, dc = proj(c)
            items.append(((da + db + dc) / 3, [pa, pb, pc], tuple(int(255 * x) for x in col)))
        for _, pts, col in sorted(items, key=lambda t: -t[0] if view == "side" else -t[0]):
            d.polygon(pts, fill=col)
        d.text((ox - 150, 5), view + (" (front faces right)" if view == "side" else " (from front)"), fill=(200, 200, 200))
    img.save(out)
render(sys.argv[1], sys.argv[2])
