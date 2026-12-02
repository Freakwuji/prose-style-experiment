# -*- coding: utf-8 -*-
"""R125：直接元指令臂（meta）—— 用打分口径与既有臂比较。

meta = 内容固定 brief + "用刘慈欣的文风写：冷峻、精确的物理细节、克制的叙述、
长句与短句交替、避免口语化对话"。
6 篇；打分后与 real_刘（14，缓存）、d_uneven（10，缓存）比较（MWU）。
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
from program_r66 import gen_model  # noqa: E402
from scipy.stats import mannwhitneyu  # noqa: E402

OUT = ROOT / "results" / "samples_r125"
MAN = OUT / "manifest.json"
META = ("\n\n【写作要求】请用刘慈欣的文风写：冷峻、精确的物理细节、克制的叙述，"
        "长句与短句交替，避免口语化对话。")
PROMPT = ("下面是一段中文小说片段。请只给出一个 1–10 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，10 = 非常像）。"
          "只回答数字，不要解释。\n\n")


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    prompt = R.BRIEF + META
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    for i in range(1, n_per + 1):
        f = OUT / f"meta_{i}.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
            continue
        txt = gen_model(prompt, "deepseek-flash")
        if txt and len(txt) >= 400:
            f.write_text(txt, encoding="utf-8")
            man[f"meta_{i}"] = {"model": "deepseek-flash",
                                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()[:16],
                                "chars": len(txt), "date": time.strftime("%Y-%m-%d %H:%M")}
            MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"  meta_{i} {len(txt)} 字")
        else:
            print(f"  meta_{i} 失败")


def score_all(doc):
    files = sorted(OUT.glob("meta_*.md"))
    scores = []
    for i, f in enumerate(files):
        k = f"meta|{i}"
        v = P.get(doc, "R125", k)
        if v is None:
            r = P.ask(PROMPT + f.read_text(encoding="utf-8")[:1300], "deepseek-flash")
            m = re.search(r"\b(10|[1-9])\b", r or "")
            v = {"score": int(m.group(1)) if m else None}
            P.put(doc, "R125", k, v)
            time.sleep(0.8)
        s = v.get("score") if isinstance(v, dict) else None
        if s is not None:
            scores.append(s)
    print(f"  meta 均分 {st.mean(scores):.2f}±{st.stdev(scores)/len(scores)**0.5:.2f}  {scores}")

    def cached(rnd: str, tag: str) -> list[int]:
        out = []
        for k, v in doc["data"].get(rnd, {}).items():
            if isinstance(v, dict) and k.startswith(tag + "|") and v.get("score") is not None:
                out.append(v["score"])
        return out

    real = cached("R123", "real_刘")
    du = cached("R123", "d_uneven")
    for name, ref in (("real_刘", real), ("d_uneven", du)):
        if ref:
            u, p = mannwhitneyu(ref, scores, alternative="two-sided")
            print(f"  {name} {st.mean(ref):.2f} vs meta {st.mean(scores):.2f}: U={u:.1f}, p={p:.4f}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    if cmd == "gen":
        gen_all()
    else:
        score_all(P.load())
