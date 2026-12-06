"""P124：独立特征集稳健性（预注册 `plans/423`）——13 根排列轴上的"宽"还在吗？

人类：`results/h_band_windows.json` 的 360 窗 × 13 轴（三人各 120）。
机器：对指定池的每篇正文跑 `h_band.axes()`（独立于 N19 七轴）。
零 LLM 调用。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import h_band as HB  # noqa: E402

OUT = ROOT / "results" / "qq_axis_robustness.json"
CACHE = ROOT / "results" / "qq_axis_robustness_feats.json"
POOL = ROOT / "results" / "pool_n19"
TAGS = ["s1_lean6_200", "s1_seam2_n140", "a_p23_s1_base", "s1_zeroana_n120", "p72L_200"]
NFIX, DRAWS = 50, 5


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hb = json.loads((ROOT / "results" / "h_band_windows.json").read_text(encoding="utf-8"))
    rows = hb["windows"]
    keys = [k for k in rows[0] if k not in ("author", "work", "offset")]
    print("人类窗口 %d，轴 %d：%s" % (len(rows), len(keys), keys))
    bya: dict[str, list] = {}
    for r in rows:
        bya.setdefault(r["author"], []).append([float(r[k]) for k in keys])
    Hall = np.array([x for a in sorted(bya) for x in bya[a]], float)
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    rng = np.random.default_rng(20261207)

    out = {"axes": keys, "human": {}, "machine": {}}
    print("\n=== 人类（13 轴标准化空间，n=50×%d）===" % DRAWS)
    hs = {}
    for a in sorted(bya):
        Z = (np.array(bya[a], float) - mu) / sd
        vals = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        hs[a] = float(np.mean(vals))
        out["human"][a] = {"n": len(Z), "S": round(hs[a], 3)}
        print("  %-6s 窗 %3d S %.3f" % (a, len(Z), hs[a]))
    band = max(hs.values())
    print("  人类上界 %.3f" % band)

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    print("\n=== 机器（同一 13 轴）===")
    for tag in TAGS:
        d = POOL / tag
        if not d.exists():
            continue
        files = sorted(d.glob("s1c*.md"))[:200]
        vecs = []
        for p in files:
            ck = "%s|%s" % (tag, p.name)
            if ck in cache:
                vecs.append(cache[ck]); continue
            a = HB.axes(read(p))
            if not a:
                continue
            v = [float(a[k]) for k in keys]
            cache[ck] = v
            vecs.append(v)
        if len(vecs) < NFIX:
            print("  %-18s 可用窗 %d，跳过" % (tag, len(vecs)))
            continue
        Z = (np.array(vecs, float) - mu) / sd
        vals = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        s = float(np.mean(vals))
        out["machine"][tag] = {"n": len(Z), "S": round(s, 3), "files": len(files),
                               "inband": bool(s <= band)}
        print("  %-18s 窗 %3d/%d S %.3f %s" % (tag, len(Z), len(files), s,
                                              "✅带内" if s <= band else ""))
        CACHE.write_text(json.dumps(cache), encoding="utf-8")

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ms = [v["S"] for v in out["machine"].values()]
    print("\n=== 判定 ===")
    print("  人类上界 %.3f；机器 %s" % (band, [round(x, 2) for x in ms]))
    if ms and min(ms) > band:
        print("  M1 ✅ 13 轴上机器仍然全宽于人类 ⇒ 宽度结论不依赖 N19 七轴选择")
    elif ms:
        print("  M2 ❗ 有机器池在 13 轴上进入人类带 ⇒ 宽度是轴集相关的，须加限定")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
