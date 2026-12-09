"""跨进程复现性检查器（`plans/247`/`248` 的教训）。

用法：
    python code/qq_repro_check.py                 # 检查全部已登记指标
    python code/qq_repro_check.py feat d2p        # 只查指定指标

原理：Python 默认对字符串哈希做每进程随机化（`PYTHONHASHSEED`）。
若指标实现里出现「迭代 set 再取前 k 个」「Counter.most_common() 取同频项」
「依赖 dict 插入顺序」等写法，同一份数据在不同进程会算出不同数值，
而这种差异**不会报错**，只会让结论悄悄失去可复现性。

`D2'` 就是这么栽的（`plans/247`）：`most_common()` 在同频时按插入顺序取，
输入又是 `set` ⇒ 每次进程选出不同的高频 bigram 集合。

本脚本把同一指标放到多个 `PYTHONHASHSEED` 下各跑一个独立子进程，
比对结果签名。签名一致 ⇒ 该指标跨进程可复现。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

SEEDS = ["0", "1", "999"]
MACHINE_GLOB = "results/pool_n19/seam2_1/s1c*.md"
N_MACHINE = 40
N_HUMAN = 20


def _cjk(text: str) -> int:
    import re
    return len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", text or ""))


def _sig(values) -> str:
    return hashlib.md5(json.dumps(values, ensure_ascii=False).encode()).hexdigest()[:16]


def _machine_texts(n: int = N_MACHINE) -> list[str]:
    files = sorted(ROOT.glob(MACHINE_GLOB))[:n]
    return [p.read_text(encoding="utf-8-sig") for p in files]


def _human_texts(n: int = N_HUMAN) -> list[str]:
    """取少量人类文本（与 D2'/D1 那批人类集同源，按文件名排序前 N 块）。"""
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    if not d.exists():
        # 缺语料时**不能**返回空列表：下游会把「没算」当成「算过且一致」而静默通过。
        raise SystemExit(
            "[qq_repro_check] 人类语料目录不存在：%s\n"
            "该目录不随仓库分发（人类原文按 §7.1 不再分发）。\n"
            "因此 d1/d2p 两个分支在仓库副本上无法运行——请只用 `feat` 分支，"
            "人类侧七轴比对请改用 results/qq_human_vs_gen.json 的派生量。" % d)
    return Q.chroma(sorted(d.glob("*.txt")), want=n)


# ---------- 指标登记 ----------

def metric_feat() -> dict:
    """N19 八轴（`band_twoside.feat`）+ `C3`。"""
    import band_twoside as B
    axes = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
    rows = []
    for t in _machine_texts():
        f = B.feat(t)
        rows.append([round(float(f[k]), 10) for k in axes])
    return {"n": len(rows), "sig": _sig(rows)}


def metric_d2p() -> dict:
    """`D2'`（句间重叠比，`plans/243` 冻接口径）。"""
    import qq_arrangement_axes as Q
    vals = []
    for t in _machine_texts() + _human_texts():
        v = Q.d2p(t)
        vals.append(None if v is None else round(v, 10))
    return {"n": len(vals), "sig": _sig(vals)}


def metric_d1() -> dict:
    """`D1`（段间重叠比）。"""
    import qq_arrangement_axes as Q
    vals = []
    for t in _machine_texts() + _human_texts():
        v = Q.d1(t)
        vals.append(None if v is None else round(v, 10))
    return {"n": len(vals), "sig": _sig(vals)}


def metric_sents() -> dict:
    """分句 + bigram 集合的**有序**表示（检查分句/正则有隐性顺序依赖）。"""
    import qq_arrangement_axes as Q
    rows = []
    for t in _machine_texts()[:15]:
        ss = Q.sents(t)
        bags = [sorted(Q.bigrams(x)) for x in ss]
        rows.append([len(ss), _sig(bags), _sig([b[::-1] for b in bags])])
    return {"n": len(rows), "sig": _sig(rows)}


