# -*- coding: utf-8 -*-
"""B 线 P1（`plans/439`）：**换判官** —— 让活动路由上的大模型直接判"人类 / AI"。

人类侧：`h_band_lead.PEERS` 的窗口（与 `plans/369` 同取法）。
机器侧：`s1` 场景 E 配方的稿，按文件序每 k 篇取 1。
判官题面逐字固定（见 Q）。结果存 `results/qa_judge_p1.json`。

用法：python -X utf8 code/qa_judge_p1.py [--n 120] [--resume]
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import program_r53 as P            # noqa: E402
import qa_gen_activity as A        # noqa: E402
import h_band_lead as HB           # noqa: E402
import band_twoside as BS          # noqa: E402

SEED = 20261205
E_FILL = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
Q = ("下面是一段中文小说片段。它要么是人类作家写的，要么是 AI 写的。"
     "只回答两个字：人类 或 AI。\n\n%s")
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
SENT_END = "。！？…"
OUT = ROOT / "results" / "qa_judge_p1.json"


def windows(t: str):
    L = len(t)
    out = []
    for f in FRACS:
        i = int(L * f)
        seg = t[i:i + int(WIN * 1.35)]
        cut, acc = -1, 0
        for j, ch in enumerate(seg):
            if ch in SENT_END:
                cut = j
            if len([c for c in seg[:j] if "\u4e00" <= c <= "\u9fff"]) >= WIN:
                break
        if cut < 0:
            continue
        seg = seg[:cut + 1]
        if len([c for c in seg if "\u4e00" <= c <= "\u9fff"]) >= 400:
            out.append(seg)
    return out


def human_docs(n: int):
    docs = []
    for nm, (mode, d) in HB.PEERS.items():
        works = HB.load_files(d) if mode == "files" else HB.load_sections(d)
        for stem, t in works[:10]:
            for w in windows(t):
                docs.append((nm, w))
    return docs[:n]


def machine_docs(n: int):
    base = ROOT / "results" / "pool_n19"
    files = []
    for d in sorted(base.glob("a_*")):
        if not d.is_dir():
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        if not mp:
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if [x for x in (meta.get("fill") or "").split(",") if x.strip()] != E_FILL.split(","):
            continue
        files += [f for f in sorted(d.glob("s1c*.md"))
                  if ".skel" not in f.name and ".meta" not in f.name]
    k = max(1, len(files) // n)
    picked = files[::k][:n]
    return [(f.parent.name, f.read_text(encoding="utf-8-sig")) for f in picked]


def ask(text: str) -> str:
    body = {"model": "deepseek-flash", "temperature": 0, "max_tokens": 8,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": Q % text}]}
    last = ""
    for k in range(5):
        try:
            d = P.chat(body, timeout=300)
            return ((d["choices"][0]["message"]["content"] or "").strip() or "?")[:12]
        except Exception as e:               # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            wait = 70 if "429" in str(e) else 2 * (k + 1)
            print("   !! %s ⇒ 退避 %ds" % (last, wait))
            time.sleep(wait)
    raise SystemExit("!! 判官连续失败：%s" % last)


def auc(xs, ys):
    t = 0.0
    for x in xs:
        for y in ys:
            t += 1.0 if x > y else (0.5 if x == y else 0.0)
    return t / (len(xs) * len(ys))


def boot(xs, ys, reps=2000):
    rng = random.Random(SEED)
    v = sorted(auc([rng.choice(xs) for _ in xs], [rng.choice(ys) for _ in ys]) for _ in range(reps))
    return v[int(0.025 * len(v))], v[int(0.975 * len(v))]


def main() -> int:
    n = 120
    if "--n" in sys.argv:
        n = int(sys.argv[sys.argv.index("--n") + 1])

    A._lock_activity()                       # noqa: SLF001
    print("路由：%s" % P.route())

    H = human_docs(n)
    G = machine_docs(n)
    print("人类 %d 段（%d 位作者）、机器 %d 篇" % (len(H), len({a for a, _ in H}), len(G)))

    done = {}
    if "--resume" in sys.argv and OUT.exists():
        for r in json.loads(OUT.read_text(encoding="utf-8"))["rows"]:
            done[(r["side"], r["src"], r["idx"])] = r["ans"]

    rows = []
    for side, docs in (("human", H), ("machine", G)):
        for i, (src, t) in enumerate(docs):
            key = (side, src, i)
            if key in done:
                ans = done[key]
            else:
                ans = ask(t)
                print("  [%s %3d/%3d] %s ⇒ %s" % (side, i + 1, len(docs), src, ans))
            rows.append({"side": side, "src": src, "idx": i, "ans": ans})
            OUT.write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")

    def is_human(a: str) -> float:
        if "人类" in a or a.upper().startswith("HUMAN"):
            return 1.0
        if "AI" in a.upper() or "机器" in a or "人工" in a:
            return 0.0
        return 0.5

    xs = [is_human(r["ans"]) for r in rows if r["side"] == "human"]
    ys = [is_human(r["ans"]) for r in rows if r["side"] == "machine"]
    a = auc(xs, ys)
    lo, hi = boot(xs, ys)
    acc = (sum(xs) + sum(1 - y for y in ys)) / (len(xs) + len(ys))
    p_m_as_h = sum(ys) / len(ys)
    p_h_as_a = 1 - sum(xs) / len(xs)
    print("\n人类被判'人类' %.1f%%（%d/%d）；机器被判'人类' %.1f%%（%d/%d）"
          % (100 * sum(xs) / len(xs), int(sum(xs)), len(xs),
             100 * p_m_as_h, int(sum(ys)), len(ys)))
    print("AUC = %.3f  95%%CI [%.3f, %.3f]  一致率 = %.1f%%" % (a, lo, hi, 100 * acc))
    print("J1（CI 下界 > 0.5）：%s" % ("成立" if lo > 0.5 else "**未能证明**"))
    print("J2（AUC ≥ 0.85）：%s（对照：九轴 O3c 0.69–0.76）" % ("成立" if a >= 0.85 else "**未成立**"))
    diff = 100 * (p_m_as_h - p_h_as_a)
    print("J3（两类错误差 ≥ 20pp）：%+.1fpp ⇒ %s" % (diff, "成立" if abs(diff) >= 20 else "**未成立**"))

    (ROOT / "results" / "qa_judge_p1.json").write_text(
        json.dumps({"rows": rows, "auc": a, "ci": [lo, hi], "acc": acc,
                    "p_machine_as_human": p_m_as_h, "p_human_as_ai": p_h_as_a},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_judge_p1.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
