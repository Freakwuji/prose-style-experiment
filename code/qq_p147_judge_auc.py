"""P147 阶段 2：LLM 判官 2AFC 的 AUC（预注册 `plans/444` §三阶段 2）。

6 对配对池（lean6 vs +nosim，各 40 篇），每对抽 20 个人类窗；每窗与同序号机器文本配对，
两个呈现顺序各判一次 ⇒ 6 × 20 × 2 条件 × 2 顺序 = 480 次判官调用。

判据（预注册 D1/D2/D3）：|ΔAUC| ≥ 0.03 且 ≥5/6 对同号才可判（ΔAUC = acc(+nosim) − acc(lean6)）。
断点续跑：已有记录按键 (pair, cond, item, order) 跳过。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c", "p128_C"),
         ("B", "p140_L6a", "p138_Cn"),
         ("C", "p140_L6b", "p139_Cn"),
         ("D", "p141_L6d", "p141_Nd"),
         ("E", "p142_L6e", "p142_Ne"),
         ("F", "p142_L6f", "p142_Nf")]
BATCH = int(sys.argv[2]) if len(sys.argv) > 2 else 1
OUT = ROOT / "results" / ("qq_p147_judge_auc.json" if BATCH == 1 else "qq_p147_judge_auc_b%d.json" % BATCH)
NITEM = 20
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def is_fiction(t: str) -> bool:
    if any(b in t[:400] for b in BAD):
        return False
    if len(t) < 400:
        return False
    return ("“" in t or t.count("他") >= 5 or t.count("她") >= 5)


def pick_human(n: int):
    """与 qq_judge_hv 同源：何夕合集切块 + 小说正文筛选，取前 n 个。"""
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    raw = Q.chroma(sorted(d.glob("*.txt")), want=n * 6)
    hum = [x for x in raw if is_fiction(x)]
    print("人类块：取 %d → 小说正文 %d（用 %d）" % (len(raw), len(hum), min(n, len(hum))))
    return hum[:n]


def ask_pair(a: str, b: str) -> str:
    prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
    raw = P.ask(prompt, cap=16, effort="none")
    t = (raw or "").strip()
    for ch in "甲乙":
        if ch in t[:6]:
            return ch
    return "?"


def load_state() -> dict:
    if OUT.exists():
        try:
            return json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"records": {}, "meta": {"n_item": NITEM, "instr": INSTR}}


def save(state: dict) -> None:
    OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def judge_key(pair: str, cond: str, item: int, order: str) -> str:
    return "%s|%s|%02d|%s" % (pair, cond, item, order)


def run(limit: int | None = None) -> dict:
    state = load_state()
    rec = state["records"]
    start = 0 if BATCH == 1 else NITEM
    hums = pick_human(NITEM * 2)[start:start + NITEM]
    tried = added = 0
    for name, lt, nt in PAIRS:
        for cond, tag in (("lean6", lt), ("nosim", nt)):
            fs = sorted((POOL / tag).glob("s1c*.md"))[start:start + NITEM]
            if len(fs) < NITEM:
                print("!! %s 只有 %d 篇，跳过" % (tag, len(fs)))
                continue
            for i in range(NITEM):
                mach = read(fs[i])
                if not mach:
                    continue
                for order in ("MH", "HM"):
                    k = judge_key(name, cond, i + start, order)
                    if k in rec:
                        continue
                    if limit is not None and added >= limit:
                        save(state)
                        print("达到本次上限 %d 条，已保存" % added)
                        return state
                    a, b = (mach, hums[i]) if order == "MH" else (hums[i], mach)
                    try:
                        v = ask_pair(a, b)
                    except Exception as e:  # noqa: BLE001
                        print("!! 调用失败：%r" % (e,))
                        save(state)
                        return state
                    tried += 1
                    if v == "?":
                        print("!! 判官返回无法解析，跳过 %s" % k)
                        continue
                    human_side = "甲" if order == "HM" else "乙"
                    rec[k] = {"pick": v, "correct": int(v == human_side),
                              "pair": name, "cond": cond, "item": i + start, "order": order}
                    added += 1
                    if added % 10 == 0:
                        save(state)
                        print("  已落 %d 条（本次）" % added)
    save(state)
    print("本次新增 %d 条，总计 %d 条" % (added, len(rec)))
    return state


def analyze(state: dict) -> dict:
    rec = state["records"]
    res = {"pairs": {}, "n_records": len(rec)}
    ds = []
    for name, _, _ in PAIRS:
        row = {}
        for cond in ("lean6", "nosim"):
            vals = [r["correct"] for k, r in rec.items()
                    if r["pair"] == name and r["cond"] == cond]
            row[cond] = {"n": len(vals), "acc": round(float(np.mean(vals)), 3) if vals else None}
        if row["lean6"]["acc"] is not None and row["nosim"]["acc"] is not None:
            d = row["nosim"]["acc"] - row["lean6"]["acc"]
            row["d_acc"] = round(d, 3)
            ds.append(d)
        res["pairs"][name] = row
    if ds:
        d = np.array(ds)
        res["mean_d_acc"] = round(float(d.mean()), 3)
        res["n_negative"] = int((d < 0).sum())
        res["D1"] = bool(abs(float(d.mean())) >= 0.03)
        res["D2"] = bool((d < 0).sum() >= 5 or (d > 0).sum() >= 5)
    return res


if __name__ == "__main__":
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else None
    st = run(lim)
    print(json.dumps(analyze(st), ensure_ascii=False, indent=1))