def metric_bad() -> dict:
    """⚠️ 阳性对照：刻意写成哈希依赖的版本，**应当被判 ❌**。

    复现 `plans/247` 的错误写法：`Counter.most_common()` 作用在 set 上，
    同频并列时按插入顺序取 ⇒ 跨进程选出不同的高频集合。

    这个指标存在的唯一目的是**证明检查器真的能抓到问题**——
    没有阳性对照的检查器，和一个从没抓过错的仪器一样不可信（`plans/241` 的教训）。
    """
    from collections import Counter
    import qq_arrangement_axes as Q
    vals = []
    for t in _machine_texts()[:15]:
        bags = [Q.bigrams(s) for s in Q.sents(t)]
        c = Counter(b for s in bags for b in s)
        vals.append([g for g, _ in c.most_common(3)])   # ← 故意：同频并列不定序
    return {"n": len(vals), "sig": _sig(vals)}


def metric_l2() -> dict:
    """`|d|`（七轴标准化距离）——P60/P62 的承重指标，2026-12-06 加入。

    检查整条链路：特征提取 → 人类基准 mean/sd → L2 范数，跨进程是否稳定。
    用两个真实池（lean6 / 8键+long2，seed0=9200）算绝对值，
    避免"指标本身稳但池子读进来不稳"这类问题被漏掉。
    """
    from pathlib import Path
    import numpy as np
    from qq_feat_cache import feats_tag
    root = Path(__file__).resolve().parent.parent
    d = json.loads((root / "results" / "qq_human_vs_gen2.json").read_text(encoding="utf-8"))
    byw: dict[str, list] = {}
    for r in d["human"]:
        byw.setdefault(r["w"], []).append(r["x"])
    H = np.array([x for v in byw.values() for x in v], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    vals = []
    for t in ("p62L_200", "p62K_200"):
        M = feats_tag(t)
        vals.append(round(float(np.linalg.norm((M.mean(0) - mu) / sd)), 10))
    return {"n": len(vals), "sig": _sig(vals), "values": vals}




def metric_pct() -> dict:
    """P100 百分位仪器：固定文本上的 median p（去 den_all 依赖）。"""
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import band_twoside as B
    from qq_human_band import windows as _win

    AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
    win = Path(__file__).resolve().parent.parent / "results" / "qq_human_win_feats.json"
    import json as _json
    d = _json.loads(win.read_text(encoding="utf-8"))
    Hs = {k: np.array(v, float) for k, v in d.items()}
    names = list(Hs)
    H = np.vstack([Hs[a] for a in names])
    idx = np.concatenate([np.full(len(Hs[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(D, np.inf)
    Dx = np.where(idx[:, None] == idx[None, :], np.inf, D)
    nn = np.sort(Dx.min(1))

    M = np.array([[B.feat(s)[k] for k in AX] for s in _machine_texts(40)], float)
    Mz = (M - mu) / sd
    dv = np.sqrt(((Mz[:, None, :] - Z[None, :, :]) ** 2).sum(-1)).min(1)
    pr = np.searchsorted(nn, dv, side="right") / len(nn)
    vals = [round(float(x), 6) for x in pr]
    return {"n": len(vals), "sig": _sig(vals), "med_p": float(np.median(pr))}


def metric_disp() -> dict:
    """色散 S（类内平均两两距离，`plans/392/396/407` 的承重指标），2026-12-07 加入。

    固定池 `s1_lean6_200`、固定 50 窗（按文件名排序取前 50，**不用随机**，避免抽样不可复现）、
    四人池标准化。检查：特征缓存读取 → 标准化 → 两两距离 → 均值，整条链路跨进程是否稳定。
    """
    from pathlib import Path
    import numpy as np
    root = Path(__file__).resolve().parent.parent
    AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
    d = json.loads((root / "results" / "qq_human_win_feats.json").read_text(encoding="utf-8"))
    liu = json.loads((root / "results" / "qq_liu_win_feats.json").read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in d.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    cache = json.loads((root / "results" / "qq_disp_screen_feats.json").read_text(encoding="utf-8"))
    keys = sorted([k for k in cache if k.startswith("s1_lean6_200|")],
                  key=lambda s: s.split("|", 1)[1])[:50]
    Z = (np.array([cache[k] for k in keys], float) - mu) / sd
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    vals = [round(float(D[iu].mean()), 10)]
    return {"n": len(Z), "sig": _sig(vals), "values": vals}


def metric_disp13() -> dict:
    """排列轴色散 S13（13 根 `h_band.axes` 轴，`plans/425/428/429` 的承重指标），2026-12-07 加入。

    固定池 `p128_C`（nosim 试点）、固定 15 窗（按文件名排序取前 15，**不用随机**），
    标准化基准用 `results/qq_arrange_human_base.json`（700 字人类窗，n=40 时算出的 mu/sd）。
    检查：读正文 → 算 13 轴 → 标准化 → 两两距离 → 均值，整条链路跨进程是否稳定。
    """
    import sys
    from pathlib import Path
    import numpy as np
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "code"))
    import h_band as HB
    base = json.loads((root / "results" / "qq_arrange_human_base.json").read_text(encoding="utf-8"))
    keys, mu, sd = base["axes"], np.array(base["mu"]), np.array(base["sd"])
    fs = sorted((root / "results" / "pool_n19" / "p128_C").glob("s1c*.md"))[:15]
    vecs = []
    for f in fs:
        txt = None
        for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
            try:
                txt = f.read_text(encoding=enc); break
            except Exception:  # noqa: BLE001
                continue
        if txt is None:
            continue
        a = HB.axes(txt)
        if a:
            vecs.append([float(a[k]) for k in keys])
    Z = (np.array(vecs, float) - mu) / sd
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    vals = [round(float(D[iu].mean()), 10)]
    return {"n": len(Z), "sig": _sig(vals), "values": vals}


def metric_self1() -> dict:
    """1-NN 自认率（`plans/392` 的承重指标），2026-12-07 加入。

    机器侧取 `s1_lean6_200` 前 50 窗（按文件名排序），人类侧取四作者各 120 窗；
    每个机器窗在"机器其余窗 + 四个人类作者"里找最近邻，统计被判回自己类的比例。
    """
    from pathlib import Path
    import numpy as np
    root = Path(__file__).resolve().parent.parent
    d = json.loads((root / "results" / "qq_human_win_feats.json").read_text(encoding="utf-8"))
    liu = json.loads((root / "results" / "qq_liu_win_feats.json").read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in d.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    cache = json.loads((root / "results" / "qq_disp_screen_feats.json").read_text(encoding="utf-8"))
    keys = sorted([k for k in cache if k.startswith("s1_lean6_200|")],
                  key=lambda s: s.split("|", 1)[1])[:50]
    Mz = (np.array([cache[k] for k in keys], float) - mu) / sd
    Z = {a: (H[a] - mu) / sd for a in sorted(H)}
    own = []
    for i in range(len(Mz)):
        others = np.delete(Mz, i, axis=0)
        best_d, best_lab = np.inf, ""
        for j, row in enumerate(others):
            dd = float(np.linalg.norm(Mz[i] - row))
            if dd < best_d:
                best_d, best_lab = dd, "machine"
        for a in sorted(Z):
            for row in Z[a]:
                dd = float(np.linalg.norm(Mz[i] - row))
                if dd < best_d:
                    best_d, best_lab = dd, a
        own.append(1 if best_lab == "machine" else 0)
    vals = [round(float(np.mean(own)), 10), int(sum(own))]
    return {"n": len(Mz), "sig": _sig(vals), "values": vals}


def metric_deff() -> dict:
    """有效维度 `D_eff = (Σλ)²/Σλ²`（`plans/413` 的"云的形状"指标），2026-12-07 加入。

    固定：人类何夕前 50 窗 + 机器 `s1_lean6_200` 前 50 窗（均按排序取，不用随机）。
    """
    from pathlib import Path
    import numpy as np
    root = Path(__file__).resolve().parent.parent
    d = json.loads((root / "results" / "qq_human_win_feats.json").read_text(encoding="utf-8"))
    liu = json.loads((root / "results" / "qq_liu_win_feats.json").read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in d.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    def deff(Z):
        lam = np.clip(np.linalg.eigvalsh(np.cov(Z, rowvar=False))[::-1], 0, None)
        s = lam.sum()
        return float(s * s / float((lam ** 2).sum())) if s > 0 else float("nan")

    vals = [round(deff((H["何夕"][:50] - mu) / sd), 10)]
    cache = json.loads((root / "results" / "qq_disp_screen_feats.json").read_text(encoding="utf-8"))
    keys = sorted([k for k in cache if k.startswith("s1_lean6_200|")],
                  key=lambda s: s.split("|", 1)[1])[:50]
    vals.append(round(deff((np.array([cache[k] for k in keys], float) - mu) / sd), 10))
    return {"n": len(vals), "sig": _sig(vals), "values": vals}


METRICS = {"pct": metric_pct, "feat": metric_feat, "d2p": metric_d2p, "d1": metric_d1,
           "sents": metric_sents, "bad": metric_bad, "l2": metric_l2,
           "disp": metric_disp, "disp13": metric_disp13, "self1": metric_self1, "deff": metric_deff}


# ---------- 父子进程 ----------

def _child(name: str, out_path: str) -> int:
    fn = METRICS[name]
    try:
        payload = {"ok": True, "metric": name, "seed": os.environ.get("PYTHONHASHSEED", "?"), **fn()}
    except Exception as exc:  # noqa: BLE001
        payload = {"ok": False, "metric": name, "seed": os.environ.get("PYTHONHASHSEED", "?"),
                   "error": f"{type(exc).__name__}: {exc}"}
    Path(out_path).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return 0


def _run(name: str) -> list[dict]:
    results = []
    with tempfile.TemporaryDirectory() as td:
        for seed in SEEDS:
            out = Path(td) / f"{name}_{seed}.json"
            env = dict(os.environ)
            env["PYTHONHASHSEED"] = seed
            env["PYTHONIOENCODING"] = "utf-8"
            subprocess.run(
                [sys.executable, "-X", "utf8", __file__, "--child", name, "--out", str(out)],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            )
            if out.exists():
                results.append(json.loads(out.read_text(encoding="utf-8")))
            else:
                results.append({"ok": False, "metric": name, "seed": seed, "error": "子进程未产出"})
    return results


def main(argv: list[str]) -> int:
    if "--child" in argv:
        name = argv[argv.index("--child") + 1]
        out = argv[argv.index("--out") + 1] if "--out" in argv else "child.json"
        return _child(name, out)

    want = [a for a in argv if a in METRICS] or list(METRICS)
    print("跨进程复现性检查（PYTHONHASHSEED = %s）\n" % ", ".join(SEEDS))
    bad = []
    for name in want:
        rows = _run(name)
        sigs = [r.get("sig") for r in rows]
        ok = all(r.get("ok") for r in rows) and len(set(sigs)) == 1
        if not ok:
            bad.append(name)
        print("%-7s %s" % (name, "✅ 一致" if ok else "❌ 不一致"))
        for r in rows:
            if r.get("ok"):
                print("    seed=%-5s n=%-4s sig=%s" % (r.get("seed"), r.get("n"), r.get("sig")))
            else:
                print("    seed=%-5s 失败: %s" % (r.get("seed"), r.get("error")))
        print()
    if bad:
        print("❌ 以下指标跨进程不可复现，**不得写进结论**：%s" % ", ".join(bad))
        return 1
    print("✅ 全部一致：这些指标可跨进程复现。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
