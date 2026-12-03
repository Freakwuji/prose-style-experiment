# -*- coding: utf-8 -*-
"""池票的「按变体贴着看」视图：票数分布、饱和率、理由标签、判断用时。

为什么单独一个脚本（不改 `pool_report.py`）：
- `pool_report.py` 出的是**判决口径**（装置胜率 + Wilson + 预注册门槛），
  `pool_bc_vs_votes.py` 出的是**预注册的关联检验**；两者都不该塞进描述性统计。
- 本脚本只做**描述**：够不够饱和、理由分布在哪些轴、哪几组值得深评。
  **不产生任何判决结论，也不进预注册。**

三个读数（都只描述）：
1. **变体覆盖**：哪个变异（=哪一组装置×场景切片）有票、几个组、n 多少；
   池的结构是「一个变体 10 组、同一格」，所以变体就是"票是否集中在单格"的可见化。
2. **饱和率**：n≥2 的组里，机器票为 0 的占比。这个数字直接说明选择题还有没有分辨力。
3. **理由标签分布**（`eval_answers.why`，2026-12-03 起采集）：把「一眼假」拆成可计数
   的轴，用来回答「仪器的 13 轴之外，人到底在看什么」。

用法：
    python -X utf8 code/pool_why.py             # 打印
    python -X utf8 code/pool_why.py --json      # 另存 results/pool_why.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of  # noqa: E402
from h6_summary import resolve  # noqa: E402

WAVES = (("pool_index.json", "eval_keys"),
         ("pool_index_v2.json", "eval_keys_v2"),
         ("pool_index_v3.json", "eval_keys_v3"))


def load_all():
    idx, keys = {}, {}
    for ifile, kdir in WAVES:
        p = ROOT / "results" / ifile
        if p.exists():
            idx.update(json.loads(p.read_text(encoding="utf-8"))["index"])
        for f in (ROOT / "results" / kdir).glob("pool*_v*.json"):
            keys.update(json.loads(f.read_text(encoding="utf-8")))
    return idx, keys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    idx, keys = load_all()
    rows = rows_of("select tag,uid,item,pick,ord,ms,why,note_a,note_b,created_at "
                   "from eval_answers where tag like 'pool%' order by created_at")
    print("池票 %d 条 / %d 人 / 组 %d 个（答案键 %d，池条目 %d）"
          % (len(rows), len({r["uid"] for r in rows}),
             len({r["item"] for r in rows}), len(keys), len(idx)))

    per_item = defaultdict(Counter)
    bad = 0
    for r in rows:
        if r["item"] not in keys:
            bad += 1
            continue
        try:
            arm = resolve(keys, r["item"], (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except (KeyError, ValueError):
            bad += 1
            continue
        per_item[r["item"]]["机器" if arm != "人类" else "人类"] += 1
    if bad:
        print("⚠ %d 条票的 item/pick 与答案键对不上，已跳过" % bad)

    # ① 变体覆盖
    by_tag = defaultdict(Counter)
    by_var = defaultdict(Counter)
    for r in rows:
        by_tag[r["tag"]]["票"] += 1
        var = r["item"].split("p")[0] if "p" in r["item"] else r["item"]
        by_var[var]["票"] += 1
    print("\n== 按变体（票是否集中在单格）")
    print("%-8s %4s %4s %6s %s" % ("变体", "组", "票", "n/组", "装置/场景"))
    for var, c in sorted(by_var.items()):
        items = [it for it in per_item if it.startswith(var + "p")]
        meta = idx.get(items[0], {}) if items else {}
        ns = sorted({sum(per_item[it].values()) for it in items})
        devs = Counter(idx.get(it, {}).get("device", "?") for it in items)
        scs = Counter(idx.get(it, {}).get("scene", "?") for it in items)
        print("%-8s %4d %4d %6s %s / %s"
              % (var, len(items), c["票"], "/".join(map(str, ns)) or "-",
                 ",".join("%s×%d" % (k, v) for k, v in devs.items()) or "?",
                 ",".join("%s×%d" % (k, v) for k, v in scs.items()) or "?"))

    # ② 饱和率
    ns2 = {it: c for it, c in per_item.items() if sum(c.values()) >= 2}
    sat = [it for it, c in ns2.items() if c["机器"] == 0]
    m = sum(c["机器"] for c in per_item.values())
    h = sum(c["人类"] for c in per_item.values())
    print("\n== 饱和（描述，不参与判决）")
    print("合计 机器 %d / 人类 %d（人类被选 %.0f%%）" % (m, h, 100 * h / max(m + h, 1)))
    print("n≥2 的组 %d 个，其中机器 0 票（全选人类）%d 个 = %.0f%%"
          % (len(ns2), len(sat), 100 * sat.__len__() / max(len(ns2), 1)))
    if ns2 and len(sat) == len(ns2):
        print("  ⚠ 本轮所有可比较的组都是「机器 0 票」：选择题在这批装置上已饱和，")
        print("    继续加量只会得到更多 0/n，给不出组间方差（见回执 §11.5 的读数）。")

    # ③ 理由标签
    why = Counter((r["why"] or "").strip() for r in rows if (r.get("why") or "").strip())
    print("\n== 理由标签（判者侧之外的新通道，2026-12-03 起采集）")
    if why:
        tot = sum(why.values())
        for k, v in why.most_common():
            print("  %-14s %3d  %4.0f%%" % (k, v, 100 * v / tot))
        print("  勾选率 %.0f%%（%d/%d 条判断）" % (100 * tot / len(rows), tot, len(rows)))
    else:
        print("  还没有标签（列已加；页面已上线，下一位评者起就会有）")

    # ④ 判断用时
    ms = sorted(int(r["ms"] or 0) for r in rows if r.get("ms"))
    if ms:
        print("\n== 判断用时（读到点选，不含勾标签）")
        print("  中位 %.1fs / P90 %.1fs / 最快 %.1fs"
              % (ms[len(ms) // 2] / 1000.0, ms[int(len(ms) * .9) - 1] / 1000.0, ms[0] / 1000.0))
        fast = sum(1 for x in ms if x < 3000)
        print("  <3 秒的 %d/%d 条（%.0f%%）—— 越快越说明不是「分辨」而是「认出来」"
              % (fast, len(ms), 100 * fast / len(ms)))

    if a.json:
        out = {"rows": len(rows), "people": len({r["uid"] for r in rows}),
               "groups": len(per_item), "bad": bad,
               "machine": m, "human": h,
               "saturated_groups": len(sat), "comparable_groups": len(ns2),
               "by_tag": {k: dict(v) for k, v in by_tag.items()},
               "by_variant": {k: dict(v) for k, v in by_var.items()},
               "why": dict(why),
               "ms_median": (ms[len(ms) // 2] if ms else None)}
        (ROOT / "results" / "pool_why.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/pool_why.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
