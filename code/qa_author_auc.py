# -*- coding: utf-8 -*-
"""B 线 P2：作者内 AUC —— "分得出人机"是作者依赖的吗？（`plans/369` 预注册的执行脚本，零调用）

人类侧：每作者 ≤10 部 × 5 中段窗口（15/30/45/60/75%，约 800 汉字），不用 clip()。
生成侧：场景 1 的 E 配方臂，按文件序每 k 篇取 1，共 300 篇。
主判据轴 O3c；AUC=P(人类>生成)，bootstrap 2000（SEED=20261205）。

判据（写死）：三作者里存在一对 AUC 的 95%CI 不相交 ⇒ 判别力随作者变化；否则未能证明。

用法：python -X utf8 code/qa_author_auc.py
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K       # noqa: E402
import band_twoside as BS  # noqa: E402
import h_band_lead as HB   # noqa: E402

SEED = 20261205
AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
PRIMARY = "O3c"
E_FILL = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
MAX_WORKS = 10
N_GEN = 300
SENT_END = "。！？…"


def windows(t: str):
    L = len(t)
    out = []
    for f in FRACS:
        i = int(L * f)
        seg = t[i:i + int(WIN * 1.35)]
        cut, acc = -1, 0
        for j, ch in enumerate(seg):
            if ch in SENT_END:
                cut = j
                acc = len(K.hz(seg[:j]))
                if acc >= WIN:
                    break
        if cut < 0 or acc < 400:
            continue
        out.append(seg[:cut + 1])
    return out


def human_feats():
    per = {}
    for nm, (mode, d) in HB.PEERS.items():
        works = HB.load_files(d) if mode == "files" else HB.load_sections(d)
        rows = []
        for stem, t in works[:MAX_WORKS]:
            for w in windows(t):
                try:
                    rows.append(BS.feat(w))
                except Exception:
                    pass
        per[nm] = rows
        print("  %-6s 人类窗口 %d 个" % (nm, len(rows)))
    return per


def gen_feats():
    base = ROOT / "results" / "pool_n19"
    files = []
    for d in sorted(base.glob("a_*")):
        if not d.is_dir():
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        if not mp:
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if [p for p in (meta.get("fill") or "").split(",") if p.strip()] != E_FILL.split(","):
            continue
        fs = [f for f in sorted(d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        files += fs
    if not files:
        return []
    k = max(1, len(files) // N_GEN)
    picked = files[::k][:N_GEN]
    rows = []
    for f in picked:
        try:
            rows.append(BS.feat(f.read_text(encoding="utf-8-sig")))
        except Exception:
            pass
    print("  生成（场景1 E 配方）文件 %d 个，抽 %d 篇" % (len(files), len(rows)))
    return rows


def auc(xs, ys):
    n1, n2 = len(xs), len(ys)
    tot = 0.0
    for x in xs:
        for y in ys:
            tot += 1.0 if x > y else (0.5 if x == y else 0.0)
    return tot / (n1 * n2)


def boot(xs, ys, reps=2000):
    rng = random.Random(SEED)
    v = sorted(auc([rng.choice(xs) for _ in xs], [rng.choice(ys) for _ in ys]) for _ in range(reps))
    return v[int(0.025 * len(v))], v[int(0.975 * len(v))]


def main() -> int:
    print("载入人类侧：")
    H = human_feats()
    print("载入生成侧：")
    G = gen_feats()
    if not G:
        print("生成侧为空，退出。")
        return 1

    res = {"seed": SEED, "n_gen": len(G), "primary": PRIMARY, "per_author": {}}
    print("\n=== 主判据轴 %s：AUC = P(人类 > 生成) ===" % PRIMARY)
    print("%-8s %6s %9s %-18s %s" % ("作者", "n", "AUC", "95%CI", "判定"))
    cis = {}
    for nm, rows in H.items():
        if len(rows) < 10:
            continue
        xs = [r[PRIMARY] for r in rows]
        ys = [r[PRIMARY] for r in G]
        a = auc(xs, ys)
        lo, hi = boot(xs, ys)
        cis[nm] = (a, lo, hi)
        res["per_author"][nm] = dict(n=len(rows), auc=a, ci=[lo, hi])
        print("%-8s %6d %9.3f [%5.2f, %5.2f] %s"
              % (nm, len(rows), a, lo, hi, "✅ 有判别力" if lo > 0.5 else "❌ CI 含 0.5"))

    names = list(cis)
    disjoint = None
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a1, l1, h1 = cis[names[i]]
            a2, l2, h2 = cis[names[j]]
            if h1 < l2 or h2 < l1:
                disjoint = (names[i], names[j])
    print("\n--- 主判据（`plans/369` §三）---")
    if disjoint:
        print("判决：**判别力随作者变化**——%s 与 %s 的 AUC CI 不相交。" % disjoint)
        res["verdict"] = "author-dependent"
    else:
        print("判决：**未能证明判别力作者依赖**（三作者 CI 两两相交）。")
        res["verdict"] = "not-proven"

    print("\n=== 副表（七轴 AUC，描述性）===")
    print("%-8s %s" % ("作者", " ".join("%7s" % a for a in AXES)))
    for nm in names:
        if nm not in H:
            continue
        cells = []
        for ax in AXES:
            xs = [r[ax] for r in H[nm]]
            ys = [r[ax] for r in G]
            cells.append("%7.3f" % auc(xs, ys))
        print("%-8s %s" % (nm, " ".join(cells)))
        res.setdefault("per_axis_auc", {})[nm] = {
            ax: auc([r[ax] for r in H[nm]], [r[ax] for r in G]) for ax in AXES}

    # 长度匹配子集
    print("\n=== 长度匹配子集（600 ≤ len ≤ 900）重算主判据轴 ===")
    for nm in names:
        if nm not in H:
            continue
        xs = [r[PRIMARY] for r in H[nm] if 600 <= r["len"] <= 900]
        ys = [r[PRIMARY] for r in G if 600 <= r["len"] <= 900]
        if len(xs) < 30 or len(ys) < 30:
            print("  %-6s n_h=%d n_g=%d <30，只报不判" % (nm, len(xs), len(ys)))
            continue
        a = auc(xs, ys)
        lo, hi = boot(xs, ys, reps=800)
        print("  %-6s n_h=%d n_g=%d AUC=%.3f [%.2f,%.2f]" % (nm, len(xs), len(ys), a, lo, hi))

    p = ROOT / "results" / "qa_author_auc.json"
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
