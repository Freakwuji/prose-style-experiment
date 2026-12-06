"""**人类语料特征溯源核对**：`qq_human_vs_gen2.json`（2706 块）的数值，能否从原著独立重算出来。

动机（`plans/364`）：本仓库 **79 个原著 txt 里 37 个不是 UTF-8**（何夕全部是 GBK）。
主特征文件 `qq_human_vs_gen2.json` 的**构建脚本已不在 code/ 里**（无法追溯），
所以只能靠"独立重算 + 比均值"来验证它没有被 `errors="replace"` 静默毁掉。

做法：用 `qq_human_band.py` 同一套读取（utf-8 → utf-8-sig → gb18030 → utf-16）
与同一套 765 字窗口，重算三作者七轴均值/标准差，与台账值对比。

零生成成本（需重算约 15k 窗口特征，约 1–2 分钟）。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import read, windows  # noqa: E402

OUT = ROOT / "results" / "qq_human_provenance.json"
SRC = ROOT / "作品"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
PER_FILE = 6          # 抽样：每篇前 6 个窗口，够比均值


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    stored = defaultdict(list)
    for r in d["human"]:
        stored[r["w"].split("/")[0]].append(r["x"])
    print("=== 存档（%d 块）===" % len(d["human"]))
    for a, v in stored.items():
        m = np.array(v, float).mean(0)
        print("%-4s %5d 块  七轴均值 %s" % (a, len(v), " ".join("%.2f" % x for x in m)))

    print("\n=== 从原著抽样重算（每篇前 %d 个 765 字窗口）===" % PER_FILE)
    mine = defaultdict(list)
    nfiles = defaultdict(int)
    for p in sorted(SRC.rglob("*.txt")):
        nm = str(p)
        for a in stored:
            if a in nm:
                nfiles[a] += 1
                for seg in windows(read(p))[:PER_FILE]:
                    ft = B.feat(seg)
                    mine[a].append([ft[k] for k in AX])
    ok = True
    for a in stored:
        if not mine[a]:
            print("%-4s 重算 0 窗口 ❌" % a)
            ok = False
            continue
        m = np.array(mine[a], float).mean(0)
        ms = np.array(stored[a], float).mean(0)
        rel = np.abs(m - ms) / np.maximum(np.abs(ms), 1e-6)
        worst = int(np.argmax(rel))
        flag = "✅" if rel.max() < 0.15 else ("⚠️" if rel.max() < 0.35 else "❌")
        print("%-4s %2d 篇 %4d 窗口  最大偏差 %-5s 轴=%s 重算 %.2f vs 存档 %.2f"
              % (a, nfiles[a], len(mine[a]), flag, AX[worst], m[worst], ms[worst]))
        if rel.max() >= 0.35:
            ok = False

    print("\n=== 结论 ===")
    print("存档七轴与原著重算一致 ⇒ 特征未被编码损坏" if ok
          else "⚠️ 存在大偏差 ⇒ 需逐块核对（可能是窗口抽样差异，也可能真损坏）")
    print("注意：抽样窗口（每篇前 %d）与存档分块不逐条对应，均值比较只对大偏差敏感。" % PER_FILE)
    OUT.write_text(json.dumps({a: {"stored_n": len(stored[a]),
                                   "mine_n": len(mine[a]),
                                   "stored_mu": [float(x) for x in np.array(stored[a], float).mean(0)],
                                   "mine_mu": [float(x) for x in np.array(mine[a], float).mean(0)]}
                               for a in stored}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
