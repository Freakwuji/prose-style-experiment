# -*- coding: utf-8 -*-
"""第 1 轮：锚例 few-shot 是否能把「明喻密度 = 0」这个缺失轴抬起来。

主结局（primary outcome）在跑之前就定死，不许事后改：
  `simile_per1k` 的组均值，以及 simile>0 的样本占比。
理由：上一轮 24 份样本明喻全为 0，这是选稿补不了的「缺失」；少数几根结构轴
（de / para_mean_len / fw_delta）只是「差距」，选稿已经能补。

次要结局：3 轴评分、带内份数、以及各轴读数。次要结局不得推翻主结局的判定。

公平性：bon 批 N=8、锚例批 N=6。直接比「八选一」对「六选一」偏袒大 N。
所以 bon 批按全部 C(8,6)=28 种子集重算「六选一」的均值与分布，再与锚例批的六选一相比。
"""
import json
import statistics as st
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, metrics             # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
OUT = RES / "round1_anchor.json"
LO, HI = 700, 1300
CAP = 3.0
SCENES = {"a": "对话", "b": "场面", "c": "收尾"}
PROF = json.loads((RES / "score_profile_v3.json").read_text(encoding="utf-8"))
SEL = list(PROF["feats"])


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
    m = metrics(text)
    d.update(m)                       # 全量指标都带上，避免各轴 KeyError
    d["fv"] = funcword_vector(text)
    d["fw_delta"] = sum(abs(d["fv"][w] - PROF["funcword_center"][w]) / PROF["funcword_scale"][w]
                        for w in FUNCWORDS) / len(FUNCWORDS)
    return d


def score(r):
    zs = [min(PROF["sign"][k] * (r[k] - PROF["center"][k]) / PROF["scale"][k], CAP) for k in SEL]
    return sum(zs) / len(zs)


def load_arm(name):
    out = {}
    for p in sorted((RES / name).glob("*.md")):
        if p.name.startswith("_"):
            continue
        scn = p.stem.split("_")[0]
        r = feats(p.read_text(encoding="utf-8", errors="replace"))
        r["file"], r["chars"] = p.name, n_chars(p.read_text(encoding="utf-8", errors="replace"))
        r["score"] = score(r)
        out.setdefault(scn, []).append(r)
    return out


def best_of_n_avg(rows, n=6):
    """所有 C(len, n) 子集里「子集最大分」的均值 —— 消除 N 不同的偏袒。"""
    xs = [r["score"] for r in rows]
    if len(xs) <= n:
        return max(xs)
    picks = [max(c) for c in combinations(xs, n)]
    return sum(picks) / len(picks)


