# -*- coding: utf-8 -*-
"""B 线 P3：句内高阶特征（`plans/364` 预注册的执行脚本，零调用）

两个特征（定义写死在 `plans/364` §一）：
  F1 分句数/句    = 每句按 [，、；] 切出的分句数（篇内均值）
  F2 O3w 句内咬合 = 句内**相邻分句**的实字集合 Jaccard，取**中位数**（与 O3c 同口径，只换单位）

判据（`plans/364` §三，写死）：Δ=均值(生成)−均值(人类)，MDE=2.8√(v/n+v/n)；
  |Δ|>MDE ⇒ 「生成与人类不同」；否则「未能证明不同」。

用法：
  python -X utf8 code/qa_intra.py                 # 跑并落盘 results/qa_intra.json
  python -X utf8 code/qa_intra.py --verify 0      # 重读 JSON 复核（0=全对才退出 0）
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K                       # noqa: E402
import band_twoside as BS                  # noqa: E402
from build_pool_specs import human_anchors  # noqa: E402

E_FILL = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
CL = re.compile(r"[，、；]")


def clauses(s: str) -> list[str]:
    return [c for c in CL.split(s) if K.hz(c)]


def f1_clauses_per_sent(text: str) -> float | None:
    ss = K.split_sents(text)
    if len(ss) < 3:
        return None
    return st.mean(len(clauses(s)) for s in ss)


def f2_o3w(text: str) -> float | None:
    vals = []
    for s in K.split_sents(text):
        cls = clauses(s)
        for a, b in zip(cls, cls[1:]):
            sa, sb = set(K.content(a)), set(K.content(b))
            if sa and sb:
                vals.append(len(sa & sb) / len(sa | sb))
    if len(vals) < 3:
        return None
    return st.median(vals)


def feats(text: str) -> dict:
    return {"F1": f1_clauses_per_sent(text), "F2": f2_o3w(text)}


def summarize(vals):
    xs = [v for v in vals if v is not None]
    if len(xs) < 3:
        return None
    return dict(n=len(xs), mean=st.mean(xs), sd=st.pstdev(xs) * (len(xs) / (len(xs) - 1)) ** 0.5,
                median=st.median(xs))


def cmp(gen, hum):
    if not gen or not hum:
        return None
    d = gen["mean"] - hum["mean"]
    mde = 2.8 * math.sqrt(gen["sd"] ** 2 / gen["n"] + hum["sd"] ** 2 / hum["n"])
    return dict(delta=d, mde=mde, z=(abs(d) / mde if mde else 0.0),
                differ=bool(mde and abs(d) > mde))


def gen_docs(scenes: list[int] | None = None):
    """E 配方的臂，按场景分组。"""
    out: dict[int, list[str]] = {}
    base = ROOT / "results" / "pool_n19"
    for d in sorted(base.glob("a_*")):
        if not d.is_dir() or re.search(r"v1|v2", d.name):
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        if not mp:
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        parts = [p for p in (meta.get("fill") or "").split(",") if p.strip()]
        if parts != E_FILL.split(","):
            continue
        files = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if not files:
            continue
        m = re.match(r"s(\d+)c", files[0].name)
        if not m:
            continue
        sc = int(m.group(1))
        if scenes and sc not in scenes:
            continue
        for f in files:
            out.setdefault(sc, []).append(f.read_text(encoding="utf-8-sig"))
    return out


def run() -> dict:
    res: dict = {"features": ["F1 clausulas_per_sent", "F2 O3w within-sentence jaccard median"],
                 "note": "plans/364; E-fill arms for generated; human_anchors() for human"}

    hum_texts = human_anchors()
    print("人类锚段：%d 条（何夕/王晋康/韩松，%s）" % (len(hum_texts), "build_pool_specs.human_anchors()"))
    hum = {"F1": summarize([feats(t)["F1"] for t in hum_texts]),
           "F2": summarize([feats(t)["F2"] for t in hum_texts])}
    res["human"] = hum

    gdocs = gen_docs()
    per_scene = {}
    print("\n生成侧（E 配方，按场景）：")
    for sc in sorted(gdocs):
        fs = [feats(t) for t in gdocs[sc]]
        g = {"F1": summarize([x["F1"] for x in fs]), "F2": summarize([x["F2"] for x in fs])}
        per_scene[sc] = dict(raw=g, n_docs=len(gdocs[sc]),
                             cmp={k: cmp(g[k], hum[k]) for k in ("F1", "F2")})
        print("  场景%d  %4d 篇  F1=%.3f(人类%.3f)  F2=%.4f(人类%.4f)"
              % (sc, len(gdocs[sc]),
                 g["F1"]["mean"] if g["F1"] else float("nan"), hum["F1"]["mean"],
                 g["F2"]["mean"] if g["F2"] else float("nan"), hum["F2"]["mean"]))
    res["per_scene"] = {str(k): v for k, v in per_scene.items()}

    # 合并：所有场景的生成文档合并
    allfs = [feats(t) for sc in gdocs for t in gdocs[sc]]
    gen = {"F1": summarize([x["F1"] for x in allfs]), "F2": summarize([x["F2"] for x in allfs])}
    res["generated_pooled"] = gen
    res["main"] = {k: cmp(gen[k], hum[k]) for k in ("F1", "F2")}

    print("\n=== 主比较（人类合并 vs 生成合并）===")
    for k in ("F1", "F2"):
        h, g, c = hum[k], gen[k], res["main"][k]
        if not c:
            print("%s：样本不足" % k)
            continue
        print("%s  人类 %.4f(n=%d,SD%.4f)  生成 %.4f(n=%d,SD%.4f)  Δ=%+.4f  MDE=%.4f  z=%.2f  %s"
              % (k, h["mean"], h["n"], h["sd"], g["mean"], g["n"], g["sd"],
                 c["delta"], c["mde"], c["z"],
                 "✅ 不同" if c["differ"] else "❌ 未能证明不同"))

    print("\n=== 副表（描述性，不独立：作者/场景共享同一批人类文本）===")
    print("%-14s %-3s %9s %9s %7s" % ("组", "特征", "Δ", "MDE", "z"))
    for k in ("F1", "F2"):
        c = res["main"][k]
        print("%-14s %-3s %+9.4f %9.4f %7.2f" % ("生成合并", k, c["delta"], c["mde"], c["z"]))
    for sc in sorted(per_scene):
        for k in ("F1", "F2"):
            c = per_scene[sc]["cmp"][k]
            if c:
                print("%-14s %-3s %+9.4f %9.4f %7.2f"
                      % ("场景%d" % sc, k, c["delta"], c["mde"], c["z"]))
    print("\n⚠️ 副表共 %d 个比较，且场景组共享同一批人类文本（不独立）；"
          "α=0.05 下期望 %.1f 个假阳性。主判据只看「生成合并 vs 人类合并」那两行。"
          % (len(per_scene) * 2, 0.05 * len(per_scene) * 2))
    return res


def verify() -> int:
    p = ROOT / "results" / "qa_intra.json"
    if not p.exists():
        print("缺 results/qa_intra.json")
        return 1
    j = json.loads(p.read_text(encoding="utf-8"))
    ok = True
    for k in ("F1", "F2"):
        c = j["main"][k]
        h, g = j["human"][k], j["generated_pooled"][k]
        d = g["mean"] - h["mean"]
        mde = 2.8 * math.sqrt(g["sd"] ** 2 / g["n"] + h["sd"] ** 2 / h["n"])
        m1 = abs(d - c["delta"]) < 1e-9
        m2 = abs(mde - c["mde"]) < 1e-9
        m3 = (abs(d) > mde) == bool(c["differ"])
        ok = ok and m1 and m2 and m3
        print("%s  Δ %.6f vs %.6f %s | MDE %.6f vs %.6f %s | 判决 %s %s"
              % (k, c["delta"], d, "✅" if m1 else "❌", c["mde"], mde,
                 "✅" if m2 else "❌", c["differ"], "✅" if m3 else "❌"))
    print("\n结论：%s" % ("✅ JSON 自洽，可脱离随机性复核" if ok else "❌ 不一致"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", type=int, default=None)
    a = ap.parse_args()
    if a.verify is not None:
        return verify()
    res = run()
    p = ROOT / "results" / "qa_intra.json"
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
