# -*- coding: utf-8 -*-
"""通用判者跑批（不修改对方脚本）：支持任意题包 tag、任意模型、显式目标作者。

为什么另起一个而不是改 `judge_eval.py`：
1. 它 `--task` 只有 a/b，而要跑的是 2A 的**效度对照包 c**（`h5c`，问句换成何夕）；
2. `MODEL`/`EFFORT` 是模块常量，做**判者敏感性**（换更弱的判者）需要覆盖；
3. 它的 `score()` 把「刘慈欣」写死成正确答案，对照包要按 `--target` 算。

复用它的 `judge()`（洗牌、断点续跑、429 退避、picked_idx→picked_arm 映射都已验证
0 处错位，见 `docs/M-B-复核-2026-12-02.md`）。

用法：
  python code/judge_extra.py --list-models
  python code/judge_extra.py --task c --rounds 1 --key-file <key> --out results/judge_h5c.json
  python code/judge_extra.py --task a --model <弱模型> --rounds 1 --key-file <key> --out results/judge_h5a_weak.json
  python code/judge_extra.py --task c --score results/judge_h5c.json --target 何夕
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge_eval as je                                   # noqa: E402

SPECS = ROOT / "results" / "eval_specs"


def list_models(key: str) -> int:
    req = urllib.request.Request(je.API.replace("/chat/completions", "/models"),
                                 headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:                    # noqa: PERF203
        print(f"!! /models HTTP {e.code}: {e.read()[:200]!r}")
        return 2
    ids = [m.get("id") for m in data.get("data", [])]
    print(f"可用模型 {len(ids)} 个：")
    for i in ids:
        print(f"  - {i}")
    return 0


def score(tag: str, path: Path, target: str) -> int:
    keys = json.loads((je.KEYS / f"h5{tag}.json").read_text(encoding="utf-8"))["keys"]
    d = json.loads(path.read_text(encoding="utf-8"))
    n = len(keys)
    print(f"=== 打分 {tag}（n={n}，目标作者={target}，判者={d.get('model')}）===")
    allk = 0
    for r in d["runs"]:
        hit = sum(1 for q, a in r["answers"].items()
                  if a.get("picked_arm") == target)
        p = je.binom_ge(hit, n, 0.25) if hit else 1.0
        lo, hi = je.wilson(hit, n)
        allk += hit
        print(f"  轮 {r['round']}：命中 {hit}/{n} = {100*hit/n:.1f}%  "
              f"95% CI [{100*lo:.1f}%, {100*hi:.1f}%]  P(X≥{hit}|p=0.25)={p:.4f}")
    # 逐题：两轮及以上时看「稳定判错」
    if len(d["runs"]) > 1:
        wrong = None
        for r in d["runs"]:
            w = {q for q, a in r["answers"].items() if a.get("picked_arm") != target}
            wrong = w if wrong is None else (wrong & w)
        print(f"  每轮都判错的题：{sorted(wrong or [])}")
        for q in sorted(wrong or []):
            arms = [r["answers"][q].get("picked_arm") for r in d["runs"]]
            print(f"    {q}: 两轮都选了 {arms[0]}")
    print(f"  合计 {allk}/{n*len(d['runs'])}（判者不独立，仅描述）")
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                     # noqa: BLE001
        pass
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--effort", default="")
    ap.add_argument("--rounds", type=int, default=0)
    ap.add_argument("--key-file", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--target", default="刘慈欣")
    ap.add_argument("--score", default="")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()

    key = je.read_key(Path(a.key_file)) if a.key_file else ""
    if a.list_models:
        return list_models(key) if key else print("!! 需要 --key-file") or 2
    if a.score:
        return score(a.task, Path(a.score), a.target)
    if a.verify:
        return je.verify(a.task)
    if not a.task or not a.rounds:
        print(__doc__)
        return 0
    if not key:
        raise SystemExit("!! 需要 --key-file")
    if a.model:
        je.MODEL = a.model
    if a.effort:
        je.EFFORT = a.effort
    out = Path(a.out or ROOT / "results" / f"judge_h5{a.task}.json")
    print(f"判者 {je.MODEL}（effort={je.EFFORT}），题包 h5{a.task}，{a.rounds} 轮 → {out.name}")
    return je.judge(a.task, a.rounds, key, out)


if __name__ == "__main__":
    sys.exit(main())
