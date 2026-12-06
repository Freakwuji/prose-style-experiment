"""P148：判官在看什么？——用已有 960 条 2AFC 记录对句子级特征做归因。

记录里每个 (pair, cond, item) 有两次判定（双顺序），取其平均正确率作为该窗的"可识别度"。
特征：C（比喻密度）、S1、C2、Bc、O3、O3c、ci、字数、以及"到人类中心的距离"（窗级色散代理）。
分析：① 全池 Spearman；② 池内（pair×cond）去均值后的 Spearman，排除配方/配对混杂。
纯本地，0 次 LLM 调用。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as HB  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c", "p128_C"), ("B", "p140_L6a", "p138_Cn"),
         ("C", "p140_L6b", "p139_Cn"), ("D", "p141_L6d", "p141_Nd"),
         ("E", "p142_L6e", "p142_Ne"), ("F", "p142_L6f", "p142_Nf")]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
OUT = ROOT / "results" / "qq_p148_judge_attrib.json"
RECS = [ROOT / "results" / "qq_p147_judge_auc.json",
        ROOT / "results" / "qq_p147_judge_auc_b2.json"]


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def z(x):
    x = np.asarray(x, float)
    return (x - x.mean()) / (x.std(ddof=1) + 1e-12)


def spearman(x, y) -> float:
    rx = np.argsort(np.argsort(np.asarray(x, float))).astype(float)
    ry = np.argsort(np.argsort(np.asarray(y, float))).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    return float(rx @ ry / (np.linalg.norm(rx) * np.linalg.norm(ry) + 1e-12))


def main() -> int:
    rec = {}
    for si, f in enumerate(RECS):
        if not f.exists():
            print("缺记录文件 %s" % f.name)
            return 1
        d = json.loads(f.read_text(encoding="utf-8"))["records"]
        off = 0 if si == 0 else 20      # b2 用的是第 20–39 篇，记录里的 item 需补偏移
        for k, v in d.items():
            v = dict(v)
            v["item"] = v["item"] + off
            rec["%s|%d" % (k, off)] = v

    # 每个 (pair,cond,item) 的正确率（两次判定平均）
    cell = {}
    for r in rec.values():
        cell.setdefault((r["pair"], r["cond"], r["item"]), []).append(r["correct"])
    cell = {k: float(np.mean(v)) for k, v in cell.items()}
    print("判定单元 %d 个（每个含 2 次双顺序判定）" % len(cell))

    # 特征
    hum = json.loads((ROOT / "results" / "qq_human_win_feats.json").read_text(encoding="utf-8"))
    liu = json.loads((ROOT / "results" / "qq_liu_win_feats.json").read_text(encoding="utf-8"))
    H = [np.array(v, float) for v in hum.values()]
    H.append(np.array([liu[str(i)] for i in range(120)], float))
    Hall = np.vstack(H)
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    rows = []
    for name, lt, nt in PAIRS:
        for cond, tag in (("lean6", lt), ("nosim", nt)):
            for i, p in enumerate(sorted((POOL / tag).glob("s1c*.md"))[:40]):
                k = (name, cond, i)
                if k not in cell:
                    continue
                t = read(p)
                ft = HB.feat(t)
                v = np.array([ft[a] for a in AX7], float)
                rows.append({"pair": name, "cond": cond, "item": i, "acc": cell[k],
                             **{a: float(ft[a]) for a in AX7},
                             "chars": float(len(t)),
                             "dist": float(np.sqrt((((v - mu) / sd) ** 2).sum()))})
    print("可用窗 %d" % len(rows))
    feats = AX7 + ["chars", "dist"]
    acc = np.array([r["acc"] for r in rows])

    out = {"n": len(rows), "pooled": {}, "within": {}}
    print("\n特征       全池 Spearman   池内去均值 Spearman")
    for f in feats:
        x = np.array([r[f] for r in rows])
        rho_all = spearman(x, acc)
        # 池内去均值
        g = {}
        for r in rows:
            g.setdefault((r["pair"], r["cond"]), []).append(r[f])
        xw, yw = [], []
        for r in rows:
            key = (r["pair"], r["cond"])
            arm = g[key]
            xw.append(r[f] - float(np.mean(arm)))
        # acc 也在池内去均值
        g2 = {}
        for r in rows:
            g2.setdefault((r["pair"], r["cond"]), []).append(r["acc"])
        for r in rows:
            yw.append(r["acc"] - float(np.mean(g2[(r["pair"], r["cond"])])))
        rho_w = spearman(xw, yw)
        out["pooled"][f] = round(rho_all, 3)
        out["within"][f] = round(rho_w, 3)
        print("  %-8s %+.3f            %+.3f" % (f, rho_all, rho_w))

    # 最强池内信号
    best = max(out["within"].items(), key=lambda kv: abs(kv[1]))
    print("\n池内最强：%s rho=%+.3f" % best)
    out["best_within"] = {"feat": best[0], "rho": best[1]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
