#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 results/samples_n1/*.md 收成 results/results_n1.json（与 results.json 同 schema）。

同时检查 markdown 残留：子代理有时会自己加标题/加粗，残留会把标点与句长算歪。
"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import metrics  # noqa: E402

SRC = ROOT / "results" / "samples_n1"
CELLS = [f"{t}{p}" for t in ("T1", "T2", "T3") for p in ("P1", "P2")]
REPS = 3
PAT = re.compile(r"^(T[123]P[12])-r([123])\.md$")


def residue(text):
    return bool(re.search(r"^#|^\*\*|^```|^\s*[-*]\s+\*\*", text, re.M))


def main():
    samples, missing = [], []
    for cell in CELLS:
        for r in range(1, REPS + 1):
            sid = f"{cell}-r{r}"
            f = SRC / f"{sid}.md"
            if not f.exists():
                missing.append(sid)
                continue
            text = f.read_text(encoding="utf-8").strip()
            samples.append({
                "id": sid, "scene": "dialogue", "task": cell[:2], "stance": cell[2:], "rep": r,
                "prompt_file": f"results/prompts_n1/{sid}.txt",
                "sample_file": f"results/samples_n1/{sid}.md",
                "metrics": metrics(text), "status": "ok",
                "md_residue": residue(text),
                "head": text[:120],
            })
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "design": "N1：任务形式（T1 正文/T2 续写/T3 要点扩写）× 姿态（P1 助手/P2 作者本人），"
                     "内容恒定（同一场景，坞帮总堂谈判），对话场景，3 次重复",
           "n_requested": len(CELLS) * REPS, "n_ok": len(samples),
           "n_failed": len(missing), "failed_ids": missing, "samples": samples}
    dest = ROOT / "results" / "results_n1.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"收样 {len(samples)}/{len(CELLS)*REPS}；缺失 {missing}")
    bad = [s["id"] for s in samples if s["md_residue"]]
    print("markdown 残留:", bad or "无")
    for s in samples:
        m = s["metrics"]
        print(f"  {s['id']:10s} {m['chars']:5d}字 句长{m['mean_sent_len']:6.2f} "
              f"≤12:{m['share_le12']:5.1f}% 引号{m['quote_per1k']:6.2f} neg{m['neg_assert_per1k']:5.2f}")
    print("写入", dest)


if __name__ == "__main__":
    main()
