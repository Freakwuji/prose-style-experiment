# -*- coding: utf-8 -*-
"""O3c（实字咬合，Jaccard）的判别力：人 vs 机器，按本项目既有统计口径。

O3 只认「两字实词原样复现」，换说法在它眼里等于零重叠；人写东西靠的是**实字咬合**
（上一句的「柜」「灰」在下一句以另一种说法回来）。本脚本检验 O3c 能不能把人分开，
并给出与 C2/C3/O3 的相关，判断它是不是新信息。

  python -X utf8 code/probe_coherence_char.py
"""
from __future__ import annotations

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


def docs() -> tuple[list[str], list[str]]:
    hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    mach = [f.read_text(encoding="utf-8-sig") for f in sorted((ROOT / "results" / "pool_200").glob("s*n1[34]_*.md"))]
    return hum, mach


def main() -> int:
    hum, mach = docs()
    h = [K.char_overlap(t)["O3c"] for t in hum]
    m = [K.char_overlap(t)["O3c"] for t in mach]
    a = C.auc(h, m)                      # 人 > 机 的概率
    lo, hi = C.boot_ci(h, m)
    p = C.perm_p(h, m)
    print("O3c 实字咬合（每千句 Jaccard 均值）")
    print("  人锚 %d 段：中位 %.1f（p5 %.1f，p95 %.1f）" % (len(h), st.median(h),
                                                        sorted(h)[max(0, int(.05 * len(h)))],
                                                        sorted(h)[min(len(h) - 1, int(.95 * len(h)))]))
    print("  机器 %d 份：中位 %.1f（p5 %.1f，p95 %.1f）" % (len(m), st.median(m),
                                                        sorted(m)[max(0, int(.05 * len(m)))],
                                                        sorted(m)[min(len(m) - 1, int(.95 * len(m)))]))
    print("  AUC 人>机 = %.3f（95%% CI %.3f–%.3f；置换 p = %.4g；Cliff δ = %.3f）"
          % (a, lo, hi, p, 2 * a - 1))

    # 与人可噪声明的其它量做相关：确认它不是 C2/C3 的复本
    c2, c3, o3 = [], [], []
    for t in hum + mach:
        cu = C.score(t) or {}
        c2.append(float((cu.get("C2") or {}).get("rate", 0) or 0))
        c3.append(float((cu.get("C3") or {}).get("rate", 0) or 0))
        o3.append(K.rates(t)["O3"])
    allc = h + m
    for name, xs in (("C2 短句罗列", c2), ("C3 顶针", c3), ("O3 零重叠", o3)):
        print("  Spearman O3c × %s = %+.3f" % (name, C.spearman(allc, xs)))

    out = {"n_human": len(h), "n_machine": len(m),
           "human_median": round(st.median(h), 1), "machine_median": round(st.median(m), 1),
           "auc": round(a, 3), "ci": [round(lo, 3), round(hi, 3)], "perm_p": p,
           "cliff_delta": round(2 * a - 1, 3),
           "corr": {"C2": round(C.spearman(allc, c2), 3), "C3": round(C.spearman(allc, c3), 3),
                    "O3": round(C.spearman(allc, o3), 3)}}
    (ROOT / "results" / "o3c_auc.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                   encoding="utf-8")
    print("→ results/o3c_auc.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
