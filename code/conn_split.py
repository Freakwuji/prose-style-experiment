# -*- coding: utf-8 -*-
"""第二十九轮五轮（R146–R150）：句中连接词才是人机差异所在吗？

plans/139 留了三个问题：换宽词表、句中连接词、段首/句首分开算。
本批先拆「段首 / 句首（非段首）/ 句中」三个位置：

  - 段首：段落的第一个句子以连接词开头
  - 句首：句子以连接词开头但不在段首
  - 句中：连接词出现在句子内部（非开头）

  R146 三类的密度与占比（锚 / 6 书 / 机器）
  R147 各自 AUC
  R148 哪一类最强
  R149 长度稳健性（对最强的那一类）
  R150 交付 plans/140 + 是否纳入 v3.3

用法：python -X utf8 code/conn_split.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import metric_sensitivity as MS      # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
from cohesion import CONNECT, hz, split_sents, starts_with  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "conn_split.json"


def split_paras(t: str) -> list[str]:
    return [p.strip() for p in t.replace("\r", "").split("\n") if p.strip()]


def counts(t: str) -> dict:
    sents = [s for s in split_sents(t) if len(hz(s)) >= 5]
    n = len(sents) or 1
    para_head = 0
    sent_head = 0
    mid = 0
    for p in split_paras(t):
        ps = [s for s in split_sents(p) if len(hz(s)) >= 5]
        for i, s in enumerate(ps):
            if starts_with(s, CONNECT):
                if i == 0:
                    para_head += 1
                else:
                    sent_head += 1
            # 句中：去掉开头后仍出现连接词
            body = s
            for w in CONNECT:
                if starts_with(s, (w,)):
                    body = s[len(w):]
                    break
            mid += sum(body.count(w) for w in CONNECT)
    return {"para_head_pct": 100.0 * para_head / n,
            "sent_head_pct": 100.0 * sent_head / n,
            "mid_pct": 100.0 * mid / n}


def agg(texts: list[str]) -> dict:
    rows = [counts(t) for t in texts]
    return {k: round(st.median([r[k] for r in rows]), 2) for k in rows[0]}


def auc(hs, ms):
    win, n = 0.0, 0
    for h in hs:
        for m in ms:
            n += 1
            win += 1.0 if h < m else (0.5 if h == m else 0.0)
    return round(win / n, 3)


def r146(books) -> dict:
    print("== R146 三类连接词位置的中位占比（% 句）")
    sets = {"锚": [x["human"] for x in HP.specs()[:200]],
            "6书": [t for ts in books.values() for t in ts],
            "机器": [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]}
    res = {}
    for name, texts in sets.items():
        res[name] = agg(texts)
        a = res[name]
        print("   %-4s 段首 %5.2f%%｜句首 %5.2f%%｜句中 %5.2f%%"
              % (name, a["para_head_pct"], a["sent_head_pct"], a["mid_pct"]))
    return res


def r147(books) -> dict:
    print("\n== R147 三类各自 AUC（人写 6 书 vs 机器 60）")
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    hc = [counts(t) for t in humans]
    mc = [counts(t) for t in machines]
    res = {}
    for k in ("para_head_pct", "sent_head_pct", "mid_pct"):
        a = auc([r[k] for r in hc], [r[k] for r in mc])
        res[k] = a
        print("   %-14s AUC %.3f（反向 %.3f）" % (k, a, 1 - a))
    return res


def r148(r147res) -> dict:
    print("\n== R148 哪一类最强")
    best = max(r147res.items(), key=lambda kv: max(kv[1], 1 - kv[1]))
    strength = max(best[1], 1 - best[1])
    print("   最强：%s（AUC %.3f，方向%s）" % (best[0], best[1],
                                          "正向" if best[1] > 0.5 else "反向"))
    print("   判别力：%s" % ("可用（>0.65）" if strength > 0.65 else "弱（≤0.65），只能当提示"))
    return {"best": best[0], "auc": best[1], "strength": round(strength, 3)}


def r149(best_key: str) -> dict:
    print("\n== R149 长度稳健性（%s 中位）" % best_key)
    text = MC.book_paths()[0].read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        rows = [counts(t) for t in MS.windows(text, L)]
        res[str(L)] = round(st.median([r[best_key] for r in rows]), 2)
        print("   %4d 字：%5.2f%%" % (L, res[str(L)]))
    print("   → 极差 %.2f 个点" % (max(res.values()) - min(res.values())))
    return res


def r150(r146res, r147res, r148res, r149res) -> dict:
    print("\n== R150 结论")
    keep = r148res["strength"] > 0.65
    print("   段首/句首/句中 AUC：%.3f / %.3f / %.3f"
          % (r147res["para_head_pct"], r147res["sent_head_pct"], r147res["mid_pct"]))
    print("   → %s" % ("可作软提示（不作硬阈值）" if keep else "全部不可作判据，连接词类指标整体放弃"))
    return {"keep": keep, "best": r148res["best"], "strength": r148res["strength"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r146res = r146(books)
    r147res = r147(books)
    r148res = r148(r147res)
    r149res = r149(r148res["best"])
    r150res = r150(r146res, r147res, r148res, r149res)
    cur.update({"r146": r146res, "r147": r147res, "r148": r148res, "r149": r149res,
                "r150": r150res, "meta": {"seed": SEED}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/conn_split.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
