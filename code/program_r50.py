# -*- coding: utf-8 -*-
"""R28–R34：逼出"臂间刻度"的七种手段（一个驱动，断点续跑）。

R28 位置偏置      ：c/t 12 对 × 两种呈现顺序 = 24 次
R29 功效扩展(2AFC) ：d/q 6 题 × 8 窗口 = 48 次（48 个独立刺激）
R30 问句构造扫描  ：c/t 12 对 × 4 种问法 = 48 次
R31 评分量表      ：c/t 12 题 × 2 臂 = 24 次（0–100 分，Wilcoxon）
R32 量表扩到其余臂：d/q 各 6 + r44 11 = 23 次
R33 句级投票      ：c/t 4 题 × 2 臂 × 8 句 = 64 次
R34 第二判者交叉  ：qwen-flash 对 c/t 打分 = 24 次

所有读数写 results/program_r50.json（按 key 断点续跑）。控制台只打每轮小结。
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

STORE = ROOT / "results" / "program_r50.json"
EX27 = ROOT / "results" / "excerpts_r27b"
S28 = ROOT / "results" / "samples_r28"
EX44 = ROOT / "results" / "excerpts_r44"
JUDGE = "deepseek-flash"
WIN = 480


# ---------------------------------------------------------------- API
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
            wait = 65.0 if "429" in str(e) else 4.0 * (att + 1)
            time.sleep(wait)
    return ""


def load() -> dict:
    if STORE.exists():
        d = json.loads(STORE.read_text(encoding="utf-8"))
        if d.get("tag") == "r50":
            return d
    return {"tag": "r50", "data": {}}


def put(doc: dict, rnd: str, k: str, v) -> None:
    doc["data"].setdefault(rnd, {})[k] = v
    STORE.write_text(json.dumps(doc, ensure_ascii=False, indent=0), encoding="utf-8")


def cached(doc: dict, rnd: str, k: str):
    return doc["data"].get(rnd, {}).get(k)


# ---------------------------------------------------------------- 工具
def cjk(t: str) -> int:
    return len(G.CJK.findall(t))


def windows(text: str, n: int, win: int = WIN) -> list[str]:
    t = re.sub(r"\s+", "", text)
    idx = list(G.CJK.finditer(t))
    if len(idx) < win:
        return []
    step = max(1, (len(idx) - win) // n)
    return [t[idx[i * step].start(): idx[i * step + win - 1].end()] for i in range(n)]


def sents(text: str, k: int) -> list[str]:
    ss = [s.strip() for s in G.SENT.split(re.sub(r"\s+", "", text)) if s.strip() and cjk(s) >= 6]
    return ss[:k]


def letters(ans: str, opts=("A", "B")) -> str | None:
    for ch in ans:
        if ch.upper() in opts:
            return ch.upper()
    return None


def number(ans: str) -> float | None:
    m = re.search(r"\d{1,3}", ans)
    return float(m.group()) if m else None


def pair2afc(pa: str, pb: str, q: str) -> str | None:
    ans = ask(f"{q}\n\n【A】\n{pa}\n\n【B】\n{pb}")
    return letters(ans)


# ---------------------------------------------------------------- R28
def r28(doc: dict) -> None:
    q = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
    for i in range(1, 13):
        qid = f"q{i:02d}"
        c = (EX27 / f"r27b_{qid}_2.md").read_text(encoding="utf-8")
        t = (EX27 / f"r27b_{qid}_3.md").read_text(encoding="utf-8")
        for order, (a, b) in (("AB", (c, t)), ("BA", (t, c))):
            k = f"{qid}|{order}"
            if cached(doc, "R28", k) is None:
                put(doc, "R28", k, pair2afc(a, b, q))
                time.sleep(1.2)
            # 记录时统一成"选 c 了吗"
    res = {"c_win_AB": 0, "n_AB": 0, "c_win_BA": 0, "n_BA": 0, "a_choice": 0, "n": 0}
    for i in range(1, 13):
        qid = f"q{i:02d}"
        a1, a2 = cached(doc, "R28", f"{qid}|AB"), cached(doc, "R28", f"{qid}|BA")
        if a1 in ("A", "B"):
            res["n_AB"] += 1
            res["c_win_AB"] += 1 if a1 == "A" else 0
            res["a_choice"] += 1 if a1 == "A" else 0
        if a2 in ("A", "B"):
            res["n_BA"] += 1
            res["c_win_BA"] += 1 if a2 == "B" else 0
            res["a_choice"] += 1 if a2 == "A" else 0
        res["n"] = res["n_AB"] + res["n_BA"]
    print("\n=== R28 位置偏置 ===")
    if res["n_AB"]:
        print(f"  顺序 AB（A=c）：c 被选 {res['c_win_AB']}/{res['n_AB']}")
    if res["n_BA"]:
        print(f"  顺序 BA（B=c）：c 被选 {res['c_win_BA']}/{res['n_BA']}")
    if res["n"]:
        print(f"  选 A 的总比例 {res['a_choice']}/{res['n']} = {res['a_choice']/res['n']:.1%}"
              f"（50% 表示无位置偏置）")
    put(doc, "R28", "summary", res)


# ---------------------------------------------------------------- R29
def r29(doc: dict) -> None:
    q = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
    rng = random.Random(20261202)
    for i in range(1, 7):
        d = (S28 / f"s{i}d.md").read_text(encoding="utf-8")
        w = (S28 / f"s{i}q.md").read_text(encoding="utf-8")
        wd, wq = windows(d, 8), windows(w, 8)
        for j in range(min(len(wd), len(wq))):
            k = f"s{i}|w{j}"
            if cached(doc, "R29", k) is None:
                if rng.random() < .5:
                    put(doc, "R29", k, {"pick": pair2afc(wd[j], wq[j], q), "d_is_A": True})
                else:
                    put(doc, "R29", k, {"pick": pair2afc(wq[j], wd[j], q), "d_is_A": False})
                time.sleep(1.2)
    res = {"d_win": 0, "n": 0}
    for i in range(1, 7):
        for j in range(8):
            v = cached(doc, "R29", f"s{i}|w{j}")
            if not v or v.get("pick") not in ("A", "B"):
                continue
            res["n"] += 1
            res["d_win"] += 1 if v["pick"] == ("A" if v["d_is_A"] else "B") else 0
    print("\n=== R29 2AFC 功效扩展（d vs q，48 个独立窗口）===")
    if res["n"]:
        p = res["d_win"] / res["n"]
        print(f"  d 被选 {res['d_win']}/{res['n']} = {p:.1%}（50% = 无分辨力）")
    put(doc, "R29", "summary", res)


# ---------------------------------------------------------------- R30
FRAMES = {
    "F1": "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。",
    "F2": "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。",
    "F3": "下面两段中文小说片段，哪一段读起来更自然、更像从一部长篇小说里摘出来的？只回答 A 或 B。",
    "F4": "下面两段中文小说片段，哪一段更可能通过文学编辑的初审？只回答 A 或 B。",
}


def r30(doc: dict) -> None:
    for i in range(1, 13):
        qid = f"q{i:02d}"
        c = (EX27 / f"r27b_{qid}_2.md").read_text(encoding="utf-8")
        t = (EX27 / f"r27b_{qid}_3.md").read_text(encoding="utf-8")
        for f, q in FRAMES.items():
            k = f"{qid}|{f}"
            if cached(doc, "R30", k) is None:
                put(doc, "R30", k, pair2afc(c, t, q))
                time.sleep(1.2)
    print("\n=== R30 问句构造扫描（c 恒在 A 位；>50% 表示 c 更胜）===")
    res = {}
    for f in FRAMES:
        vals = [cached(doc, "R30", f"q{i:02d}|{f}") for i in range(1, 13)]
        vals = [v for v in vals if v in ("A", "B")]
        if vals:
            k = sum(1 for v in vals if v == "A")
            res[f] = [k, len(vals)]
            print(f"  {f}: c 被选 {k}/{len(vals)} = {k/len(vals):.1%}")
    put(doc, "R30", "summary", res)


# ---------------------------------------------------------------- R31/R32
RATE_Q = "给下面这段中文小说片段打分（0–100 的整数），衡量它有多像刘慈欣已发表作品的文风。只输出一个整数。"


def rate(text: str, model: str = JUDGE, cap: int = 24, effort: str | None = "none") -> float | None:
    return number(ask(f"{RATE_Q}\n\n【文本】\n{text}", model, cap, effort))


def r31(doc: dict) -> None:
    for i in range(1, 13):
        qid = f"q{i:02d}"
        for arm, idx in (("c", 2), ("t", 3)):
            k = f"{qid}|{arm}"
            if cached(doc, "R31", k) is None:
                txt = (EX27 / f"r27b_{qid}_{idx}.md").read_text(encoding="utf-8")
                put(doc, "R31", k, rate(txt))
                time.sleep(1.2)
    print("\n=== R31 评分量表（0–100）c vs t ===")
    for arm in ("c", "t"):
        v = [cached(doc, "R31", f"q{i:02d}|{arm}") for i in range(1, 13)]
        v = [x for x in v if x is not None]
        if v:
            v.sort()
            print(f"  {arm}: n={len(v)} 中位 {v[len(v)//2]:.0f} 均值 {sum(v)/len(v):.1f}")
    from scipy.stats import wilcoxon
    a = [(cached(doc, "R31", f"q{i:02d}|c"), cached(doc, "R31", f"q{i:02d}|t")) for i in range(1, 13)]
    a = [(x, y) for x, y in a if x is not None and y is not None]
    if len(a) >= 5:
        diff = [x - y for x, y in a]
        if any(d != 0 for d in diff):
            print(f"  配对 Wilcoxon（c−t）：W={wilcoxon([x for x, _ in a], [y for _, y in a]).statistic:.1f}"
                  f" p={wilcoxon([x for x, _ in a], [y for _, y in a]).pvalue:.4f}  n={len(a)}")


def r32(doc: dict) -> None:
    jobs = [("d", S28 / f"s{i}d.md", i) for i in range(1, 7)] + \
           [("q", S28 / f"s{i}q.md", i) for i in range(1, 7)]
    jobs += [("r44", p, i) for i, p in enumerate(sorted(EX44.glob("r44_*.md")), 1)]
    for arm, p, i in jobs:
        k = f"{arm}|{i}"
        if cached(doc, "R32", k) is None:
            put(doc, "R32", k, rate(p.read_text(encoding="utf-8")))
            time.sleep(1.2)
    print("\n=== R32 量表扩到其余臂 ===")
    for arm in ("d", "q", "r44"):
        v = [x for k, x in doc["data"].get("R32", {}).items()
             if k.startswith(arm + "|") and isinstance(x, (int, float))]
        if v:
            v.sort()
            print(f"  {arm}: n={len(v)} 中位 {v[len(v)//2]:.0f} 均值 {sum(v)/len(v):.1f}")


# ---------------------------------------------------------------- R33
SENT_Q = "这一句更可能出自人类作家，还是 AI 生成？只回答「人类」或「AI」。"


def r33(doc: dict) -> None:
    for i in (1, 2, 3, 4):
        qid = f"q{i:02d}"
        for arm, idx in (("c", 2), ("t", 3)):
            txt = (EX27 / f"r27b_{qid}_{idx}.md").read_text(encoding="utf-8")
            for j, s in enumerate(sents(txt, 8)):
                k = f"{qid}|{arm}|{j}"
                if cached(doc, "R33", k) is None:
                    ans = ask(f"{SENT_Q}\n\n【句子】\n{s}")
                    put(doc, "R33", k, "AI" if "AI" in ans.upper() else ("人类" if "人类" in ans else "?"))
                    time.sleep(1.2)
    print("\n=== R33 句级 AI 判定率（越高越像 AI）===")
    for arm in ("c", "t"):
        vals = [v for k, v in doc["data"].get("R33", {}).items()
                if k.split("|")[1] == arm and v in ("AI", "人类")]
        if vals:
            ai = sum(1 for v in vals if v == "AI")
            print(f"  {arm}: AI {ai}/{len(vals)} = {ai/len(vals):.1%}")


# ---------------------------------------------------------------- R34
def r34(doc: dict) -> None:
    for i in range(1, 13):
        qid = f"q{i:02d}"
        for arm, idx in (("c", 2), ("t", 3)):
            k = f"{qid}|{arm}"
            if cached(doc, "R34", k) is None:
                txt = (EX27 / f"r27b_{qid}_{idx}.md").read_text(encoding="utf-8")
                put(doc, "R34", k, rate(txt, model="qwen-flash", cap=1200, effort=None))
                time.sleep(1.5)
    print("\n=== R34 第二判者（qwen-flash）量表 ===")
    from scipy.stats import spearmanr
    for arm in ("c", "t"):
        a = [cached(doc, "R31", f"q{i:02d}|{arm}") for i in range(1, 13)]
        b = [cached(doc, "R34", f"q{i:02d}|{arm}") for i in range(1, 13)]
        pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
        if len(pairs) >= 5:
            rho = spearmanr([x for x, _ in pairs], [y for _, y in pairs]).statistic
            mb = sorted(y for _, y in pairs)[len(pairs) // 2]
            print(f"  {arm}: qwen 中位 {mb:.0f}；与 deepseek 相关 ρ={rho:.2f} (n={len(pairs)})")


def main() -> int:
    rounds = sys.argv[1:] or ["R28", "R29", "R30", "R31", "R32", "R33", "R34"]
    doc = load()
    for r in rounds:
        fn = {"R28": r28, "R29": r29, "R30": r30, "R31": r31,
              "R32": r32, "R33": r33, "R34": r34}.get(r)
        if fn is None:
            print(f"未知轮次 {r}")
            continue
        try:
            fn(doc)
        except Exception as e:                                 # noqa: BLE001
            print(f"!! {r} 出错：{type(e).__name__} {e}")
    return 0


KEY = ""
if __name__ == "__main__":
    p = Path(r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt")
    KEY = next(l.strip() for l in p.read_text(encoding="utf-8-sig").splitlines()
               if l.strip() and not l.startswith("#"))
    sys.exit(main())
