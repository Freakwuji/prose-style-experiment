"""P99 加第 4 位科幻作者（刘慈欣）重建人类 r 带（预注册 `plans/377`）。

对称定义沿用 `plans/373`：
  den_all = median over 所有人类点 y 的 min_{z: 作者(z)≠作者(y)} d(y,z)
  r_A     = median_{x∈A} min_{y∉A} d(x,y) / den_all
  r_M     = median_{x∈M, 场景} min_{y∈H} d(x,y) / den_all

刘慈欣取 570 / 839 / 全量 三种窗口数做敏感性；机器侧按场景分报（s1 / s3）。
判据 U1 带外 / U2 带内（撤回主结论）/ U3 不确定。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

OUT = ROOT / "results" / "qq_knn_liu.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
BOOT = 1000
EQ = 120   # windows() 每篇固定截 120 ⇒ 等窗口数设计


def read_smart(p: Path) -> tuple[str, str, int]:
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            s = raw.decode(enc)
            return s, enc, s.count("\ufffd")
        except UnicodeDecodeError:
            continue
    s = raw.decode("utf-8", errors="replace")
    return s, "utf-8+replace", s.count("\ufffd")


def feats(segs) -> np.ndarray:
    return np.array([[B.feat(s)[k] for k in AX] for s in segs], float)


def dmat(X, Y):
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def band(Hs: dict, Mz_by_scene: dict) -> dict:
    names = list(Hs)
    H = np.vstack([Hs[a] for a in names])
    idx = np.concatenate([np.full(len(Hs[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    same = idx[:, None] == idx[None, :]
    Dx = np.where(same, np.inf, D)
    nn = Dx.min(1)
    den = float(np.median(nn))

    rng = np.random.default_rng(99)
    res = {"den_all": den, "authors": {}, "machine": {}}
    for i, a in enumerate(names):
        A = Z[idx == i]
        dA = dmat(A, Z[idx != i]).min(1)
        num = float(np.median(dA))
        bs = [float(np.median(rng.choice(dA, len(dA), True)) / np.median(rng.choice(nn, len(nn), True)))
              for _ in range(BOOT)]
        res["authors"][a] = {"n": len(A), "num": num, "r": num / den,
                             "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
    rs = [v["r"] for v in res["authors"].values()]
    res["lo"], res["hi"] = min(rs), max(rs)
    res["hi_ci"] = max(v["ci"][1] for v in res["authors"].values())

    for sc, Mz in Mz_by_scene.items():
        dM = dmat(Mz, Z).min(1)
        num = float(np.median(dM))
        bs = [float(np.median(rng.choice(dM, len(dM), True)) / np.median(rng.choice(nn, len(nn), True)))
              for _ in range(BOOT)]
        res["machine"][sc] = {"n": len(Mz), "r": num / den,
                              "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
    return res


def verdict(res: dict) -> dict:
    out = {}
    for sc, v in res["machine"].items():
        if v["ci"][0] > res["hi_ci"]:
            out[sc] = "U1 ✅ 带外（下界 CI %.3f > 带上界 CI %.3f）" % (v["ci"][0], res["hi_ci"])
        elif v["ci"][1] <= res["hi"]:
            out[sc] = "U2 ❗带内（上界 CI %.3f ≤ 带上界 %.3f）⇒ 主结论须撤回" % (v["ci"][1], res["hi"])
        else:
            out[sc] = "U3 不确定（CI 跨边界）"
    return out


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    txt, enc, bad = read_smart(LIU)
    print("刘慈欣：%s，解码 %s，替换符 %d，字数 %d" % (LIU.name, enc, bad, len(txt)))
    if bad:
        print("❗替换符 > 0 ⇒ 按纪律 ⑧ 不得进池，退出")
        return 1
    segs = windows(txt)
    print("切窗 %d 个（765 字整句对齐）" % len(segs))
    LF = feats(segs)

    M = json.loads(MC.read_text(encoding="utf-8"))
    mu0 = np.vstack(list(base.values())).mean(0)
    sd0 = np.vstack(list(base.values())).std(0, ddof=1)
    bysc = {}
    for r in M:
        bysc.setdefault(r["scene"], []).append(r["x"])
    Mz = {s: (np.array(v, float) - mu0) / sd0 for s, v in bysc.items()}

    all_res = {}
    rng0 = np.random.default_rng(2024)

    def run(tag: str, Hs: dict, note: str):
        res = band(Hs, Mz)
        all_res[tag] = res
        res["note"] = note
        print("\n=== %s（%s）===" % (tag, note))
        print("  den_all %.3f，人类点 %d" % (res["den_all"], sum(len(v) for v in Hs.values())))
        for a, v in sorted(res["authors"].items(), key=lambda kv: kv[1]["r"]):
            print("   %-4s r %.3f CI [%.3f, %.3f]（n=%d）" % (a, v["r"], v["ci"][0], v["ci"][1], v["n"]))
        print("  带 = [%.3f, %.3f]，上界 CI %.3f" % (res["lo"], res["hi"], res["hi_ci"]))
        vd = verdict(res)
        for sc, v in res["machine"].items():
            print("   机器 %s: r %.3f CI [%.3f, %.3f] ⇒ %s"
                  % (sc, v["r"], v["ci"][0], v["ci"][1], vd[sc]))
        res["verdict"] = vd
        return res

    # A：等窗口数（4 人各 120）—— 决定性配置
    Hs4 = {}
    for a, v in base.items():
        sel = rng0.choice(len(v), min(EQ, len(v)), replace=False)
        Hs4[a] = v[np.sort(sel)]
    Hs4["刘慈欣"] = LF
    run("A_等120_4人", Hs4, "四位作者各 %d 窗口，密度可比" % EQ)

    # B：只有原来的三人（等 120）—— 看"加刘慈欣"改变了什么
    Hs3 = {a: Hs4[a] for a in base}
    run("B_等120_3人", Hs3, "去掉刘慈欣的等密度对照")

    OUT.write_text(json.dumps(all_res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
