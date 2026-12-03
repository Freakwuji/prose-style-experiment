# -*- coding: utf-8 -*-
"""h7 题包的仪器快照：八段文本各自的轴值，收卷后直接与评者选择对照。

为什么要有：人评回来之后，第一个要问的是「评者挑走的那段，仪器怎么说？」。
如果那时再算，容易先看到人评结果再去挑轴（事后选轴）。**先算、先存**，才叫盲。

判读用：
- H 带在带根数（像不像人写的）——h7 的题面就是这个；
- 严格顶针（v3.15-e，阈值 3.0）与宽顶针（v3.15-d，阈值 4.0）各记一份，便于以后换判据复算；
- L 带在带根数（像不像刘慈欣），只作参考，**不用于回答 h7 的问题**（`plans/64`）。

用法：python -X utf8 code/h7_snapshot.py [--json results/h7_snapshot.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                       # noqa: E402
from probe_defects import rate_of_text      # noqa: E402
from probe_anad_strict import rate_strict   # noqa: E402
from probe_anad_vf import rate_vf          # noqa: E402

SPEC = ROOT / "results" / "eval_specs" / "h7.json"
KEYS = ROOT / "results" / "eval_keys" / "h7.json"
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
CJK = G.CJK


def side(text: str) -> dict:
    ax = G.axes(text) or {}
    r = {"n_cjk": len(CJK.findall(text)),
         "anad_strict": round(rate_strict(text), 2),
         "anad_word": round(rate_vf(text), 2),
         "anad_wide": round(rate_of_text(text), 2)}
    for band in ("H", "L"):
        st = GATE["bands"][band]["stats"]
        out = [k for k in G.ALL_AXES if k in ax and not (st[k]["p10"] <= ax[k] <= st[k]["p90"])]
        r[band] = {"in": len(G.ALL_AXES) - len(out), "out": out}
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/h7_snapshot.json")
    a = ap.parse_args()

    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    keys = json.loads(KEYS.read_text(encoding="utf-8"))
    rows = []
    print("h7 题包的仪器快照（先算先存，避免事后挑轴）\n")
    print("%-3s %-6s %6s %7s %7s %7s %s" % ("组", "臂", "汉字", "严顶针", "宽顶针", "H 在带", "出带项（H）"))
    for p in spec["pairs"]:
        pid = p["id"]
        for s in ("a", "b"):
            r = side(p[s]["text"])
            r.update({"pair": pid, "side": s, "arm": keys[pid][s]})
            rows.append(r)
            print("%-3s %-6s %6d %7.2f %7.2f %5d/13 %s" % (
                pid, keys[pid][s], r["n_cjk"], r["anad_strict"], r["anad_wide"],
                r["H"]["in"], "、".join(r["H"]["out"]) or "—"))

    print("\n每组的差距（甲 − 乙，正数表示甲更「机器」/更不像人）：")
    for pid in keys:
        A = next(r for r in rows if r["pair"] == pid and r["side"] == "a")
        B = next(r for r in rows if r["pair"] == pid and r["side"] == "b")
        print("  %s  H 在带 %d vs %d（差 %+d）   严顶针 %.2f vs %.2f（差 %+.2f）" % (
            pid, A["H"]["in"], B["H"]["in"], A["H"]["in"] - B["H"]["in"],
            A["anad_strict"], B["anad_strict"], A["anad_strict"] - B["anad_strict"]))

    print("\n预测（供收卷后核对，不是结论）：")
    preds = {}
    for pid in keys:
        A = next(r for r in rows if r["pair"] == pid and r["side"] == "a")
        B = next(r for r in rows if r["pair"] == pid and r["side"] == "b")
        # 更少出带、顶针更低的一侧 = 仪器认为更像人
        score = lambda r: (r["H"]["in"], -r["anad_word"], -r["anad_strict"])   # noqa: E731
        win = "甲" if score(A) > score(B) else ("乙" if score(B) > score(A) else "平")
        preds[pid] = {"like_human_side": win,
                      "arm": ("平" if win == "平" else keys[pid]["a" if win == "甲" else "b"]),
                      "a_arm": keys[pid]["a"], "b_arm": keys[pid]["b"],
                      "basis": "H 在带 %d vs %d；词级顶针 %.2f vs %.2f" % (
                          A["H"]["in"], B["H"]["in"], A["anad_word"], B["anad_word"])}
        print("  %s 仪器认为更像人：%s（甲=%s，乙=%s）" % (pid, win, keys[pid]["a"], keys[pid]["b"]))

    (ROOT / a.json).write_text(json.dumps({"spec": str(SPEC.relative_to(ROOT)), "rows": rows,
                                           "predictions": preds},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
