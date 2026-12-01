#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""通用收样器：把 results/samples_<batch>/ 下的 md 收成 results/results_<batch>.json。

用法：python code/build_batch.py r6b r7
每份样本记录 metrics、md 残留、引号写法、sha256_16、mtime —— 哈希与时间戳是为了防止
"子代理收尾晚于统计" 导致报告数字基于旧稿（R6 踩过一次）。
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import metrics  # noqa: E402

R = ROOT / "results"


def residue(text):
    return bool(re.search(r"^#|^\*\*|^```|^\s*[-*]\s+\*\*", text, re.M))


def quote_style(t):
    n = {"corner": t.count("“"), "jiao": t.count("「"), "ascii": t.count('"')}
    top = max(n, key=n.get)
    return top if n[top] else "none"


def collect(batch):
    src = R / f"samples_{batch}"
    files = sorted(f for f in src.glob("*.md") if not f.name.startswith("_"))
    samples = []
    for f in files:
        text = f.read_text(encoding="utf-8").strip()
        stem = f.stem
        parts = stem.rsplit("-r", 1)
        head, rep = parts[0], int(parts[1]) if parts[1].isdigit() else 0
        scene = "dialogue" if "dialogue" in head else "combat"
        arm = head.split("-")[0]
        samples.append({"id": stem, "scene": scene, "arm": arm, "rep": rep,
                        "prompt_file": f"results/prompts_{batch}/{stem}.txt",
                        "sample_file": f"results/samples_{batch}/{f.name}",
                        "metrics": metrics(text), "status": "ok",
                        "md_residue": residue(text), "quote_style": quote_style(text),
                        "sha256_16": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
                        "mtime": f.stat().st_mtime_ns, "chars_check": len(text)})
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "batch": batch,
           "n_ok": len(samples), "samples": samples}
    (R / f"results_{batch}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    print(f"[{batch}] 收样 {len(samples)} 份；残留 {[s['id'] for s in samples if s['md_residue']] or '无'}")
    by = {}
    for s in samples:
        by.setdefault((s["arm"], s["scene"]), []).append(s["metrics"])
    for (arm, scene), g in sorted(by.items()):
        m = lambda k: sum(x[k] for x in g) / len(g)  # noqa: E731
        print(f"  {arm}/{scene:9s} n={len(g)} 字数 {m('chars'):6.0f} 句长 {m('mean_sent_len'):6.2f} "
              f"cv {m('sent_len_cv'):5.3f} ≤12 {m('share_le12'):5.1f} >35 {m('share_gt35'):5.1f}")
    return out


if __name__ == "__main__":
    for b in sys.argv[1:] or ["r6b", "r7"]:
        collect(b)
