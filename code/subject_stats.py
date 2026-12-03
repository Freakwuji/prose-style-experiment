# -*- coding: utf-8 -*-
"""R281 主语复述率：机器文本是不是反复重报主语。

人类中文写作常用「零主语」（承前省略），机器则习惯每句都带「他/她/名字」。
指标：
  subj_rep  相邻句对中，后句以「与前句相同的主语」开头的比例（含代词同指）
  pron_share 句首为代词（他/她/它/他们…）的句子占比

在 12 人写 + 12 机器（judge_abs_inputs）上计算，报均值与 AUC。

用法：python -X utf8 code/subject_stats.py --json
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

PRON = ("他", "她", "它", "他们", "她们", "它们")
NAMES = ("林砚", "沈岚", "陈默", "方兰", "周德海", "郑铎", "老雷", "苗青", "楚光", "殷方",
         "克莱恩", "邓肯", "颜冬", "李火旺", "王崎", "周瑾", "老周")


def head_subject(s: str) -> str | None:
    s = s.strip().lstrip("“「‘")
    for nm in NAMES:
        if s.startswith(nm):
            return nm
    for p in PRON:
        if s.startswith(p):
            return "PRON"
    return None


def stats(t: str) -> dict:
    ss = [s for s in split_sents(t) if hz(s)]
    if len(ss) < 2:
        return {"subj_rep": 0.0, "pron_share": 0.0}
    heads = [head_subject(s) for s in ss]
    pairs = 0
    reps = 0
    for i in range(1, len(heads)):
        if heads[i] is None or heads[i - 1] is None:
            continue
        pairs += 1
        if heads[i] == heads[i - 1]:
            reps += 1
        elif heads[i] == "PRON" and heads[i - 1] in NAMES:
            reps += 1
    pron = sum(1 for h in heads if h == "PRON")
    return {"subj_rep": reps / pairs if pairs else 0.0, "pron_share": pron / len(heads)}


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
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    rows = [{"aid": x["aid"], "queue": x["queue"], **stats(x["text"])} for x in items]
    out = {}
    print("== R281 主语复述（12 人写 / 12 机器）")
    for k in ("subj_rep", "pron_share"):
        h = [r[k] for r in rows if r["queue"] == "human"]
        m = [r[k] for r in rows if r["queue"] == "machine"]
        au = auc(m, h)
        print("   %-10s 人写 %.3f｜机器 %.3f｜AUC(机>人) %.3f" % (k, st.mean(h), st.mean(m), au))
        out[k] = {"human": round(st.mean(h), 4), "machine": round(st.mean(m), 4), "auc": round(au, 3)}
    if a.json:
        (ROOT / "results" / "subject_stats.json").write_text(
            json.dumps({"rows": rows, "summary": out}, ensure_ascii=False, indent=1),
            encoding="utf-8", newline="")
        print("→ results/subject_stats.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
