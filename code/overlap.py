# -*- coding: utf-8 -*-
"""重叠度：AUC 好看不代表"一眼分得开"——算人类里有多少段落落在机器分布内。

对四个指标，报：
  - 人类窗口有多少比例落在「机器均值之外/之内」
  - 若用机器均值当阈值，多少人类会被误判为机器（假阳率），多少机器会被漏判
用法：python -X utf8 code/overlap.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from style_fingerprint import feats   # noqa: E402

R = ROOT / "results"
KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H = [feats(x["text"]) for x in corp["human"]]
    M = [feats(x["text"]) for x in corp["machine"]]
    out = {}
    print("== 重叠度：阈值=机器均值时的误判率（42/42）")
    print("   %-12s %9s %9s %11s %11s" % ("指标", "人<机均", "机>人阈", "人类被判机器", "机器被判人类"))
    for k in KEYS:
        h = [x[k] for x in H]
        m = [x[k] for x in M]
        thr = st.mean(m)
        # 机器在这些指标上普遍更高（sent_mean 相反），方向按全样本 AUC 定
        machine_higher = st.mean(m) > st.mean(h)
        # 「机器式」判定：punct/para/four 越高越机器；sent_mean 越低越机器
        is_machine_like = (lambda v: v > thr) if machine_higher else (lambda v: v < thr)
        human_misjudged = sum(1 for v in h if is_machine_like(v)) / len(h)
        mac_misjudged = sum(1 for v in m if not is_machine_like(v)) / len(m)
        inside = sum(1 for v in h if (v > min(m) and v < max(m))) / len(h)
        print("   %-12s %9.3f %9.3f %10.0f%% %10.0f%%（人类落在机器全距内 %.0f%%）"
              % (k, st.mean(h), thr, 100 * human_misjudged, 100 * mac_misjudged, 100 * inside))
        out[k] = {"human_mean": round(st.mean(h), 3), "machine_mean": round(thr, 3),
                  "human_misjudged_rate": round(human_misjudged, 3),
                  "machine_misjudged_rate": round(mac_misjudged, 3),
                  "human_inside_machine_range": round(inside, 3)}
    print("\n   误判率越低越可分；50% 即与抛硬币无异。")
    if a.json:
        (R / "overlap.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                        encoding="utf-8", newline="")
        print("→ results/overlap.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
