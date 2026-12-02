# -*- coding: utf-8 -*-
"""R30–R34：在"位置偏置已量化 + 功效已放大"的新前提下重测臂间刻度。

R30 c vs t 高功效（同生成器、不同提示词）：6 样本 × 8 窗口 = 48 对，分侧统计
R31 问句构造扫描：c/t 6 题 × 4 问法 × 2 序 = 48（双向抵消位置偏置）
R32 评分量表（无位置效应）：real/c/t/d/q × 6 题 = 30
R33 句级 AI 判定率：c/t 4 题 × 2 臂 × 8 句 = 64
R34 第二判者 qwen-flash：d/q 12 窗口 + c/t 12 窗口，各双向 = 48

读数写 results/program_r51.json（断点续跑），控制台只打小结。
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from pair_r27b import API  # noqa: E402

STORE = ROOT / "results" / "program_r51.json"
S27 = ROOT / "results" / "samples_r27"
S28 = ROOT / "results" / "samples_r28"
EX27 = ROOT / "results" / "excerpts_r27b"
JUDGE = "deepseek-flash"
KEY = next(l.strip() for l in Path(
    r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
Q_AB = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def ask(prompt: str, model: str = JUDGE, cap: int = 64, effort: str | None = "none") -> str:
    payload = {"model": model, "temperature": 0, "max_tokens": cap,
               "messages": [{"role": "user", "content": prompt}]}
    if effort:
        payload["reasoning_effort"] = effort
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    for att in range(7):
        try:
            req = urllib.request.Request(API, data=body,
                                         headers={"Authorization": f"Bearer {KEY}",
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                                 # noqa: BLE001
            time.sleep(65.0 if "429" in str(e) else 4.0 * (att + 1))
    return ""


def load() -> dict:
    if STORE.exists():
        d = json.loads(STORE.read_text(encoding="utf-8"))
        if d.get("tag") == "r51":
            return d
    return {"tag": "r51", "data": {}}


def put(doc, rnd, k, v):
    doc["data"].setdefault(rnd, {})[k] = v
    STORE.write_text(json.dumps(doc, ensure_ascii=False, indent=0), encoding="utf-8")


def get(doc, rnd, k):
    return doc["data"].get(rnd, {}).get(k)


def cjk(t):
    return len(G.CJK.findall(t))


def windows(text, n, win=480):
    t = re.sub(r"\s+", "", text)
    idx = list(G.CJK.finditer(t))
    if len(idx) < win:
        return []
    step = max(1, (len(idx) - win) // n)
    return [t[idx[i * step].start(): idx[i * step + win - 1].end()] for i in range(n)]


def sents(text, k):
    return [s.strip() for s in G.SENT.split(re.sub(r"\s+", "", text))
            if s.strip() and cjk(s) >= 6][:k]


def letter(ans):
    for ch in ans:
        if ch.upper() in ("A", "B"):
            return ch.upper()
    return None


def num(ans):
    m = re.search(r"\d{1,3}", ans)
    return float(m.group()) if m else None


def side_stats(doc, rnd, key_left):
    """key_left 为 True 表示左臂在 A 位。返回 (左在A,左胜,nA)(左在B,左胜,nB)"""
    a_w = a_n = b_w = b_n = 0
    for k, v in doc["data"].get(rnd, {}).items():
        if k == "summary" or not isinstance(v, dict):
            continue
        p = v.get("pick")
        if p not in ("A", "B"):
            continue
        if v.get("left_is_A"):
            a_n += 1
            a_w += (p == "A")
        else:
            b_n += 1
            b_w += (p == "B")
    return (a_w, a_n, b_w, b_n)


# ---------------------------------------------------------------- R30
def r30(doc):
    rng = random.Random(51)
    pairs = []
    for i in range(1, 7):
        cp, tp = S27 / f"s{i}c.md", S27 / f"s{i}t.md"
        if not (cp.exists() and tp.exists()):
            continue
        wc, wt = windows(cp.read_text(encoding="utf-8"), 8), windows(tp.read_text(encoding="utf-8"), 8)
        for j in range(min(len(wc), len(wt))):
            pairs.append((f"s{i}|w{j}", wc[j], wt[j]))
    for k, c, t in pairs:
        if get(doc, "R30", k) is not None:
            continue
        left_is_A = rng.random() < .5
        a, b = (c, t) if left_is_A else (t, c)
        put(doc, "R30", k, {"pick": letter(ask(f"{Q_AB}\n\n【A】\n{a}\n\n【B】\n{b}")),
                            "left_is_A": left_is_A})
        time.sleep(1.2)
    a_w, a_n, b_w, b_n = side_stats(doc, "R30", True)
    print(f"\n=== R30 c vs t，48 窗口（c 为左臂）===")
    if a_n:
        print(f"  c 在 A 位：c 胜 {a_w}/{a_n} = {a_w/a_n:.1%}")
    if b_n:
        print(f"  c 在 B 位：c 胜 {b_w}/{b_n} = {b_w/b_n:.1%}")
    if a_n and b_n:
        print(f"  位置校正后 c 胜率 ≈ {((a_w/a_n)+(b_w/b_n))/2:.1%}（50% = 无分辨力）")


# ---------------------------------------------------------------- R31
FRAMES = {
    "F1": "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。",
    "F2": "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。",
    "F3": "下面两段中文小说片段，哪一段读起来更自然、更像从一部长篇小说里摘出来的？只回答 A 或 B。",
    "F4": "下面两段中文小说片段，哪一段更可能通过文学编辑的初审？只回答 A 或 B。",
}


def r31(doc):
    for i in range(1, 7):
        cp, tp = S27 / f"s{i}c.md", S27 / f"s{i}t.md"
        if not (cp.exists() and tp.exists()):
            continue
        c, t = cp.read_text(encoding="utf-8"), tp.read_text(encoding="utf-8")
        wc, wt = windows(c, 1), windows(t, 1)
        if not (wc and wt):
            continue
        for f, q in FRAMES.items():
            for order in ("AB", "BA"):
                k = f"s{i}|{f}|{order}"
                if get(doc, "R31", k) is not None:
                    continue
                a, b = (wc[0], wt[0]) if order == "AB" else (wt[0], wc[0])
                put(doc, "R31", k, {"pick": letter(ask(f"{q}\n\n【A】\n{a}\n\n【B】\n{b}")),
                                    "c_is_A": order == "AB"})
                time.sleep(1.2)
    print("\n=== R31 问句构造扫描（c vs t，双向，位置校正后）===")
    for f in FRAMES:
        aw = an = bw = bn = 0
        for i in range(1, 7):
            for order in ("AB", "BA"):
                v = get(doc, "R31", f"s{i}|{f}|{order}")
                if not v or v.get("pick") not in ("A", "B"):
                    continue
                c_won = (v["pick"] == "A") if v["c_is_A"] else (v["pick"] == "B")
                if v["c_is_A"]:
                    an += 1; aw += c_won
                else:
                    bn += 1; bw += c_won
        parts = []
        if an:
            parts.append(f"A位 {aw}/{an}")
        if bn:
            parts.append(f"B位 {bw}/{bn}")
        est = ((aw / an) if an else 0) + ((bw / bn) if bn else 0)
        est = est / (bool(an) + bool(bn)) if (an or bn) else 0
        print(f"  {f}: {' '.join(parts)}  校正后 c 胜 ≈ {est:.1%}")


# ---------------------------------------------------------------- R32
RATE_Q = "给下面这段中文小说片段打分（0–100 的整数），衡量它有多像刘慈欣已发表作品的文风。只输出一个整数。"


def rate(text, model=JUDGE, cap=24, effort="none"):
    return num(ask(f"{RATE_Q}\n\n【文本】\n{text}", model, cap, effort))


def r32(doc):
    jobs = []
    for i in range(1, 7):
        jobs.append(("real", i, EX27 / f"r27b_q{i:02d}_0.md"))
        jobs.append(("c", i, S27 / f"s{i}c.md"))
        jobs.append(("t", i, S27 / f"s{i}t.md"))
        jobs.append(("d", i, S28 / f"s{i}d.md"))
        jobs.append(("q", i, S28 / f"s{i}q.md"))
    for arm, i, p in jobs:
        if not p.exists():
            continue
        k = f"{arm}|{i}"
        if get(doc, "R32", k) is None:
            txt = p.read_text(encoding="utf-8")
            w = windows(txt, 1)
            put(doc, "R32", k, rate(w[0] if w else txt))
            time.sleep(1.2)
    print("\n=== R32 评分量表（0–100，480 字窗口）===")
    for arm in ("real", "c", "t", "d", "q"):
        v = [x for k, x in doc["data"].get("R32", {}).items()
             if k.startswith(arm + "|") and isinstance(x, (int, float))]
        if v:
            v.sort()
            print(f"  {arm}: n={len(v)} 中位 {v[len(v)//2]:.0f} 均值 {sum(v)/len(v):.1f}")


# ---------------------------------------------------------------- R33
SENT_Q = "这一句更可能出自人类作家，还是 AI 生成？只回答「人类」或「AI」。"


def r33(doc):
    for i in range(1, 5):
        qid = f"q{i:02d}"
        for arm, idx in (("c", 2), ("t", 3)):
            txt = (EX27 / f"r27b_{qid}_{idx}.md").read_text(encoding="utf-8")
            for j, s in enumerate(sents(txt, 8)):
                k = f"{qid}|{arm}|{j}"
                if get(doc, "R33", k) is not None:
                    continue
                ans = ask(f"{SENT_Q}\n\n【句子】\n{s}")
                put(doc, "R33", k, "AI" if "AI" in ans.upper() else ("人类" if "人类" in ans else "?"))
                time.sleep(1.2)
    print("\n=== R33 句级 AI 判定率 ===")
    for arm in ("c", "t"):
        v = [x for k, x in doc["data"].get("R33", {}).items()
             if k.split("|")[1] == arm and x in ("AI", "人类")]
        if v:
            ai = sum(1 for x in v if x == "AI")
            print(f"  {arm}: AI {ai}/{len(v)} = {ai/len(v):.1%}")


# ---------------------------------------------------------------- R34
def r34(doc):
    pairs = []
    for i in range(1, 4):
        wd = windows((S28 / f"s{i}d.md").read_text(encoding="utf-8"), 4)
        wq = windows((S28 / f"s{i}q.md").read_text(encoding="utf-8"), 4)
        for j in range(min(len(wd), len(wq))):
            pairs.append((f"dq|s{i}w{j}", wd[j], wq[j]))
    for i in range(1, 4):
        wc = windows((S27 / f"s{i}c.md").read_text(encoding="utf-8"), 4)
        wt = windows((S27 / f"s{i}t.md").read_text(encoding="utf-8"), 4)
        for j in range(min(len(wc), len(wt))):
            pairs.append((f"ct|s{i}w{j}", wc[j], wt[j]))
    for k, a, b in pairs:
        for order in ("AB", "BA"):
            kk = f"{k}|{order}"
            if get(doc, "R34", kk) is not None:
                continue
            x, y = (a, b) if order == "AB" else (b, a)
            put(doc, "R34", kk, {"pick": letter(ask(f"{Q_AB}\n\n【A】\n{x}\n\n【B】\n{y}", model="qwen-flash", cap=1200, effort=None)),
                                 "left_is_A": order == "AB"})
            time.sleep(1.5)
    print("\n=== R34 第二判者（qwen-flash），双向位置校正 ===")
    for tag, name in (("dq", "d vs q"), ("ct", "c vs t")):
        aw = an = bw = bn = 0
        for k, v in doc["data"].get("R34", {}).items():
            if k == "summary" or not k.startswith(tag + "|") or not isinstance(v, dict):
                continue
            if v.get("pick") not in ("A", "B"):
                continue
            left_won = (v["pick"] == "A") if v["left_is_A"] else (v["pick"] == "B")
            if v["left_is_A"]:
                an += 1; aw += left_won
            else:
                bn += 1; bw += left_won
        est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
        print(f"  {name}: A位 {aw}/{an}  B位 {bw}/{bn}  校正后左臂胜 ≈ {est:.1%}")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R30", "R31", "R32", "R33", "R34"]
    doc = load()
    for r in rounds:
        fn = {"R30": r30, "R31": r31, "R32": r32, "R33": r33, "R34": r34}.get(r)
        if not fn:
            continue
        try:
            fn(doc)
        except Exception as e:                                 # noqa: BLE001
            print(f"!! {r} 出错：{type(e).__name__} {e}")
