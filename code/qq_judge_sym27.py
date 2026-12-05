"""P27：对称题面下，题材是不是判官分辨力的全部（`plans/279`）。

只动人类侧题材，题面固定为"哪一段更像人类写的"。key 纪律同 `plans/249`。
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_judge_hv import BASE, cjk, cred, human_chunks, is_fiction, machine_texts  # noqa: E402

OUT = ROOT / "results" / "qq_judge_sym27.json"
API = BASE + "/chat/completions"
MODEL = "qwen-27b"
N_ITEM = 20
ARM = "b_p8_n2_high_rep"
MAXTOK = 1024

TECH = ["屏幕", "终端", "计算机", "电脑", "程序", "数据", "机房", "实验室", "仪器", "设备",
        "系统", "网络", "算法", "卫星", "飞船", "实验", "电极", "芯片", "键盘", "显示器"]
OLD = ["老爷", "丫鬟", "轿子", "衙门", "民国", "光绪", "宣统", "铜钱", "银元", "袍子",
       "妾", "府上", "请安", "洋车", "戏园"]
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "答：", "记者")

SYSTEM = "你是一位中文文学编辑，正在做盲测。只回答一个字母（A 或 B），不要解释。"
USER = ("下面两段中文短篇片段，一段是真人作者写的，一段是 AI 写的。\n"
        "哪一段更像真人作者写的？只回答 A 或 B。\n\n【A】\n{a}\n\n【B】\n{b}")


def topic_ok(t: str) -> bool:
    if not is_fiction(t) or any(b in t[:300] for b in BAD):
        return False
    return sum(t.count(k) for k in TECH) >= 3 and sum(t.count(k) for k in OLD) == 0


def call(user: str, key: str, retries: int = 4) -> tuple[str, str]:
    body = json.dumps({"model": MODEL, "temperature": 0, "max_tokens": MAXTOK,
                       "messages": [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": user}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(API, data=body,
                                         headers={"Authorization": "Bearer " + key,
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode("utf-8"))
            c = (d["choices"][0]["message"].get("content") or "").strip()
            m = re.search(r"[AB]", c.upper())
            if m:
                return m.group(0), ""
            last = "no_letter(%s)" % (d["choices"][0].get("finish_reason") or "?")
        except Exception as exc:                       # noqa: BLE001
            last = type(exc).__name__
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
                time.sleep(8)
        time.sleep(3.0 * (k + 1))
    return "", last


def build() -> dict:
    raw = human_chunks(800)
    mixed = [x for x in raw if is_fiction(x)][:N_ITEM]
    topic = [x for x in raw if topic_ok(x)][:N_ITEM]
    mach = machine_texts(ARM, N_ITEM + 10)
    out = {}
    for cond, hum in (("M", mixed), ("T", topic)):
        used, tasks = set(), []
        for i, h in enumerate(hum):
            cand = [(abs(cjk(m) - cjk(h)), j) for j, m in enumerate(mach) if j not in used]
            if not cand:
                break
            _, j = min(cand)
            used.add(j)
            tasks.append({"item": i, "human": h, "machine": mach[j]})
        out[cond] = tasks
    return out


def main() -> int:
    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 2
    doc = {"meta": {"protocol": "对称题面(更像真人写的)；同题材；qwen-27b", "base": BASE, "model": MODEL},
           "votes": [], "failed": []}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(old.get("votes"), list):
                doc = old
        except Exception:                              # noqa: BLE001
            pass
    tasks = build()
    print("M(混题材) %d 题, T(同题材) %d 题" % (len(tasks["M"]), len(tasks["T"])))
    done = {(v["cond"], v["item"], v["form"]) for v in doc["votes"]}
    for cond in ("T",):
        for t in tasks[cond]:
            for form in ("HA", "HB"):
                if (cond, t["item"], form) in done:
                    continue
                a, b = (t["human"], t["machine"]) if form == "HA" else (t["machine"], t["human"])
                ans, err = call(USER.format(a=a, b=b), key)
                doc["votes"].append({"cond": cond, "item": t["item"], "form": form, "answer": ans, "err": err,
                                     "picked_human": (ans == "A") if form == "HA" else (ans == "B")})
                if err:
                    doc["failed"].append({"cond": cond, "item": t["item"], "err": err})
                OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                time.sleep(0.5)
        print("  [%s] 完成，票 %d" % (cond, len(doc["votes"])))

    stat = {}
    print("\n%-12s %5s %8s %8s" % ("条件", "n题", "准确率", "SE"))
    for cond, name in (("T", "T 同题材"),):
        items = {}
        for v in doc["votes"]:
            if v["cond"] == cond and v["answer"]:
                items.setdefault(v["item"], []).append(1.0 if v["picked_human"] else 0.0)
        acc = [np.mean(x) for x in items.values()]
        if acc:
            stat[cond] = {"n": len(acc), "acc": float(np.mean(acc)),
                          "se": float(np.std(acc, ddof=1) / np.sqrt(len(acc))) if len(acc) > 1 else float("nan")}
            print("%-12s %5d %8.3f %8.3f" % (name, len(acc), stat[cond]["acc"], stat[cond]["se"]))
    if "M" in stat and "T" in stat:
        diff = stat["T"]["acc"] - stat["M"]["acc"]
        se = float(np.hypot(stat["T"]["se"], stat["M"]["se"]))
        stat["diff"] = {"d": diff, "se": se, "ci": [diff - 1.96 * se, diff + 1.96 * se]}
        print("Δ(T−M) = %+.3f  95%%CI [%+.3f, %+.3f]" % (diff, diff - 1.96 * se, diff + 1.96 * se))
        c0 = stat["M"]["acc"] >= 0.80
        c1 = stat["T"]["acc"] <= 0.65
        c2 = stat["T"]["acc"] >= 0.80
        c3 = 0.65 < stat["T"]["acc"] < 0.80
        print("\n判据(plans/279 §三)：C0 复现=%s(M %.3f) | C1 题材是全部=%s | C2 题材不是全部=%s | C3 部分=%s(T %.3f)"
              % (c0, stat["M"]["acc"], c1, c2, c3, stat["T"]["acc"]))
        doc["criteria"] = {"C0": bool(c0), "C1": bool(c1), "C2": bool(c2), "C3": bool(c3)}
    doc["stats"] = stat
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
