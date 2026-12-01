# -*- coding: utf-8 -*-
"""评分器 v4：带内距离评分（**双侧**，惩罚越界）。

v3 的两个缺陷（用户反馈直接暴露）：
  1) 定向线性评分只奖励「更多」，没有上界。于是句长 81 字（作者 27.7）反而得分最高，
     评分器在选 caricature —— 而它同时是我的验收标准。
  2) 数字密度在数词口径修正后「失去区分力」就被删掉了。删掉的判据错了：
     它不能区分「谁更像」，但它能判断「谁越界」。实际 60/60 份样本全部超标，
     平均是作者的 6.4 倍 —— 正是用户一眼看出的「数字滥用」。

v4 规则：
  - 每根轴都有参照带（作者 p5–p95，按场景模式匹配）。
  - 越界才算分：band 内 = 0，band 外按 (x-bound)/scale 计。
  - 总分 = −越界距离均值，0 表示完全带内，负数表示越界越多。
  - 带内时用第二判据排序：离带中心越近越好（−|z| 均值）。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, metrics             # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
OUT = RES / "score_profile_v4.json"
LO, HI = 700, 1300
# 四根轴：前三根来自 v3 的判别子集；第四根是被我误删的数字密度（现作「越界判据」）
AXES = ["de_per1k", "para_mean_len", "fw_delta", "num_unit_per1k"]


def windows(text):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def feats(text):
    d = narr_dims(text)
    d.update(metrics(text))
    d["fv"] = funcword_vector(text)
    return d


def add_fw(rows, cw, sw):
    for r in rows:
        r["fw_delta"] = sum(abs(r["fv"][w] - cw[w]) / sw[w] for w in FUNCWORDS) / len(FUNCWORDS)
    return rows


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    ref = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        ref.extend(feats(w) for w in windows(body))
    held = []
    for n in pools["heldout"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        held.extend(feats(w) for w in windows(body))

    cw = {w: sum(r["fv"][w] for r in ref) / len(ref) for w in FUNCWORDS}
    sw = {w: (st.pstdev([r["fv"][w] for r in ref]) or 1e-6) for w in FUNCWORDS}
    add_fw(ref, cw, sw)
    add_fw(held, cw, sw)

    prof = {"axes": AXES, "band": {}, "center": {}, "scale": {},
            "funcword_center": {k: round(v, 6) for k, v in cw.items()},
            "funcword_scale": {k: round(v, 6) for k, v in sw.items()}}
    for k in AXES:
        xs = sorted(r[k] for r in ref)
        q = st.quantiles(xs, n=20) if len(xs) >= 20 else [min(xs)] * 19 + [max(xs)]
        prof["band"][k] = [round(q[0], 4), round(q[18], 4)]
        prof["center"][k] = round(sum(xs) / len(xs), 4)
        prof["scale"][k] = round(st.pstdev(xs) or 1e-6, 4)

    def score(r):
        out, oob = [], []
        for k in AXES:
            lo, hi = prof["band"][k]
            c, s = prof["center"][k], prof["scale"][k]
            if r[k] < lo:
                out.append(-(lo - r[k]) / s)
                oob.append(k)
            elif r[k] > hi:
                out.append(-(r[k] - hi) / s)
                oob.append(k)
            else:
                out.append(0.0)
        within = sum(min(abs((r[k] - prof["center"][k]) / prof["scale"][k]), 3.0) for k in AXES) / len(AXES)
        return sum(out) / len(AXES), within, oob

    def report(name, rows):
        rows = [dict(r) for r in rows]
        for r in rows:
            r["band_score"], r["within"], r["oob"] = score(r)
        ok = [r for r in rows if not r["oob"]]
        ok.sort(key=lambda x: x["within"])
        bs = [r["band_score"] for r in rows]
        print(f"  {name:<16} n={len(rows):>3} 越界分均值 {sum(bs)/len(bs):>7.3f}  "
              f"带内 {len(ok):>2}/{len(rows):<3} 最接近中心者越界分 "
              f"{(ok[0]['band_score'] if ok else float('nan')):>7.3f}")
        return rows

    print("=== 参照带（作者 p5–p95）===")
    for k in AXES:
        print(f"  {k:<20}{prof['band'][k][0]:>10.2f} .. {prof['band'][k][1]:>9.2f}")
    print()
    print("=== 各臂（v4 双侧评分）===")
    summary = {}
    for a in ["samples_bon", "samples_anchor", "samples_r2", "samples_r3", "samples_r5"]:
        d = RES / a
        if not d.is_dir():
            continue
        rows = []
        for p in sorted(d.glob("*.md")):
            if not p.name.startswith("_"):
                t = p.read_text(encoding="utf-8", errors="replace")
                r = feats(t)
                add_fw([r], cw, sw)
                r["file"] = p.name
                rows.append(r)
        rows = report(a, rows)
        summary[a] = {"n": len(rows),
                      "band_score_mean": round(sum(r["band_score"] for r in rows) / len(rows), 4),
                      "n_in_band": sum(1 for r in rows if not r["oob"])}

    print("\n=== 人工盲测那 8 份样本，v4 重排 ===")
    key = json.loads((RES / "human_eval_r6_key.json").read_text(encoding="utf-8"))
    rows = []
    for it in key["items"]:
        p = RES / it["ai"]["arm"] / it["ai"]["file"]
        t = p.read_text(encoding="utf-8", errors="replace")
        r = feats(t)
        add_fw([r], cw, sw)
        r["item"], r["v3"] = it["item"], it["ai"]["score"]
        r["band_score"], r["within"], r["oob"] = score(r)
        rows.append(r)
    print(f"  {'题':>3}{'v3分':>9}{'v4越界分':>10}{'出界轴':>26}")
    for r in sorted(rows, key=lambda x: -x["band_score"]):
        print(f"  {r['item']:>3}{r['v3']:>9.3f}{r['band_score']:>10.3f}   {','.join(r['oob']) or '无'}")

    prof["arms"] = summary
    prof["note"] = ("v4 双侧评分：越界才扣分。数字密度重新纳入，作为「越界判据」而非「区分判据」。"
                    "v3 的定向线性分对越界无罚，导致选 caricature。")
    OUT.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
