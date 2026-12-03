# -*- coding: utf-8 -*-
"""R102 盲写：把 prompts_r102 的装置交给模型，成稿落盘并写 stamp。

为什么用 API 而不是让人/子代理写：R101 是「看着偏离清单改出来的」（`plans/31` §37.3），
这一轮要问的正是「不给清单、只给定性规则，写出来还在不在带内」。用 API 有两个好处：
可复现（同装置同种子可重跑）、带版本戳（§V3.1(4)）。提示词里**不含任何指标数值**，
写手只有「三条规则」，因此这是真正的盲写转移测试。

用法：
    python -X utf8 code/gen_r102.py            # 生成 3 份
    python -X utf8 code/gen_r102.py --dry-run  # 只打印装置 sha，不调用

模型：官方 deepseek-flash（key 取自 ~/.dsh/.credentials.yaml，只读不打印）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import program_r53 as P  # noqa: E402  复用同一套路线与凭据读取

PROMPTS = ROOT / "results" / "prompts_r102"
OUT = ROOT / "results" / "samples_r102"
MODEL = P.DEFAULT_MODEL          # 官方路由下为 deepseek-flash
TEMP = 0.85

# (输出名, 装置文件, 种子)
JOBS = [
    ("s1n13.md", "s1n13.txt", 1301),
    ("s2n13.md", "s2n13.txt", 1302),
    ("s1n13b.md", "s1n13.txt", 1303),
]


def call(prompt: str, seed: int, retries: int = 6) -> tuple[str, float]:
    """一次生成。返回 (正文, 耗时秒)。临时错误重试，空正文视为失败。"""
    body = {
        "model": MODEL,
        "temperature": TEMP,
        "max_tokens": 3500,
        # 官方路由下该模型默认可能走 reasoning，导致 content 为空 → 显式关掉
        "reasoning_effort": "none",
        "messages": [{"role": "user", "content": prompt}],
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                P.API, data=data,
                headers={"Authorization": "Bearer " + P.KEY,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read().decode("utf-8"))
            txt = (d["choices"][0]["message"]["content"] or "").strip()
            if len(txt) < 300:
                raise RuntimeError("正文过短（%d 字），视为失败" % len(txt))
            return txt, time.time() - t0
        except Exception as e:                    # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    last += " " + e.read().decode("utf-8", "replace")[:200]
                except Exception:                 # noqa: BLE001
                    pass
            time.sleep(2.0 * (k + 1))
    raise SystemExit("!! 生成失败：%s" % last)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--src", default="results/prompts_r102", help="装置目录")
    ap.add_argument("--dst", default="results/samples_r102", help="成稿目录")
    ap.add_argument("--jobs", default="", help="name:file:seed[,name:file:seed…]，省略用 R102 的默认三份")
    ap.add_argument("--tag", default="R102", help="写进 stamp 的轮次名")
    a = ap.parse_args()

    prompts = ROOT / a.src
    out = ROOT / a.dst
    jobs = JOBS
    if a.jobs:
        jobs = []
        for spec in a.jobs.split(","):
            name, pfile, seed = spec.split(":")
            jobs.append((name, pfile, int(seed)))

    if not P.KEY:
        raise SystemExit("!! 没有读到 API key（~/.dsh/.credentials.yaml）")

    out.mkdir(parents=True, exist_ok=True)
    stamp = []
    for name, pfile, seed in jobs:
        prompt = (prompts / pfile).read_text(encoding="utf-8")
        sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
        if a.dry_run:
            print("%-12s ← %-12s sha16=%s（dry-run，未调用）" % (name, pfile, sha))
            continue
        txt, secs = call(prompt, seed)
        (out / name).write_text(txt + "\n", encoding="utf-8")
        n_cjk = sum(1 for ch in txt if "\u4e00" <= ch <= "\u9fff")
        stamp.append({
            "file": name, "model": MODEL, "temperature": TEMP, "seed": seed,
            "prompt": a.src + "/" + pfile, "prompt_sha16": sha,
            "n_cjk": n_cjk, "seconds": round(secs, 1),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800"),
            "blind": "提示词只含定性规则，不含任何指标数值",
            "round": a.tag,
        })
        print("%-12s %5d 汉字  %.1fs  sha16=%s" % (name, n_cjk, secs, sha))

    if stamp:
        (out / "stamp.json").write_text(
            json.dumps(stamp, ensure_ascii=False, indent=1), encoding="utf-8")
        print("→ %s/stamp.json（%d 条）" % (a.dst, len(stamp)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
