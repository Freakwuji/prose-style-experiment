"""修正 `plans/390 §四` 的误判：**不是缓存漂移，是标准化池不同（2032 vs 2152）**。

用同一个 4 人池（各 120 窗，2152 点，含刘慈欣）作唯一参照，重算：
  - 4 位作者的聚合 |d|
  - 韩松 4 段（cap=480）的 |d|
  - 机器 4 批（s1）的 |d|
并把 2032 池（无刘慈欣）的结果并列，量化"参照池"本身的影响。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
HAN = ROOT / "results" / "qq_han_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
OUT = ROOT / "results" / "qq_pool_fix.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
W, CAP = 765, 120
SRC = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"


def windows(t: str, cap: int = CAP) -> list[str]:
    idx = [m.start() for m in CJK.finditer(t)]
    out, i = [], 0
    while i + W <= len(idx) and len(out) < cap:
        cut = idx[i + W - 1] + 1
        head = t[:cut]
        k = head.rfind("。")
        seg = head[: k + 1] if k >= int(cut * 0.8) else head
        if len(CJK.findall(seg)) >= int(W * 0.85):
            out.append(seg)
        i += W
    return out


def liu_feats() -> list[list[float]]:
    if LIU.exists():
        d = json.loads(LIU.read_text(encoding="utf-8"))
        return [d[str(i)] for i in range(len(d))]
    txt = SRC.read_text(encoding="utf-8")
    ws = windows(txt)
    done, out = {}, []
    for i, s in enumerate(ws):
        ft = B.feat(s)                      # 每窗只算一次
        row = [ft[k] for k in AX]
        done[str(i)] = row
        out.append(row)
        if i % 20 == 0:
            LIU.write_text(json.dumps(done), encoding="utf-8")
            print("  刘慈欣特征 %d/%d" % (i + 1, len(ws)), flush=True)
    LIU.write_text(json.dumps(done), encoding="utf-8")
    return out


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    base["刘慈欣"] = np.array(liu_feats(), float)
    han480 = np.array([json.loads(HAN.read_text(encoding="utf-8"))[str(i)] for i in range(480)], float)
    M = json.loads(MC.read_text(encoding="utf-8"))
    bytag = {}
    for r in M:
        if r["scene"] == "s1":
            bytag.setdefault(r["tag"], []).append(r["x"])

    pools = {"4人池(2152,含刘慈欣)": np.vstack(list(base.values())),
             "3人池(2032,无刘慈欣)": np.vstack([base[a] for a in ("何夕", "王晋康", "韩松")])}
    res = {}
    for pname, Hall in pools.items():
        mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
        dd = lambda X: float(np.linalg.norm((X.mean(0) - mu) / sd))  # noqa: E731
        print("\n=== 参照池：%s ===" % pname)
        rows = {"author": {}, "han_regions": [], "machine": {}}
        for a in ("何夕", "王晋康", "韩松", "刘慈欣"):
            rows["author"][a] = dd(base[a])
            print("  %-4s 聚合(n=%4d) |d| %.3f" % (a, len(base[a]), rows["author"][a]))
        for i in range(4):
            v = dd(han480[i * 120:(i + 1) * 120])
            rows["han_regions"].append(v)
            print("  韩松 blk%d(n=120) |d| %.3f" % (i, v))
        for tag, xs in sorted(bytag.items()):
            rows["machine"][tag] = dd(np.array(xs, float))
            print("  机器 %-14s |d| %.3f" % (tag, rows["machine"][tag]))
        hv = rows["han_regions"]
        mv = list(rows["machine"].values())
        print("  ⇒ 韩松 4 段 [%.3f, %.3f] 极差 %.3f ｜ 机器 [%.3f, %.3f] 均值 %.3f"
              % (min(hv), max(hv), max(hv) - min(hv), min(mv), max(mv), np.mean(mv)))
        rows["han_min"], rows["han_max"] = min(hv), max(hv)
        rows["machine_min"], rows["machine_max"] = min(mv), max(mv)
        rows["machine_mean"] = float(np.mean(mv))
        n_below = sum(1 for v in mv if v < min(hv))
        n_inside = sum(1 for v in mv if min(hv) <= v <= max(hv))
        rows["machine_below_all_han"] = n_below
        rows["machine_inside_han"] = n_inside
        print("  ⇒ 低于韩松每一段的机器批：%d/4；落在韩松区间内：%d/4" % (n_below, n_inside))
        res[pname] = rows

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
