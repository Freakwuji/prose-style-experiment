# -*- coding: utf-8 -*-
"""段落级口径量「段末句一族」（样本只有 ~1000 字，凑不出带内的 1000 字窗口，
所以这里按**段**统计，不可与 L 带窗口口径直接混引；用于同一生成器下 c/t 两臂的对照）。

用法：python code/_arm_endofpara.py results/samples_r27/s1c.md results/samples_r27/s1t.md ...
     python code/_arm_endofpara.py --glob results/samples_r27/*c.md
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402


def paras(t: str) -> list[str]:
    """按空行/换行切段，丢掉过短的行（标题、空行）。"""
    out = []
    for blk in t.replace("\r\n", "\n").split("\n"):
        s = blk.strip()
        if len(G.CJK.findall(s)) >= 8:
            out.append(s)
    return out


def end_sent(p: str) -> str:
    """一段的最后一句（按句末标点切）。"""
    parts = [x for x in G.SENT.split(p) if x.strip()]
    return parts[-1].strip() if parts else p.strip()


def stat(path: Path) -> dict:
    t = G.read_any(path)
    ps = paras(t)
    short, pron, ends, lens = 0, 0, [], []
    for p in ps:
        e = end_sent(p)
        n = len(G.CJK.findall(e))
        ends.append(e)
        lens.append(n)
        if n < 10:
            short += 1
        if G.PRON_START.match(e):
            pron += 1
    n = max(len(ps), 1)
    body = [len(G.CJK.findall(s)) for s in G.SENT.split(t) if s.strip()]
    return {"file": path.name, "段数": len(ps),
            "段末<10字%": 100 * short / n, "段末主语起头%": 100 * pron / n,
            "段末句长中位": G.pct(lens, .5) if lens else 0,
            "全篇句长CV": (G.sd(body) / (sum(body) / len(body))) if len(body) > 1 else 0,
            "汉字": len(G.CJK.findall(t))}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    files: list[Path] = []
    for a in args:
        p = Path(a)
        if p.is_file():
            files.append(p)
    files.sort(key=lambda x: ("c" not in x.name, x.name))   # c 在前
    print(f"{'文件':<10}{'段数':>4}{'段末<10字%':>11}{'段末主语起头%':>13}"
          f"{'段末句长中位':>12}{'全篇句长CV':>10}{'汉字':>6}")
    rows = []
    for f in files:
        s = stat(f)
        rows.append(s)
        print(f"{s['file']:<10}{s['段数']:>4}{s['段末<10字%']:>11.1f}"
              f"{s['段末主语起头%']:>13.1f}{s['段末句长中位']:>12.1f}"
              f"{s['全篇句长CV']:>10.2f}{s['汉字']:>6}")
    for arm, key in (("对照 c（旧 prompt）", "c"), ("处理 t（新 prompt）", "t")):
        sel = [r for r in rows if f"_{key}" in r["file"].replace(".md", "")[-2:]
               or r["file"].replace(".md", "").endswith(key)]
        if not sel:
            continue
        print(f"\n{arm}：n={len(sel)}  "
              f"段末<10字% 中位 {G.pct([r['段末<10字%'] for r in sel], .5):.1f}  "
              f"段末主语起头% 中位 {G.pct([r['段末主语起头%'] for r in sel], .5):.1f}  "
              f"句长CV 中位 {G.pct([r['全篇句长CV'] for r in sel], .5):.2f}")
    print("\n⚠ 段落级口径：不可与 L 带（1000 字窗口）的百分位直接比数；"
          "它只用于同一生成器下 c/t 两臂的对照。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
