# -*- coding: utf-8 -*-
import re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
CJK = re.compile(r"[\u4e00-\u9fff]")
TARGET = {
    "的": (43.10, 0.25), "是": (12.90, 0.25), "不": (8.73, 0.30), "了": (13.66, 0.30),
    "这": (10.84, 0.30), "那": (5.82, 0.35), "中": (6.73, 0.30), "就": (4.05, 0.35),
    "过": (3.11, 0.40), "上": (7.13, 0.35), "之": (1.50, 0.50), "两": (1.80, 0.45),
    "着": (5.14, 0.40), "里": (2.28, 0.45), "得": (2.18, 0.45), "把": (1.86, 0.45),
    "她": (2.76, 0.45), "以": (2.90, 0.40),
    "，": (52.41, 0.22), "。": (20.94, 0.22), "：": (3.52, 0.50),
}
t = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
n = len(CJK.findall(t))
print(f"N={n}  段={len([x for x in t.split(chr(10)+chr(10)) if x.strip()])}")
dlg = re.findall(r"“([^”]*)”", t)
dlgn = len(CJK.findall("".join(dlg)))
print(f"引语汉字={dlgn} 占比={dlgn*100.0/n:.1f}%")
for w,(tgt,tol) in TARGET.items():
    c = t.count(w); r = c*1000.0/n; lo,hi = tgt*(1-tol), tgt*(1+tol)
    need = "" if lo<=r<=hi else (f"多{c-round(hi*n/1000)}" if r>hi else f"少{round(lo*n/1000)-c}")
    print(f"{w} {c:3d} {r:6.1f} [{lo:.1f}-{hi:.1f}] {need}")
