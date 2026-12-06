"""P112：判官偏好窄窗还是宽窗（预注册 `plans/404`）。

双方都是机器文本；24 组"窄 vs 宽"+ 12 组"窄 vs 窄"对照，各跑两个呈现顺序。
路由：活动 key（`program_r53.ask`，温度 0，判官默认模型）。
"""
from __future__ import annotations

import json
import re
import random
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402
from qq_human_band import windows  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
POOL = ROOT / "results" / "pool_n19" / "s1_lean6_200"
OUT = ROOT / "results" / "qq_judge_width.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
NEXP, NCTRL = 24, 12
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def ask_pair(t1: str, t2: str) -> str:
    prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (t1.strip(), t2.strip(), INSTR)
    raw = P.ask(prompt, cap=16, effort="none")
    t = (raw or "").strip()
    if "甲" in t:
        return "甲"
    if "乙" in t:
        return "乙"
    m = re.search(r"[ABab]", t)
    if m:
        return {"a": "甲", "b": "乙"}[m.group(0).lower()]
    return "?"


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    # s1_lean6_200 的窗特征在 disp_screen 缓存里（键形如 "s1_lean6_200|s1c07.md"）
    DS = ROOT / "results" / "qq_disp_screen_feats.json"
    dcache = json.loads(DS.read_text(encoding="utf-8"))
    keys = sorted([k for k in dcache if k.startswith("s1_lean6_200|")],
                  key=lambda s: s.split("|")[1])
    names = [k.split("|", 1)[1] for k in keys]
    X = np.array([dcache[k] for k in keys], float)
    rows = list(zip(names, X))
    Z = (X - mu) / sd
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(D, np.nan)
    tight = np.nanmean(D, axis=1)
    order = np.argsort(tight)
    k = 25
    tight_idx = order[:k]
    loose_idx = order[-k:]

    texts = {}
    for nm in names:
        p = POOL / nm
        if p.exists():
            ws = windows(read(p))
            if ws:
                texts[nm] = ws[0]
    tight_idx = [i for i in tight_idx if names[i] in texts]
    loose_idx = [i for i in loose_idx if names[i] in texts]
    print("可用窄窗 %d / 宽窗 %d；紧度范围 窄 %.3f–%.3f 宽 %.3f–%.3f"
          % (len(tight_idx), len(loose_idx),
             min(tight[i] for i in tight_idx), max(tight[i] for i in tight_idx),
             min(tight[i] for i in loose_idx), max(tight[i] for i in loose_idx)))

    rng = random.Random(20261206)
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"pairs": []}
    done = {p["pid"] for p in res["pairs"]}
    t0 = time.time()

    def run(pid, i, j, kind):
        if pid in done:
            return
        a, b = names[i], names[j]
        ta, tb = texts[a], texts[b]
        r0 = ask_pair(ta, tb)          # 甲=a 乙=b
        r1 = ask_pair(tb, ta)          # 甲=b 乙=a
        pick = "?"
        if r0 == "甲" and r1 == "乙":
            pick = a
        elif r0 == "乙" and r1 == "甲":
            pick = b
        rec = {"pid": pid, "kind": kind, "narrow": a, "wide": b,
               "r0": r0, "r1": r1, "pick": pick,
               "narrow_pick": (pick == a) if pick != "?" else None,
               "t_narrow": float(tight[i]), "t_wide": float(tight[j])}
        res["pairs"].append(rec)
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("  %s %s 窄=%s(%.2f) 宽=%s(%.2f) r0=%s r1=%s → %s（%.0fs）"
              % (pid, kind, a, tight[i], b, tight[j], r0, r1, pick, time.time() - t0), flush=True)

    for idx in range(NEXP):
        i = tight_idx[idx % len(tight_idx)]
        j = loose_idx[rng.randrange(len(loose_idx))]
        run("E%02d" % idx, i, j, "narrow_vs_wide")
    for idx in range(NCTRL):
        i, j = tight_idx[rng.randrange(len(tight_idx))], tight_idx[rng.randrange(len(tight_idx))]
        if i == j:
            continue
        run("C%02d" % idx, i, j, "narrow_vs_narrow")

    def rate(kind):
        v = [p["narrow_pick"] for p in res["pairs"] if p["kind"] == kind and p["narrow_pick"] is not None]
        return v

    exp = rate("narrow_vs_wide")
    ctl = rate("narrow_vs_narrow")
    print("\n实验对 %d 组，窄被选 %d（%.3f）" % (len(exp), sum(exp), np.mean(exp) if exp else float("nan")))
    print("对照对 %d 组，前者被选 %d（%.3f）" % (len(ctl), sum(ctl), np.mean(ctl) if ctl else float("nan")))
    res["experiment"] = {"n": len(exp), "narrow_picks": int(sum(exp)),
                         "rate": float(np.mean(exp)) if exp else None}
    res["control"] = {"n": len(ctl), "first_picks": int(sum(ctl)),
                      "rate": float(np.mean(ctl)) if ctl else None}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
