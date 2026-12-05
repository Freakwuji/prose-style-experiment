"""P26：同题材配对下的判官对照（`plans/278`）。

人类侧只取"现代科技场景"块（tech>=3, old==0），王晋康同样筛选。
max_tokens=1024（避免推理饥饿）。key 纪律同 `plans/249`。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_judge_hv import BASE, cjk, cred, human_chunks, is_fiction, machine_texts  # noqa: E402

OUT = ROOT / "results" / "qq_judge_topic.json"
API = BASE + "/chat/completions"
MODEL = "qwen-flash"
N_ITEM = 20
ARM = "b_p8_n2_high_rep"
MAXTOK = 1024

TECH = ["屏幕", "终端", "计算机", "电脑", "程序", "数据", "机房", "实验室", "仪器", "设备",
        "系统", "网络", "算法", "卫星", "飞船", "实验", "电极", "芯片", "键盘", "显示器"]
OLD = ["老爷", "丫鬟", "轿子", "衙门", "民国", "光绪", "宣统", "铜钱", "银元", "袍子",
       "妾", "府上", "请安", "洋车", "戏园"]
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "答：", "记者")

SYSTEM = "你是一位中文文学编辑，正在做盲测。只回答一个字母（A 或 B），不要解释。"
USER = ("下面两段中文短篇片段，其中一段出自作家何夕，另一段不是。\n"
        "哪一段更像何夕写的？只回答 A 或 B。\n\n【A】\n{a}\n\n【B】\n{b}")


def topic(t: str) -> bool:
    if not is_fiction(t) or any(b in t[:300] for b in BAD):
        return False
    return sum(t.count(k) for k in TECH) >= 3 and sum(t.count(k) for k in OLD) == 0 and cjk(t) >= 400


def call(user: str, key: str, retries: int = 4) -> tuple[str, str]:
    import re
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


def main() -> int:
    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 2
    doc = {"meta": {"protocol": "同题材配对，题面不指位次，max_tokens=1024", "base": BASE, "model": MODEL},
           "votes": [], "failed": []}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(old.get("votes"), list):
                doc = old
        except Exception:                              # noqa: BLE001
            pass

    hum = [x for x in human_chunks(800) if topic(x)][:N_ITEM]
    import qq_arrangement_axes as Q
    wjk_pool = Q.chroma(sorted((ROOT / "作品" / "王晋康").glob("*.txt")), want=N_ITEM * 10)
    wjk = [x for x in wjk_pool if topic(x)]
    print("同题材：何夕 %d 块、王晋康 %d 块" % (len(hum), len(wjk)))
    if len(hum) < N_ITEM or len(wjk) < 5:
        print("!! 同题材样本不足，先不跑")
        return 3
    mach = machine_texts(ARM, N_ITEM + 10)
    used, tasks = set(), []
    for i, h in enumerate(hum):
        cand = [(abs(cjk(m) - cjk(h)), j) for j, m in enumerate(mach) if j not in used]
        if not cand:
            break
        _, j = min(cand)
        used.add(j)
        _, k = min((abs(cjk(w) - cjk(h)), k) for k, w in enumerate(wjk))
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
                ans, err = call(USER.format(a=a, b=b), key)
                doc["votes"].append({"task": task, "item": t["item"], "form": form, "answer": ans,
                                     "err": err, "picked_A": (ans == "A") if form == "AB" else (ans == "B")})
                if err:
                    doc["failed"].append({"task": task, "item": t["item"], "err": err})
                OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                time.sleep(0.5)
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
        stat["diff"] = {"d": diff, "se": se, "ci": [diff - 1.96 * se, diff + 1.96 * se]}
        print("差值 = %+.3f  95%%CI [%+.3f, %+.3f]" % (diff, diff - 1.96 * se, diff + 1.96 * se))
        c0 = stat["T_hm"]["acc"] >= 0.80
        c1 = stat["T_hm"]["acc"] <= 0.65
        c2 = stat["T_hh"]["acc"] >= 0.80
        c3 = stat["T_hh"]["acc"] <= 0.65 and diff >= 0.15
        print("\n判据(plans/278 §三)：C0 复现=%s(T_hm %.3f) | C1 题材捷径=%s | C2 人类也可分=%s(T_hh %.3f) | C3 机器超常=%s"
              % (c0, stat["T_hm"]["acc"], c1, c2, stat["T_hh"]["acc"], c3))
        doc["criteria"] = {"C0": bool(c0), "C1": bool(c1), "C2": bool(c2), "C3": bool(c3)}
    doc["stats"] = stat
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
