# -*- coding: utf-8 -*-
"""N17：修复式压 Bc——不给新规则，让模型对已写好的正文**只补主语**，别的一个字不改。

为什么换层级：N15（加三条规则）与 N16（给示范仿写）都是**预防式**，都没压动 Bc
（`plans/91` §2、`plans/92`）。修复式针对的是具体的病句，不需要模型在写作时同时
兼顾句法自觉——它是「编辑稿」而不是「换笔法」，所以两端需要不同的判断。

只对 s4/s5 的 N14 原文做（与 N14、N15、N16 同格可比），每份一次调用。
保存 `results/samples_bc17/<原名>`，并在 meta 里记录原汉字数/新汉字数/相似度。

用法：python -X utf8 code/rewrite_bc17.py [--per 20] [--workers 6]
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import CJK  # noqa: E402
from gen_r102 import MODEL, TEMP, call  # noqa: E402

SRC = ROOT / "results" / "pool_200"
OUT = ROOT / "results" / "samples_bc17"

PROMPT = """下面正文里有若干「动词开头、没有主语」的动作分句（例如「站在槐树底下」「摇摇头」「拉上拉链」）。
第一步：把这些分句逐条抄出来，按出现顺序编号。
第二步：给每一条补上主语（他／她／我／方兰这种人名，按上下文定），把句子改回正文；
除了补主语，一个字都不要改（不许改情节、细节、比喻、段落）。
输出格式：
【病句】
1. ……
【改后正文】
（完整正文）
正文：
"""

SPLIT = "【改后正文】"


def parse_body(out: str) -> str:
    i = out.find(SPLIT)
    return out[i + len(SPLIT):].strip() + "\n" if i >= 0 else out.strip() + "\n"


def one(name: str, per: int) -> dict:
    src = SRC / name
    text = src.read_text(encoding="utf-8")
    new, secs = call(PROMPT + text, seed=77000 + hash(name) % 1000)
    new = parse_body(new)
    (OUT / name).write_text(new, encoding="utf-8")
    a, b = CJK.findall(text), CJK.findall(new)
    ratio = difflib.SequenceMatcher(None, text, new).ratio()
    meta = {"file": name, "src": "pool_200/" + name, "n_cjk_old": len(a), "n_cjk_new": len(b),
            "ratio": round(ratio, 3), "seconds": round(secs, 1),
            "model": MODEL, "temperature": TEMP,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
    (OUT / (name + ".meta.json")).write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=20)
    ap.add_argument("--scenarios", default="4,5")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--force", action="store_true", help="覆盖已有修复稿")
    a = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    names = []
    for sc in [s.strip() for s in a.scenarios.split(",") if s.strip()]:
        for k in range(1, a.per + 1):
            names.append("s%sn14_%02d.md" % (sc, k))
    jobs = [n for n in names if (SRC / n).exists() and (a.force or not (OUT / n).exists())]
    print("修复 %d 份（已有 %d 份跳过）" % (len(jobs), len(names) - len(jobs)))

    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, n, a.per): n for n in jobs}
        for f in as_completed(futs):
            n = futs[f]
            try:
                m = f.result()
                done += 1
                print("[%2d/%2d] %-14s %4d→%4d 汉字  相似度 %.3f  %5.1fs"
                      % (done, len(jobs), n, m["n_cjk_old"], m["n_cjk_new"], m["ratio"], m["seconds"]),
                      flush=True)
            except Exception as e:                       # noqa: BLE001
                print("[ERR] %-14s %s: %s" % (n, type(e).__name__, e), flush=True)
    print("\n完成：%d 份，%.1f 分钟 → %s" % (done, (time.time() - t0) / 60.0, OUT.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
