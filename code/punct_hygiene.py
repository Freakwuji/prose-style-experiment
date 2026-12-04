# -*- coding: utf-8 -*-
"""标点卫生：人写稿里的半角标点会不会把 punch_dens 算低？

配对判官 12/12 全中，理由全是「半角标点、错字、章节标题、缩进、OCR 错」——
说明人写语料带**编排破绽**，而 feats.punct_dens 只数全角标点。
若人写稿大量用半角 , . ? ! 标注，它的标点密度会被**系统性低估**，
则 punct_dens 的 .954 AUC 里有一部分是"排版差异"而不是"标点习惯差异"。

本脚本：
  1. 统计人/机两组的半角标点数量与占比；
  2. 把半角标点在中文语境下归一化为全角，重算 punct_dens 与 AUC；
  3. 报"归一化前后"差多少。

用法：python -X utf8 code/punct_hygiene.py [--json]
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
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731
HALF = {",": "，", ".": "。", "?": "？", "!": "！", ";": "；", ":": "：",
        "(": "（", ")": "）", '"': "“"}
FW = set("，。！？；：、（）“”‘’")


def half_rate(t):
    n = max(1, CJK(t))
    return sum(t.count(c) for c in HALF) / n * 1000


def normalize(t):
    """中文语境下把半角标点换成全角（不动英文单词里的 . ,）。"""
    out = []
    for i, ch in enumerate(t):
        prev = t[i - 1] if i else ""
        nxt = t[i + 1] if i + 1 < len(t) else ""
        if ch in HALF and ("\u4e00" <= prev <= "\u9fff" or "\u4e00" <= nxt <= "\u9fff"):
            out.append(HALF[ch])
        else:
            out.append(ch)
    return "".join(out)


def dens_cjk(t):
    """只数全角标点（与 feats 同口径）。"""
    return sum(1 for ch in t if ch in FW) / max(1, CJK(t))


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H = [x["text"] for x in corp["human"]]
    M = [x["text"] for x in corp["machine"]]
    print("== 标点卫生：半角标点会不会低估人写稿的标点密度")
    hr_h = st.mean([half_rate(t) for t in H])
    hr_m = st.mean([half_rate(t) for t in M])
    print("   半角标点/千汉字：人 %.1f｜机 %.1f（人 = 机的 %.1f 倍）" % (hr_h, hr_m, hr_h / max(1e-9, hr_m)))
    print("   含半角的人写段：%d/%d｜机器段：%d/%d"
          % (sum(1 for t in H if half_rate(t) > 0), len(H),
             sum(1 for t in M if half_rate(t) > 0), len(M)))

    d_h, d_m = st.mean([dens_cjk(t) for t in H]), st.mean([dens_cjk(t) for t in M])
    Hn = [normalize(t) for t in H]
    dn_h = st.mean([dens_cjk(t) for t in Hn])
    print("\n   归一化前：人 %.4f｜机 %.4f（AUC %.3f）"
          % (d_h, d_m, auc([dens_cjk(t) for t in M], [dens_cjk(t) for t in H])))
    print("   归一化后：人 %.4f（+%.1f%%）｜机 %.4f（AUC %.3f）"
          % (dn_h, 100 * (dn_h / d_h - 1), d_m,
             auc([dens_cjk(t) for t in M], [dens_cjk(t) for t in Hn])))
    print("   句长（feats）：归一化后 人 %.2f"
          % st.mean([feats(t)["sent_mean"] for t in Hn]))
    out = {"half_per_1k": {"human": round(hr_h, 1), "machine": round(hr_m, 1)},
           "human_with_half": sum(1 for t in H if half_rate(t) > 0),
           "machine_with_half": sum(1 for t in M if half_rate(t) > 0),
           "dens_before": {"human": round(d_h, 4), "machine": round(d_m, 4),
                           "auc": round(auc([dens_cjk(t) for t in M], [dens_cjk(t) for t in H]), 3)},
           "dens_after": {"human": round(dn_h, 4), "machine": round(d_m, 4),
                          "auc": round(auc([dens_cjk(t) for t in M], [dens_cjk(t) for t in Hn]), 3)}}
    if a.json:
        (R / "punct_hygiene.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                              encoding="utf-8", newline="")
        (R / "corpus_v2_norm.json").write_text(json.dumps(
            {"human": [{"cid": x["cid"], "text": normalize(x["text"])} for x in corp["human"]],
             "machine": corp["machine"], "note": "人写稿半角标点已归一化为全角"}, ensure_ascii=False),
            encoding="utf-8", newline="")
        print("\n→ results/punct_hygiene.json、results/corpus_v2_norm.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
