"""P149：判官线索的句法归因——"平"是不是句长造成的？

用 P147 的 480 个判定单元（每单元 2 次双顺序判定），算窗级句法特征，
与判定正确率做 Spearman（全池 + 池内去均值），并给出**偏相关**：
  ① acc ~ 特征 | C（控制比喻密度）
  ② acc ~ 特征 | chars（控制总字数）
纯本地，0 次 LLM 调用。
"""
from __future__ import annotations

import json
import re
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
RECS = [ROOT / "results" / "qq_p147_judge_auc.json",
        ROOT / "results" / "qq_p147_judge_auc_b2.json"]
OUT = ROOT / "results" / "qq_p149_sent_attrib.json"
SENT = re.compile(r"[。！？!?…]+")


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def spearman(x, y) -> float:
    rx = np.argsort(np.argsort(np.asarray(x, float))).astype(float)
    ry = np.argsort(np.argsort(np.asarray(y, float))).astype(float)
    rx -= rx.mean(); ry -= ry.mean()
    return float(rx @ ry / (np.linalg.norm(rx) * np.linalg.norm(ry) + 1e-12))


def partial(x, y, z) -> float:
    """y 与 x 在控制 z 之后的偏相关（Pearson，先把三者秩化再回归残差）。"""
    def rank(v):
        v = np.asarray(v, float)
        r = np.argsort(np.argsort(v)).astype(float)
        return r - r.mean()
    rx, ry, rz = rank(x), rank(y), rank(z)
    b1 = rz @ ry / (rz @ rz + 1e-12)
    b2 = rz @ rx / (rz @ rz + 1e-12)
    ex = rx - b2 * rz
    ey = ry - b1 * rz
    return float(ex @ ey / (np.linalg.norm(ex) * np.linalg.norm(ey) + 1e-12))


def sent_feats(t: str) -> dict:
    ss = [s.strip() for s in SENT.split(t) if s.strip()]
    ln = [len(SENT.split(s)[0]) for s in ss] or [0]
    ln = [x for x in ln if x > 0] or [0]
    arr = np.array(ln, float)
    return {"s_num": float(len(ss)),
            "s_mean": float(arr.mean()),
            "s_sd": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
            "s_short": float(np.mean(arr <= 12)),
            "s_long": float(np.mean(arr >= 30))}


def main() -> int:
    rec = {}
    for si, f in enumerate(RECS):
        d = json.loads(f.read_text(encoding="utf-8"))["records"]
        off = 0 if si == 0 else 20
        for k, v in d.items():
            v = dict(v); v["item"] = v["item"] + off
            rec["%s|%d" % (k, off)] = v
    cell = {}
    for r in rec.values():
        cell.setdefault((r["pair"], r["cond"], r["item"]), []).append(r["correct"])
    cell = {k: float(np.mean(v)) for k, v in cell.items()}

    rows = []
    for name, lt, nt in PAIRS:
        for cond, tag in (("lean6", lt), ("nosim", nt)):
            for i, p in enumerate(sorted((POOL / tag).glob("s1c*.md"))[:40]):
                k = (name, cond, i)
                if k not in cell:
                    continue
                t = read(p)
                ft = HB.feat(t)
                rows.append({"pair": name, "cond": cond, "item": i, "acc": cell[k],
                             "C": float(ft["C"]), "chars": float(len(t)),
                             **sent_feats(t)})
    print("窗数 %d" % len(rows))
    feats = ["s_num", "s_mean", "s_sd", "s_short", "s_long", "chars", "C"]
    acc = np.array([r["acc"] for r in rows])
    C = np.array([r["C"] for r in rows])
    ch = np.array([r["chars"] for r in rows])

    g = {}
    for r in rows:
        g.setdefault((r["pair"], r["cond"]), []).append(r)
    out = {"n": len(rows), "rows": {}}
    print("\n特征      池内 rho   | 控制C 偏相关 | 控制字数 偏相关")
    for f in feats:
        x = np.array([r[f] for r in rows])
        xw, yw = [], []
        for r in rows:
            key = (r["pair"], r["cond"])
            arm = g[key]
            xw.append(r[f] - float(np.mean([q[f] for q in arm])))
            yw.append(r["acc"] - float(np.mean([q["acc"] for q in arm])))
        rho_w = spearman(xw, yw)
        pc = partial(x, acc, C)
        pch = partial(x, acc, ch)
        out["rows"][f] = {"within_rho": round(rho_w, 3),
                          "partial_C": round(pc, 3), "partial_chars": round(pch, 3)}
        print("  %-7s %+.3f       %+.3f          %+.3f" % (f, rho_w, pc, pch))

    # 关键对照：C 控制后，句长是否还剩信号
    print("\n重点关注：s_mean / s_short 在控制 C 后是否仍有信号")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
