# -*- coding: utf-8 -*-
"""语料卫生检查：从 作品/*.txt 抽出的 42 段人写里，有多少带着抓取/传送垃圾？

判官（j42a）在盲评时点名 A09 含「（本章未完！）」「温馨提示:请勿使用浏览器阅读模式」
和大量掉字 ⇒ 说明人写语料可能被污染，会直接影响标点/句长统计。

本脚本：
  1. 扫 42 段人写，用一组特征串找垃圾（站点水印、未完标记、乱码替代符、竖排符号等）；
  2. 报被污染段数、污染位置、以及"剔除污染段后"的人/机 AUG 是否变化；
  3. 给每个污染段一个可读的理由。

用法：python -X utf8 code/corpus_hygiene.py [--json]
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
MARKS = ["本章未完", "温馨提示", "请勿使用浏览器阅读模式", "最新网址", "手机版阅读网址",
         "内容未完", "未完待续", "收藏本站", "最新章节", "www.", "http", "笔趣阁",
         "&nbsp;", "\\u3000\\u3000", "\ufffd", "??", "。。", "、、"]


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
    dirty = []
    for it in corp["human"]:
        t = it["text"]
        hits = [m for m in MARKS if m in t]
        # 掉字特征：单字成句、连续标点、超短句占比
        weird = t.count("。。") + t.count("、、") + t.count("\ufffd")
        if hits or weird:
            dirty.append({"cid": it["cid"], "source": it.get("source_file"),
                          "marks": hits, "weird": weird,
                          "sample": t[:80].replace("\n", " ")})
    n = len(corp["human"])
    print("== 语料卫生（人写 %d 段）" % n)
    print("   带垃圾的段：%d/%d（%.0f%%）" % (len(dirty), n, 100 * len(dirty) / n))
    for d in dirty:
        print("   %s  %s  标记=%s 乱码=%d" % (d["cid"], Path(str(d["source"])).name, d["marks"], d["weird"]))
        print("      开头：%s" % d["sample"][:60])

    clean_ids = {it["cid"] for it in corp["human"]} - {d["cid"] for d in dirty}
    Hc = [feats(it["text"]) for it in corp["human"] if it["cid"] in clean_ids]
    H = [feats(it["text"]) for it in corp["human"]]
    M = [feats(it["text"]) for it in corp["machine"]]
    print("\n   剔除污染段前后（AUC 机/人）：")
    out = {"n_human": n, "n_dirty": len(dirty), "dirty": dirty}
    for k in ("sent_mean", "punct_dens", "para_len"):
        before = auc([x[k] for x in M], [x[k] for x in H])
        after = auc([x[k] for x in M], [x[k] for x in Hc])
        print("     %-11s 全 %.3f → 干净 %3d 段 %.3f（变化 %+.3f）"
              % (k, before, len(Hc), after, after - before))
        out[k] = {"all": round(before, 3), "clean": round(after, 3), "n_clean": len(Hc)}
    if a.json:
        (R / "corpus_hygiene.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("\n→ results/corpus_hygiene.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
