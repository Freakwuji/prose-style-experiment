# -*- coding: utf-8 -*-
"""R4-a：判者量程标定（同作者二选一 2AFC）。

## 问题
`results/judge_h5b.json` 里判者 24/24 全拒两条臂，不一致对 = 0，McNemar 无从计算。
在饱和区做配对比较，臂再强也测不出差。所以先测：**判者在什么难度上开始出错**。

## 材料从哪来（不新造语料）
直接复用 `results/eval_specs/h5a.json` 的 12 题 × 4 段（全真人）。每题 = 1 段刘慈欣 +
何夕/王晋康/韩松各 1 段，且四段已按长度配对 ⇒ 每题天然产生 **3 个二选一配对**，
共 **36 对**、每位干扰作者 **n=12**。四选一（R2）是它的嵌套超集，可做嵌套对照。

## 判读（预注册见 plans/23）
  ≥10/12（p<0.05） 判者在该作者对上仍有识别力 → 该配对下 2B 有动态范围
  8–9/12           临界，记「判别下限」
  ≤7/12            与随机不可区分 → 该配对下 2B 测不出配对差

## 用法
    python code/calibrate_2afc.py --key-file <活动 key 文件> [--rounds 1] [--out results/calib_2afc.json]
    python code/calibrate_2afc.py --score results/calib_2afc.json     # 只重算，不联网

判者设置与 R2 严格一致：deepseek-flash / temperature=0 / reasoning_effort=none / 每题独立洗牌。
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
import zlib
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "results" / "eval_specs" / "h5a.json"
API = "https://maas.whu.edu.cn/v1/chat/completions"
MODEL = "deepseek-flash"
EFFORT = "none"
TARGET = "刘慈欣"

SYS = ("你是中文科幻小说的资深读者。用户给你两段中文科幻正文（已裁到相近长度），"
       "其中只有一段出自刘慈欣。请只凭**文风**判断——不要依据题材、设定、人名，"
       "或任何你「觉得像他的作品」的印象。只输出一个字母（A 或 B），不要解释。")


# ---------------------------------------------------------------- 材料
def pairs() -> list[dict]:
    """把 12 题 × 4 段拆成 36 个 (真, 干扰) 配对。"""
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    out = []
    for it in spec["items"]:
        opts = it["options"]
        tgt = [o for o in opts if o["arm"] == TARGET]
        if len(tgt) != 1:
            raise SystemExit(f"!! {it['id']} 的真作者选项不是恰好 1 个：{len(tgt)}")
        t = tgt[0]
        for o in opts:
            if o["arm"] == TARGET:
                continue
            out.append({"qid": it["id"], "author": o["arm"],
                        "target_file": t["file"], "other_file": o["file"]})
    return out


def text(p: str) -> str:
    return (ROOT / p).read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------- 调用
def read_key(p: Path) -> str:
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s
    raise SystemExit(f"!! {p} 里没有可用的 key 行")


def ask(key: str, a: str, b: str, pace: float = 2.0, retries: int = 6) -> str:
    prompt = (f"【第 A 段】\n{a.strip()}\n\n【第 B 段】\n{b.strip()}"
              "\n\n问题：这两段里，哪一段是刘慈欣写的？\n只输出一个字母（A/B）：")
    body = json.dumps({"model": MODEL, "temperature": 0, "reasoning_effort": EFFORT,
                       "max_tokens": 32,
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": prompt}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(
                API, data=body,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode("utf-8"))
            return (d["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                       # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            wait = pace * (k + 1)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    t = e.read().decode("utf-8", "replace")
                    last += " " + t[:160]
                    if e.code == 429:
                        wait = max(wait, 65.0)
                except Exception:                    # noqa: BLE001
                    pass
            if k == retries - 1:
                break
            print(f"    … 重试 {k+1}（{wait:.0f}s）：{last[:100]}")
            time.sleep(wait)
    raise RuntimeError(last)


# ---------------------------------------------------------------- 跑
def run(key: str, rounds: int, out: Path, pace: float) -> int:
    items = pairs()
    print(f"配对 {len(items)} 个（12 题 × 3 位干扰作者）")
    prev = {}
    if out.exists():
        try:
            prev = {r["round"]: r for r in json.loads(out.read_text(encoding="utf-8"))["runs"]}
            print(f"（续跑：已有轮次 {sorted(prev)}）")
        except Exception:                            # noqa: BLE001
            pass
    runs = []
    for r in range(rounds):
        rec = prev.get(r, {"round": r, "answers": {}})
        rec.setdefault("answers", {})
        done = sum(1 for v in rec["answers"].values() if v.get("letter") in ("A", "B"))
        print(f"\n-- 轮 {r}：已有 {done}/{len(items)}")
        for it in items:
            k = f"{it['qid']}|{it['author']}"
            old = rec["answers"].get(k)
            if old and old.get("letter") in ("A", "B"):
                continue
            ta, to = text(it["target_file"]), text(it["other_file"])
            # 洗牌必须可复跑：不能用 hash()（Python 每次进程的 str hash 随机化）
            flip = random.Random(zlib.crc32(k.encode("utf-8"))).random() < 0.5
            a, b = (to, ta) if flip else (ta, to)
            raw = ask(key, a, b, pace=pace)
            m = re.search(r"[AB]", raw.upper())
            letter = m.group(0) if m else "?"
            # flip=True 时 A=干扰段，选 A 即选错
            hit = None if letter == "?" else ((letter == "B") if flip else (letter == "A"))
            rec["answers"][k] = {"letter": letter, "raw": raw[:20], "flipped": flip,
                                 "picked_target": hit}
            print(f"  {k:<12} {letter} → {'✓' if hit else ('✗' if hit is False else '?')}")
            doc = {"tag": "r4a-2afc", "model": MODEL, "effort": EFFORT,
                   "note": "2AFC 量程标定；同一段刘慈欣在 3 个配对里各出现一次，是配对设计必然，不是泄漏。",
                   "rounds": rounds, "runs": runs + [rec]}
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
        runs.append(rec)
    out.write_text(json.dumps({"tag": "r4a-2afc", "model": MODEL, "effort": EFFORT,
                               "note": "2AFC 量程标定；同一段刘慈欣在 3 个配对里各出现一次，"
                                       "是配对设计必然，不是泄漏。",
                               "rounds": rounds, "runs": runs},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {out}")
    return score(out)


# ---------------------------------------------------------------- 打分
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def binom_ge(k: int, n: int, p: float) -> float:
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def score(path: Path) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    print("\n=== R4-a 判者量程标定（2AFC，p0=0.5）===")
    verdicts = {}
    for rec in doc["runs"]:
        per = {}
        for k, v in rec["answers"].items():
            per.setdefault(k.split("|")[1], []).append(v.get("picked_target"))
        print(f"\n-- 轮 {rec['round']}")
        for au, vals in per.items():
            n = len([x for x in vals if x is not None])
            hit = sum(1 for x in vals if x is True)
            if n == 0:
                print(f"  {au}: 无有效答案")
                continue
            lo, hi = wilson(hit, n)
            p = binom_ge(hit, n, 0.5)
            if hit >= 10 * n / 12:
                j = "有识别力（2B 有动态范围）"
            elif hit >= 8 * n / 12:
                j = "临界（判别下限）"
            else:
                j = "与随机不可区分（2B 测不出配对差）"
            verdicts.setdefault(au, []).append((hit, n, p, j))
            print(f"  {au}: {hit}/{n} = {hit/n:.1%}  CI [{lo:.1%}, {hi:.1%}]"
                  f"  P(X≥{hit}|p=.5)={p:.4f}  → {j}")
    print("\n=== 汇总判定 ===")
    for au, rows in verdicts.items():
        print(f"  {au}: " + " | ".join(f"{h}/{n} p={p:.4f} {j}" for h, n, p, j in rows))
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--key-file", default="")
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--out", default=str(ROOT / "results" / "calib_2afc.json"))
    ap.add_argument("--score", default="")
    a = ap.parse_args()
    if a.score:
        return score(Path(a.score))
    if not a.key_file:
        raise SystemExit("!! 需要 --key-file（或 --score）")
    return run(read_key(Path(a.key_file)), a.rounds, Path(a.out), a.pace)


if __name__ == "__main__":
    sys.exit(main())
