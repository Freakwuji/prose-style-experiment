# -*- coding: utf-8 -*-
"""双距离评估：与作者的距离 vs 与「人类重心」的距离。

第 34 条起的核心问题：
  按轴对齐会让文本靠近人类重心（= AI 所在处），还是靠近某个具体作者？
两个参照点都是固定画像：
  results/author_profile.json  —— 刘慈欣参考池（1342 窗口）
  results/human_centroid.json  —— HC3-Chinese 人类答案（5000 条，问答语域，仅作固定参照）

注意语域：重心来自问答语域，与小说不同域。因此**绝对不值得解读**，
只做同一批内的臂间比较（参照点固定，比较仍有效）。
"""
from __future__ import annotations

import json
import re
import sys
import statistics as st
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import check_ready, delta                      # noqa: E402
from metrics import n_chars, paragraphs                  # noqa: E402
from variance_metrics import var_dims                    # noqa: E402

RES = Path(__file__).resolve().parent.parent / "results"
HEAD = re.compile(r"^\s{0,3}#{1,6}\s+", re.M)
ENUM = re.compile(r"^\s*(?:[-*•]|\d+[.、)]|[（(]\d+[）)]|第[一二三四五六七八九十]+[、.])", re.M)
ENUM_CN = re.compile(r"^\s*[一二三四五六七八九十]+[、．.]", re.M)


def load(name: str):
    d = json.loads((RES / name).read_text(encoding="utf-8"))
    return d["vocab"], d["mu"], d["sd"]


def fmt_feats(t: str) -> dict:
    """排版型「八股」特征：小标题、分点、冒号、破折号。"""
    L = max(1, n_chars(t))
    lines = [x for x in t.splitlines() if x.strip()]
    n_head = len(HEAD.findall(t)) + len(ENUM_CN.findall(t))
    n_enum = len(ENUM.findall(t))
    return {
        "小标题/千字": n_head * 1000.0 / L,
        "分点行/千字": n_enum * 1000.0 / L,
        "冒号/千字": t.count("：") * 1000.0 / L,
        "破折号/千字": (t.count("——") + t.count("—")) * 1000.0 / L,
        "行数": len(lines),
        "段数": len(paragraphs(t)),
    }


def main() -> int:
    name, title = sys.argv[1], sys.argv[2]
    use_ready = "--no-ready" not in sys.argv
    d = RES / name
    mp = d / "_meta.json"
    if not mp.exists():
        mp = RES / name.replace("samples_", "prompts_") / "_meta.json"
    meta = json.loads(mp.read_text(encoding="utf-8"))

    if use_ready:
        problems = check_ready(d)
        if problems:
            print("!! 生成契约不通过：")
            for x in problems:
                print("   -", x)
            return 2

    av, am, asd = load("author_profile.json")
    cv, cm, csd = load("human_centroid.json")

    print("=" * 86)
    print(title)
    print(f"{'文件':<10}{'臂':>4}{'字数':>7}{'D作者':>8}{'D重心':>8}{'句长CV':>8}"
          f"{'MATTR':>7}{'小标题':>7}{'分点':>6}{'冒号':>6}")
    rows = {}
    for stem, info in meta.items():
        p = d / f"{stem}.md"
        if not p.exists():
            print(f"{stem:<10} 缺失")
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        v = var_dims(t)
        f = fmt_feats(t)
        da = delta(t, av, am, asd)
        dc = delta(t, cv, cm, csd)
        rows[stem] = dict(arm=info["arm"], scene=info.get("scene"), chars=n_chars(t),
                          da=da, dc=dc, cv=v["句长CV"], mattr=v["MATTR"], **f)
        r = rows[stem]
        print(f"{stem:<10}{r['arm']:>4}{r['chars']:>7}{da:>8.3f}{dc:>8.3f}"
              f"{r['cv']:>8.3f}{r['mattr']:>7.3f}{r['小标题/千字']:>7.2f}"
              f"{r['分点行/千字']:>6.2f}{r['冒号/千字']:>6.2f}")

    by = {}
    for r in rows.values():
        by.setdefault(r["arm"], []).append(r)
    print()
    for arm in sorted(by):
        v = by[arm]
        m = lambda k: st.median([x[k] for x in v])
        print(f"  {arm} n={len(v)}  字数 {m('chars'):.0f}  **D作者 {m('da'):.3f}**  "
              f"**D重心 {m('dc'):.3f}**  句长CV {m('cv'):.3f}  "
              f"小标题 {m('小标题/千字'):.2f}  分点 {m('分点行/千字'):.2f}")
    if len(by) == 2:
        a, b = sorted(by)
        print(f"\n  臂间差（{b} − {a}）：D作者 {st.median([x['da'] for x in by[b]]) - st.median([x['da'] for x in by[a]]):+.3f}"
              f"｜D重心 {st.median([x['dc'] for x in by[b]]) - st.median([x['dc'] for x in by[a]]):+.3f}"
              f"｜句长CV {st.median([x['cv'] for x in by[b]]) - st.median([x['cv'] for x in by[a]]):+.3f}")
        print("  同向 = 两个距离一起变大/变小；反向 = 离开重心却靠近作者（或相反）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
