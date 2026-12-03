# -*- coding: utf-8 -*-
"""等长校正：O3c 与篇幅强负相关（× 汉字数 = −0.41），N19 各轮又比 N13 短一半。
把每份稿子都截到**前 N 句**再算 O3c，长度混杂就消掉了。

  python -X utf8 code/normalize_o3c.py            # 默认 N=20
  python -X utf8 code/normalize_o3c.py --n 12
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K          # noqa: E402
import cue_detect as C        # noqa: E402
from build_pool_specs import human_anchors   # noqa: E402


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig")


def o3c_head(text: str, n: int) -> float | None:
    ss = K.split_sents(text)
    if len(ss) < n:
        return None
    head = "".join(ss[:n])
    return K.char_overlap(head)["O3c"]


def group_o3c(texts: list[str], n: int) -> list[float]:
    return [x for x in (o3c_head(t, n) for t in texts) if x is not None]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    n = a.n

    hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    n13 = [read(f) for f in sorted((ROOT / "results" / "pool_200").glob("s*n13_*.md"))]
    rounds = [(d.name, [read(f) for f in sorted(d.glob("s*c*.md"))])
              for d in sorted((ROOT / "results" / "pool_n19").glob("r*")) if d.is_dir()]

    print("=== 前 %d 句等长校正（括号内是未校正的全篇读数）" % n)
    print("  %-32s %4s %8s %8s" % ("组", "有效", "O3c(head)", "O3c(全篇)"))
    out = {}
    for name, texts in [("人锚", hum), ("N13基线", n13)] + rounds:
        head = group_o3c(texts, n)
        full = [K.char_overlap(t)["O3c"] for t in texts]
        out[name] = {"n_head": len(head), "n_all": len(texts),
                     "o3c_head": round(st.median(head), 1) if head else None,
                     "o3c_full": round(st.median(full), 1),
                     "skipped": len(texts) - len(head)}
        print("  %-32s %4d %8s %8.1f" % (name, len(head),
                                         "%.1f" % st.median(head) if head else "—",
                                         st.median(full)))

    # 校正后 r8/r10 还比 N13 强多少
    base = group_o3c(n13, n)
    for tag in ("r8", "r10", "r5"):
        d = ROOT / "results" / "pool_n19" / tag
        if not d.exists():
            continue
        g = group_o3c([read(f) for f in sorted(d.glob("s*c*.md"))], n)
        if len(g) < 4:
            print("  %s：可用于校正的稿子只有 %d 份（多数不足 %d 句）" % (tag, len(g), n))
            continue
        auc = C.auc(g, base)
        lo, hi = C.boot_ci(g, base)
        print("  %-4s > N13（校正后）：AUC %.3f（CI %.3f–%.3f，p=%.4g）中位 %.1f"
              % (tag, auc, lo, hi, C.perm_p(g, base), st.median(g)))

    (ROOT / "results" / "o3c_head.json").write_text(
        json.dumps({"n_sent": n, "groups": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/o3c_head.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
