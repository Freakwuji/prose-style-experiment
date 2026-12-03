# -*- coding: utf-8 -*-
"""R266 可计算的「文风指纹」基线：不用判官，只用统计量区分人写/机器。

指标（全部无需模型、可复现）：
  burstiness  句长变异系数（std/mean）——人类写作句长起伏更大
  mattr       移动平均词汇多样性（窗口 50 字）
  para_len    平均段落字数
  dial_ratio  引号对话占字数比例
  punct_dens  标点/字数
  sent_mean   平均句长
  four_gram   4-gram 重复率（复读程度）

在 results/judge_abs_inputs.json 的 24 段上算，按 queue 分组，报均值与 AUC。

用法：python -X utf8 code/style_fingerprint.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cohesion import hz, split_sents  # noqa: E402

PUNCT = "，。！？、；：“”‘’（）—…"


def mattr(text: str, w: int = 50) -> float:
    t = "".join(ch for ch in text if "\u4e00" <= ch <= "\u9fff")
    if len(t) <= w:
        return len(set(t)) / max(1, len(t))
    vals = []
    for i in range(0, len(t) - w + 1, max(1, w // 2)):
        seg = t[i:i + w]
        vals.append(len(set(seg)) / w)
    return st.mean(vals)


def fourgram_rep(text: str) -> float:
    t = "".join(ch for ch in text if "\u4e00" <= ch <= "\u9fff")
    gs = [t[i:i + 4] for i in range(len(t) - 3)]
    if not gs:
        return 0.0
    return 1.0 - len(set(gs)) / len(gs)


def feats(text: str) -> dict:
    ss = [s for s in split_sents(text) if hz(s)]
    lens = [len(hz(s)) for s in ss] or [1]
    total = max(1, len(hz(text)))
    paras = [p for p in text.split("\n") if p.strip()]
    dial = sum(len(hz(s)) for s in ss if "“" in s or "「" in s)
    pc = sum(1 for ch in text if ch in PUNCT)
    return {
        "burstiness": st.pstdev(lens) / st.mean(lens) if len(lens) > 1 else 0.0,
        "mattr": mattr(text),
        "para_len": st.mean([len(hz(p)) for p in paras]) if paras else total,
        "dial_ratio": dial / total,
        "punct_dens": pc / total,
        "sent_mean": st.mean(lens),
        "four_gram": fourgram_rep(text),
    }


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(c / (len(pos) * len(neg)), 3)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    rows = [{"aid": x["aid"], "queue": x["queue"], **feats(x["text"])} for x in items]
    keys = list(feats(items[0]["text"]).keys())
    out = {}
    print("== R266 文风指纹基线（%d 段：人写 %d / 机器 %d）"
          % (len(rows), sum(1 for r in rows if r["queue"] == "human"),
             sum(1 for r in rows if r["queue"] == "machine")))
    for k in keys:
        h = [r[k] for r in rows if r["queue"] == "human"]
        m = [r[k] for r in rows if r["queue"] == "machine"]
        au = auc(m, h)          # P(机器 > 人写)
        sep = abs(au - 0.5) * 2
        print("   %-11s 人写 %7.3f｜机器 %7.3f｜AUC(机>人) %.3f｜分离度 %.2f"
              % (k, st.mean(h), st.mean(m), au, sep))
        out[k] = {"human": round(st.mean(h), 4), "machine": round(st.mean(m), 4), "auc": au}
    if a.json:
        (ROOT / "results" / "style_fingerprint.json").write_text(
            json.dumps({"rows": rows, "summary": out}, ensure_ascii=False, indent=1),
            encoding="utf-8", newline="")
        print("→ results/style_fingerprint.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
