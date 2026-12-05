"""P24：判官线索消融（`plans/276`）。

只测 b_p8_n2_high_rep（|d|=0.836、AUC 0.791、七轴判为"不可检测"）。
四条件：A0 原文 / A1 去引号 / A2 单段 / A3 全消融。两侧同等处理。
key 纪律同 `plans/249`：只读凭据文件的 WHU_ACTIVITY_API_KEY。
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_judge_hv import ARMS, BASE, MODELS, call, cjk, cred, human_chunks, is_fiction, machine_texts, numkey  # noqa: E402

OUT = ROOT / "results" / "qq_judge_abl.json"
ARM = "b_p8_n2_high_rep"
MODEL = "qwen-flash"
N_ITEM = 20
CONDS = ["A0", "A1", "A2", "A3"]

SYSTEM = "你是一位中文文学编辑，正在做盲测。只回答一个字母（A 或 B），不要解释。"
USER = ("下面两段中文短篇片段，一段是真人作者写的，一段是 AI 写的。\n"
        "哪一段更像真人作者写的？只回答 A 或 B。\n\n"
        "【A】\n{a}\n\n【B】\n{b}")

QUOTE = re.compile(r"[“\"][^”\"]{0,400}[”\"]")


def ablate(t: str, cond: str) -> str:
    if cond in ("A1", "A3"):
        t = QUOTE.sub("……", t)
        t = t.replace("“", "").replace("”", "").replace('"', "")
    if cond in ("A2", "A3"):
        t = re.sub(r"\s*\n\s*", "", t)
    return t.strip()


def build() -> list[dict]:
    raw = human_chunks(400)
    hum = [x for x in raw if is_fiction(x)][:N_ITEM]
    mach = machine_texts(ARM, N_ITEM + 10)
    used, tasks = set(), []
    for i, h in enumerate(hum):
        cand = [(abs(cjk(m) - cjk(h)), j) for j, m in enumerate(mach) if j not in used]
        if not cand:
            break
        _, j = min(cand)
        used.add(j)
        tasks.append({"item": i, "human": h, "machine": mach[j]})
    return tasks


def main() -> int:
    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 2
    doc = {"meta": {"protocol": "线索消融 A0/A1/A2/A3", "arm": ARM, "model": MODEL, "base": BASE},
           "votes": [], "failed": []}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(old.get("votes"), list):
                doc = old
        except Exception:                              # noqa: BLE001
            pass
    tasks = build()
    done = {(v["cond"], v["item"], v["form"]) for v in doc["votes"]}
    print("题 %d，已有票 %d" % (len(tasks), len(done)))
    for cond in CONDS:
        for t in tasks:
            for form in ("HA", "HB"):
                if (cond, t["item"], form) in done:
                    continue
                h = ablate(t["human"], cond)
                m = ablate(t["machine"], cond)
                a, b = (h, m) if form == "HA" else (m, h)
                ans, err = call(MODEL, key, USER.format(a=a, b=b))
                doc["votes"].append({"cond": cond, "item": t["item"], "form": form, "answer": ans,
                                     "err": err,
                                     "picked_human": (ans == "A") if form == "HA" else (ans == "B")})
                if err:
                    doc["failed"].append({"cond": cond, "item": t["item"], "err": err})
                time.sleep(0.4)
            if len(doc["votes"]) % 20 == 0:
                OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                print("  票 %d" % len(doc["votes"]))
        OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        print("  [%s] 完成，票 %d" % (cond, len(doc["votes"])))

    print("\n%-5s %5s %8s %8s" % ("条件", "n题", "准确率", "SE"))
    stat = {}
    for cond in CONDS:
        items = {}
        for v in doc["votes"]:
            if v["cond"] == cond and v["answer"]:
                items.setdefault(v["item"], []).append(1.0 if v["picked_human"] else 0.0)
        acc = [np.mean(x) for x in items.values()]
        if not acc:
            continue
        stat[cond] = {"n": len(acc), "acc": float(np.mean(acc)),
                      "se": float(np.std(acc, ddof=1) / np.sqrt(len(acc))) if len(acc) > 1 else float("nan")}
        print("%-5s %5d %8.3f %8.3f" % (cond, len(acc), stat[cond]["acc"], stat[cond]["se"]))
    c0 = stat.get("A0", {}).get("acc", 0) >= 0.80
    a3 = stat.get("A3", {}).get("acc", 1.0)
    c1 = a3 <= 0.60
    c2 = a3 >= 0.80
    c3 = 0.60 < a3 < 0.80
    print("\n判据(plans/276 §三)：C0 对照复现=%s(A0=%.3f) | A3=%.3f ⇒ C1 表面线索=%s | C2 真文风=%s | C3 部分=%s"
          % (c0, stat.get("A0", {}).get("acc", float("nan")), a3, c1, c2, c3))
    doc["stats"] = stat
    doc["criteria"] = {"C0": bool(c0), "C1": bool(c1), "C2": bool(c2), "C3": bool(c3)}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
