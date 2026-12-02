# -*- coding: utf-8 -*-
"""R142：四模型扫描（同一份内容固定 brief）。

对 qwen-flash / qwen-27b / glm 各生成 6 篇（deepseek-flash 已有 base 6 篇），
再用 1–100 打分法排列，报档位分布 + 对真人单侧 MWU。
用法：python code\\program_r142.py gen | score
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

OUT = ROOT / "results" / "samples_r142"
MAN = OUT / "manifest.json"
MODELS = ["qwen-flash", "qwen-27b", "glm"]
PROMPT = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
          "只回答数字，不要解释。\n\n")
S109 = ROOT / "results" / "samples_r109"


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    for model in MODELS:
        for i in range(1, n_per + 1):
            f = OUT / f"{model.replace('-', '')}_{i}.md"
            if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
                continue
            txt = gen_model(R.BRIEF, model)
            if txt and len(txt) >= 400:
                f.write_text(txt, encoding="utf-8")
                man[f.stem] = {"model": model, "chars": len(txt),
                               "brief_sha": hashlib.sha256(R.BRIEF.encode()).hexdigest()[:12],
                               "date": time.strftime("%Y-%m-%d %H:%M")}
                MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  {f.stem} {len(txt)} 字")
            else:
                print(f"  {f.stem} 失败/过短")


def arms():
    out = {"deepseek-flash": [p.read_text(encoding="utf-8") for p in sorted(S109.glob("base_*.md"))]}
    for model in MODELS:
        out[model] = [p.read_text(encoding="utf-8") for p in
                      sorted(OUT.glob(f"{model.replace('-', '')}_*.md"))]
    return out


def score_all(doc):
    data = arms()
    real = [v["score"] for k, v in doc["data"].get("R126", {}).items()
            if isinstance(v, dict) and v.get("score") and k.startswith("real_刘|")]
    print(f"{'模型':<16}{'n':>3}{'均分':>7}{'档位':>22}  对真人(单侧MWU)")
    for model, texts in data.items():
        scores = []
        for i, t in enumerate(texts):
            k = f"{model}|{i}"
            v = P.get(doc, "R142", k)
            if v is None:
                r = P.ask(PROMPT + t[:1300], "deepseek-flash")
                m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
                v = {"score": int(m.group(1)) if m else None}
                P.put(doc, "R142", k, v)
                time.sleep(0.8)
            s = v.get("score") if isinstance(v, dict) else None
            if s is not None:
                scores.append(s)
        if not scores:
            print(f"{model:<16}  无分数")
            continue
        p = "—"
        if real and len(scores) >= 4:
            _, pv = mannwhitneyu(real, scores, alternative="greater")
            p = f"{pv:.4f}"
        print(f"{model:<16}{len(scores):>3}{st.mean(scores):>7.1f}{str(sorted(set(scores))):>22}  {p}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    if cmd == "gen":
        gen_all()
    else:
        score_all(P.load())
