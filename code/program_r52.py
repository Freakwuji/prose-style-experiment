# -*- coding: utf-8 -*-
"""R38/R39：c vs t 的 2AFC 复现（按 plans/44 预注册执行）。

- 32 个独立配对（s1..s8 × 4 窗口），每配对双向各一次 ⇒ 64 次/判者
- R38 = deepseek-flash；R39 = qwen-flash
- 统计：位置校正胜率 + 单侧精确二项（H1: t 更胜）

另含 R41：t vs r44（定性臂）与 c vs r44 的对照，同样双向。
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from scipy.stats import binomtest  # noqa: E402
from pair_r27b import API  # noqa: E402

STORE = ROOT / "results" / "program_r52.json"
S27 = ROOT / "results" / "samples_r27"
S44 = ROOT / "results" / "samples_r44"
Q = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
KEY = next(l.strip() for l in Path(
    r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))


def ask(prompt: str, model: str, cap: int = 64, effort: str | None = "none") -> str:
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
        if d.get("tag") == "r52":
            return d
    return {"tag": "r52", "data": {}}


def put(doc, rnd, k, v):
    doc["data"].setdefault(rnd, {})[k] = v
    STORE.write_text(json.dumps(doc, ensure_ascii=False, indent=0), encoding="utf-8")


def get(doc, rnd, k):
    return doc["data"].get(rnd, {}).get(k)


def windows(text: str, n: int, win: int = 480) -> list[str]:
    """等距起点窗口；允许最多 50% 重叠（补记口径）。"""
    t = re.sub(r"\s+", "", text)
    idx = list(G.CJK.finditer(t))
    if len(idx) < win:
        return []
    n = max(1, min(n, len(idx) - win + 1))
    step = max(1, (len(idx) - win) // max(n - 1, 1))
    out = []
    for i in range(n):
        st = min(i * step, len(idx) - win)
        out.append(t[idx[st].start(): idx[st + win - 1].end()])
    return out


def pairs_ct() -> list[tuple[str, str, str]]:
    out = []
    for i in range(1, 9):
        cp, tp = S27 / f"s{i}c.md", S27 / f"s{i}t.md"
        if not (cp.exists() and tp.exists()):
            continue
        wc = windows(cp.read_text(encoding="utf-8"), 4)
        wt = windows(tp.read_text(encoding="utf-8"), 4)
        for j in range(min(len(wc), len(wt))):
            out.append((f"s{i}w{j}", wc[j], wt[j]))
    return out


def letter(ans: str) -> str | None:
    for ch in ans:
        if ch.upper() in ("A", "B"):
            return ch.upper()
    return None


def run_pair_round(doc, rnd: str, pairs, model: str, left_name: str, pace: float = 1.2) -> dict:
    for k, left, right in pairs:
        for order in ("AB", "BA"):
            kk = f"{k}|{order}"
            if get(doc, rnd, kk) is not None:
                continue
            a, b = (left, right) if order == "AB" else (right, left)
            put(doc, rnd, kk, {"pick": letter(ask(f"{Q}\n\n【A】\n{a}\n\n【B】\n{b}", model)),
                               "left_is_A": order == "AB"})
            time.sleep(pace)
    aw = an = bw = bn = 0
    for k, v in doc["data"].get(rnd, {}).items():
        if not isinstance(v, dict) or v.get("pick") not in ("A", "B"):
            continue
        won = (v["pick"] == "A") if v["left_is_A"] else (v["pick"] == "B")
        if v["left_is_A"]:
            an += 1
            aw += won
        else:
            bn += 1
            bw += won
    n = an + bn
    est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
    k_est = int(round(est * n))
    p_one = binomtest(k_est, n, .5, alternative="greater").pvalue if n else 1.0
    res = {"left_name": left_name, "A位": [aw, an], "B位": [bw, bn], "n": n,
           "校正胜率": est, "p_one_sided": p_one}
    put(doc, rnd, "summary", res)
    print(f"\n=== {rnd}（判者 {model}，左臂={left_name}）===")
    print(f"  A位 {aw}/{an}   B位 {bw}/{bn}   校正胜率 {est:.1%}  n={n}  单侧 p={p_one:.4f}")
    return res


def r38(doc):
    run_pair_round(doc, "R38", pairs_ct(), "deepseek-flash", "c")


def r39(doc):
    run_pair_round(doc, "R39", pairs_ct(), "qwen-flash", "c", pace=1.5)


def r41(doc):
    """t vs r44（定性臂）与 c vs r44，各 16 配对 × 双向。"""
    tr44 = sorted(S44.glob("s*r44.md"))
    tr44 = [p for p in tr44 if p.stem != "s4r44"]
    tsamples = [S27 / f"s{i}t.md" for i in range(1, 9) if (S27 / f"s{i}t.md").exists()]
    csamples = [S27 / f"s{i}c.md" for i in range(1, 9) if (S27 / f"s{i}c.md").exists()]
    for tag, base in (("tvr44", tsamples), ("cvr44", csamples)):
        pairs = []
        for i, bp in enumerate(base):
            qp = tr44[i % len(tr44)]
            wb = windows(bp.read_text(encoding="utf-8"), 2)
            wq = windows(qp.read_text(encoding="utf-8"), 2)
            for j in range(min(len(wb), len(wq))):
                pairs.append((f"{tag}|s{i}w{j}", wb[j], wq[j]))
        pairs = pairs[:16]
        run_pair_round(doc, "R41", pairs, "deepseek-flash", f"{tag} 的左臂", pace=1.2)




def r41b(doc):
    """第二判者 qwen-flash 复核 t vs r44（16 配对 × 双向）。"""
    tr44 = [p for p in sorted(S44.glob("s*r44.md")) if p.stem != "s4r44"]
    tsamples = [S27 / f"s{i}t.md" for i in range(1, 9) if (S27 / f"s{i}t.md").exists()]
    pairs = []
    for i, bp in enumerate(tsamples):
        qp = tr44[i % len(tr44)]
        wb = windows(bp.read_text(encoding="utf-8"), 2)
        wq = windows(qp.read_text(encoding="utf-8"), 2)
        for j in range(min(len(wb), len(wq))):
            pairs.append((f"tvr44b|s{i}w{j}", wb[j], wq[j]))
    run_pair_round(doc, "R41B", pairs[:16], "qwen-flash", "t", pace=1.5)


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R38", "R39"]
    doc = load()
    for r in rounds:
        fn = {"R38": r38, "R39": r39, "R41": r41, "R41B": r41b}.get(r)
        if fn:
            fn(doc)
