# -*- coding: utf-8 -*-
"""R145：跨路线模型扫描（同一内容固定 brief + 限长 900–1200 字）。

可用路线（DSH 凭据）：
  官方 DeepSeek  https://api.deepseek.com/v1        deepseek-flash（已有 r109 base 6 篇）
  阿里百炼        https://dashscope.aliyuncs.com/... qwen3.8-flash / ZHIPU/GLM-5.4 / qwen3.8-max
做法：每个候选模型生成 6 篇（限长），再用官方 deepseek-flash 打分（1–100）+ 与 deepseek 臂配对（L，双向）。
用法：python code\\program_r145.py gen | score | judge
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r109 as R  # noqa: E402
from scipy.stats import mannwhitneyu  # noqa: E402

OUT = ROOT / "results" / "samples_r145"
MAN = OUT / "manifest.json"
S109 = ROOT / "results" / "samples_r109"
BAILIAN = ("https://dashscope.aliyuncs.com/compatible-mode/v1", P._cred("DSH_VISION_BAILIAN_API_KEY"))
OFFICIAL = ("https://api.deepseek.com/v1", P._cred("DEEPSEEK_API_KEY"))

CANDS = [
    ("qwen38flash", BAILIAN, "qwen3.8-flash"),
    ("glm54", BAILIAN, "ZHIPU/GLM-5.4"),
]
LEN_HINT = "\n\n【长度】正文 900–1200 字，不要超过 1200 字。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
SCORE_Q = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
           "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
           "只回答数字，不要解释。\n\n")


def gen(base: str, key: str, model: str, prompt: str) -> str:
    payload = {"model": model, "temperature": 1, "max_tokens": 4000,
               "messages": [{"role": "user", "content": prompt}]}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    for att in range(5):
        try:
            req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=body,
                                         headers={"Authorization": f"Bearer {key}",
                                                  "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            txt = (d["choices"][0]["message"]["content"] or "").strip()
            if len(txt) >= 400:
                return txt
        except Exception as e:  # noqa: BLE001
            print(f"    att{att} {type(e).__name__}: {str(e)[:100]}")
        time.sleep(5 * (att + 1))
    return ""


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    prompt = R.BRIEF + LEN_HINT
    for tag, (base, key), model in CANDS:
        for i in range(1, n_per + 1):
            f = OUT / f"{tag}_{i}.md"
            if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
                continue
            txt = gen(base, key, model, prompt)
            if txt:
                f.write_text(txt, encoding="utf-8")
                man[f.stem] = {"route": base, "model": model, "chars": len(txt),
                               "brief_sha": hashlib.sha256(prompt.encode()).hexdigest()[:12],
                               "date": time.strftime("%Y-%m-%d %H:%M")}
                MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  {f.stem} {len(txt)} 字")
            else:
                print(f"  {f.stem} 失败")


def arms():
    out = {"deepseek-flash": [p.read_text(encoding="utf-8") for p in sorted(S109.glob("base_*.md"))]}
    for tag, _, _ in CANDS:
        out[tag] = [p.read_text(encoding="utf-8") for p in sorted(OUT.glob(f"{tag}_*.md"))]
    return out


def cut(t: str, n: int = 1200) -> str:
    t = t.strip()
    if len(t) <= n:
        return t
    k = t.rfind("。", 0, n)
    return t[:k + 1] if k > n // 2 else t[:n]


def score_all(doc):
    print(f"{'臂':<14}{'n':>3}{'字数':>8}{'均分':>7}{'档位':>20}")
    for tag, ts in arms().items():
        if not ts:
            continue
        scores = []
        for i, t in enumerate(ts):
            k = f"{tag}|{i}"
            v = P.get(doc, "R145S", k)
            if v is None:
                r = P.ask(SCORE_Q + cut(t), cap=512, effort=None)
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None}
                P.put(doc, "R145S", k, v)
                time.sleep(0.5)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                scores.append(s)
        if scores:
            print(f"{tag:<14}{len(scores):>3}{st.mean(len(t) for t in ts):>8.0f}"
                  f"{st.mean(scores):>7.1f}{str(sorted(set(scores))):>20}")


def judge(doc):
    a = [cut(p.read_text(encoding="utf-8")) for p in sorted(S109.glob("base_*.md"))]
    for tag, _, _ in CANDS:
        b = [cut(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob(f"{tag}_*.md"))]
        n = min(len(a), len(b))
        if not n:
            print(f"  {tag}: 无样本")
            continue
        win = tot = 0
        for i in range(n):
            for order in ("AB", "BA"):
                x, y = (a[i], b[i]) if order == "AB" else (b[i], a[i])
                k = f"{tag}|{i}|{order}"
                v = P.get(doc, "R145J", k)
                if v is None:
                    v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{x}\n\n【B】\n{y}", cap=512))
                    P.put(doc, "R145J", k, {"pick": v})
                    time.sleep(0.5)
                pick = v["pick"] if isinstance(v, dict) else None
                if pick in ("A", "B"):
                    tot += 1
                    win += (pick == "A") if order == "AB" else (pick == "B")
        print(f"  deepseek-flash 胜 {tag}: {win}/{tot} = {win/max(tot,1):.1%}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    d = P.load()
    {"gen": lambda: gen_all(), "score": lambda: score_all(d), "judge": lambda: judge(d)}[cmd]()
