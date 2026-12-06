"""**编码损坏会不会毁掉特征？** 决定性微测试（`plans/365`）。

问题：`qq_human_vs_gen2.json` 的构建脚本已不在仓库里，
无法证明它当年没有用 `errors="replace"` 读过 GBK 的何夕原著。

思路：同一篇何夕原著，分别用
  ① 正确解码（gb18030）
  ② 错误解码（utf-8 + errors="replace"，即那个 bug 的做法）
算七轴特征，看差异有多大。
若 ② 与 ① 差距巨大、且与存档值明显不符 ⇒ 存档不可能是 ② 的产物。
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
from qq_human_band import windows  # noqa: E402

AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    stored = np.array([r["x"] for r in d["human"] if r["w"].startswith("何夕")], float).mean(0)

    files = sorted((ROOT / "作品").rglob("*.txt"))
    hx = [p for p in files if "何夕" in str(p)]
    print("何夕原著 %d 篇；存档 570 块" % len(hx))
    p = hx[0]
    raw = p.read_bytes()
    good = raw.decode("gb18030", errors="strict")
    bad = raw.decode("utf-8", errors="replace")
    print("\n样本：%s" % p.name)
    print("  正确解码：汉字 %d，替换符 %d" % (len(CJK.findall(good)), good.count("\ufffd")))
    print("  错误解码：汉字 %d，替换符 %d" % (len(CJK.findall(bad)), bad.count("\ufffd")))

    print("\n%-5s %10s %10s %10s %8s" % ("轴", "正确解码", "replace解码", "存档均值", "①vs②"))
    wg, wb = windows(good)[:6], windows(bad)[:6]
    if not wb:
        print("  （replace 解码后已切不出合格窗口 ⇒ 该错误解码连语料都无法产出）")
        return 0
    fg = np.array([[B.feat(s)[k] for k in AX] for s in wg], float).mean(0)
    fb = np.array([[B.feat(s)[k] for k in AX] for s in wb], float).mean(0)
    for i, a in enumerate(AX):
        print("%-5s %10.2f %10.2f %10.2f %7.0f%%"
              % (a, fg[i], fb[i], stored[i], 100.0 * abs(fb[i] - fg[i]) / max(abs(fg[i]), 1e-6)))
    rel_bad = np.abs(fb - stored) / np.maximum(np.abs(stored), 1e-6)
    print("\nreplace解码 vs 存档：最大相对偏差 %.0f%%（轴 %s）"
          % (100 * rel_bad.max(), AX[int(np.argmax(rel_bad))]))
    print("窗口数：正确 %d / 错误 %d" % (len(wg), len(wb)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
