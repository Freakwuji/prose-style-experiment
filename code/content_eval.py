# -*- coding: utf-8 -*-
"""R292/R293/R294 内容层改写验收：指纹 + 事件保真 + 改写幅度。

读 results/rewrite_inputs.json（原文）、results/content_out_{1,2,3}.json（内容层改写稿），
与 results/rewrite_out_{1,2,3}.json（上一批：标点搬运版）并列比较。

保真：
  num_keep    数字串保留率
  name_keep   人名保留率
  key4_keep   原文高频 4-gram（top20）在改写稿中的保留率（事件/器物线索）
  sim         去标点后 difflib 相似度（改写幅度）

用法：python -X utf8 code/content_eval.py --json
"""
from __future__ import annotations

import difflib
import json
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from style_fingerprint import feats        # noqa: E402
from subject_stats import NAMES, stats     # noqa: E402

KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def cjk(t: str) -> str:
    return "".join(ch for ch in t if "\u4e00" <= ch <= "\u9fff")


def key4(t: str, top: int = 20) -> list[str]:
    b = cjk(t)
    c = Counter(b[i:i + 4] for i in range(len(b) - 3))
    return [g for g, _ in c.most_common(top)]


def fidelity(src: str, dst: str) -> dict:
    nums = re.findall(r"\d+(?:\.\d+)?", src)
    names = [n for n in NAMES if n in src]
    k4 = key4(src)
    return {"num_keep": sum(1 for n in nums if n in dst) / len(nums) if nums else 1.0,
            "name_keep": sum(1 for n in names if n in dst) / len(names) if names else 1.0,
            "key4_keep": sum(1 for g in k4 if g in dst) / len(k4) if k4 else 1.0,
            "sim": difflib.SequenceMatcher(None, cjk(src), cjk(dst)).ratio(),
            "len_ratio": len(cjk(dst)) / max(1, len(cjk(src)))}


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def load(prefix: str) -> dict:
    out = {}
    for p in sorted((ROOT / "results").glob(prefix + "_*.json")):
        if p.name.endswith("_all.json"):
            continue
        for it in json.loads(p.read_text(encoding="utf-8"))["items"]:
            out[it["rid"]] = it["text"]
    return out


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    src = {x["rid"]: x["text"] for x in
           json.loads((ROOT / "results" / "rewrite_inputs.json").read_text(encoding="utf-8"))["items"]}
    content = load("content_out")
    punct = load("rewrite_out")
    if not content:
        print("尚无 content_out_*.json")
        return 0

    res = {}
    hf = [feats(t) for t in hum]
    bf = [feats(t) for t in mac]
    sets = [("内容层改写", [content[r] for r in sorted(content)])]
    if punct:
        sets.append(("标点搬运版", [punct[r] for r in sorted(punct)]))

    print("== R293 指纹（人类 %d / 机器原 %d）" % (len(hf), len(bf)))
    hdr = "   %-11s %8s %8s" % ("指标", "人类", "机器原")
    for name, texts in sets:
        hdr += " %10s" % name[:8]
    hdr += "｜AUC(原)"
    for name, _ in sets:
        hdr += " AUC(%s)" % name[:4]
    print(hdr)
    for k in KEYS + ("subj_rep", "pron_share"):
        if k in KEYS:
            h = [x[k] for x in hf]
            b = [x[k] for x in bf]
            vals = [([feats(t)[k] for t in texts]) for _, texts in sets]
        else:
            h = [stats(t)[k] for t in hum]
            b = [stats(t)[k] for t in mac]
            vals = [[stats(t)[k] for t in texts] for _, texts in sets]
        line = "   %-11s %8.3f %8.3f" % (k, st.mean(h), st.mean(b))
        for v in vals:
            line += " %10.3f" % st.mean(v)
        line += "｜%9.3f" % auc(b, h)
        for v in vals:
            line += " %10.3f" % auc(v, h)
        print(line)
        res[k] = {"human": round(st.mean(h), 3), "before": round(st.mean(b), 3),
                  **{"after_%d" % i: round(st.mean(v), 3) for i, v in enumerate(vals)},
                  "auc_before": round(auc(b, h), 3),
                  **{"auc_after_%d" % i: round(auc(v, h), 3) for i, v in enumerate(vals)}}

    print("\n== R292 保真 + 改写幅度")
    res["fidelity"] = {}
    for name, texts in sets:
        rids = sorted(content) if name == "内容层改写" else sorted(punct)
        fs = [fidelity(src[r], t) for r, t in zip(rids, texts)]
        print("   %s：" % name + "｜".join(
            "%s %.3f(%.2f–%.2f)" % (k, st.mean([x[k] for x in fs]),
                                    min(x[k] for x in fs), max(x[k] for x in fs))
            for k in ("num_keep", "name_keep", "key4_keep", "sim", "len_ratio")))
        res["fidelity"][name] = {k: round(st.mean([x[k] for x in fs]), 3)
                                 for k in ("num_keep", "name_keep", "key4_keep", "sim", "len_ratio")}
    print("\n== R294 幅度对比：平均相似度 内容层 %.3f vs 标点搬运 %.3f"
          % (res["fidelity"]["内容层改写"]["sim"],
             res["fidelity"].get("标点搬运版", {}).get("sim", 0)))
    print("\n== 样例：\n" + content[sorted(content)[0]][:400])
    if a.json:
        (ROOT / "results" / "content_eval.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/content_eval.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
