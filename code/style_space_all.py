#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把四类语料放进同一把尺子：作者 / 刘慈欣 / 7 本网文 / 游戏说明文（原神·星铁）/ AI 样本。

做法：所有距离统一用**作者整章基线的 σ**（跨语料 σ 不可比，见 §4.11），只让 μ 不同。
输出：results/style_space.json（在原有键上追加 reference_kinds / genre_band，不破坏既有断言）。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
MAIN = json.loads((R / "baseline.json").read_text(encoding="utf-8"))
LIU = json.loads((R / "corpus_liu.json").read_text(encoding="utf-8"))
WEN = json.loads((R / "corpus_webnovels.json").read_text(encoding="utf-8"))
EXTRA = json.loads((R / "corpus_extra.json").read_text(encoding="utf-8"))
SS = json.loads((R / "style_space.json").read_text(encoding="utf-8"))
METRICS = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_per1k"]

AU = MAIN["chapters"]
MU, SG = AU["mu"], AU["sigma"]


def d_common(mu):
    zs = {k: abs(mu[k] - MU[k]) / SG[k] for k in METRICS}
    return sum(zs.values()) / len(zs), zs


def row(name, kind, mu, extra=None):
    d, zs = d_common(mu)
    out = {"name": name, "kind": kind, "mu": {k: round(mu[k], 3) for k in METRICS},
           "distance_to_author": round(d, 4),
           "z_vs_author": {k: round(v, 2) for k, v in zs.items()}}
    if extra:
        out.update(extra)
    return out


refs = []
# 作者自己（参照点）
refs.append(row("作者 8 章", "作者", MU))
# 刘慈欣
liu_mu = LIU["baselines"]["works"]["mu"]
refs.append(row("刘慈欣 41 部", "小说·科幻", liu_mu, {"works": LIU["n_works"], "chars": LIU["total_chars"]}))
# 7 本网文
for fname, info in WEN["novels"].items():
    refs.append(row(fname.replace(".txt", ""), "小说·网文", info["windows"]["mu"],
                    {"chars": info["chars_clean"], "windows": info["windows_used"]}))
# 游戏说明文
for key, label in (("gi", "原神文本"), ("hsr", "星铁书籍")):
    if key in EXTRA:
        b = EXTRA[key]["baselines"]["windows"]
        refs.append(row(label, "说明文·游戏", b["mu"],
                        {"files": EXTRA[key]["n_files"], "chars": EXTRA[key]["total_chars"],
                         "windows": b.get("n_windows")}))
# AI 样本池：从三批结果里现算（不写死）
_samples = []
for fn in ("results.json", "results_m2.json", "results_m3.json"):
    _d = json.loads((R / fn).read_text(encoding="utf-8"))
    _samples += [s["metrics"] for s in _d["samples"] if s.get("status") == "ok"]
ai_pool = {k: sum(s[k] for s in _samples) / len(_samples) for k in METRICS}
refs.append(row("AI 生成（%d 份池化）" % len(_samples), "AI", ai_pool))

# 网文体裁带：7 本网文每项指标的 min–max
wen_rows = [r for r in refs if r["kind"] == "小说·网文"]
band = {k: [round(min(r["mu"][k] for r in wen_rows), 3), round(max(r["mu"][k] for r in wen_rows), 3)]
        for k in METRICS}


def pos(mu):
    """AI / 作者 相对体裁带的位置：低于带 / 带内 / 高于带。"""
    res = {}
    for k in METRICS:
        lo, hi = band[k]
        v = mu[k]
        res[k] = "low" if v < lo else ("high" if v > hi else "in")
    return res


SS["reference_kinds"] = refs
SS["genre_band"] = {"source": "7 本热门网文（窗口口径）", "band": band,
                    "author_position": pos(MU), "ai_position": pos(ai_pool)}
SS["note_v2"] = "距离统一用作者整章 σ；reference_kinds 把作者/刘慈欣/网文/说明文/AI 放同一把尺子"
(R / "style_space.json").write_text(json.dumps(SS, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"{'语料':22s}{'类别':12s}{'距离':>8s}  句长   引号  破折号  字数")
for r in refs:
    m = r["mu"]
    print(f"{r['name']:22s}{r['kind']:12s}{r['distance_to_author']:8.4f}  "
          f"{m['mean_sent_len']:5.2f} {m['quote_per1k']:6.2f} {m['dash_per1k']:7.2f}  {r.get('chars','')}")
print("\n体裁带（7 本网文）:", json.dumps(band, ensure_ascii=False))
print("作者位置:", SS["genre_band"]["author_position"])
print("AI 位置:  ", SS["genre_band"]["ai_position"])
