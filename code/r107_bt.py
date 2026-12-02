# -*- coding: utf-8 -*-
"""R107：Bradley–Terry 阶梯（带位置项）——把配对读数变成连续刻度，绕开 1–100 打分的天花板。

六段，各约 1000 汉字：
  RE = 真人刘同长窗口（随机，种子固定）   —— 上锚
  R1 = samples_r105/s1k.md                —— 本线 13/13 臂
  R2 = samples_r105/s2k.md
  N1 = samples_r76/s1n10.md（截到 1000）  —— 本线手艺臂 12/13
  V1 = samples_r86b/s1.md（截到 1000）    —— 拟合臂（A 位只赢 33%）
  D1 = samples_r147/ds_len_1.md           —— 另线最好

15 对 × 双向 × 2 重复 = 60 次。模型：
    logit P(i 胜 j | i 在 A 位) = θ_i − θ_j + δ
θ 为各段的强度（0 均值锚定），δ 为 A 位偏置。

用法：python code/r107_bt.py            # 跑（带缓存）
      python code/r107_bt.py fit        # 只拟合
"""
from __future__ import annotations

import json
import sys
import time
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np                                         # noqa: E402
import program_r53 as P                                    # noqa: E402
from r103_pairwise import cut800                           # noqa: E402

STORE = ROOT / "results" / "r107_bt.json"
CAP = 512
FRAME = "L"
REPS = 2

ITEMS = {
    "RE": None,      # 真人窗口，运行时现切
    "R1": ROOT / "results" / "samples_r105" / "s1k.md",
    "R2": ROOT / "results" / "samples_r105" / "s2k.md",
    "N1": ROOT / "results" / "samples_r76" / "s1n10.md",
    "V1": ROOT / "results" / "samples_r86b" / "s1.md",
    "D1": ROOT / "results" / "samples_r147" / "ds_len_1.md",
}


def real_window(seed: int = 20261202) -> str:
    """从刘慈欣语料切一段 ~1000 汉字窗口（与作者画像同一清洗口径）。"""
    import corpus_pools as cp
    from metrics import n_chars, paragraphs
    from split_liucixin import SRC, split_works

    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    rng = np.random.default_rng(seed)
    nums = [w["num"] for w in works]
    by = {w["num"]: w for w in works}
    while nums:
        num = int(rng.choice(nums))
        body, _ = cp.clean(by[num]["body"], num)
        paras = paragraphs(body)
        if len(paras) < 12:
            continue
        start = int(rng.integers(0, max(1, len(paras) - 8)))
        text = "\n".join(paras[start:start + 12])
        if n_chars(text) >= 950:
            return cut800(text)
    raise RuntimeError("找不到合适窗口")


def texts() -> dict:
    out = {}
    for k, p in ITEMS.items():
        if k == "RE":
            t = real_window()
        else:
            t = p.read_text(encoding="utf-8-sig", errors="replace").strip()
            t = cut800(t)
        out[k] = t
    return out


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r107":
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": "r107", "data": {}}


def save(d: dict) -> None:
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def run() -> int:
    d = load()
    T = texts()
    if "texts" not in d:
        d["texts"] = {k: v[:60] for k, v in T.items()}
    pairs = list(combinations(sorted(T), 2))
    todo = [(a, b, rep, order) for a, b in pairs for rep in range(REPS)
            for order in ("AB", "BA")]
    print(f"配对 {len(pairs)}  读数 {len(todo)}")
    done = 0
    for a, b, rep, order in todo:
        ck = f"{a}__{b}|rep{rep}|{order}"
        if ck in d["data"]:
            continue
        left, right = (T[a], T[b]) if order == "AB" else (T[b], T[a])
        prompt = f"{P.FRAMES[FRAME]}\n\n【A】\n{left}\n\n【B】\n{right}"
        pick = P.letter(P.ask(prompt, cap=CAP))
        if pick not in ("A", "B"):
            print("  [skip]", ck)
            continue
        d["data"][ck] = {"a": a, "b": b, "rep": rep, "order": order, "pick": pick}
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …{done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done}")
    return 0


def fit() -> int:
    from sklearn.linear_model import LogisticRegression

    d = load()
    rows = list(d["data"].values())
    names = sorted(ITEMS)
    idx = {k: i for i, k in enumerate(names[:-1])}

    def design(rs):
        X, y = [], []
        for r in rs:
            a, b = r["a"], r["b"]
            win_a = (r["pick"] == "A") if r["order"] == "AB" else (r["pick"] == "B")
            x = np.zeros(len(names))
            for k, sign in ((a, 1.0), (b, -1.0)):
                if k in idx:
                    x[idx[k]] += sign
            x[-1] = 1.0 if r["order"] == "AB" else 0.0
            X.append(x)
            y.append(1 if win_a else 0)
        return np.array(X), np.array(y)

    X, y = design(rows)
    lr = LogisticRegression(fit_intercept=False, C=1e6, max_iter=2000).fit(X, y)
    coef = lr.coef_[0]
    theta = {k: (coef[idx[k]] if k in idx else 0.0) for k in names}
    delta = coef[-1]

    rng = np.random.default_rng(7)
    boot = {k: [] for k in names}
    dlt = []
    for _ in range(300):
        pick = rng.integers(0, len(rows), len(rows))
        Xb, yb = design([rows[i] for i in pick])
        if len(set(yb)) < 2:
            continue
        try:
            cb = LogisticRegression(fit_intercept=False, C=1e6,
                                    max_iter=1000).fit(Xb, yb).coef_[0]
        except Exception:                              # noqa: BLE001
            continue
        for k in names:
            boot[k].append(cb[idx[k]] if k in idx else 0.0)
        dlt.append(cb[-1])

    print(f"读数 {len(rows)} 条，bootstrap {len(dlt)} 次")
    print(f"A 位偏置 δ = {delta:+.2f}  95%CI [{np.percentile(dlt, 2.5):+.2f}, "
          f"{np.percentile(dlt, 97.5):+.2f}]  （exp δ = {np.exp(delta):.1f} 倍）")
    print(f"\n{'段':6s}{'θ':>8s}{'95%CI':>18s}{'原始胜率':>10s}")
    for k, v in sorted(theta.items(), key=lambda kv: -kv[1]):
        lo, hi = np.percentile(boot[k], [2.5, 97.5])
        w = sum(1 for r in rows
                if k in (r["a"], r["b"])
                and ((r["pick"] == "A" and r["a"] == k) or
                     (r["pick"] == "B" and r["b"] == k)))
        n = sum(1 for r in rows if k in (r["a"], r["b"]))
        print(f"{k:6s}{v:>8.2f}   [{lo:+.2f},{hi:+.2f}]{w:>6d}/{n:<4d}")
    return 0


if __name__ == "__main__":
    sys.exit(fit() if len(sys.argv) > 1 and sys.argv[1] == "fit" else run())
