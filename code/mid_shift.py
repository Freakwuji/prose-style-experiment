# -*- coding: utf-8 -*-
"""第三十一轮五轮（R156–R160）：不引入外文的句内承接——把句首连接词往后挪两个拍。

plans/141 用「换人写句」补 mid，是作弊参照。本批试一个**只用原稿字词**的变换：
句首连接词「于是/所以/但…」如果出现在句首，就把它挪到前两个字之后
（「于是他转身」→「他于是转身」），不加任何新词。

  R156 c18b 里句首连接词的句子有多少
  R157 变换后 mid_pct 变化
  R158 整闸门（z + mid≥5%）变化
  R159 安全性：O3long / Δ / score 是否被打坏
  R160 交付 plans/142

用法：python -X utf8 code/mid_shift.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import conn_split as CS              # noqa: E402
import hard_pack as HP               # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion import CONNECT, hz, split_sents, starts_with  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "mid_shift.json"
Z = ZG.Z
FLOOR = 5.0


def head_word(s: str) -> str | None:
    for w in sorted(CONNECT, key=len, reverse=True):
        if starts_with(s, (w,)):
            return w
    return None


def shift_one(s: str) -> str:
    w = head_word(s)
    if not w:
        return s
    rest = s[len(w):].lstrip("，,。 ")
    if len(hz(rest)) < 6:
        return s
    # 挪到前两个字之后
    k = 0
    for i, ch in enumerate(rest):
        if "\u4e00" <= ch <= "\u9fff":
            k += 1
            if k == 2:
                return rest[:i + 1] + w + rest[i + 1:]
    return s


def apply(t: str) -> str:
    return "".join(shift_one(s) for s in split_sents(t))


def judge(t: str, stat: dict) -> dict:
    f = ZG.feats(t)
    z = ZG.zscore(f, stat)
    comp = max(z["o3"], abs(z["sp"]), z["delta"])
    mid = CS.counts(t)["mid_pct"]
    return {"z_ok": comp <= Z, "mid_ok": mid >= FLOOR, "both": comp <= Z and mid >= FLOOR,
            "mid": round(mid, 2), "o3": round(f["o3"], 1), "delta": round(f["delta"], 1),
            "comp": round(comp, 2)}


def r156(drafts: list[str]) -> dict:
    print("== R156 c18b 中句首连接词的句子")
    n_tot = n_head = 0
    for t in drafts:
        for s in split_sents(t):
            n_tot += 1
            n_head += 1 if head_word(s) else 0
    print("   句数 %d｜句首连接词 %d 句（%.1f%%）" % (n_tot, n_head, 100.0 * n_head / max(n_tot, 1)))
    return {"sents": n_tot, "head": n_head}


def r157(drafts: list[str]) -> dict:
    print("\n== R157 挪位后 mid_pct")
    before = [CS.counts(t)["mid_pct"] for t in drafts]
    after = [CS.counts(apply(t))["mid_pct"] for t in drafts]
    print("   mid 中位 %.2f%% → %.2f%%" % (st.median(before), st.median(after)))
    print("   mid≥5%% 通过 %.1f%% → %.1f%%"
          % (100.0 * sum(1 for m in before if m >= FLOOR) / len(before),
             100.0 * sum(1 for m in after if m >= FLOOR) / len(after)))
    return {"before": round(st.median(before), 2), "after": round(st.median(after), 2)}


def r158(drafts: list[str], stat: dict) -> dict:
    print("\n== R158 整闸门")
    res = {}
    for name, texts in (("原稿", drafts), ("挪位后", [apply(t) for t in drafts])):
        rows = [judge(t, stat) for t in texts]
        row = {"z": round(100.0 * sum(1 for r in rows if r["z_ok"]) / len(rows), 1),
               "mid": round(100.0 * sum(1 for r in rows if r["mid_ok"]) / len(rows), 1),
               "both": round(100.0 * sum(1 for r in rows if r["both"]) / len(rows), 1)}
        res[name] = row
        print("   %-5s z %5.1f%%｜mid %5.1f%%｜双闸门 %5.1f%%" % (name, row["z"], row["mid"], row["both"]))
    return res


def r159(drafts: list[str], stat: dict) -> dict:
    print("\n== R159 安全性（O3long / Δ 中位）")
    b = [judge(t, stat) for t in drafts]
    a = [judge(apply(t), stat) for t in drafts]
    res = {"o3": [round(st.median([r["o3"] for r in b]), 1), round(st.median([r["o3"] for r in a]), 1)],
           "delta": [round(st.median([r["delta"] for r in b]), 1), round(st.median([r["delta"] for r in a]), 1)],
           "comp": [round(st.median([r["comp"] for r in b]), 2), round(st.median([r["comp"] for r in a]), 2)]}
    print("   O3long %s → %s" % tuple(res["o3"]))
    print("   Δ      %s → %s" % tuple(res["delta"]))
    print("   复合分 %s → %s" % tuple(res["comp"]))
    print("   → %s" % ("指标未被破坏" if res["o3"][1] <= res["o3"][0] + 30 else "O3long 明显变差"))
    return res


def r160(r156res, r157res, r158res, r159res) -> dict:
    print("\n== R160 结论")
    gain = r158res["挪位后"]["both"] - r158res["原稿"]["both"]
    print("   双闸门 %.1f%% → %.1f%%（%+.1f 点）" % (r158res["原稿"]["both"], r158res["挪位后"]["both"], gain))
    ok = gain >= 0 and r159res["o3"][1] <= r159res["o3"][0] + 30
    print("   → %s" % ("纯字词挪位可作配方一步（不引入外文）" if ok else "挪位无效或伤指标"))
    return {"gain": round(gain, 1), "usable": ok}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    drafts = HP.c18().get("pool_c18b", [])[:12]
    stat = ZG.summarise([ZG.feats(x["human"]) for x in HP.specs()[:200]])
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r156res = r156(drafts)
    r157res = r157(drafts)
    r158res = r158(drafts, stat)
    r159res = r159(drafts, stat)
    r160res = r160(r156res, r157res, r158res, r159res)
    cur.update({"r156": r156res, "r157": r157res, "r158": r158res, "r159": r159res,
                "r160": r160res, "meta": {"seed": SEED, "z": Z, "floor": FLOOR}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/mid_shift.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
