# -*- coding: utf-8 -*-
"""R17（构造效度）：表层画像能否把刘慈欣排在其他三位作者之前？

这是「自动指标替代判者」路线的**必要门**：若连作者都分不开，谈何测量「像刘慈欣」。
零 API。用 R16 的 feats_v2（虚词/标点 + 13 轴 + 句长分布 + 二字组重复率）与鲁棒 z 距离。

口径：
- 刘慈欣样本：50 篇按 480 汉字切块，**留一法**（剔除其所属篇）；
- 其他作者：何夕/王晋康/韩松 目录下的文本切 480 字块（不在参照里，无需留一）；
- 判据：AUC(刘慈欣 < 该作者) ≥ 0.90 视为「该对比上能分开」；四位作者两两都要过。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np  # noqa: E402
from instr2_r39 import feats_v2  # noqa: E402
from instr_r38 import CJK, auc, load_corpus  # noqa: E402
import gate_axes as G  # noqa: E402

OUT = ROOT / "results" / "instr_r40.json"
OTHERS = {"何夕": "何夕科幻小说合集（TXT）", "王晋康": "王晋康", "韩松": "韩松"}


def chunks(text: str, n: int = 12, win: int = 480) -> list[str]:
    t = re.sub(r"\s+", "", text)
    m = list(CJK.finditer(t))
    if len(m) < win:
        return []
    step = max(1, (len(m) - win) // (n + 1))
    out = []
    for i in range(n):
        s = i * step
        out.append(t[m[s].start():m[s + win - 1].end()])
    return out


def main() -> int:
    works = load_corpus()
    Wf = np.array([feats_v2(w["body"]) for w in works], dtype=float)
    med = np.median(Wf, axis=0)
    iqr = np.subtract(*np.percentile(Wf, [75, 25], axis=0)) + 1e-9

    def dist(t: str, drop=None) -> float:
        idx = [i for i in range(len(Wf)) if i != drop]
        mu = np.median(Wf[idx], axis=0)
        iq = np.subtract(*np.percentile(Wf[idx], [75, 25], axis=0)) + 1e-9
        return float(np.abs((np.array(feats_v2(t)) - mu) / iq).mean())

    liu = []
    for i, w in enumerate(works):
        for c in chunks(w["body"], n=2):
            liu.append(dist(c, drop=i))
    print(f"刘慈欣 {len(liu)} 块（留一法）  中位 {np.median(liu):.3f}")

    res = {"刘慈欣": {"median": float(np.median(liu)), "n": len(liu)}}
    for name, sub in OTHERS.items():
        d = ROOT / "作品" / sub
        files = [p for p in d.rglob("*") if p.is_file() and p.suffix.lower() in (".txt", ".md")]
        blocks = []
        for p in files[:6]:
            try:
                blocks += chunks(G.read_any(p), n=3)
            except Exception:                             # noqa: BLE001
                pass
        if not blocks:
            print(f"  !! {name} 无可用文本（{len(files)} 文件）")
            continue
        ds = [dist(b) for b in blocks]
        a = auc(liu, ds)
        res[name] = {"median": float(np.median(ds)), "n": len(ds), "auc_liu_lower": a}
        print(f"{name:<4} {len(ds):>3} 块  中位 {np.median(ds):>6.3f}  "
              f"AUC(刘<{name}) = {a:.3f}  {'可分开' if a >= .90 else '分不开'}")
    import json
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = all(v.get("auc_liu_lower", 0) >= .90 for k, v in res.items() if k != "刘慈欣")
    print(f"\n构造效度：{'通过（表层画像能把刘慈欣排在最前）' if ok else '不通过（连作者都分不开）'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
