# -*- coding: utf-8 -*-
"""R67（零 API）：表层特征 × 问句倾向 的相关分析。
R68：d_uneven 补到 10 份，与 d 重测（n≈40 次判定）。
R69：d+spec 臂（deepseek + 只具体压倒形容），测 vs d / vs d_uneven。
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
import program_r53 as P  # noqa: E402
import program_r60 as Q  # noqa: E402
import program_r66 as R  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

S28 = ROOT / "results" / "samples_r28"
OUT66 = ROOT / "results" / "samples_r66"
OUT69 = ROOT / "results" / "samples_r69"


def feats(t: str) -> dict:
    ss = [s for s in G.SENT.split(t) if s.strip()]
    lens = [len(G.CJK.findall(s)) for s in ss] or [1]
    paras = [p for p in re.split(r"\n{1,}", t.strip()) if p.strip()] or ["x"]
    plens = [len(G.CJK.findall(p)) for p in paras]
    m = sum(lens) / len(lens)
    sd = (sum((x - m) ** 2 for x in lens) / len(lens)) ** .5
    pm = sum(plens) / len(plens)
    psd = (sum((x - pm) ** 2 for x in plens) / len(plens)) ** .5
    n = len(G.CJK.findall(t)) or 1
    return {"句长SD": sd, "句长均值": m, "短句占比": sum(1 for x in lens if x <= 9) / len(lens),
            "长句占比": sum(1 for x in lens if x >= 40) / len(lens),
            "段数": len(paras), "段长SD": psd, "数字密度": len(re.findall(r"\d+", t)) / n * 100,
            "汉字": n}


def r67(doc):
    groups = {
        "real": P.real_files(), "d": [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()],
        "d_uneven": sorted(OUT66.glob("s*du.md")),
        "r44": P.r44_files(), "uneven": sorted(Q.OUT.glob("s*uneven.md")),
        "spec": sorted(Q.OUT.glob("s*spec.md")), "hyb": sorted((ROOT / "results" / "samples_r64").glob("s*hyb.md")),
        "t": P.tfiles(), "c": P.cfiles(),
    }
    print(f"\n{'臂':<10}{'份':>3}{'句长SD':>8}{'短句%':>7}{'长句%':>7}{'段数':>6}{'数字密度':>9}")
    rows = {}
    for name, files in groups.items():
        acc = []
        for f in files[:12]:
            w = P.windows(f.read_text(encoding="utf-8"), 1)
            if w:
                acc.append(feats(w[0]))
        if not acc:
            continue
        avg = {k: float(np.mean([a[k] for a in acc])) for k in acc[0]}
        rows[name] = avg
        print(f"{name:<10}{len(acc):>3}{avg['句长SD']:>8.1f}{avg['短句占比']*100:>6.0f}%"
              f"{avg['长句占比']*100:>6.0f}%{avg['段数']:>6.1f}{avg['数字密度']:>9.2f}")
    # 与 BT 强度做相关（L 问句）
    bt = {"real": 0.0, "d": -1.65, "r44": -2.49, "t": -3.99, "q": -3.99, "c": -4.67}
    xs = [(rows[a]["句长SD"], bt[a]) for a in bt if a in rows]
    if len(xs) >= 4:
        rho = spearmanr([x for x, _ in xs], [y for _, y in xs])
        print(f"\n  句长SD 与 L 强度（BT）的 Spearman ρ={rho.statistic:.2f} p={rho.pvalue:.3f} n={len(xs)}")


def r68(doc):
    prompt = f"{Q.SCENE}\n\n{Q.UNEVEN}\n\n要求约 1200 字，一次成稿。"
    for i in range(5, 11):
        f = OUT66 / f"s{i}du.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
            continue
        txt = R.gen_model(prompt, "deepseek-flash")
        n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
        print(f"  d_uneven s{i}: {n} 汉字")
        if n >= 600:
            f.write_text(txt, encoding="utf-8")
        time.sleep(2)
    du = sorted(OUT66.glob("s*du.md"))
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    print(f"  d_uneven {len(du)} 份 vs d {len(d)} 份")
    P.run(doc, "R68", P.build_pairs(du, d, n_per=2, limit=20),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "d_uneven")


def r69(doc):
    OUT69.mkdir(parents=True, exist_ok=True)
    prompt = f"{Q.SCENE}\n\n{Q.SPEC}\n\n要求约 1200 字，一次成稿。"
    for i in range(1, 5):
        f = OUT69 / f"s{i}ds.md"
        if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
            continue
        txt = R.gen_model(prompt, "deepseek-flash")
        n = len(re.findall(r"[\u4e00-\u9fa5]", txt))
        print(f"  d_spec s{i}: {n} 汉字")
        if n >= 600:
            f.write_text(txt, encoding="utf-8")
        time.sleep(2)
    ds = sorted(OUT69.glob("s*ds.md"))
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    if ds:
        P.run(doc, "R69d", P.build_pairs(ds, d, n_per=2, limit=8),
              {"L": P.FRAMES["L"]}, "deepseek-flash", "d_spec")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R67", "R68", "R69"]
    doc = P.load()
    for r in rounds:
        {"R67": r67, "R68": r68, "R69": r69}.get(r, lambda _: None)(doc)
