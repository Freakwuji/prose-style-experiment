# -*- coding: utf-8 -*-
"""`plans/642`：**手术是平移还是重排**——6 臂的条件化组合拳抬升量与排名一致性（0 calls）。"""
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from qa_mech_full import combo, strict    # noqa: E402

ARMS = ["a_s2_f4", "a_qwf_w3b_s2", "a_s1_w6", "a_s4_w5", "a_qwf_w3b_s3", "a_q5_s3_cg36"]
LIMIT = 120


def kendall(x, y):
    """两个排名的 Kendall τ（同名同序时 = 1.0）。"""
    n = len(x)
    con = dis = 0
    for i, j in itertools.combinations(range(n), 2):
        a, b = x[i] - x[j], y[i] - y[j]
        if a == 0 or b == 0:
            continue
        if a * b > 0:
            con += 1
        else:
            dis += 1
    tot = con + dis
    return (con - dis) / tot if tot else 1.0


def main() -> int:
    base = ROOT / "results" / "pool_n19"
    out = []
    for tag in ARMS:
        d = base / tag
        files = sorted(d.glob("*.md"))[:LIMIT]
        s0 = s1 = 0
        for f in files:
            t = f.read_text(encoding="utf-8-sig").strip()
            if strict(t):
                s0 += 1
            o, *_ = combo(t)
            if strict(o):
                s1 += 1
        n = len(files)
        out.append({"tag": tag, "n": n, "before": s0, "after": s1,
                    "rate0": round(100 * s0 / n, 1), "rate1": round(100 * s1 / n, 1),
                    "lift": round(100 * (s1 - s0) / n, 1)})
    print("%-20s %4s %7s %7s %7s" % ("臂", "n", "手术前", "手术后", "抬升"))
    for r in out:
        print("%-20s %4d %6.1f%% %6.1f%% %+6.1fpp" % (r["tag"], r["n"], r["rate0"], r["rate1"], r["lift"]))
    r0 = [r["rate0"] for r in out]
    r1 = [r["rate1"] for r in out]
    tau = kendall(r0, r1)
    lifts = [r["lift"] for r in out]
    print("\n排名一致性 Kendall τ = %.3f ｜抬升 中位 %.1fpp 极差 %.1fpp"
          % (tau, sorted(lifts)[len(lifts) // 2], max(lifts) - min(lifts)))
    # 方向翻转
    flips = []
    for (i, j) in itertools.combinations(range(len(out)), 2):
        d0 = r0[i] - r0[j]
        d1 = r1[i] - r1[j]
        if d0 * d1 < 0:
            flips.append((out[i]["tag"], out[j]["tag"], round(d0, 1), round(d1, 1)))
    print("方向被翻转的对比：%d 对 %s" % (len(flips), flips if flips else ""))
    p = ROOT / "results" / "qa_mech_arms.json"
    p.write_text(json.dumps({"arms": out, "kendall_tau": round(tau, 4), "flips": flips}, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    print("→ %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
