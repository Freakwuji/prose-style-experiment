# -*- coding: utf-8 -*-
"""R105：不截断的跨线对照——补回 R104 被 800 字截断吃掉的分辨力。

臂（各约 970–1017 汉字，接近等长，均不截断）：
  R101k = results/samples_r105/s1k.md, s2k.md      （本线 13/13 臂扩到 1000 字：Δ P55.7/P80.5）
  DS    = results/samples_r147/ds_len_{1,3,5}.md   （另线最好：等长 deepseek-flash）
  QW    = results/samples_r145/qwen38flash_{1,3,5}.md（另线次好）

每样本对 2 重复 × 双向 = 4 读数；框架 L；官方 deepseek-flash，cap=512。

用法：python code/r105_crossline.py [tally]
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

STORE = ROOT / "results" / "r105_cross.json"
CAP = 512
REPS = 2
FRAME = "L"

ARMS = {
    "R101k": [ROOT / "results" / "samples_r105" / n for n in ("s1k.md", "s2k.md")],
    "DS": [ROOT / "results" / "samples_r147" / f"ds_len_{i}.md" for i in (1, 3, 5)],
    "QW": [ROOT / "results" / "samples_r145" / f"qwen38flash_{i}.md" for i in (1, 3, 5)],
}
PAIR_ARMS = [("R101k", "DS"), ("R101k", "QW")]     # 只跑含本线臂的两组


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r105":
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": "r105", "data": {}}


def save(d: dict) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def build():
    texts = {}
    for arm, files in ARMS.items():
        for f in files:
            texts[(arm, f.stem)] = f.read_text(encoding="utf-8-sig", errors="replace").strip()
    out = []
    for a, b in PAIR_ARMS:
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
    print("各臂汉字：", {k: n_chars(v) for k, v in
                        ([(p[2].split("__")[0], p[3]) for p in pairs[:1]] or [])} or "-")
    todo = [(a, b, k, x, y, rep, order)
            for (a, b, k, x, y) in pairs
            for rep in range(REPS)
            for order in ("AB", "BA")]
    print(f"配对 {len(pairs)}  读数 {len(todo)}  路线 {P.ROUTE}")
    done = skip = 0
    for a, b, k, x, y, rep, order in todo:
        ck = f"{k}|rep{rep}|{order}"
        if ck in d["data"]:
            skip += 1
            continue
        left, right = (x, y) if order == "AB" else (y, x)
        prompt = f"{P.FRAMES[FRAME]}\n\n【A】\n{left}\n\n【B】\n{right}"
        pick = P.letter(P.ask(prompt, cap=CAP))
        if pick not in ("A", "B"):
            print(f"  [skip] {ck}")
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
    print(f"缓存读数 {len(d['data'])} 条（框架 {FRAME}，官方路线，不截断）\n")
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
