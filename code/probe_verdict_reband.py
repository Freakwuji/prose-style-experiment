# -*- coding: utf-8 -*-
"""h6/h7 的 16 段物料，换 670 带判一次：判决会不会变，与人评是否更对得上？

背景：h6/h7 每题文本约 670 汉字，但 `gate.json` 的 H 带按 1000 汉字标定。
`plans/87` 已显示带的 P90 在多根轴上随长度大幅收缩（para_mean −51、quote_pct −29、
para_end_short10% −33），所以这批物料可能一直被错带判。

用法：python -X utf8 code/probe_verdict_reband.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G              # noqa: E402
from probe_anad_vf import rate_vf  # noqa: E402

ANAD_THR, WARN_THR, HARD_THR = 3.5, 2.5, 8.0


def verdict(text: str, band: dict) -> tuple[str, int, float]:
    ax = G.axes(text)
    if not ax:
        return "拒", 0, 99.0
    out = [k for k in G.ALL_AXES if not (band[k]["p10"] <= ax[k] <= band[k]["p90"])]
    n13 = len(G.ALL_AXES) - len(out)
    anad = rate_vf(text)
    n14 = n13 + (1 if anad <= ANAD_THR else 0)
    if anad > HARD_THR:
        return "拒", n14, anad
    if n14 == 14 and anad <= ANAD_THR:
        return "通过", n14, anad
    if anad > ANAD_THR:
        return "警告强", n14, anad
    if n14 >= 13 or anad <= WARN_THR:
        return "警告弱", n14, anad
    return "拒", n14, anad


def main() -> int:
    b1000 = {k: {"p10": v["p10"], "p90": v["p90"]}
             for k, v in json.loads((ROOT / "results" / "gate.json")
                                    .read_text(encoding="utf-8"))["bands"]["H"]["stats"].items()}
    b670 = json.loads((ROOT / "results" / "band670.json")
                      .read_text(encoding="utf-8"))["bands"]["H_670"]["stats"]

    items = []
    for tag in ("h6", "h7"):
        spec = json.loads((ROOT / "results" / "eval_specs" / f"{tag}.json").read_text(encoding="utf-8"))
        keys = json.loads((ROOT / "results" / "eval_keys" / f"{tag}.json").read_text(encoding="utf-8"))
        for p in spec["pairs"]:
            for s in ("a", "b"):
                t = p[s].get("text")
                if not t:
                    t = (ROOT / p[s]["file"]).read_text(encoding="utf-8", errors="replace")
                items.append((tag + "-" + p["id"] + s, keys[p["id"]][s], t))

    print("%-10s %-7s %5s | %-16s | %-16s | 变" % ("来源", "臂", "汉字", "1000 带（档/14/顶针）", "670 带（档/14/顶针）"))
    rows, changed = [], 0
    for nm, arm, t in items:
        v1, n1, a1 = verdict(t, b1000)
        v2, n2, a2 = verdict(t, b670)
        flag = "★" if (v1, n1) != (v2, n2) else ""
        print("%-10s %-7s %5d | %-14s %2d %5.2f | %-14s %2d %5.2f | %s" % (
            nm, arm, len(G.CJK.findall(t)), v1, n1, a1, v2, n2, a2, flag))
        changed += 1 if flag else 0
        rows.append({"src": nm, "arm": arm, "v1000": v1, "n14_1000": n1, "anad": round(a1, 2),
                     "v670": v2, "n14_670": n2, "changed": bool(flag)})

    print("\n判决/在带数发生变化的：%d/%d 段" % (changed, len(rows)))

    # 只用 h6 的**真实人评**方向做检验；h7 尚无票，它的「方向」只是预注册预测，不能当人评用
    H6_VOTES = {"h6-p1": "人类", "h6-p2": "人类", "h6-p3": "R101", "h6-p4": "N4"}
    order = {"拒": 0, "警告强": 1, "警告弱": 2, "通过": 3}
    print("\n配对层面的方向（谁被判得更像人 = 档位更高；同档再看在带数）：")
    print("%-7s %-8s %-8s %-8s %s" % ("配对", "h6 人评", "1000 带", "670 带", "670 带是否更接近人评"))
    agree1 = agree2 = dec = 0
    for pid, want in H6_VOTES.items():
        a = next(r for r in rows if r["src"] == pid + "a")
        b = next(r for r in rows if r["src"] == pid + "b")
        def side(x, y, key_v, key_n):
            ka = (order[x[key_v]], x[key_n])
            kb = (order[y[key_v]], y[key_n])
            if ka == kb:
                return "平"
            return x["arm"] if ka > kb else y["arm"]
        s1 = side(a, b, "v1000", "n14_1000")
        s2 = side(a, b, "v670", "n14_670")
        dec += 1
        agree1 += 1 if s1 == want else 0
        agree2 += 1 if s2 == want else 0
        print("%-7s %-8s %-8s %-8s %s" % (
            pid, want, s1, s2, "✅" if s2 == want else ("❌" if s2 != "平" else "平")))
    print("\n读法：若 670 带让更多配对与人评同向，则「用错带」是本项目一直被低估的问题；")
    print("      若两带结论一致，则 h6/h7 的判决对长度错配不敏感（因为物料长度≈670 而轴多为比例量）。")

    (ROOT / "results" / "verdict_reband.json").write_text(
        json.dumps({"rows": rows, "changed": changed, "agree1000": agree1,
                    "agree670": agree2, "decidable": dec}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ results/verdict_reband.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
