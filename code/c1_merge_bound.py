# -*- coding: utf-8 -*-
"""C1 上界实验：把 v4 的段内合并（唯一"不删内容"的标点操作）压到极限，看标点密度能到哪。

三档合并目标（target = 合并后句子目标长度，cap = 合并上限倍数）：
  m36 / m48 / m60 —— 越往上句子越长、点越少，但一逗到底风险越高。

测：标点密度、句长均值、P90、four_gram、话题回归间隔，以及语法风险：
  - 每句句中点数 >6 的句子占比（一逗到底）
  - 引号是否配对、句末是否缺句号

用法：python -X utf8 code/c1_merge_bound.py [--json]
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pipeline_v4 import merge_para          # noqa: E402
from style_fingerprint import feats         # noqa: E402
from metrics_v2 import b4                   # noqa: E402

R = ROOT / "results"
INTRA = set("，、；：")
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731


def risk(t):
    sents = [s for s in re.split(r"(?<=[。！？…])", t) if CJK(s) > 1]
    long_comma = sum(1 for s in sents if sum(1 for ch in s if ch in INTRA) > 6)
    bad_end = sum(1 for s in sents if s.strip() and s.strip()[-1] not in "。！？…”「」")
    q = t.count("“") == t.count("”")
    return {"sent": len(sents), "comma_gt6_share": round(long_comma / max(1, len(sents)), 3),
            "bad_end": bad_end, "quotes_ok": q}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = [x["text"] for x in corp["human"]]
    mac = [x["text"] for x in corp["machine"]]
    H = [feats(t) for t in hum]

    def row(tag, texts):
        f = [feats(t) for t in texts]
        r = [risk(t) for t in texts]
        g = [b4(t)["mean_gap"] for t in texts]
        d = {"punct": round(st.mean([x["punct_dens"] for x in f]), 4),
             "sent": round(st.mean([x["sent_mean"] for x in f]), 2),
             "p90": round(st.mean([sorted([len(s) for s in re.split(r"(?<=[。！？…])", t) if CJK(s) > 1] or [0])[int(0.9 * max(0, len([s for s in re.split(r"(?<=[。！？…])", t) if CJK(s) > 1])) - 1)] for t in texts]), 1),
             "four_gram": round(st.mean([x["four_gram"] for x in f]), 4),
             "b4": round(st.mean(g), 2),
             "comma_gt6": round(st.mean([x["comma_gt6_share"] for x in r]), 3),
             "bad_end": sum(x["bad_end"] for x in r),
             "quotes_bad": sum(0 if x["quotes_ok"] else 1 for x in r)}
        print("   %-6s 标点 %.4f｜句长 %5.2f｜P90 %5.1f｜4gram %.4f｜话题间隔 %5.2f"
              "｜超长逗号句 %5.1f%%｜句末异常 %d｜引号破损 %d"
              % (tag, d["punct"], d["sent"], d["p90"], d["four_gram"], d["b4"],
                 100 * d["comma_gt6"], d["bad_end"], d["quotes_bad"]))
        return d

    print("== C1 合并且不删内容：标点密度的经验上界（42 篇机器稿）")
    hum_d = {"punct": round(st.mean([x["punct_dens"] for x in H]), 4),
             "sent": round(st.mean([x["sent_mean"] for x in H]), 2),
             "four_gram": round(st.mean([x["four_gram"] for x in H]), 4),
             "b4": round(st.mean([b4(t)["mean_gap"] for t in hum]), 2)}
    print("   人类   标点 %.4f｜句长 %5.2f｜4gram %.4f｜话题间隔 %5.2f"
          % (hum_d["punct"], hum_d["sent"], hum_d["four_gram"], hum_d["b4"]))
    out = {"human": hum_d, "baseline": row("原始", mac)}
    for tag, target, cap in (("m36", 36.0, 2.8), ("m48", 48.0, 3.6), ("m60", 60.0, 4.4)):
        out[tag] = row(tag, [merge_para(t, target, cap) for t in mac])
    best = min(out[k]["punct"] for k in ("m36", "m48", "m60"))
    print("\n   下界（最好成绩）标点 %.4f，人类 %.4f，差 %.4f"
          % (best, hum_d["punct"], best - hum_d["punct"]))
    print("   判定：%s" % ("合并不足以达到人类水平（C9 成立，但需改为「密度=断句+分句+引号」三分表述）"
                          if best > hum_d["punct"] + 0.005 else "合并即可达标（C9 被推翻）"))
    out["best_punct"] = best
    if a.json:
        (R / "c1_merge_bound.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("→ results/c1_merge_bound.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
