"""P101 用新仪器 `p` 复筛已有配置（预注册 `plans/381`）。

人类池 = 4 位科幻作者 × 120 窗口（与 `plans/380` 配置 A 一致）。
每个候选配置：按整数 id 排序 → 等分 2 块 → 每块抽 100 文档 → 每块最多 120 窗口 → 算 p + bootstrap CI。
判据：W1 某配置两块都 < 韩松 CI 下界(0.694) ⇒ 找到杠杆；W2 全部两块都 ≥ 带上界(0.756) ⇒ 无一进入。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

OUT = ROOT / "results" / "qq_p_rescreen.json"
FCACHE = ROOT / "results" / "qq_rescreen_feats.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CFGS = ["s1_lean6_o3c_400", "zero60g", "v4h", "r60f"]
EQ = 120
DOCS_PER_CHUNK = 100
BOOT = 1000
ID = re.compile(r"c(\d+)")


def dmat(X, Y):
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def human_pool():
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    rng0 = np.random.default_rng(2024)
    Hs = {}
    for a, v in base.items():
        sel = rng0.choice(len(v), min(EQ, len(v)), replace=False)
        Hs[a] = v[np.sort(sel)]
    # 刘慈欣（P99/P100 已确认替换符 0）
    raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    Hs["刘慈欣"] = np.array([[B.feat(s)[k] for k in AX] for s in windows(txt)[:EQ]], float)
    names = list(Hs)
    H = np.vstack([Hs[a] for a in names])
    idx = np.concatenate([np.full(len(Hs[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    Dx = np.where(idx[:, None] == idx[None, :], np.inf, D)
    nn_raw = Dx.min(1)
    nn = np.sort(nn_raw)
    # 韩松的 p 与 CI
    rng = np.random.default_rng(1000)
    ks = nn_raw[idx == names.index("韩松")]
    ps = np.searchsorted(nn, ks, side="right") / len(nn)
    bs = [float(np.median(rng.choice(ps, len(ps), True))) for _ in range(BOOT)]
    han = {"p": float(np.median(ps)), "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
    return Z, mu, sd, nn, han


def cfg_chunks(tag: str) -> list[list[Path]]:
    fs = [p for p in (POOL / tag).glob("*.md") if ID.search(p.name)]
    fs.sort(key=lambda p: int(ID.search(p.name).group(1)))
    if not fs:
        return []
    k = 2
    size = len(fs) // k
    return [fs[i * size:(i + 1) * size if i < k - 1 else len(fs)] for i in range(k)]


def main() -> int:
    Z, mu, sd, nn, han = human_pool()
    print("人类池 %d 点（4 位作者 × %d）；韩松 p = %.3f CI [%.3f, %.3f]"
          % (len(Z), EQ, han["p"], han["ci"][0], han["ci"][1]))
    hi = 0.724
    hi_ci = 0.756
    print("参考：带上界（韩松 p）%.3f，上界 CI %.3f，判据 W1 阈值 %.3f\n" % (hi, hi_ci, han["ci"][0]))

    rng = np.random.default_rng(101)
    fc = json.loads(FCACHE.read_text(encoding='utf-8')) if FCACHE.exists() else {}
    out = {}
    print("%-20s %-4s %5s %6s %8s %-18s %s"
          % ("配置", "块", "文档", "窗口", "p", "95%CI", "判定"))
    for cfg in CFGS:
        chunks = cfg_chunks(cfg)
        if not chunks:
            print("%-20s 无文件，跳过" % cfg)
            continue
        out[cfg] = []
        for ci_, fs in enumerate(chunks, 1):
            pick = fs if len(fs) <= DOCS_PER_CHUNK else [fs[i] for i in
                                                         np.sort(rng.choice(len(fs), DOCS_PER_CHUNK, replace=False))]
            key = "%s|b%d" % (cfg, ci_)
            rows = fc.get(key)
            if rows is None:
                rows = []
                for f in pick:
                    for seg in windows(f.read_text(encoding="utf-8-sig")):
                        ft = B.feat(seg)
                        rows.append([ft[k] for k in AX])
                        if len(rows) >= EQ:
                            break
                    if len(rows) >= EQ:
                        break
                fc[key] = rows
                FCACHE.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
            if not rows:
                print("%-20s b%d  无可用窗口" % (cfg, ci_))
                continue
            Mz = (np.array(rows, float) - mu) / sd
            p = np.searchsorted(nn, dmat(Mz, Z).min(1), side="right") / len(nn)
            bs = [float(np.median(rng.choice(p, len(p), True))) for _ in range(BOOT)]
            cl, ch = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
            if ch < han["ci"][0]:
                vd = "W1 ✅ 进人类带"
            elif cl >= hi:
                vd = "W2 明显高于带"
            else:
                vd = "中间"
            out[cfg].append({"chunk": ci_, "docs": len(pick), "n": len(p),
                             "p": float(np.median(p)), "ci": [cl, ch], "verdict": vd})
            print("%-20s b%d %5d %6d %8.3f [%.3f, %.3f]  %s"
                  % (cfg, ci_, len(pick), len(p), np.median(p), cl, ch, vd))

    print("\n=== 判据 ===")
    w1 = [c for c, v in out.items() if len(v) == 2 and all(x["verdict"].startswith("W1") for x in v)]
    all_hi = all(all(x["ci"][0] >= hi for x in v) for v in out.values() if v)
    if w1:
        print("W1 ✅ 找到新杠杆：%s ⇒ 须另立预注册复验" % ", ".join(w1))
    elif all_hi:
        print("W2 ✅ 现有配置无一进入人类范围（全部两块 p 下界 ≥ %.3f）" % hi)
        print("   ⇒ 机器偏离人类带是「配方外」的性质，不是某个杠杆没调到位")
    else:
        print("W3 不确定 ⇒ 报数不下结论")
    OUT.write_text(json.dumps({"han": han, "band_hi": hi, "band_hi_ci": hi_ci, "configs": out},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
