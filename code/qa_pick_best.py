# -*- coding: utf-8 -*-
"""`plans/547`：**逐稿择优**（0 calls）——在两版稿子里按**预先写死的规则**挑一版写进新臂。

规则（`plans/547` §二，跑之前定死，不许事后改）：
  score = (是否严格, 是否在带内, −|O3c − 58.7|)
  逐字段比较取大者；完全相同时取 `--prefer-a` 指定的那一臂（默认 A=源版）。

为什么需要：`plans/546` 的 40 篇条件重做里，**有的变好（回带 15 篇）、有的变坏（`O3c` −8.3、或被冲到 +44.5 越过上沿）**。
两版都在手上 ⇒ **按规则逐稿挑**，不需要再花一次调用。

用法：
  python -X utf8 code/qa_pick_best.py --arm-a a_qwf_c3list_q4_s3 --arm-b a_qwf_cond2_q4_s3 \
      --dst-tag a_qwf_pick_q4_s3 --window "600,900"
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import cue_detect as CD            # noqa: E402
import gen_pool_n19 as G           # noqa: E402

BASE = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26
CENTER = (LO + HI) / 2.0           # 58.695


def opt(name: str, default: str) -> str:
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    for a in sys.argv:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def score(t: str, lo_len: int, hi_len: int):
    cjk = G.CJK(t)
    len_ok = lo_len <= cjk <= hi_len
    seams = CD.cue_c3(t)[0]
    o3c = BS.feat(t)["O3c"]
    in_band = LO <= o3c <= HI
    strict = len_ok and seams == 0 and in_band
    return (1 if strict else 0, 1 if in_band else 0, -abs(o3c - CENTER)), dict(
        cjk=cjk, seams=seams, o3c=round(o3c, 2), in_band=in_band, strict=strict)


def main() -> int:
    arm_a = opt("--arm-a", "a_qwf_c3list_q4_s3")
    arm_b = opt("--arm-b", "a_qwf_cond2_q4_s3")
    dst_tag = opt("--dst-tag", "a_qwf_pick_q4_s3")
    lo_len, hi_len = [int(x) for x in opt("--window", "600,900").split(",")]

    a_dir, b_dir, dst = BASE / arm_a, BASE / arm_b, BASE / dst_tag
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(a_dir.glob("s*c*.md"))
    if not files:
        raise SystemExit("A 臂没有稿子：%s" % a_dir)

    rows, pick_b = [], 0
    for f in files:
        ta = f.read_text(encoding="utf-8-sig").strip()
        fb = b_dir / f.name
        if not fb.exists():
            raise SystemExit("B 臂缺稿：%s" % fb)
        tb = fb.read_text(encoding="utf-8-sig").strip()
        sa, ia = score(ta, lo_len, hi_len)
        sb, ib = score(tb, lo_len, hi_len)
        take_b = sb > sa
        if sb == sa:
            take_b = opt("--prefer-a", "1") == "0"
        text, info, who = (tb, ib, "B") if take_b else (ta, ia, "A")
        (dst / f.name).write_text(text, encoding="utf-8")
        pick_b += int(take_b)
        rows.append((f.name, who, ia, ib))
        (dst / (f.name + ".meta.json")).write_text(json.dumps(
            {"pick": who, "arm_a": arm_a, "arm_b": arm_b, "chosen": info},
            ensure_ascii=False, indent=1), encoding="utf-8")

    print("%s：%d 篇；选 B %d 篇、选 A %d 篇" % (dst_tag, len(rows), pick_b, len(rows) - pick_b))
    # 只打印两版判定不同的稿子，便于人工核对规则行为
    diff = [r for r in rows if (r[2]["strict"] != r[3]["strict"]) or (r[2]["in_band"] != r[3]["in_band"])]
    print("两版判定不同：%d 篇" % len(diff))
    for name, who, ia, ib in diff:
        print("  %-11s 选 %s ｜A: 带内%d 严格%d O3c%5.1f C3=%d ｜B: 带内%d 严格%d O3c%5.1f C3=%d"
              % (name, who, ia["in_band"], ia["strict"], ia["o3c"], ia["seams"],
                 ib["in_band"], ib["strict"], ib["o3c"], ib["seams"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
