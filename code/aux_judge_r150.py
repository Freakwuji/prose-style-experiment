# -*- coding: utf-8 -*-
"""辅助侧 · 独立复核 R101：配对盲评（不碰主会话产物）。

arms:
  R150AA  同文对照（两侧同一段，看判者是否默认选 A）
  R150F   全文：evals/blind/r6/src/s{1,2}.txt（真人）vs results/samples_r97/s{1,2}n12.md（R101）
  R150S   人类在 h6 页面上实际看到的截断版（results/eval_texts_h6/*）
判者：官方 DeepSeek（缺省路由），temperature=0，cap=512，reasoning_effort=none。
缓存写 results/aux_r150.json（独立文件，避免与主会话共用 program_r53.json 时互相覆盖）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r150.json"

H = P.FRAMES["H"]
REAL = [ROOT / "evals/blind/r6/src/s1.txt", ROOT / "evals/blind/r6/src/s2.txt"]
R101 = [ROOT / "results/samples_r97/s1n12.md", ROOT / "results/samples_r97/s2n12.md"]
SEEN_R = [ROOT / "results/eval_texts_h6/human_s1.md", ROOT / "results/eval_texts_h6/human_s2.md"]
SEEN_G = [ROOT / "results/eval_texts_h6/r101_s1.md", ROOT / "results/eval_texts_h6/r101_s2.md"]
REPS = 4


def txt(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def aa(doc) -> None:
    """A/A 同文：两侧放同一段。若选 A 明显多于 50%，说明仍有位置默认。"""
    for i, p in enumerate(REAL + R101):
        t = txt(p)
        for rep in range(2):
            k = f"aa{i}|rep{rep}"
            if P.get(doc, "R150AA", k) is not None:
                continue
            prompt = f"{H}\n\n【A】\n{t}\n\n【B】\n{t}"
            P.put(doc, "R150AA", k, {"pick": P.letter(P.ask(prompt, cap=512, effort="none"))})
    rows = [v["pick"] for v in doc["data"].get("R150AA", {}).values() if isinstance(v, dict)]
    n, a = len(rows), rows.count("A")
    print(f"\n=== R150AA 同文对照 ===\n  A={a} B={rows.count('B')} 失败={n - a - rows.count('B')} n={n} A占比={a / max(n, 1):.1%}")


def full(doc) -> None:
    pairs = [(f"h{i}r{rep}", txt(REAL[i]), txt(R101[i])) for i in range(2) for rep in range(REPS)]
    P.run(doc, "R150F", pairs, {"H": H}, "deepseek-flash", "真人·刘慈欣（r6 全文）")


def seen(doc) -> None:
    pairs = [(f"h6{i}r{rep}", txt(SEEN_R[i]), txt(SEEN_G[i])) for i in range(2) for rep in range(2)]
    P.run(doc, "R150S", pairs, {"H": H}, "deepseek-flash", "真人（h6 所见截断版）")


def win(doc) -> None:
    """等长窗口臂：两侧各取 480 字窗口（与历史 harness 同规格），
    用来给位置偏置留出余量——A/A 已显示整篇长文本会饱和到 100% 选 A。"""
    pairs = []
    for i in range(2):
        wr = P.windows(txt(REAL[i]), 2, 480)
        wg = P.windows(txt(R101[i]), 2, 480)
        for j in range(min(len(wr), len(wg))):
            pairs.append((f"w{i}w{j}", wr[j], wg[j]))
    P.run(doc, "R150W", pairs, {"H": H}, "deepseek-flash", "真人（480 字窗口）")


def aaw(doc) -> None:
    """同文对照的第二档：480 字窗口（与 R150W 同规格），检验默认 A 是否随文本长度减弱。"""
    wins = P.windows(txt(REAL[0]), 2, 480) + P.windows(txt(R101[0]), 2, 480)
    for i, t in enumerate(wins):
        k = f"aaw{i}"
        if P.get(doc, "R150AAW", k) is not None:
            continue
        prompt = f"{H}\n\n【A】\n{t}\n\n【B】\n{t}"
        P.put(doc, "R150AAW", k, {"pick": P.letter(P.ask(prompt, cap=512, effort="none")),
                                  "chars": len(t)})
    rows = [v["pick"] for v in doc["data"].get("R150AAW", {}).values() if isinstance(v, dict)]
    n, a = len(rows), rows.count("A")
    print(f"\n=== R150AAW 同文对照（480 字窗口）===\n  A={a} B={rows.count('B')} n={n} A占比={a / max(n, 1):.1%}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    doc = P.load()
    for name, fn in (("aa", aa), ("full", full), ("seen", seen), ("win", win), ("aaw", aaw)):
        if cmd in ("all", name):
            fn(doc)
