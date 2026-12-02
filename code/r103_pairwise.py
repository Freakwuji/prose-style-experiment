# -*- coding: utf-8 -*-
"""R103 v2：度量排序能否预测判者排序（只比臂，不比真人——避开与真人比的饱和）。

材料 8 份，全部截到 800 汉字（句末切）：
  R101 = samples_r97/s1n12.md, s2n12.md          （Δ P27.0/P71.9，形状八量在带，1b 13/13）
  N10  = samples_r76/s1n10.md, s2n10.md, s3n10.md（Δ P78-85，1b 12/13）
  v4   = samples_r86b/s1.md, s2.md, s3.md        （Δ 中位 P37.5，1b 9/13）

设计：三种臂两两配对，每样本对 2 次重复 × 双向 = 4 次读数；框架 L；官方路线 deepseek-flash，cap=512。
统计：两侧胜率分别算再平均（抵消位置偏置）；按 program_r53.check_gates 同口径判「位置主导」。

用法：
  python code/r103_pairwise.py           # 跑（带缓存，只补缺）
  python code/r103_pairwise.py tally      # 只从缓存聚合
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import program_r53 as P                                    # noqa: E402
from metrics import n_chars                                # noqa: E402

STORE = ROOT / "results" / "r103_pairs.json"
CAP = 512
REPS = 2
CUT = 800
FRAME = "L"

ARMS = {
    "R101": [ROOT / "results" / "samples_r97" / n for n in ("s1n12.md", "s2n12.md")],
    "N10": [ROOT / "results" / "samples_r76" / n
            for n in ("s1n10.md", "s2n10.md", "s3n10.md")],
    "v4": [ROOT / "results" / "samples_r86b" / n for n in ("s1.md", "s2.md", "s3.md")],
}
METRIC_ORDER = ["R101", "N10", "v4"]        # 度量上的预登记排序


def cut800(t: str) -> str:
    """截到不超过 800 汉字，尽量在句末断开。"""
    t = t.strip()
    if n_chars(t) <= CUT:
        return t
    out, buf = [], 0
    for p in [x for x in t.split("\n") if x.strip()]:
        out.append(p)
        buf = n_chars("\n".join(out))
        if buf >= CUT:
            break
    s = "\n".join(out)
    if n_chars(s) <= CUT:
        return s
    sents, cur = [], ""
    for ch in s:
        cur += ch
        if ch in "。！？…":
            sents.append(cur)
            cur = ""
    if cur:
        sents.append(cur)
    acc, keep = 0, []
    for x in sents:
        k = n_chars(x)
        if acc + k > CUT:
            break
        keep.append(x)
        acc += k
    return "".join(keep).strip()


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r103":
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": "r103", "data": {}}


def save(d: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def build() -> list[tuple[str, str, str, str, str]]:
    texts = {}
    for arm, files in ARMS.items():
        for f in files:
            texts[(arm, f.stem)] = cut800(f.read_text(encoding="utf-8-sig", errors="replace"))
    out = []
    names = list(ARMS)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            for ka in texts:
                if ka[0] != a:
                    continue
                for kb in texts:
                    if kb[0] != b:
                        continue
                    key = f"{ka[0]}-{ka[1]}__{kb[0]}-{kb[1]}"
                    out.append((ka[0], kb[0], key, texts[ka], texts[kb]))
    return out


def run() -> int:
    d = load()
    pairs = build()
    todo = [(a, b, k, x, y, rep, order)
            for (a, b, k, x, y) in pairs
            for rep in range(REPS)
            for order in ("AB", "BA")]
    print(f"配对 {len(pairs)} 个  读数 {len(todo)} 次  路线 {P.ROUTE}  模型 {P.DEFAULT_MODEL}")
    done = skip = 0
    for a, b, k, x, y, rep, order in todo:
        ck = f"{k}|rep{rep}|{order}"
        if ck in d["data"]:
            skip += 1
            continue
        left, right = (x, y) if order == "AB" else (y, x)
        prompt = f"{P.FRAMES[FRAME]}\n\n【A】\n{left}\n\n【B】\n{right}"
        ans = P.ask(prompt, cap=CAP)
        pick = P.letter(ans)
        if pick not in ("A", "B"):
            print(f"  [skip] {ck} 回答不可解析：{ans[:40]!r}")
            time.sleep(2.0)
            continue
        d["data"][ck] = {
            "arm1": a, "arm2": b, "pair": k, "rep": rep, "order": order,
            "pick": pick, "sha": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12],
            "plen": len(prompt),
        }
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …已写入 {done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done} 条，跳过已有 {skip} 条")
    return 0


def tally() -> int:
    from scipy.stats import binomtest

    d = load()
    data = d["data"]
    print(f"缓存读数 {len(data)} 条（框架 {FRAME}，路线 official）\n")

    per_pair = {}
    for v in data.values():
        a, b = v["arm1"], v["arm2"]
        won = (v["pick"] == "A") if v["order"] == "AB" else (v["pick"] == "B")
        node = per_pair.setdefault((a, b), {"ab": [0, 0], "ba": [0, 0]})
        slot = node["ab" if v["order"] == "AB" else "ba"]
        slot[0] += won
        slot[1] += 1

    print(f"{'配对':18s}{'AB位':>10s}{'BA位':>10s}{'合并':>9s}{'p':>9s}  判定")
    valid = {}
    for (a, b), node in sorted(per_pair.items()):
        wa, na = node["ab"]
        wb, nb = node["ba"]
        ra = wa / na if na else 0
        rb = wb / nb if nb else 0
        est = (ra + rb) / 2
        n = na + nb
        win = int(round(est * n))
        p = min(binomtest(win, n, .5, alternative="greater").pvalue,
                binomtest(n - win, n, .5, alternative="greater").pvalue)
        pos = (ra - .5) * (rb - .5) < 0 and abs(ra - rb) >= .5
        verdict = "位置主导·不可用" if pos else ("%s 胜" % (a if est > .5 else b))
        if not pos:
            valid[(a, b)] = est
        print(f"{a} vs {b:12s}{wa:>4d}/{na:<5d}{wb:>4d}/{nb:<5d}{est:>8.1%}{p:>9.4f}  {verdict}")

    beats = {}
    for (a, b), est in valid.items():
        if est > .5:
            beats.setdefault(a, set()).add(b)
        elif est < .5:
            beats.setdefault(b, set()).add(a)
    print("\n有效的臂间胜负：", {k: sorted(v) for k, v in beats.items()} or "无")

    def tau(x, y):
        inv = sum(1 for i in range(len(x)) for j in range(i + 1, len(x))
                  if (x[i] > x[j]) != (y[i] > y[j]))
        return 1 - 2 * inv / (len(x) * (len(x) - 1) / 2)

    order = [a for a in ARMS
             if a in beats and all(a not in beats.get(b, set()) for b in beats)]
    if len(order) == len(ARMS):
        print(f"判者臂序：{' > '.join(order)}")
        print(f"度量臂序：{' > '.join(METRIC_ORDER)}")
        rank = {a: i for i, a in enumerate(order)}
        metric = {a: i for i, a in enumerate(METRIC_ORDER)}
        print(f"Kendall τ = {tau([rank[a] for a in METRIC_ORDER], "
                              f"[metric[a] for a in METRIC_ORDER]):+.2f}")
    else:
        print("三种臂无法排出全序（存在位置主导或缺比较）→ 不报 τ")
    return 0


if __name__ == "__main__":
    sys.exit(tally() if len(sys.argv) > 1 and sys.argv[1] == "tally" else run())
