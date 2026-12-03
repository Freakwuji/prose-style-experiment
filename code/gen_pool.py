# -*- coding: utf-8 -*-
"""建池·第二步：按 5 场景 × 2 装置 × N 份 并发生成（可断点续跑）。

用户决定（2026-12-03）：生成 **200+ 份**不同场景/环境的样本，供人评网页随机抽题。
本脚本只负责生成与落盘；等长裁剪、配对、页面由后续脚本做。

用法：
    python -X utf8 code/gen_pool.py --per 2 --scenarios 1        # 试点 4 份
    python -X utf8 code/gen_pool.py                              # 全量 5×2×20 = 200 份
    python -X utf8 code/gen_pool.py --workers 6 --per 20         # 加并发

特性：
- **断点续跑**：已存在的 .md 跳过，不会重复花钱；
- 每份写 sidecar `*.meta.json`（模型/温度/种子/提示词 sha/字数/耗时/时间戳）；
- 结束时汇总 `stamp.json`；
- 失败重试沿用 `gen_r102.call` 的口径（含 reasoning 关闭、空正文判失败）。

模型：官方 deepseek-flash（凭据经 program_r53 读取，不打印）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from gen_r102 import MODEL, TEMP, call  # noqa: E402

PROMPTS = ROOT / "results" / "prompts_pool"
OUT = ROOT / "results" / "pool_200"
CJK = lambda t: sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")  # noqa: E731


def job_list(scenarios: list[int], per: int, devices: tuple[int, ...]) -> list[tuple[str, str, int]]:
    jobs = []
    for sc in scenarios:
        for dev in devices:
            for k in range(1, per + 1):
                name = "s%dn%d_%02d.md" % (sc, dev, k)
                seed = 100000 + sc * 1000 + dev * 10 + k
                jobs.append((name, "s%dn%d.txt" % (sc, dev), seed))
    return jobs


def one(name: str, pfile: str, seed: int, out: Path) -> dict:
    prompt = (PROMPTS / pfile).read_text(encoding="utf-8")
    txt, secs = call(prompt, seed)
    (out / name).write_text(txt + "\n", encoding="utf-8")
    meta = {"file": name, "prompt": "prompts_pool/" + pfile, "seed": seed,
            "model": MODEL, "temperature": TEMP, "n_cjk": CJK(txt),
            "seconds": round(secs, 1),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800"),
            "blind": "提示词只含定性规则，不含任何指标数值"}
    (out / (name + ".meta.json")).write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=20, help="每格（场景×装置）份数")
    ap.add_argument("--scenarios", default="1,2,3,4,5")
    ap.add_argument("--devices", default="13,14", help="装置号，逗号分隔（如 13,14 或 15）")
    ap.add_argument("--out", default="", help="输出目录（默认 results/pool_200）")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    scs = [int(x) for x in a.scenarios.split(",") if x.strip()]
    devs = tuple(int(x) for x in a.devices.split(",") if x.strip())
    out = ROOT / a.out if a.out else OUT
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(n, p, s) for n, p, s in job_list(scs, a.per, devs) if not (out / n).exists()]
    total = len(job_list(scs, a.per, devs))
    print("目标 %d 份，待生成 %d 份（已有 %d），并发 %d"
          % (total, len(jobs), total - len(jobs), a.workers))
    if not jobs:
        print("全部已存在，无需生成。")
    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, n, p, s, out): n for n, p, s in jobs}
        for f in as_completed(futs):
            n = futs[f]
            try:
                m = f.result()
                done += 1
                el = time.time() - t0
                eta = el / done * (len(jobs) - done) / 60.0
                print("[%3d/%3d] %-14s %4d 汉字 %5.1fs  剩余约 %.0f 分"
                      % (done, len(jobs), n, m["n_cjk"], m["seconds"], eta), flush=True)
            except Exception as e:                     # noqa: BLE001
                print("[ERR] %-14s %s: %s" % (n, type(e).__name__, e), flush=True)

    stamp = []
    for f in sorted(out.glob("*.meta.json")):
        stamp.append(json.loads(f.read_text(encoding="utf-8")))
    (out / "stamp.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print("\n完成：本次 %d 份，累计 %d 份（%.1f 分钟）→ %s"
          % (done, len(stamp), (time.time() - t0) / 60.0, out.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
