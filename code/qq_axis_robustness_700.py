"""P124b：单位匹配检验——人类窗也切到 ~700 字，再看 13 轴上的宽窄方向。

零 LLM 调用。只重切人类语料（读 `作品/`），不改任何既有结果文件。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import h_band as HB  # noqa: E402

OUT = ROOT / "results" / "qq_axis_robustness_700.json"
CACHE = ROOT / "results" / "qq_axis_robustness_feats.json"
POOL = ROOT / "results" / "pool_n19"
TAGS = ["s1_lean6_200", "s1_seam2_n140", "a_p23_s1_base"]
NFIX, DRAWS = 50, 5
WIN2 = 700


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
    HB.WIN = WIN2
    rows = []
    for name, specs in HB.PEERS.items():
        cnt = 0
        for spec in specs:
            # spec 形如 ('files', Path) 的字符串或元组
            if isinstance(spec, str):
                mode, _, p = spec.partition("Path('")
                mode = mode.strip("(' ,")
                p = p.rstrip("')")
            else:
                mode, p = spec
                p = str(p)
            p = Path(p)
            if not p.exists():
                print("  ⚠️ 路径不存在：%s" % p)
                continue
            works = HB.load_files(p) if mode == "files" else HB.load_sections(p)
            for fn, t in works:
                for r in HB.work_windows(str(fn), t, 4):
                    r["author"] = name
                    rows.append(r); cnt += 1
        print("  %s：%d 窗" % (name, cnt))
    if not rows:
        print("❗未能切出人类窗")
        return 1
    print("人类窗合计 %d（窗长 %d）" % (len(rows), WIN2))

    hb = json.loads((ROOT / "results" / "h_band_windows.json").read_text(encoding="utf-8"))
    keys = [k for k in hb["windows"][0] if k not in ("author", "work", "offset")]
    bya: dict[str, list] = {}
    for r in rows:
        a = r.get("a") or {}
        if a:
            bya.setdefault(r["author"], []).append([float(a[k]) for k in keys])
    Hall = np.array([x for a in sorted(bya) for x in bya[a]], float)
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    rng = np.random.default_rng(20261207)
    out = {"win": WIN2, "axes": keys, "human": {}, "machine": {}}
    print("\n=== 人类（窗长 %d）===" % WIN2)
    hs = {}
    for a in sorted(bya):
        Z = (np.array(bya[a], float) - mu) / sd
        if len(Z) < NFIX:
            continue
        vals = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        hs[a] = float(np.mean(vals))
        out["human"][a] = {"n": len(Z), "S": round(hs[a], 3)}
        print("  %-6s 窗 %3d S %.3f" % (a, len(Z), hs[a]))
    band = max(hs.values()) if hs else float("nan")
    print("  上界 %.3f" % band)

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    print("\n=== 机器（同 13 轴，标准化用本次人类基准）===")
    for tag in TAGS:
        files = sorted((POOL / tag).glob("s1c*.md"))[:200]
        vecs = []
        for p in files:
            ck = "%s|%s" % (tag, p.name)
            if ck in cache:
                vecs.append(cache[ck]); continue
            a = HB.axes(read(p))
            if a:
                vecs.append([float(a[k]) for k in keys])
        if len(vecs) < NFIX:
            print("  %-18s 窗 %d 跳过" % (tag, len(vecs)))
            continue
        Z = (np.array(vecs, float) - mu) / sd
        vals = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        s = float(np.mean(vals))
        out["machine"][tag] = {"n": len(Z), "S": round(s, 3)}
        print("  %-18s 窗 %3d S %.3f %s" % (tag, len(Z), s, "（比人类窄）" if s <= band else "（比人类宽）"))

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ms = [v["S"] for v in out["machine"].values()]
    print("\n人类上界 %.3f｜机器 %s" % (band, [round(x, 2) for x in ms]))
    if ms:
        print("方向：%s" % ("机器更窄（与 1000 字窗一致）" if min(ms) < band else "机器更宽（与前面相反）"))
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
