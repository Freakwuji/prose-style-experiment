# -*- coding: utf-8 -*-
"""`plans/633`：**A2（`s2` 链 8 进 0 出）的稳健性谱**——换判据定义后还剩几篇、p 变多少（0 calls）。

对同一对臂（源 `a_qwf_w3b_s2` → 改后 `a_s2_f4`，120 篇同名稿）逐个变体算 McNemar：
  V0 原判据：600≤字≤900 ∧ C3==0 ∧ 39.13≤O3c≤78.26
  V1 带宽 ±10%（35.2–82.1）｜V2 带宽 ±20%（31.3–86.1）｜V3 带宽 −10%（43.0–74.3）
  V4 长度窗 550–950｜V5 长度窗 500–1000
  V6 C3 ≤ 1 ｜V7 只要内带（不看长度与 C3）｜V8 只要长度+C3（不看 O3c）
  V9 排除崩坏稿（`O3c>90` 或 长度出 [450,1300]）
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS    # noqa: E402
import cue_detect as CD      # noqa: E402
import gen_pool_n19 as G     # noqa: E402

H = 55.9
LO0, HI0 = 0.7 * H, 1.4 * H
SRC, DST = "a_qwf_w3b_s2", "a_s2_f4"
if len(sys.argv) > 2:
    SRC, DST = sys.argv[1], sys.argv[2]

VARIANTS = [
    ("V0 原判据", 600, 900, LO0, HI0, 0),
    ("V1 带宽+10%", 600, 900, LO0 * 0.9, HI0 * 1.05, 0),
    ("V2 带宽+20%", 600, 900, LO0 * 0.8, HI0 * 1.1, 0),
    ("V3 带宽−10%", 600, 900, LO0 * 1.1, HI0 * 0.95, 0),
    ("V4 长度550-950", 550, 950, LO0, HI0, 0),
    ("V5 长度500-1000", 500, 1000, LO0, HI0, 0),
    ("V6 C3≤1", 600, 900, LO0, HI0, 1),
    ("V7 只要内带", 0, 99999, LO0, HI0, 99),
    ("V8 只要长度+C3", 600, 900, -1e9, 1e9, 0),
    ("V9 排崩坏(原判据)", 600, 900, LO0, HI0, 0),
]


def judge(t: str, v) -> bool:
    name, lmin, lmax, lo, hi, c3max = v
    n = G.CJK(t)
    o = BS.feat(t)["O3c"]
    c = CD.cue_c3(t)[0]
    if name.startswith("V9") and (o > 90 or o <= 0 or n < 450 or n > 1300):
        return False
    return (lmin <= n <= lmax) and (c <= c3max) and (lo <= o <= hi)


def main() -> int:
    sd, dd = ROOT / "results" / "pool_n19" / SRC, ROOT / "results" / "pool_n19" / DST
    print("源 %s → 改后 %s（人类锚 H=%.1f，带 [%.2f, %.2f]）\n" % (SRC, DST, H, LO0, HI0))
    print("%-18s %6s %6s %6s %6s  %s" % ("变体", "源过", "改后过", "出", "进", "McNemar"))
    rows = []
    for v in VARIANTS:
        b = c = n1 = n2 = 0
        for f in sorted(sd.glob("s*c*.md"), key=lambda p: int(p.stem[3:])):
            g = dd / f.name
            if not g.exists():
                continue
            t1, t2 = f.read_text(encoding="utf-8-sig").strip(), g.read_text(encoding="utf-8-sig").strip()
            ok1, ok2 = judge(t1, v), judge(t2, v)
            n1 += ok1
            n2 += ok2
            if ok1 and not ok2:
                b += 1
            if ok2 and not ok1:
                c += 1
        disc = b + c
        z = (c - b) / math.sqrt(disc) if disc else 0.0
        p = math.erfc(abs(z) / math.sqrt(2)) if disc else 1.0
        star = "★" if p < 0.05 else ""
        print("%-18s %6d %6d %6d %6d  z=%5.2f p=%.4f %s" % (v[0], n1, n2, b, c, z, p, star))
        rows.append({"variant": v[0], "src_pass": n1, "dst_pass": n2, "out": b, "in": c, "z": round(z, 3), "p": round(p, 4)})
    ok = sum(1 for r in rows if r["p"] < 0.05)
    print("\n%d/%d 个变体仍显著（p<0.05）" % (ok, len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
