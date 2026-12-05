"""P42：人类池自身的切分敏感性（`plans/294`）。纯本地，0 次生成。

人类随机 400 块，四种切分变体；机器池原样相对各变体标准。
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402
from qq_sentence_feats import chunk_text, read_any  # noqa: E402

WORKS = ROOT / "作品"
POOL = ROOT / "results" / "pool_n19"
MACHINE = POOL / "s1_lean6_200"
OUT = ROOT / "results" / "qq_human_seg.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FINE = "，；、"
N_HUMAN = 400
SEED = 42


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def v_orig(t):
    return t


def v_fine(t):
    return "".join("。" if ch in FINE else ch for ch in t)


def v_coarse(t):
    return "\n".join(p.replace("。", "，") for p in t.split("\n"))


def v_cap15(t):
    out = []
    for para in t.split("\n"):
        if not para.strip():
            out.append(para)
            continue
        buf, res = "", []
        for ch in para:
            buf += ch
            if ch == "。":
                res.append(buf)
                buf = ""
            elif ch in FINE and len(buf) >= 15:
                buf = buf[:-1] + "。"
                res.append(buf)
                buf = ""
        if buf:
            res.append(buf)
        out.append("".join(res))
    return "\n".join(out)


VARIANTS = [("原样", v_orig), ("细切", v_fine), ("粗切", v_coarse), ("短句封顶15", v_cap15)]


def main() -> int:
    rnd = random.Random(SEED)
    chunks = []
    for d in sorted(WORKS.iterdir()):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.txt")):
            try:
                cs = chunk_text(read_any(p))
            except Exception:                          # noqa: BLE001
                continue
            rnd.shuffle(cs)
            chunks.extend(cs[: max(1, len(cs) // 4)])
    rnd.shuffle(chunks)
    chunks = chunks[:N_HUMAN]
    print("人类块 %d 块（随机抽样）" % len(chunks))

    mfs = sorted(MACHINE.glob("*.md"), key=numkey)
    M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in mfs], float)
    print("机器 %d 篇（原样，s1_lean6_200）" % len(M))

    out = {"n_human": len(chunks), "variants": {}}
    print("\n%-14s %8s %8s %8s   %8s %10s %8s" %
          ("人类变体", "O3c", "z_O3c(机)", "|d|(机)", "AUC(机)", "句/块", "O3c变化%"))
    base_o3c = None
    for name, fn in VARIANTS:
        rows = [fn(t) for t in chunks]
        Hv = np.array([[float(B.feat(r)[k]) for k in AX] for r in rows], float)
        mu, sd = Hv.mean(0), Hv.std(0, ddof=1)
        z = (M.mean(0) - mu) / sd
        l2 = float(np.linalg.norm(z))
        auc = half_auc(M, Hv, 200)
        ns = float(np.mean([len([s for s in re.split(r"[。！？\n]", r) if s.strip()]) for r in rows]))
        if base_o3c is None:
            base_o3c = float(mu[0])
        pct = (float(mu[0]) - base_o3c) / base_o3c * 100
        out["variants"][name] = {"human_o3c": float(mu[0]), "human_sd": float(sd[0]),
                                 "machine_z_o3c": float(z[0]), "l2": l2, "auc": auc, "nsent": ns}
        print("%-14s %8.2f %+8.2f %8.3f   %8.3f %10.1f %+8.1f%%"
              % (name, mu[0], z[0], l2, auc, ns, pct))
    o3 = [v["human_o3c"] for v in out["variants"].values()]
    rng_pct = (max(o3) - min(o3)) / min(o3) * 100
    m1 = rng_pct < 10
    m2 = rng_pct >= 30
    print("\n人类 O3c 极差：%.2f → %.2f（%.1f%%）" % (min(o3), max(o3), rng_pct))
    print("判据(plans/294 §三)：M1 人类侧稳(<10%%)=%s | M2 也敏(>=30%%)=%s | M3 中间=%s"
          % (m1, m2, not m1 and not m2))
    out["criteria"] = {"M1": bool(m1), "M2": bool(m2), "range_pct": float(rng_pct)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
