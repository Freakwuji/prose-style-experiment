"""P25：判官的人类作者对照（`plans/277`）。

T_hh = 何夕 vs 王晋康；T_hm = 何夕 vs 机器(b_p8_n2_high_rep)。
题面统一"更像何夕写的"，正确答案恒在 A 位，消除位次差异。
key 纪律同 `plans/249`。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_judge_hv import BASE, call, cjk, cred, human_chunks, is_fiction, machine_texts  # noqa: E402

OUT = ROOT / "results" / "qq_judge_hh2.json"
MODEL = "qwen-flash"
N_ITEM = 20
ARM = "b_p8_n2_high_rep"
WJ_DIR = ROOT / "作品" / "王晋康"

SYSTEM = "你是一位中文文学编辑，正在做盲测。只回答一个字母（A 或 B），不要解释。"
USER = ("下面两段中文短篇片段，其中一段出自作家何夕，另一段不是。\n"
        "哪一段更像何夕写的？只回答 A 或 B。\n\n【A】\n{a}\n\n【B】\n{b}")


def wjk_chunks(n: int) -> list[str]:
    import qq_arrangement_axes as Q
    fs = sorted(WJ_DIR.glob("*.txt"))
    return Q.chroma(fs, want=n * 6)


def main() -> int:
    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 2
    doc = {"meta": {"protocol": "T_hh 何夕vs王晋康 / T_hm 何夕vs机器；题面统一'更像何夕'", "base": BASE,
                    "model": MODEL},
           "votes": [], "failed": []}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(old.get("votes"), list):
                doc = old
        except Exception:                              # noqa: BLE001
            pass

    hum = [x for x in human_chunks(400) if is_fiction(x)][:N_ITEM]
    wjk = [x for x in wjk_chunks(N_ITEM) if is_fiction(x)]
    print("何夕 %d 块，王晋康 %d 块（已筛小说正文）" % (len(hum), len(wjk)))
    mach = machine_texts(ARM, N_ITEM + 10)
    used, tasks = set(), []
    for i, h in enumerate(hum):
        cand = [(abs(cjk(m) - cjk(h)), j) for j, m in enumerate(mach) if j not in used]
        if not cand:
            break
        _, j = min(cand)
        used.add(j)
        d2 = [(abs(cjk(w) - cjk(h)), k) for k, w in enumerate(wjk)]
        _, k = min(d2)
        tasks.append({"item": i, "human": h, "machine": mach[j], "wjk": wjk[k]})
    done = {(v["task"], v["item"], v["form"]) for v in doc["votes"]}
    print("题 %d 组，已有票 %d" % (len(tasks), len(done)))
    for task in ("T_hh", "T_hm"):
        for t in tasks:
            for form in ("AB", "BA"):
                if (task, t["item"], form) in done:
                    continue
                other = t["wjk"] if task == "T_hh" else t["machine"]
                a, b = (t["human"], other) if form == "AB" else (other, t["human"])
                ans, err = call(MODEL, key, USER.format(a=a, b=b))
                doc["votes"].append({"task": task, "item": t["item"], "form": form, "answer": ans,
                                     "err": err,
                                     "picked_A": (ans == "A") if form == "AB" else (ans == "B")})
                if err:
                    doc["failed"].append({"task": task, "item": t["item"], "err": err})
                time.sleep(0.4)
        OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        print("  [%s] 完成，票 %d" % (task, len(doc["votes"])))

    stat = {}
    print("\n%-6s %5s %8s %8s" % ("任务", "n题", "准确率", "SE"))
    for task in ("T_hh", "T_hm"):
        items = {}
        for v in doc["votes"]:
            if v["task"] == task and v["answer"]:
                items.setdefault(v["item"], []).append(1.0 if v["picked_A"] else 0.0)
        acc = [np.mean(x) for x in items.values()]
        if acc:
            stat[task] = {"n": len(acc), "acc": float(np.mean(acc)),
                          "se": float(np.std(acc, ddof=1) / np.sqrt(len(acc))) if len(acc) > 1 else float("nan")}
            print("%-6s %5d %8.3f %8.3f" % (task, len(acc), stat[task]["acc"], stat[task]["se"]))
    if "T_hh" in stat and "T_hm" in stat:
        diff = stat["T_hm"]["acc"] - stat["T_hh"]["acc"]
        se = float(np.hypot(stat["T_hm"]["se"], stat["T_hh"]["se"]))
        print("差值 T_hm − T_hh = %+.3f  (SE %.3f)" % (diff, se))
        stat["diff"] = {"d": diff, "se": se, "ci": [diff - 1.96 * se, diff + 1.96 * se]}
        print("           95%% CI [%+.3f, %+.3f]" % (diff - 1.96 * se, diff + 1.96 * se))
        c0 = stat["T_hm"]["acc"] >= 0.80
        c1 = stat["T_hh"]["acc"] >= 0.80
        c2 = stat["T_hh"]["acc"] <= 0.65 and diff >= 0.15
        c3 = 0.65 < stat["T_hh"]["acc"] < 0.80
        print("\n判据(plans/277 §三)：C0 复现=%s(T_hm %.3f) | C1 人类也可分=%s(T_hh %.3f) | C2 机器超常=%s | C3 灰区=%s"
              % (c0, stat["T_hm"]["acc"], c1, stat["T_hh"]["acc"], c2, c3))
        doc["criteria"] = {"C0": bool(c0), "C1": bool(c1), "C2": bool(c2), "C3": bool(c3)}
    doc["stats"] = stat
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
