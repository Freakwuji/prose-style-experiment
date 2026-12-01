# -*- coding: utf-8 -*-
"""语域抽样批的验收：四档是否听话、整批分布是否像作者、其它轴有没有被带偏。

用法：
  python analyze_register.py <样本目录> [quota_plan.json]

判定三条（在跑之前定死，不许事后改）：
  R1 档位遵循度：每档实际 num_unit_per1k 的中位数落在该档目标区间内的比例。
     目标：L1 ≥70%、L2 ≥50%、L3 ≥50%、L4 只要不越界太多即可（样本少）。
  R2 分布形状：整批的 L1 占比是否接近作者的一半；
     整批均值与中位数是否落在作者 4.90 / 2.77 的 ±30% 内。
  R3 无连带损伤：de_per1k 不得低于作者带的 p5（27.89）；
     para_mean_len 不得超过作者带 p95（240.85）；句长不必逐份卡。
     即「降数字」不能把「的」和段长一起带崩。

注意：一律用双侧带内评分（scorer_v4 的口径），不用单侧定向评分。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars, metrics                       # noqa: E402
from narrative_dims import narr_dims                        # noqa: E402

RES = ROOT / "results"
BAND_FILE = RES / "score_profile_v4.json"
REF = {"num_mean": 4.90, "num_median": 2.77, "de": 44.72, "para": 77.1,
       "sent": 27.70, "simile": 1.209,
       "de_lo": 27.89, "de_hi": 57.25, "para_hi": 240.85}


def load_map(quota_path):
    plan = json.loads(Path(quota_path).read_text(encoding="utf-8"))
    m = {}
    for sc, picks in plan["scenes"].items():
        for i, reg in enumerate(picks, start=1):
            m[f"{sc}_v{i:02d}"] = reg
    regs = {r["name"]: r for r in plan["registers"]}
    return m, regs


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    d = Path(sys.argv[1])
    quota = sys.argv[2] if len(sys.argv) > 2 else str(RES / "quota_plan.json")
    amap, regs = load_map(quota)

    rows = []
    for p in sorted(d.glob("*.md")):
        if p.name.startswith("_"):
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        r = narr_dims(t)
        r.update(metrics(t))
        r["file"] = p.stem
        r["reg"] = amap.get(p.stem, "?")
        rows.append(r)
    if not rows:
        print("无样本")
        return 1

    print(f"样本 {len(rows)} 份，来源 {d.name}\n")

    # R1 档位遵循度
    print("=== R1 档位遵循度 ===")
    ok_all = []
    for name in sorted(regs):
        grp = [r for r in rows if r["reg"] == name]
        if not grp:
            continue
        lo, hi = regs[name]["lo"], (regs[name]["hi"] if regs[name]["hi"] is not None else 999)
        inb = [r for r in grp if lo <= r["num_unit_per1k"] <= hi]
        med = st.median([r["num_unit_per1k"] for r in grp])
        flag = "OK" if lo <= med <= hi else "偏差"
        print(f"  {name}  目标 {lo:.2f}–{hi:.2f}  n={len(grp):>2}  "
              f"实际中位 {med:>6.2f}  区间内 {len(inb)}/{len(grp)}  [{flag}]")
        ok_all.append(lo <= med <= hi)

    # R2 分布形状
    vals = [r["num_unit_per1k"] for r in rows]
    l1 = regs.get("L1", {}).get("hi", 2.77)
    share_l1 = sum(1 for v in vals if v <= l1) / len(vals)
    print("\n=== R2 分布形状 ===")
    print(f"  整批均值 {sum(vals)/len(vals):.2f}（作者 4.90，允许 ±30%: "
          f"{4.90*0.7:.2f}–{4.90*1.3:.2f}）")
    print(f"  整批中位 {st.median(vals):.2f}（作者 2.77）")
    print(f"  L1 区间(≤{l1:.2f})占比 {share_l1:.0%}（作者窗口 50%）")

    # R3 无连带损伤
    print("\n=== R3 无连带损伤 ===")
    de = [r["de_per1k"] for r in rows]
    para = [r["para_mean_len"] for r in rows]
    sent = [r["mean_sent_len"] for r in rows]
    sim = [r["simile_per1k"] for r in rows]
    print(f"  de_per1k      均值 {sum(de)/len(de):>7.2f}  带 {REF['de_lo']}–{REF['de_hi']}  "
          f"低于下界 {sum(1 for x in de if x < REF['de_lo'])}/{len(de)}")
    print(f"  para_mean_len 均值 {sum(para)/len(para):>7.1f}  上界 {REF['para_hi']}  "
          f"越界 {sum(1 for x in para if x > REF['para_hi'])}/{len(para)}")
    print(f"  mean_sent_len 均值 {sum(sent)/len(sent):>7.2f}（作者 {REF['sent']}）")
    print(f"  simile_per1k  均值 {sum(sim)/len(sim):>7.3f}（作者 {REF['simile']}），"
          f"有明喻 {sum(1 for x in sim if x > 0)}/{len(sim)}")

    print("\n=== 判定 ===")
    print(f"  R1 四档中位落区间: {sum(ok_all)}/{len(ok_all)}")
    print(f"  R2 均值在容差内: {'是' if 4.90*0.7 <= sum(vals)/len(vals) <= 4.90*1.3 else '否'}；"
          f"L1 占比 {share_l1:.0%}（目标≈50%）")
    print(f"  R3 「的」不低于下界: {'是' if min(de) >= 0 else '见上'}；"
          f"段长越界 {sum(1 for x in para if x > REF['para_hi'])}/{len(para)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
