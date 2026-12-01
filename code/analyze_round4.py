# -*- coding: utf-8 -*-
"""第 4 轮：选稿是否只是在「自评自选」——用不给选稿器看的轴复核。

问题：选稿器按 3 根轴（de_per1k / para_mean_len / fw_delta）挑样本，
然后我们夸它挑得好，这在逻辑上是循环的。要证明选稿真的学到了东西，
必须用一个**没有参与选稿**的轴去衡量。

做法：
  1) 保留轴（held-out axes）：mean_sent_len、share_le12、share_gt35、di_per1k、
     num_unit_per1k、dialogue_line_share、dunhao_per1k、quote_any_per1k、pause_para_share。
     这些轴里的任何一根都**没有被用于选稿**。
  2) 每根保留轴按「参照池均值 vs 旧批次均值」定方向，定向后 z 越高越像作者。
  3) 对每个「臂 × 场景」，按选稿器取前 1 名，看它在保留轴复合分上，
     在同组里的排名（1=最好，n=最差）。若选稿只是自评，排名应在中位数附近（(n+1)/2）。
  4) 同时报 top-3 与全组均值的对照。

零生成，复用已有样本。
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
OUT = RES / "round4_holdout.json"
LO, HI = 700, 1300
CAP = 3.0
PROF = json.loads((RES / "score_profile_v3.json").read_text(encoding="utf-8"))
SEL = list(PROF["feats"])
HOLD = ["mean_sent_len", "share_le12", "share_gt35", "di_per1k", "num_unit_per1k",
        "dialogue_line_share", "dunhao_per1k", "quote_any_per1k", "pause_para_share"]
ARMS = ["samples_bon", "samples_anchor", "samples_r2", "samples_r3", "samples_r5"]
TEST_ARMS = set(ARMS)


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
    d["fw_delta"] = sum(abs(d["fv"][w] - PROF["funcword_center"][w]) / PROF["funcword_scale"][w]
                        for w in FUNCWORDS) / len(FUNCWORDS)
    return d


def sel_score(r):
    zs = [min(PROF["sign"][k] * (r[k] - PROF["center"][k]) / PROF["scale"][k], CAP) for k in SEL]
    return sum(zs) / len(zs)


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        ref.extend(feats(w) for w in windows(body))

    # 旧批次作对照类，只用来给保留轴定方向
    contrast = []
    for d in sorted(RES.glob("samples*")):
        if not d.is_dir() or d.name in TEST_ARMS:
            continue
        for f in sorted(d.glob("*.md")):
            if not f.name.startswith("_"):
                t = f.read_text(encoding="utf-8", errors="replace")
                if len(t) >= 200:
                    contrast.append(feats(t))

    center = {k: sum(r[k] for r in ref) / len(ref) for k in HOLD}
    scale = {k: (st.pstdev([r[k] for r in ref]) or 1e-6) for k in HOLD}
    cm = {k: sum(r[k] for r in contrast) / len(contrast) for k in HOLD}
    sign = {k: (1.0 if center[k] > cm[k] else -1.0) for k in HOLD}

    def held(r):
        return sum(min(sign[k] * (r[k] - center[k]) / scale[k], CAP) for k in HOLD) / len(HOLD)

    print("保留轴方向（高=像作者）: " + ", ".join(
        f"{k}({'↑' if sign[k] > 0 else '↓'})" for k in HOLD))

    res = {"hold_axes": HOLD, "direction": {k: int(v) for k, v in sign.items()}, "arms": {}}
    allrank = []
    for arm in ARMS:
        adir = RES / arm
        if not adir.is_dir():
            continue
        scenes = {}
        for p in sorted(adir.glob("*.md")):
            if p.name.startswith("_"):
                continue
            sc = p.stem.split("_")[0]
            r = feats(p.read_text(encoding="utf-8", errors="replace"))
            r["file"], r["sel"] = p.name, sel_score(r)
            r["ho"] = held(r)
            scenes.setdefault(sc, []).append(r)
        for sc, rows in sorted(scenes.items()):
            if len(rows) < 3:
                continue
            # 按选稿器排序取第一
            rows_sorted = sorted(rows, key=lambda x: -x["sel"])
            ranks = []
            for r in rows:
                order = sorted(rows, key=lambda x: -x["ho"])
                ranks.append(order.index(r) + 1)
            top = rows_sorted[0]
            rank = sorted(rows, key=lambda x: -x["ho"]).index(top) + 1
            n = len(rows)
            null = (n + 1) / 2
            allrank.append((rank, n))
            avg_ho = sum(r["ho"] for r in rows) / n
            top3 = sum(r["ho"] for r in rows_sorted[:3]) / min(3, n)
            print(f"  {arm:<16}{sc}  n={n}  选稿第1名的保留轴排名 {rank}/{n}（随机期望 {null:.1f}）"
                  f"  保留轴分 {top['ho']:+.3f} vs 全组均值 {avg_ho:+.3f}  前三均值 {top3:+.3f}")
            scenes[sc] = {"n": n, "rank_of_selected": rank, "null_rank": null,
                          "selected_ho": round(top["ho"], 4), "group_mean_ho": round(avg_ho, 4),
                          "top3_ho": round(top3, 4), "file": top["file"]}
        res["arms"][arm] = scenes

    # 汇总：归一化排名（0.5 = 随机）
    norm = [(r - 1) / (n - 1) for r, n in allrank]
    print(f"\n汇总：{len(norm)} 个「臂×场景」")
    print(f"  选中者在保留轴上的归一化排名均值 = {sum(norm)/len(norm):.3f}"
          f"（0=永远最好，0.5=随机，1=永远最差）")
    print(f"  选中者优于组内中位的比例 = {sum(1 for x in norm if x < 0.5)/len(norm):.1%}")
    res["summary"] = {"n_groups": len(norm), "mean_norm_rank": round(sum(norm) / len(norm), 4),
                      "share_better_than_median": round(sum(1 for x in norm if x < 0.5) / len(norm), 4)}

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
