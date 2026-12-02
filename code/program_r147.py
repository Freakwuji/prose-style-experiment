# -*- coding: utf-8 -*-
"""R147：等长条件下 deepseek-flash vs qwen3.8-flash。

deepseek 臂用同一份 brief + 限长 900–1200 字重新生成 6 篇（旧 r109 base 是 1700 字，与 qwen 的 1000 字不等长）。
配对：6 组 × 双向 × 2 次重复 = 24 次（L，cap=512）；另各 6 次打分。
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r109 as R  # noqa: E402
from program_r145 import gen as bailian_gen  # noqa: F401,E402
from scipy.stats import binomtest  # noqa: E402

OUT = ROOT / "results" / "samples_r147"
MAN = OUT / "manifest.json"
S145 = ROOT / "results" / "samples_r145"
OFFICIAL = ("https://api.deepseek.com/v1", P._cred("DEEPSEEK_API_KEY"))
LEN_HINT = "\n\n【长度】正文 900–1200 字，不要超过 1200 字。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
SCORE_Q = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
           "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
           "只回答数字，不要解释。\n\n")


def cut(t: str, n: int = 1200) -> str:
    t = t.strip()
    if len(t) <= n:
        return t
    k = t.rfind("。", 0, n)
    return t[:k + 1] if k > n // 2 else t[:n]


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    prompt = R.BRIEF + LEN_HINT
    for i in range(1, n_per + 1):
        f = OUT / f"ds_len_{i}.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
            continue
        txt = bailian_gen(OFFICIAL[0], OFFICIAL[1], "deepseek-flash", prompt)
        if txt:
            f.write_text(txt, encoding="utf-8")
            man[f.stem] = {"route": OFFICIAL[0], "model": "deepseek-flash", "chars": len(txt),
                           "brief_sha": hashlib.sha256(prompt.encode()).hexdigest()[:12]}
            MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"  {f.stem} {len(txt)} 字")


def judge(doc, reps=2):
    a = [cut(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("ds_len_*.md"))]
    b = [cut(p.read_text(encoding="utf-8")) for p in sorted(S145.glob("qwen38flash_*.md"))]
    n = min(len(a), len(b))
    win = tot = 0
    sides = {"AB": [0, 0], "BA": [0, 0]}
    for i in range(n):
        for order in ("AB", "BA"):
            x, y = (a[i], b[i]) if order == "AB" else (b[i], a[i])
            for rep in range(reps):
                k = f"dsq|{i}|{order}|{rep}"
                v = P.get(doc, "R147J", k)
                if v is None:
                    v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{x}\n\n【B】\n{y}", cap=512))
                    P.put(doc, "R147J", k, {"pick": v})
                    time.sleep(0.4)
                pick = v["pick"] if isinstance(v, dict) else None
                if pick in ("A", "B"):
                    tot += 1
                    lw = (pick == "A") if order == "AB" else (pick == "B")
                    win += 1 if lw else 0
                    sides[order][0 if lw else 1] += 1
    if tot:
        p = binomtest(win, tot, 0.5).pvalue
        print(f"  deepseek(等长) 胜 qwen3.8-flash：{win}/{tot} = {win/tot:.1%}（p={p:.4f}）"
              f"  AB侧 {sides['AB']} BA侧 {sides['BA']}")
    else:
        print("  无有效读数")


def score_all(doc):
    for tag, folder, pat in (("deepseek等长", OUT, "ds_len_*.md"), ("qwen3.8-flash", S145, "qwen38flash_*.md")):
        ts = [cut(p.read_text(encoding="utf-8")) for p in sorted(folder.glob(pat))]
        sc = []
        for i, t in enumerate(ts):
            k = f"{tag}|{i}"
            v = P.get(doc, "R147S", k)
            if v is None:
                r = P.ask(SCORE_Q + t, cap=512, effort=None)
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None}
                P.put(doc, "R147S", k, v)
                time.sleep(0.4)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                sc.append(s)
        if sc:
            print(f"  {tag}: {st.mean(sc):.1f}（n={len(sc)}，字数均值 {st.mean(len(t) for t in ts):.0f}，档位 {sorted(set(sc))}）")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    doc = P.load()
    if cmd == "gen":
        gen_all()
    elif cmd == "judge":
        judge(doc)
    else:
        score_all(doc)