def main() -> int:
    arms = {k: load_arm(k) for k in ("samples_bon", "samples_anchor")}
    for k, v in arms.items():
        n = sum(len(x) for x in v.values())
        print(f"{k}: {n} 份（{ {s: len(r) for s, r in sorted(v.items())} }）")

    # ---- 主结局：明喻 ----
    print("\n=== 主结局：明喻密度（刘慈欣 1.209）===")
    res = {"primary": {}, "secondary": {}}
    for k, v in arms.items():
        allr = [r for s in v.values() for r in s]
        sim = [r["simile_per1k"] for r in allr]
        pos = sum(1 for x in sim if x > 0)
        print(f"  {k:<16} n={len(sim):>3} 均值={sum(sim)/len(sim):>6.3f} "
              f"sd={st.pstdev(sim):>5.3f} 有明喻 {pos}/{len(sim)} = {pos/len(sim):.1%}")
        res["primary"][k] = {"n": len(sim), "mean": round(sum(sim) / len(sim), 4),
                             "sd": round(st.pstdev(sim), 4),
                             "n_with_simile": pos, "share_with_simile": round(pos / len(sim), 4)}
        for s in sorted(v):
            xs = [r["simile_per1k"] for r in v[s]]
            print(f"      {SCENES[s]}: 均值 {sum(xs)/len(xs):.3f}，有明喻 {sum(1 for x in xs if x>0)}/{len(xs)}")

    # 置换检验：明喻均值差
    a = [r["simile_per1k"] for s in arms["samples_bon"].values() for r in s]
    b = [r["simile_per1k"] for s in arms["samples_anchor"].values() for r in s]
    obs = sum(b) / len(b) - sum(a) / len(a)
    import random
    random.seed(20261129)
    pool = a + b
    cnt = 0
    N = 20000
    for _ in range(N):
        random.shuffle(pool)
        d = sum(pool[len(a):]) / len(b) - sum(pool[:len(a)]) / len(a)
        if abs(d) >= abs(obs):
            cnt += 1
    print(f"  置换检验（20000 次）：均值差 {obs:+.4f}，p = {cnt/N:.4f}")
    res["primary"]["diff"] = round(obs, 4)
    res["primary"]["perm_p"] = round(cnt / N, 4)

    # 与作者的远期比较：用泊松率检验，比均值置换更有力
    # 作者明喻率 1.209/千字；若锚例批已达该率，18 份 × 平均字数 应期望约若干次
    import math
    ref_rate = 1.209 / 1000.0
    for k, v in arms.items():
        allr = [r for s in v.values() for r in s]
        chars = sum(r["chars"] for r in allr)
        expect = ref_rate * chars
        obs_cnt = sum(round(r["simile_per1k"] * r["chars"] / 1000) for r in allr)
        # P(X <= obs_cnt) 的泊松尾概率
        p_le = sum(math.exp(-expect) * expect ** i / math.factorial(i)
                   for i in range(0, obs_cnt + 1))
        print(f"  {k}: 总字数 {chars}，按作者率期望 {expect:.1f} 次，实际 {obs_cnt} 次，"
              f"泊松 P(X≤{obs_cnt}) = {p_le:.2e}")
        res["primary"][k]["expected_similes"] = round(expect, 2)
        res["primary"][k]["observed_similes"] = obs_cnt
        res["primary"][k]["poisson_p_le"] = float(f"{p_le:.3e}")

    # ---- 次要结局：3 轴评分 ----
    print("\n=== 次要结局：3 轴评分与选稿（N 已对齐到 6）===")
    for s in ("a", "b", "c"):
        rb, ra = arms["samples_bon"][s], arms["samples_anchor"][s]
        mb = sum(r["score"] for r in rb) / len(rb)
        ma = sum(r["score"] for r in ra) / len(ra)
        bb, ba = best_of_n_avg(rb, 6), best_of_n_avg(ra, 6)
        print(f"  {SCENES[s]}: 单份 {mb:+.3f} → {ma:+.3f}（差 {ma-mb:+.3f}）；"
              f"六选一均值 {bb:+.3f} → {ba:+.3f}（差 {ba-bb:+.3f}）")
        res["secondary"][s] = {"single_bon": round(mb, 4), "single_anchor": round(ma, 4),
                               "bon6": round(bb, 4), "anchor6": round(ba, 4)}

    print("\n=== 各轴组均值 ===")
    axes = ["de_per1k", "para_mean_len", "fw_delta", "simile_per1k", "num_unit_per1k",
            "dialogue_line_share", "mean_sent_len"]
    print(f"  {'轴':<22}{'bon':>10}{'锚例':>10}{'刘慈欣':>10}")
    refn = {"de_per1k": 44.716, "para_mean_len": 77.112, "fw_delta": None,
            "simile_per1k": 1.209, "num_unit_per1k": 4.535,
            "dialogue_line_share": 41.562, "mean_sent_len": 27.702}
    for k in axes:
        vb = [r[k] for s in arms["samples_bon"].values() for r in s]
        va = [r[k] for s in arms["samples_anchor"].values() for r in s]
        rn = refn.get(k)
        print(f"  {k:<22}{sum(vb)/len(vb):>10.3f}{sum(va)/len(va):>10.3f}"
              f"{(f'{rn:.3f}' if rn is not None else '   —'):>10}")

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
