# -*- coding: utf-8 -*-
"""判官体检：把「判官是否按位置/标签作答」做成可复用检查（带恒等式自检）。

背景：P165（qwen-flash，600 次）出现「乙率两顺序几乎相同（0.3633 / 0.3700）、准确率却随顺序整体翻转
（0.3633 / 0.6300）」的现象。此前这个判断只写在正文里，没有脚本、没有机器判定。

⚠️ **必须自己先说清的恒等式**（否则就是把同一事实说成两套口径）：
本设计的 2AFC 里，「正确段放在哪一侧」由 `order` 决定，因此
    P(pick=乙 | order=MH) ≡ acc(MH)        （MH 下乙侧就是正确段）
    P(pick=乙 | order=HM) ≡ 1 − acc(HM)    （HM 下乙侧是错误段）
⇒ 「乙率差」不是独立于准确率的证据，它是 `acc(MH) + acc(HM) − 1` 的另一种写法。
本脚本**显式验证**这两条恒等式（残差应 ≈0），并只用下面两个量做判定：

- `acc_mean = (acc(MH)+acc(HM))/2`：判官是否真的读出了文本（0.5 = 无信息）；
- `acc_gap  = acc(MH)−acc(HM)`：答案是否只是位置的函数。

判定：`positional`（按位置/常数标签作答）⇔ **|acc_gap| ≥ FLIP_LARGE 且 |acc_mean − 0.5| ≤ NO_INFO_BAND**。
另报 `pick_yi_all`（两顺序合计的乙率）作为**标签偏好**的描述量，不参与判定。

输出：results/qq_judge_health.json
跑法：python -X utf8 code/qq_judge_health.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_judge_health.json"

BATCHES = [
    ("P153", "results/qq_p153_rank5.json"),
    ("P154", "results/qq_p154_items20.json"),
    ("P155", "results/qq_p155_xauthor.json"),
    ("P158", "results/qq_p158_abs.json"),
    ("P159", "results/qq_p159_abs.json"),
    ("P161", "results/qq_p161_abs.json"),
    ("P162", "results/qq_p162_abs.json"),
    ("P163", "results/qq_p163_abs.json"),
    ("P165", "results/qq_p165_pilot_qwenflash.json"),
    ("P166", "results/qq_p166_pilot_glm.json",  # 换族第三判官（glm，天花板）
     ),
    ("C1", "results/qq_c1_judge.json"),          # 文本层等长插删（plans/930，非八批）
]

FLIP_LARGE = 0.15     # |acc(MH)−acc(HM)| ≥ 0.15 ⇒ 答案主要是位置的函数
NO_INFO_BAND = 0.10   # |acc_mean − 0.5| ≤ 0.10 ⇒ 平均而言没有读出信息
IDENT_TOL = 0.02      # 恒等式残差容忍（记录是离散的，逐批应精确相等；留一点余量给字段缺失）


def load(path):
    d = json.loads((ROOT / path).read_text(encoding="utf-8"))
    rec = d["records"]
    return [dict(v, _k=k) for k, v in rec.items()] if isinstance(rec, dict) else rec


def main() -> int:
    out = {
        "_note": ("判官体检。恒等式：P(乙|MH) ≡ acc(MH)、P(乙|HM) ≡ 1−acc(HM) ⇒ 乙率差不是独立证据；"
                  "判定只用 acc_mean 与 acc_gap。阈值 FLIP_LARGE=%.2f、NO_INFO_BAND=%.2f 写死在脚本里，"
                  "改阈值必须改本文件并重跑。" % (FLIP_LARGE, NO_INFO_BAND)),
        "batches": {},
    }
    rows = []
    worst_id = 0.0
    for name, path in BATCHES:
        p = ROOT / path
        if not p.exists():
            out["batches"][name] = {"status": "missing", "file": path}
            continue
        rec = load(path)
        mh = [r for r in rec if r.get("order") == "MH"]
        hm = [r for r in rec if r.get("order") == "HM"]
        acc = lambda xs: (sum(1 for r in xs if r.get("correct")) / len(xs)) if xs else None
        yi = lambda xs: (sum(1 for r in xs if r.get("pick") == "乙") / len(xs)) if xs else None
        a_mh, a_hm = acc(mh), acc(hm)
        y_mh, y_hm, y_all = yi(mh), yi(hm), yi(rec)
        gap = a_mh - a_hm
        mean = (a_mh + a_hm) / 2
        # 恒等式残差（自检）
        r1 = abs(y_mh - a_mh)          # P(乙|MH) vs acc(MH)
        r2 = abs(y_hm - (1 - a_hm))    # P(乙|HM) vs 1−acc(HM)
        worst_id = max(worst_id, r1, r2)
        positional = abs(gap) >= FLIP_LARGE and abs(mean - 0.5) <= NO_INFO_BAND
        d = {
            "file": path, "n": len(rec), "n_mh": len(mh), "n_hm": len(hm),
            "acc_mh": round(a_mh, 4), "acc_hm": round(a_hm, 4),
            "acc_gap_mh_minus_hm": round(gap, 4),
            "acc_mean": round(mean, 4),
            "pick_yi_mh": round(y_mh, 4), "pick_yi_hm": round(y_hm, 4),
            "pick_yi_all": round(y_all, 4),
            "identity_residual": [round(r1, 6), round(r2, 6)],
            "verdict": "positional" if positional else "not_positional",
            "verdict_rule": ("positional ⇔ |acc(MH)−acc(HM)| ≥ %.2f 且 |acc_mean − 0.5| ≤ %.2f"
                             % (FLIP_LARGE, NO_INFO_BAND)),
        }
        out["batches"][name] = d
        rows.append((name, len(rec), a_mh, a_hm, gap, mean, y_all, d["verdict"]))

    n_pos = sum(1 for r in rows if r[-1] == "positional")
    out["summary"] = {
        "n_batches": len(rows),
        "n_positional": n_pos,
        "positional_batches": [r[0] for r in rows if r[-1] == "positional"],
        "max_identity_residual": round(worst_id, 6),
        "identity_check": "pass" if worst_id <= IDENT_TOL else "fail",
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("%-5s %6s %8s %8s %9s %9s %9s  %s" %
          ("批", "n", "acc_MH", "acc_HM", "MH−HM", "acc_mean", "乙率(all)", "判定"))
    for r in rows:
        print("%-5s %6d %8.4f %8.4f %+9.4f %9.4f %9.4f  %s" % r)
    print("\n恒等式残差最大值 %.6f（%s）；乙率差**不**作为独立证据"
          % (worst_id, out["summary"]["identity_check"]))
    print("位置/常数标签作答：%s（%d/%d）"
          % (out["summary"]["positional_batches"] or "无", n_pos, len(rows)))
    print("已写 %s" % OUT)

    if out["summary"]["identity_check"] != "pass":
        print("❌ 恒等式残差超容忍，设计映射或字段有问题，先查数据再看判定")
        return 1
    if out["batches"].get("P165", {}).get("verdict") != "positional":
        print("❌ P165 未被判为 positional（正文 §3.6 主张该判官基本按位置作答）")
        return 1
    if n_pos != 1:
        print("⚠️ 有 %d 个批次被判 positional（正文只主张 P165）——请核对 §3.6 与 §8" % n_pos)
    # 其余批次逐批报，不写死「都明显高于 0.5」：acc_mean 可能高于、贴着、或**低于** 0.5，
    # 三者是三种不同的事，一律分开报（低于 0.5 意味着判官更常把机稿判成更像真人，
    # 那既不是「读出了文本」也不是「按位置作答」，别混）。
    high, band, below = [], [], []
    for r in rows:
        if r[0] == "P165":
            continue
        item = (r[0], round(r[5], 4))
        if abs(r[5] - 0.5) <= NO_INFO_BAND:
            band.append(item)
        elif r[5] > 0.5:
            high.append(item)
        else:
            below.append(item)
    print("✅ P165 = positional。其余 %d 批分三类：" % (len(rows) - 1))
    print("   ① acc_mean 明显高于 0.5（%d 批）：%s" % (len(high), high or "无"))
    print("   ② acc_mean 落在无信息带 |acc_mean−0.5| ≤ %.2f（%d 批）：%s"
          % (NO_INFO_BAND, len(band), band or "无"))
    print("   ③ acc_mean 明显**低于** 0.5（%d 批）：%s ⇒ 判官更常把机稿判为更像真人，"
          "优先怀疑判官层与人类对照段，而不是「文本没差别」。**2026-12-10 实测已排除窗池解释**（483b 的 K2 否证窗池差；同料重问同选率仅 0.550、acc 位移 −0.417）⇒ 归因须由校准批/复现探针给，本闸只报数不下结论" % (len(below), below or "无"))
    if band:
        print("   ⇒ 第②类只能写「该批未检出信号」，不得写「判官读出了文本」，"
              "也不得反过来说成「按位置作答」（体检未触发 ≠ 体检通过）")
    if below:
        print("   ⇒ 第③类的 Δ 仍是同窗配对，但**绝对 acc 不可与其他批互读**，"
              "且该批的灵敏度须先在校准批里查")
    return 0


if __name__ == "__main__":
    sys.exit(main())
