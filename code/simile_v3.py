# -*- coding: utf-8 -*-
"""明喻检测器 v3：正向过滤版（只认明确的比喻形式），并给出 v1/v2/v3 三档区间。

v1（原 detector）：仿佛/宛如/犹如/好似/像是/似乎/如同/好像 —— 不认单字「像」。
v2（补单字像，黑名单排除）：认出 2.47 倍，但黑名单漏了「想像 109 / 摄像 30 / 映像 23 / 照像」等名词。
v3（本文件，白名单）：只有「像」后面跟着比喻性成分、或前面是 好/就/很/正/更/也/都/又/得
    才算；再加上六个强标记。这样「图像 / 影像 / 想像 / 摄像 / 映像 / 雕像」天然不计。

为什么非要做这第三版：v2 的结果已经把一条旧结论推翻了（见报告），
所以必须确认推翻它的不是另一个计数错误。三档都算，取区间报，不挑对我有利的那档。
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, per1k               # noqa: E402

RES = ROOT / "results"
OUT = RES / "simile_v3.json"
LO, HI = 700, 1300

STRONG = r"仿佛|宛如|犹如|好似|如同|似乎|似的"
FOLLOW = "一是在你他她它那这个被有大看得样往朝从向们把给到"
PRE = "好就得很正更也都又得像"

PAT_V3 = re.compile(
    rf"{STRONG}"
    rf"|(?<=[{PRE}])像"
    rf"|像(?=[{FOLLOW}])"
)
PAT_V2 = re.compile(r"(?<![图影录镜偶肖画雕人塑佛遗绣])像"
                    r"|仿佛|宛如|犹如|好似|如同|似乎|似的")
SIM_V1 = ["仿佛", "宛如", "犹如", "好似", "像是", "似乎", "如同", "好像"]


def windows(text):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def rates(t):
    c = n_chars(t)
    return (per1k(sum(t.count(w) for w in SIM_V1), c),
            per1k(len(PAT_V2.findall(t)), c),
            per1k(len(PAT_V3.findall(t)), c))


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    wins = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        wins.extend(windows(body))
    r = [rates(w) for w in wins]
    a1 = sum(x[0] for x in r) / len(r)
    a2 = sum(x[1] for x in r) / len(r)
    a3 = sum(x[2] for x in r) / len(r)
    print(f"作者参照池 n={len(wins)} 窗口")
    print(f"  v1 {a1:.3f}   v2 {a2:.3f}   v3 {a3:.3f} /千字")
    print(f"  v3 中位 {st.median([x[2] for x in r]):.3f}，含明喻窗口 {sum(1 for x in r if x[2] > 0)/len(r):.1%}")
    print(f"  v2/v3 比 {a2/a3:.2f}  ← 越接近 1 说明 v2 的黑名单越干净")

    arms = ["samples_bon", "samples_anchor", "samples_r2", "samples_r3", "samples_r5",
            "samples_reg1", "samples_reg2", "samples_reg3", "samples_reg4"]
    print(f"\n{'臂':<16}{'n':>3}{'v1':>8}{'v2':>8}{'v3':>8}{'v3中位':>9}{'v3/v1':>7}")
    table = {}
    for arm in arms:
        d = RES / arm
        if not d.is_dir():
            continue
        rows = []
        for p in sorted(d.glob("*.md")):
            if p.name.startswith("_"):
                continue
            t = p.read_text(encoding="utf-8", errors="replace")
            if n_chars(t) < 200:
                continue
            rows.append(rates(t))
        if not rows:
            continue
        m = [sum(x[i] for x in rows) / len(rows) for i in range(3)]
        table[arm] = {"n": len(rows), "v1": round(m[0], 3), "v2": round(m[1], 3),
                      "v3": round(m[2], 3),
                      "v3_median": round(st.median([x[2] for x in rows]), 3)}
        print(f"{arm:<16}{len(rows):>3}{m[0]:>8.3f}{m[1]:>8.3f}{m[2]:>8.3f}"
              f"{table[arm]['v3_median']:>9.3f}{m[2]/max(m[0],1e-9):>7.1f}x")

    print(f"\n作者 v3 = {a3:.3f}。上表中 v3 高于作者的臂：")
    for k, v in table.items():
        flag = "高" if v["v3"] > a3 else "低"
        print(f"  {k:<16}{v['v3']:>7.3f}  {flag} {(v['v3']/a3-1)*100:+.0f}%")

    OUT.write_text(json.dumps({"author": {"n": len(wins), "v1": round(a1, 3),
                                          "v2": round(a2, 3), "v3": round(a3, 3),
                                          "v3_median": round(st.median([x[2] for x in r]), 3)},
                               "arms": table,
                               "note": "v3 为正向过滤，最保守；v1 为原始 detector。"
                                       "三档并列报告，避免挑有利值。"},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
