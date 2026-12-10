"""发版时把 changelog.d/*.md 合进 CHANGELOG.md。  python tools/changelog.py 1.5.0"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
v = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
frags = sorted(p for p in (ROOT / "changelog.d").glob("*.md") if p.name != "README.md")
lines = []
for p in frags:
    lines += [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
cl = ROOT / "CHANGELOG.md"
s = cl.read_text(encoding="utf-8")
# 旧的“## 未发布”里已有的内容也一起收进来
m = re.search(r"^## 未发布\n(.*?)(?=^## )", s, re.S | re.M)
old = [l for l in (m.group(1).splitlines() if m else []) if l.strip()]
if m:
    s = s[:m.start()] + s[m.end():]
body = old + lines
if not body:
    sys.exit("没有要发的更新说明")
i = s.index("\n## ") + 1 if "\n## " in s else len(s)
s = s[:i] + f"## {v}\n" + "\n".join(body) + "\n\n" + s[i:]
cl.write_text(s, encoding="utf-8")
for p in frags:
    p.unlink()
print(f"CHANGELOG.md 加了 ## {v}（{len(body)} 条），删了 {len(frags)} 个碎片")
