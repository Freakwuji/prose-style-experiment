"""P41：O3c 对切分的敏感性（`plans/293`）。纯本地，0 次生成。

只改标点/断句，字与词序完全不动，看 O3c 与 |d| 如何响应。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
TAG = "s1_lean6_200"
OUT = ROOT / "results" / "qq_seg_sens.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FINE = "，；、"
SENT = "。"


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def v_orig(t: str) -> str:
    return t


def v_fine(t: str) -> str:
    return "".join(SENT if ch in FINE else ch for ch in t)


def v_coarse(t: str) -> str:
    out = []
    for para in t.split("\n"):
        p = para.replace(SENT, "，")
        out.append(p)
    return "\n".join(out)


def v_single(t: str) -> str:
    return "\n".join(para.replace(SENT, "") for para in t.split("\n"))


def v_cap15(t: str) -> str:
    out = []
    for para in t.split("\n"):
        if not para.strip():
            out.append(para)
            continue
        buf, res = "", []
        for ch in para:
            buf += ch
            if ch in FINE or ch == SENT:
                # 若已经超过 15 字，在此强行断
                if len(buf) >= 15 and ch in FINE:
                    buf = buf[:-1] + SENT
                    res.append(buf)
                    buf = ""
                elif ch == SENT:
                    res.append(buf)
                    buf = ""
        if buf:
            res.append(buf)
        out.append("".join(res))
    return "\n".join(out)


VARIANTS = [("原样", v_orig), ("细切(逗→句)", v_fine), ("粗切(句→逗)", v_coarse),
            ("单句(去句号)", v_single), ("短句封顶15字", v_cap15)]


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    fs = sorted((POOL / TAG).glob("*.md"), key=numkey)
    texts = [p.read_text(encoding="utf-8-sig") for p in fs]
    print("池 %s  n=%d   人类 O3c 均值 %.2f" % (TAG, len(texts), mu[0]))
    out = {"pool": TAG, "axes": AX, "variants": {}}
    base = None
    print("\n%-16s %7s %8s %8s %8s %8s   %7s %7s" %
          ("变体", "句/篇", "O3c", "z_O3c", "|d|", "Δ|d|", "AUC", "ΔO3c"))
    for name, fn in VARIANTS:
        rows = [fn(t) for t in texts]
        M = np.array([[float(B.feat(r)[k]) for k in AX] for r in rows], float)
        nsent = float(np.mean([len([s for s in re.split(r"[。！？\n]", r) if s.strip()]) for r in rows]))
        z = (M.mean(0) - mu) / sd
        l2 = float(np.linalg.norm(z))
        auc = half_auc(M, H, 200)
        if base is None:
            base = (z[0], l2, auc, M.mean(0)[0])
        out["variants"][name] = {"nsent": nsent, "o3c_mean": float(M.mean(0)[0]),
                                 "z": z.tolist(), "l2": l2, "auc": auc}
        print("%-16s %7.1f %8.2f %+8.2f %8.3f %+8.3f   %7.3f %+8.2f"
              % (name, nsent, M.mean(0)[0], z[0], l2, l2 - base[1], auc, M.mean(0)[0] - base[3]))
    dO3 = [abs(v["o3c_mean"] - base[3]) for v in out["variants"].values()]
    dL2 = [abs(v["l2"] - base[1]) for v in out["variants"].values()]
    r1 = max(dO3) < 0.20 and max(dL2) < 0.10
    r2 = max(dO3) >= 0.50 or max(dL2) >= 0.30
    print("\n判据(plans/293 §三)：max|ΔO3c|=%.2f  max|Δ|d||=%.3f" % (max(dO3), max(dL2)))
    print("  R1 内容属性=%s | R2 切分属性=%s | R3 中间=%s" % (r1, r2, not r1 and not r2))
    out["criteria"] = {"R1": bool(r1), "R2": bool(r2), "max_dO3c": float(max(dO3)),
                       "max_dl2": float(max(dL2))}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
