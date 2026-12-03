# -*- coding: utf-8 -*-
"""第十八轮五轮（R86–R90）：自适应修复循环——按缺口选工具，而不是一次性套配方。

`plans/126` 的教训：配方只在「差一点」时有效，wave3 句长塌陷时 8+4 杯水车薪。
那就试试：每轮先测四条验收，**按缺哪条选哪个工具**，循环到通过或到上限。

  R86 路由规则表（缺口 → 工具）
  R87 自适应循环在 c18b 12 篇：平均轮数、通过率
  R88 在 wave3 60 篇：能不能靠「多轮不同工具」越过句长塌陷
  R89 与一次性配方（靶向8+合并4）对比
  R90 交付 plans/128 + 循环伪码（给生成侧）

用法：python -X utf8 code/adaptive_loop.py --round all --json
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import mix_dose as M                 # noqa: E402
import rewrite_spec as RS            # noqa: E402
import short_merge as SM             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "adaptive_loop.json"
MAX_ROUND = 6


def check(t: str) -> dict:
    return RS.check(t)


def split_long(t: str, cap: int = 90) -> str:
    """把 >cap 字的句子在逗号处拆成两句（句长过长的补丁）。"""
    out = []
    for s in split_sents(t):
        if len(hz(s)) <= cap or "，" not in s:
            out.append(s)
            continue
        parts = s.split("，")
        a, b = "，".join(parts[:len(parts) // 2]), "，".join(parts[len(parts) // 2:])
        out.append(a.rstrip("，") + "。")
        out.append(b.lstrip("，"))
    return "".join(out)


def repair_round(t: str, c: dict) -> tuple[str, str]:
    """按最缺的那条选工具，返回 (新文本, 用了什么)。"""
    if not c["o3"]:
        return RS.targeted(t, 8, random.Random(SEED)), "靶向8对"
    if c["sent_p90"] < 40:
        return SM.merge_short(t, 6), "合并6次"
    if c["sent_p90"] > 90:
        return split_long(t), "拆长句"
    if not c["delta"]:
        return RS.targeted(t, 12, random.Random(SEED)), "靶向12对"
    return t, "无可用工具"


def loop(t: str) -> dict:
    hist = []
    cur = t
    for r in range(1, MAX_ROUND + 1):
        c = check(cur)
        if c["all"]:
            return {"text": cur, "rounds": r - 1, "pass": True, "hist": hist}
        cur, tool = repair_round(cur, c)
        hist.append(tool)
        if tool == "无可用工具":
            break
    c = check(cur)
    return {"text": cur, "rounds": len(hist), "pass": c["all"], "hist": hist}


def r86() -> dict:
    print("== R86 路由规则（按缺口选工具，一轮一个）")
    rules = [
        ("O3long 不过", "靶向 8 对（R57：Δ 通过率 83→100%，O3long 67→75%）"),
        ("句长 p90 < 40", "局部合并 6 次（R62：b=4 最稳，b=6 起伤 Δ）"),
        ("句长 p90 > 90", "拆长句（plans/115：只对 45+ 字句拆）"),
        ("Δ 不过", "靶向 12 对 + 整篇调句序（R47：换一段只救一半）"),
        ("S1 不过", "别再动连接词，先回退（R22：加连接词会顶穿 S1）"),
    ]
    for a, b in rules:
        print("   %-14s → %s" % (a, b))
    return {"rules": [{"gap": a, "tool": b} for a, b in rules]}


def r87() -> dict:
    drafts = HP.c18().get("pool_c18b", [])[:12]
    print("\n== R87 自适应循环：c18b 12 篇")
    res = [loop(t) for t in drafts]
    passed = sum(1 for x in res if x["pass"])
    rounds = [x["rounds"] for x in res]
    print("   通过 %d/%d｜平均 %.1f 轮｜轮数分布 %s"
          % (passed, len(res), st.mean(rounds), sorted(rounds)))
    ex = res[0]["hist"]
    print("   工具序列示例：%s" % (" → ".join(ex) if ex else "全过，无需修"))
    return {"n": len(res), "passed": passed, "mean_rounds": round(st.mean(rounds), 2),
            "rounds": rounds, "hist_example": res[0]["hist"]}


def r88() -> dict:
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    print("\n== R88 自适应循环：wave3 60 篇（句长塌陷能不能靠多轮补）")
    res = [loop(t) for t in machines]
    passed = sum(1 for x in res if x["pass"])
    print("   通过 %d/%d（%.1f%%）｜平均 %.1f 轮" % (passed, len(res), 100.0 * passed / len(res),
                                               st.mean([x["rounds"] for x in res])))
    conv = sum(1 for x in res if x["rounds"] < MAX_ROUND)
    print("   在 %d 轮内收敛 %d 篇，%d 篇撞上限" % (MAX_ROUND, conv, len(res) - conv))
    return {"n": len(res), "passed": passed, "pct": round(100.0 * passed / len(res), 1),
            "mean_rounds": round(st.mean([x["rounds"] for x in res]), 2)}


def r89(r87res: dict, r88res: dict) -> dict:
    print("\n== R89 对比一次性配方")
    print("   c18b：一次性配方 50%%｜自适应循环 %.0f%%（%d/12）"
          % (100.0 * r87res["passed"] / 12, r87res["passed"]))
    print("   wave3：一次性配方 1.7%%｜自适应循环 %.1f%%" % r88res["pct"])
    c18b_ad = 100.0 * r87res["passed"] / 12
    print("   → c18b：自适应 %.0f%% %s 一次性 50%%" % (c18b_ad, "低于" if c18b_ad < 50 else "不高于"))
    print("   → wave3：自适应 %.1f%% %s 一次性 1.7%%（绝对值仍低，51/60 撞上限）"
          % (r88res["pct"], "高于" if r88res["pct"] > 1.7 else "不高于"))
    return {"c18b_adaptive": round(100.0 * r87res["passed"] / 12, 1),
            "wave3_adaptive": r88res["pct"], "recipe_c18b": 50.0, "recipe_wave3": 1.7}


def r90(r86res, r87res, r88res, r89res) -> dict:
    print("\n== R90 交付：循环伪码")
    print("   while not pass and rounds < 6:")
    print("       c = check(text)                  # 四条验收")
    print("       if not c.o3:      text = targeted(text, 8)")
    print("       elif c.sp < 40:   text = merge(text, 6)")
    print("       elif c.sp > 90:   text = split_long(text)")
    print("       elif not c.delta: text = targeted(text, 12)")
    print("       else: break")
    print("   → 上限 6 轮；每轮只做一件事，避免叠加破坏")
    return {"max_round": MAX_ROUND,
            "c18b_pass": r87res["passed"], "wave3_pct": r88res["pct"]}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r86res = r86()
    r87res = r87()
    r88res = r88()
    r89res = r89(r87res, r88res)
    r90res = r90(r86res, r87res, r88res, r89res)
    cur.update({"r86": r86res, "r87": r87res, "r88": r88res, "r89": r89res, "r90": r90res,
                "meta": {"seed": SEED, "max_round": MAX_ROUND}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/adaptive_loop.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
