"""P102：`p` 的批次误差棒 + 跨体裁 `p`（预注册 `plans/383`）。

① 4 批 lean6 各自算 p（人类池 = 4 位科幻作者 × 120）⇒ 均值/SD/极差
② 人类池换成 3 部网文 × 120 窗口 ⇒ 网文带内 p_A、机器对网文池的 p；同时报网文两两 AUC 作为"池本身可分"的对照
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

OUT = ROOT / "results" / "qq_p_batch_genre.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
SITE = ROOT / "作品"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
EQ = 120
BOOT = 1000
WEB = {"完美世界": "完美世界.txt", "道诡异仙": "道诡异仙.txt", "龙族": "龙族[1-3部全].txt"}


def read_smart(p: Path):
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            s = raw.decode(enc)
            return s, enc, s.count("\ufffd")
        except UnicodeDecodeError:
            continue
    s = raw.decode("utf-8", errors="replace")
    return s, "utf-8+replace", s.count("\ufffd")


def feats_of(segs):
    return np.array([[B.feat(s)[k] for k in AX] for s in segs], float)


def dmat(X, Y):
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def mk_pool(Hs: dict):
    names = list(Hs)
    H = np.vstack([Hs[a] for a in names])
    idx = np.concatenate([np.full(len(Hs[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    Dx = np.where(idx[:, None] == idx[None, :], np.inf, D)
    nn_raw = Dx.min(1)
    return {"names": names, "Z": Z, "mu": mu, "sd": sd, "idx": idx,
            "nn_raw": nn_raw, "nn": np.sort(nn_raw)}


def pstat(pool, dv):
    p = np.searchsorted(pool["nn"], dv, side="right") / len(pool["nn"])
    rng = np.random.default_rng(7)
    bs = [float(np.median(rng.choice(p, len(p), True))) for _ in range(BOOT)]
    return {"n": len(p), "p": float(np.median(p)),
            "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}


def auc(x, y):
    a = np.concatenate([x, y])
    r = np.argsort(np.argsort(a)) + 1
    nx, ny = len(x), len(y)
    return float((r[:nx].sum() - nx * (nx + 1) / 2) / (nx * ny))


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    rng0 = np.random.default_rng(2024)
    sci = {}
    for a, v in base.items():
        sel = rng0.choice(len(v), min(EQ, len(v)), replace=False)
        sci[a] = v[np.sort(sel)]
    raw = (SITE / "刘慈欣小说全合集-50篇短中长.txt").read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sci["刘慈欣"] = feats_of(windows(txt)[:EQ])
    psci = mk_pool(sci)

    M = json.loads(MC.read_text(encoding="utf-8"))
    bysc, bytag = {}, {}
    for r in M:
        bysc.setdefault(r["scene"], []).append(r["x"])
        bytag.setdefault(r.get("tag", "?"), []).append(r["x"])

    res = {"sci_band": {}, "batch": {}, "web": {}}
    print("=== ① 科幻人类带（4 人 × %d）===" % EQ)
    band = {}
    for i, a in enumerate(psci["names"]):
        st = pstat(psci, psci["nn_raw"][psci["idx"] == i])
        band[a] = st
        print("  %-4s p %.3f CI [%.3f, %.3f]" % (a, st["p"], st["ci"][0], st["ci"][1]))
    hi = max(v["p"] for v in band.values())
    hi_ci = max(v["ci"][1] for v in band.values())
    res["sci_band"] = {"authors": band, "hi": hi, "hi_ci": hi_ci}
    print("  带上界 %.3f（CI %.3f）" % (hi, hi_ci))

    print("\n=== ① 四批各自的 p（s1）===")
    for tag, xs in sorted(bytag.items()):
        if not xs:
            continue
        Z = (np.array(xs, float) - psci["mu"]) / psci["sd"]
        st = pstat(psci, dmat(Z, psci["Z"]).min(1))
        over = "✅>带上CI" if st["ci"][0] > hi_ci else ("高于带" if st["p"] > hi else "❗带内")
        res["batch"][tag] = dict(st, over=over)
        print("  %-14s n=%3d p %.3f CI [%.3f, %.3f] %s"
              % (tag, st["n"], st["p"], st["ci"][0], st["ci"][1], over))
    ps = [v["p"] for v in res["batch"].values()]
    if ps:
        print("  批间：均值 %.3f  SD %.3f  极差 %.3f" % (np.mean(ps), np.std(ps, ddof=1), max(ps) - min(ps)))
        res["batch_summary"] = {"mean": float(np.mean(ps)), "sd": float(np.std(ps, ddof=1)),
                                "range": float(max(ps) - min(ps)),
                                "all_over": all(v["p"] > hi for v in res["batch"].values()),
                                "all_over_ci": all(v["ci"][0] > hi_ci for v in res["batch"].values())}

    print("\n=== ② 网文人类带（3 部 × %d）===" % EQ)
    web = {}
    bad = {}
    for name, fn in WEB.items():
        s, enc, nbad = read_smart(SITE / fn)
        bad[name] = {"enc": enc, "fffd": nbad}
        w = windows(s)
        print("  %-4s 解码 %-10s 替换符 %d  切窗 %d" % (name, enc, nbad, len(w)))
        if len(w) >= 20:
            web[name] = feats_of(w[:EQ])
    if len(web) < 2:
        print("❗可用网文不足 2 部，退出")
        return 1
    pweb = mk_pool(web)
    wband = {}
    for i, a in enumerate(pweb["names"]):
        st = pstat(pweb, pweb["nn_raw"][pweb["idx"] == i])
        wband[a] = st
        print("  %-4s p %.3f CI [%.3f, %.3f]" % (a, st["p"], st["ci"][0], st["ci"][1]))
    whi = max(v["p"] for v in wband.values())
    whi_ci = max(v["ci"][1] for v in wband.values())
    print("  网文带上界 %.3f（CI %.3f）" % (whi, whi_ci))

    # 网文两两 AUC（对照：池本身可分）
    pairs = {}
    nm = pweb["names"]
    for i in range(len(nm)):
        for j in range(i + 1, len(nm)):
            Zi = pweb["Z"][pweb["idx"] == i][:, 0]
            Zj = pweb["Z"][pweb["idx"] == j][:, 0]
            pairs["%s_vs_%s" % (nm[i], nm[j])] = auc(Zi, Zj)
    print("  网文两两 AUC（第 1 轴）：", {k: round(v, 4) for k, v in pairs.items()})

    print("\n=== ② 机器（s1）对网文带 ===")
    Zs1 = (np.array(bysc["s1"], float) - pweb["mu"]) / pweb["sd"]
    st = pstat(pweb, dmat(Zs1, pweb["Z"]).min(1))
    if st["ci"][0] > whi:
        vd = "C1 ✅ 机器比网文作者更离群"
    elif st["ci"][1] <= whi:
        vd = "C2 ❗机器落在网文带内（像网文）"
    else:
        vd = "C3 跨边界"
    print("  机器 s1: n=%d p %.3f CI [%.3f, %.3f] ⇒ %s" % (st["n"], st["p"], st["ci"][0], st["ci"][1], vd))
    res["web"] = {"authors": wband, "hi": whi, "hi_ci": whi_ci, "pairs_auc": pairs,
                  "machine_s1": dict(st, verdict=vd), "decode": bad}

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
