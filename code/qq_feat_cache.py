"""特征缓存（N19 七轴）。`B.feat` 很慢，缓存后同一批只算一次。

缓存键 = 文件相对路径 + 大小 + mtime，改动即失效。
**不改任何计算口径**：缓存的就是 `band_twoside.feat(t)` 的七个值。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

CACHE = ROOT / "results" / "_featcache"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
POOL = ROOT / "results" / "pool_n19"


def _key(p: Path) -> str:
    st = p.stat()
    return "%s|%d|%d" % (p.name, st.st_size, int(st.st_mtime))


def feats_tag(tag: str) -> np.ndarray:
    """返回该批全部 *.md 的 (n, 7) 特征矩阵，带磁盘缓存。"""
    d = POOL / tag
    files = sorted(d.glob("*.md"))
    if not files:
        raise FileNotFoundError("批为空: %s" % d)
    CACHE.mkdir(parents=True, exist_ok=True)
    cf = CACHE / ("%s.json" % tag)
    old = {}
    if cf.exists():
        try:
            old = json.loads(cf.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
    rows, new, hit = [], {}, 0
    for p in files:
        k = _key(p)
        v = old.get(k)
        if v is None:
            f = B.feat(p.read_text(encoding="utf-8-sig"))
            v = [float(f[a]) for a in AX]
        else:
            hit += 1
        rows.append(v)
        new[k] = v
    if hit != len(files):
        cf.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
    return np.array(rows, float)


def feats_paths(paths) -> np.ndarray:
    return np.vstack([feats_tag(p.parent.name)[[i for i, q in enumerate(sorted(p.parent.glob("*.md"))) if q == p][0]]
                      for p in paths]) if paths else np.zeros((0, len(AX)))
