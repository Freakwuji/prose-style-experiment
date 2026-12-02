# -*- coding: utf-8 -*-
"""README 里没有提过的一种判读：把 2A / 2B 的**结果码**算成判据。

用法：
    python code/score_h5.py --tag h5a --codes codes.txt
    python code/score_h5.py --tag h5b --codes codes.txt
    python code/score_h5.py --selftest          # 用合成数据自检，**不是结果**

codes.txt：一行一个结果码（页面「复制结果码」按钮给出的 base64 串），可多行多评者。

## 2A（全真 4 选 1）
命中 = 选中项被 key 标为 `刘慈欣`。判据（§V3.2）：二项检验 H0 p0=1/4。
n=12 时 ≥8 命中 → p=0.0028；≥7 → p=0.0143（由本脚本现算，不手写）。

## 2B（2 真 + 旧臂 + 新臂）
每题只有「选中项属于哪个臂」有用。三种结局：真 / 旧臂 / 新臂。
判据：McNemar（等价于对**不一致题**做符号检验）——
在「伪作被选中」的题里，把 旧臂被选 vs 新臂被选 做成对比较，二项 p<0.05
才算「新臂更骗得过」。**必须同时报素材复用次数**（同一份伪作文本被用了几次），
否则 n 会被题数虚报。

只读 + 只打印，不写盘。
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "results" / "eval_keys"
ALPHA = 0.05
REAL = "刘慈欣"


def decode(code: str) -> dict:
    code = code.strip()
    pad = "=" * (-len(code) % 4)
    return json.loads(base64.b64decode(code + pad).decode("utf-8"))


def binom_p(k: int, n: int, p0: float) -> float:
    """单边 P(X>=k)。"""
    if n == 0:
        return 1.0
    return min(1.0, sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i)
                        for i in range(k, n + 1)))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    ph = k / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def binom_two_sided(k: int, n: int) -> float:
    """精确二项（p0=0.5）双侧 p。"""
    if n == 0:
        return 1.0
    pt = [math.comb(n, i) * 0.5 ** n for i in range(n + 1)]
    obs = pt[k]
    return min(1.0, sum(p for p in pt if p <= obs + 1e-12))


def score_2a(runs: list[dict], key: dict[str, list[str]]) -> int:
    print("=== 2A 全真 4 选 1 ===")
    hits = n = 0
    for r in runs:
        for a in r["answers"]:
            k = key.get(a["id"])
            if not k:
                print(f"  !! 题 {a['id']} 不在 key 里")
                continue
            n += 1
            ok = k[a["canon"]] == REAL
            hits += ok
    if n == 0:
        print("  没有可用答题记录")
        return 1
    lo, hi = wilson(hits, n)
    p = binom_p(hits, n, 0.25)
    print(f"  命中 {hits}/{n} = {100 * hits / n:.1f}%（95% CI {100 * lo:.1f}–{100 * hi:.1f}%）")
    print(f"  H0 p0=1/4 单边 p = {p:.4f}"
          f" → {'显著' if p < ALPHA else '**不显著**'}")
    print(f"  判读：{'判者有能力区分目标作者' if p < ALPHA else '判者与随机不可区分 → 2B 全部无意义（§V3.2）'}")
    return 0


def score_2b(runs: list[dict], key: dict[str, list[str]]) -> int:
    print("=== 2B 模仿质量（配对 / McNemar）===")
    old_pick = new_pick = real_pick = 0
    reuse: dict[str, int] = {}
    for r in runs:
        for a in r["answers"]:
            k = key.get(a["id"])
            if not k:
                continue
            arm = k[a["canon"]]
            if arm == REAL:
                real_pick += 1
            elif arm.startswith("r7"):
                old_pick += 1
            elif arm.startswith("r25"):
                new_pick += 1
            reuse[arm] = reuse.get(arm, 0) + 1
    n = len(runs[0]["answers"]) * len(runs) if runs else 0
    print(f"  真 {real_pick} / 旧臂被误选为真 {old_pick} / 新臂被误选为真 {new_pick}（共 {n} 题次）")
    disc = old_pick + new_pick
    if disc == 0:
        print("  没有「伪作被选中」的题：无法做配对比较（这本身是个结果）")
        return 0
    p = binom_two_sided(min(old_pick, new_pick), disc)
    print(f"  不一致题 {disc} 题：旧 {old_pick} vs 新 {new_pick}，"
          f"精确二项双侧 p = {p:.4f}")
    if new_pick > old_pick and p < ALPHA:
        print("  → 新臂被误选得更多：**改善成立**（不依赖绝对命中率）")
    elif p >= ALPHA:
        print("  → 两臂在混淆能力上**不可区分**（未检出差异）")
    else:
        print("  → 旧臂反而更容易被当成真作者：新臂在这一点上变差了")
    spec_path = ROOT / "results" / "eval_specs" / "h5b.json"
    if spec_path.exists():
        spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
        cnt: dict[str, int] = {}
        for it in spec["items"]:
            for kk in key.get(it["id"], []):
                if kk != REAL:
                    cnt[kk] = cnt.get(kk, 0) + 1
        print(f"  **素材复用**：{cnt} —— 若某臂复用次数 > 3，n 不可按题数报")
    return 0


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                              # noqa: BLE001
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", choices=["h5a", "h5b"])
    ap.add_argument("--codes", help="结果码文本文件，一行一个")
    ap.add_argument("--selftest", action="store_true",
                    help="用合成数据验证本脚本的算法（**不是实验结果**）")
    a = ap.parse_args()

    if a.selftest:
        key = {"q01": [REAL, "何夕", "王晋康", "韩松"], "q02": [REAL, "何夕", "王晋康", "韩松"]}
        good = {"answers": [{"id": "q01", "canon": 0}, {"id": "q02", "canon": 0}]}
        bad = {"answers": [{"id": "q01", "canon": 1}, {"id": "q02", "canon": 2}]}
        print("【自检·合成数据，不是结果】")
        score_2a([good, bad], key)
        print()
        k2 = {"q01": [REAL, REAL, "r7·E", "r25·N4"]}
        score_2b([{"answers": [{"id": "q01", "canon": 3}]}], k2)
        return 0

    if not (a.tag and a.codes):
        print(__doc__)
        return 1
    keyf = KEYS / f"{a.tag}.json"
    key = json.loads(keyf.read_text(encoding="utf-8-sig"))["keys"]
    raw = Path(a.codes).read_text(encoding="utf-8-sig").splitlines()
    runs, bad = [], 0
    for ln in raw:
        ln = ln.strip()
        if not ln:
            continue
        try:
            d = decode(ln)
        except Exception:                          # noqa: BLE001
            bad += 1
            continue
        if d.get("tag") != a.tag:
            print(f"  !! 结果码属于 {d.get('tag')}，与 --tag {a.tag} 不符，跳过")
            bad += 1
            continue
        runs.append(d)
    print(f"读到 {len(runs)} 份结果码（跳过 {bad} 行）")
    if not runs:
        return 2
    return score_2a(runs, key) if a.tag == "h5a" else score_2b(runs, key)


if __name__ == "__main__":
    sys.exit(main())
