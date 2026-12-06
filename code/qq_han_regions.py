"""P105 修正版：韩松 cap=480 区段 |d|（预注册 `plans/389`）。

修正两处：
  1. **`B.feat(s)` 只算一次**（旧写法 `[B.feat(s)[k] for k in AX]` 会每窗算 7 遍 ⇒ 白跑 2 小时）；
  2. **逐窗增量缓存** `results/qq_han_win_feats.json`，中断可续。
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

OUT = ROOT / "results" / "qq_han_regions.json"
CACHE = ROOT / "results" / "qq_han_win_feats.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
SRC = ROOT / "作品"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
W = 765
CAP = 480
BLK = 120


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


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


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    Hall = np.vstack(list(base.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    files = [p for p in sorted(SRC.rglob("*.txt")) if "韩松" in str(p)]
    print("韩松文件 %d 个：%s" % (len(files), [p.name for p in files]))
    if not files:
        print("❗找不到韩松语料")
        return 1
    txt = "\n".join(read(p) for p in files)
    ws = windows(txt)
    print("cap=%d 切出 %d 窗" % (CAP, len(ws)), flush=True)
    if len(ws) < 240:
        print("❗窗口不足 240")
        return 1

    done = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    F = []
    t0 = __import__("time").time()
    for i, s in enumerate(ws):
        key = str(i)
        if key in done:
            F.append(done[key])
            continue
        ft = B.feat(s)                      # ← 只算一次
        row = [ft[k] for k in AX]
        done[key] = row
        F.append(row)
        if i % 20 == 0:
            CACHE.write_text(json.dumps(done), encoding="utf-8")
            print("  特征 %d/%d（%.0fs）" % (i + 1, len(ws), __import__("time").time() - t0), flush=True)
    CACHE.write_text(json.dumps(done), encoding="utf-8")
    F = np.array(F, float)
    print("特征完成，用时 %.0fs" % (__import__("time").time() - t0), flush=True)

    def dd(X):
        return float(np.linalg.norm((X.mean(0) - mu) / sd))

    regs = []
    for i in range(len(F) // BLK):
        seg = F[i * BLK:(i + 1) * BLK]
        regs.append({"blk": i, "n": len(seg), "abs_d": dd(seg)})
        print("  韩松 blk%d n=%3d |d| %.3f" % (i, len(seg), regs[-1]["abs_d"]))

    M = json.loads(MC.read_text(encoding="utf-8"))
    bytag = {}
    for r in M:
        if r["scene"] == "s1":
            bytag.setdefault(r["tag"], []).append(r["x"])
    mach = []
    for tag, xs in sorted(bytag.items()):
        v = dd(np.array(xs, float))
        mach.append({"tag": tag, "n": len(xs), "abs_d": v})
        print("  机器 %-14s n=%3d |d| %.3f" % (tag, len(xs), v))

    vals = [r["abs_d"] for r in regs]
    mv = [r["abs_d"] for r in mach]
    print("\n韩松 %d 段：min %.3f max %.3f 极差 %.3f ｜ 机器：min %.3f max %.3f 均值 %.3f"
          % (len(vals), min(vals), max(vals), max(vals) - min(vals), min(mv), max(mv), np.mean(mv)))
    if min(vals) > max(mv):
        vd = "Z1 ✅ 韩松每一段都比机器更偏离 ⇒ 整体属性"
    elif min(vals) <= np.mean(mv):
        vd = "Z2 ❗ 存在段 ≤ 机器均值 ⇒ 2.959 是局部值"
    else:
        vd = "Z3 不确定（全部落在 [机器均值, 机器最大值]）"
    print("==> " + vd)

    OUT.write_text(json.dumps({"han_files": [p.name for p in files], "n_windows": len(ws),
                               "regions": regs, "machine": mach,
                               "han_min": min(vals), "han_max": max(vals),
                               "han_range": max(vals) - min(vals),
                               "machine_min": min(mv), "machine_max": max(mv),
                               "machine_mean": float(np.mean(mv)), "verdict": vd},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
