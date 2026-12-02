# -*- coding: utf-8 -*-
"""R108：以真人为参照的直接比较——「我的臂离真人多远」用配对胜率量。

R107 的教训：BT 阶梯在默认 A 的偏置下条件数极差（δ 的 CI 到 +15）。
改用本项目一直在用、也更稳的做法：真人 vs 单臂，各 4 重复 × 双向 = 16 读数。

比较：
  RE vs R2  —— 本线 13/13 臂的第二份（R107 里 θ 最高的臂）
  RE vs R1  —— 本线 13/13 臂的第一份（R107 里 θ 最低，与 v4 并列）
  RE vs D1  —— 另线最好（ds_len_1）
  RE vs V1  —— 本线拟合臂（对照，预期差距最大）

判据：真人胜率（两侧平均）。若 RE vs R2 显著低于 RE vs D1，则本线最好比另线最好更靠近真人。

用法：python code/r108_re.py [tally]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import program_r53 as P                                    # noqa: E402
from r103_pairwise import cut800                           # noqa: E402
from r107_bt import real_window                            # noqa: E402

STORE = ROOT / "results" / "r108_re.json"
CAP = 512
FRAME = "L"
REPS = 4

OTHERS = {
    "R2": ROOT / "results" / "samples_r105" / "s2k.md",
    "R1": ROOT / "results" / "samples_r105" / "s1k.md",
    "D1": ROOT / "results" / "samples_r147" / "ds_len_1.md",
    "V1": ROOT / "results" / "samples_r86b" / "s1.md",
}


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r108":
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": "r108", "data": {}}


def save(d: dict) -> None:
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def run() -> int:
    d = load()
    re_text = real_window()
    todo = [(k, rep, order) for k in OTHERS for rep in range(REPS)
            for order in ("AB", "BA")]
    print(f"比较 {len(OTHERS)} 组  读数 {len(todo)}（真人窗口 {len(re_text)} 字符）")
    done = 0
    for k, rep, order in todo:
        ck = f"RE__{k}|rep{rep}|{order}"
        if ck in d["data"]:
            continue
        if k not in d.get("texts", {}):
            d.setdefault("texts", {}).setdefault(
                k, cut800(OTHERS[k].read_text(encoding="utf-8-sig", errors="replace").strip()))
        other = d["texts"][k]
        left, right = (re_text, other) if order == "AB" else (other, re_text)
        prompt = f"{P.FRAMES[FRAME]}\n\n【A】\n{left}\n\n【B】\n{right}"
        pick = P.letter(P.ask(prompt, cap=CAP))
        if pick not in ("A", "B"):
            print("  [skip]", ck)
            continue
        d["data"][ck] = {"arm": k, "rep": rep, "order": order, "pick": pick}
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …{done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done}")
    return 0


def tally() -> int:
    from scipy.stats import binomtest

    d = load()
    print(f"读数 {len(d['data'])} 条（真人 vs 单臂，框架 L，官方路线）\n")
    print(f"{'对手':6s}{'真人在A位':>10s}{'真人在B位':>10s}{'真人胜率':>10s}{'p(真人>50%)':>12s}")
    for k in OTHERS:
        rel = [v for v in d["data"].values() if v["arm"] == k]
        wa = sum(1 for v in rel if v["order"] == "AB" and v["pick"] == "A")
        na = sum(1 for v in rel if v["order"] == "AB")
        wb = sum(1 for v in rel if v["order"] == "BA" and v["pick"] == "B")
        nb = sum(1 for v in rel if v["order"] == "BA")
        ra = wa / na if na else 0
        rb = wb / nb if nb else 0
        est = (ra + rb) / 2
        n = na + nb
        win = int(round(est * n))
        p = binomtest(win, n, .5, alternative="greater").pvalue if n else 1
        print(f"{k:6s}{wa:>6d}/{na:<4d}{wb:>6d}/{nb:<4d}{est:>9.1%}{p:>12.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(tally() if len(sys.argv) > 1 and sys.argv[1] == "tally" else run())
