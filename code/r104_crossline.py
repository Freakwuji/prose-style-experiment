# -*- coding: utf-8 -*-
"""R104：跨线对照——本线的 R101（指标全过）对另一条线的生成臂，判者更认哪个。

臂：
  R101 = results/samples_r97/s1n12.md, s2n12.md            （本线：Δ P27/72、形状八量在带、1b 13/13）
  DS   = results/samples_r147/ds_len_{1,3,5}.md            （另线最好：等长 deepseek-flash，R147 胜 qwen 83.3%）
  QW   = results/samples_r145/qwen38flash_{1,3,5}.md       （另线次好：qwen3.8-flash）

全部截到 800 汉字；每样本对 2 次重复 × 双向 = 4 次读数；框架 L；官方路线，cap=512。

用法：
  python code/r104_crossline.py           # 跑（带缓存）
  python code/r104_crossline.py tally     # 只聚合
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
from r103_pairwise import cut800, load as _l, save as _s   # noqa: E402,F401

STORE = ROOT / "results" / "r104_cross.json"
CAP = 512
REPS = 2
FRAME = "L"

ARMS = {
    "R101": [ROOT / "results" / "samples_r97" / n for n in ("s1n12.md", "s2n12.md")],
    "DS": [ROOT / "results" / "samples_r147" / f"ds_len_{i}.md" for i in (1, 3, 5)],
    "QW": [ROOT / "results" / "samples_r145" / f"qwen38flash_{i}.md" for i in (1, 3, 5)],
}


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r104":
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": "r104", "data": {}}


def save(d: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def build():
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
                    out.append((ka[0], kb[0], f"{ka[0]}-{ka[1]}__{kb[0]}-{kb[1]}",
                                texts[ka], texts[kb]))
    return out


def run() -> int:
    d = load()
    pairs = build()
    todo = [(a, b, k, x, y, rep, order)
            for (a, b, k, x, y) in pairs
            for rep in range(REPS)
            for order in ("AB", "BA")]
    print(f"配对 {len(pairs)} 个  读数 {len(todo)} 次  路线 {P.ROUTE}")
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
            print(f"  [skip] {ck} 不可解析：{ans[:40]!r}")
            time.sleep(2.0)
            continue
        d["data"][ck] = {"arm1": a, "arm2": b, "pair": k, "rep": rep, "order": order,
                         "pick": pick, "plen": len(prompt),
                         "sha": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]}
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …已写入 {done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done} 条，跳过 {skip} 条")
    return 0


def tally() -> int:
    from scipy.stats import binomtest

    d = load()
    print(f"缓存读数 {len(d['data'])} 条（框架 {FRAME}，官方路线）\n")
    per = {}
    for v in d["data"].values():
        won = (v["pick"] == "A") if v["order"] == "AB" else (v["pick"] == "B")
        node = per.setdefault((v["arm1"], v["arm2"]), {"ab": [0, 0], "ba": [0, 0]})
        slot = node["ab" if v["order"] == "AB" else "ba"]
        slot[0] += won
        slot[1] += 1
    print(f"{'配对':16s}{'AB位':>10s}{'BA位':>10s}{'合并':>9s}{'p':>9s}  判定")
    for (a, b), node in sorted(per.items()):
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
        print(f"{a} vs {b:11s}{wa:>4d}/{na:<5d}{wb:>4d}/{nb:<5d}{est:>8.1%}{p:>9.4f}  {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(tally() if len(sys.argv) > 1 and sys.argv[1] == "tally" else run())
