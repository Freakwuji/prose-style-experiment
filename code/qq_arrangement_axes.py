"""plans/242：构造并验证两根「排列敏感」的轴（D1 段间重叠比 / D2 句间重叠比）。

0 次生成调用，纯本地。
用法：python -X utf8 code/qq_arrangement_axes.py
输出：results/qq_arrangement_axes.json

纪律：本文件字符串内一律用「」，不用 ASCII 双引号。
"""
import json
import random
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "code")
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_arrangement_axes.json"
CORPUS = ROOT / "作品"
CJK = re.compile(r"[\u4e00-\u9fff]")
SEG = re.compile(r"[^。！？]+[。！？]?")


def read_any(p):
    raw = p.read_bytes()
    best, bestn = "", -1
    for enc in ("utf-8-sig", "gb18030"):
        try:
            t = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        n = len(CJK.findall(t))
        if n > bestn:
            best, bestn = t, n
    return best


def cjk_len(t):
    return len(CJK.findall(t))


def paras(t):
    return [p.strip() for p in t.split("\n") if cjk_len(p) >= 8]


def sents(t):
    return [s.strip() for s in SEG.findall(t) if cjk_len(s) >= 8]


def bigrams(unit):
    """只取纯 CJK 相邻二字组。"""
    out = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", unit):
        for i in range(len(run) - 1):
            out.add(run[i:i + 2])
    return out


def ov(A, B):
    if not A or not B:
        return None
    return len(A & B) / min(len(A), len(B))


def ratio(units, rng, n_rand=300):
    """相邻重叠均值 / 随机重叠均值。"""
    if len(units) < 4:
        return None
    B = [bigrams(u) for u in units]
    adj = [ov(B[i], B[i + 1]) for i in range(len(B) - 1)]
    adj = [x for x in adj if x is not None]
    if not adj:
        return None
    rnd = []
    for _ in range(n_rand):
        i, j = rng.randrange(len(B)), rng.randrange(len(B))
        if i == j:
            continue
        x = ov(B[i], B[j])
        if x is not None:
            rnd.append(x)
    if not rnd or np.mean(rnd) <= 1e-9:
        return None
    return float(np.mean(adj) / np.mean(rnd))


def d1d2(text, seed=7):
    rng = random.Random(seed)
    return ratio(paras(text), rng), ratio(sents(text), rng)


# ---------- 冻结口径（plans/243 预注册，勿改） ----------
# plans/242–245 的 `D2'` 原先只存在于临时脚本里，本段把它固化，保证可用仓库代码复现。
DROP_FRAC = 0.05     # 去掉「体内最高频 5% bigram」
N_RAND = 300         # 随机句对数
SEED = 7             # random.Random 种子


def d1(text, seed=SEED):
    """段间重叠比（`D1`）。"""
    return ratio(paras(text), random.Random(seed))


def d2p(text, seed=SEED, drop_frac=DROP_FRAC, n_rand=N_RAND):
    """句间重叠比（`D2'`）——`plans/243` 冻结定义。

    先把每个句子的 bigram 集合减去「该文本内出现频次最高的 drop_frac 比例」的 bigram
    （去掉场景术语等体内高频词），再算 相邻句重叠均值 / 随机句对重叠均值。
    """
    rng = random.Random(seed)
    ss = sents(text)
    if len(ss) < 4:
        return None
    B = [bigrams(s) for s in ss]
    allc = Counter(b for s in B for b in s)
    if not allc:
        return None
    # ⚠ 不能用 most_common()：B 是 set，Counter 的插入顺序依赖字符串哈希（每进程随机），
    # 频次并列时会选出**不同的**高频集合，导致 D2' 跨进程不可复现。
    # 按 (频次降序, bigram 字典序) 排序来固定选择。
    ranked = sorted(allc.items(), key=lambda kv: (-kv[1], kv[0]))
    hot = {g for g, _ in ranked[:max(int(len(allc) * drop_frac), 1)]}
    B = [s - hot for s in B]
    adj = [x for x in (ov(B[i], B[i + 1]) for i in range(len(B) - 1)) if x is not None]
    rnd = []
    for _ in range(n_rand):
        i, j = rng.randrange(len(B)), rng.randrange(len(B))
        if i != j:
            x = ov(B[i], B[j])
            if x is not None:
                rnd.append(x)
    if not adj or not rnd or np.mean(rnd) <= 1e-9:
        return None
    return float(np.mean(adj) / np.mean(rnd))



# ---------- 扰动（与 plans/241 一致） ----------
def p0(t):
    return t


def p1(t):
    out = []
    for p in paras(t):
        s = sents(p)
        for i in range(0, len(s) - 1, 2):
            s[i], s[i + 1] = s[i + 1], s[i]
        out.append("".join(s))
    return "\n".join(out)


def p2(t):
    return "\n".join("".join(sents(p)[::-1]) for p in paras(t))


def p3(t):
    return t.replace("，", "。").replace("、", "。")


def p5(t):
    ps = paras(t)
    random.Random(20261205).shuffle(ps)
    return "\n".join(ps)


PERTURB = [("P0", p0), ("P1", p1), ("P2", p2), ("P3", p3), ("P5", p5)]


def chroma(paths, lo=650, hi=750, want=250):
    out = []
    for p in paths:
        buf = []
        for line in read_any(p).split("\n"):
            line = line.strip()
            if not line:
                continue
            buf.append(line)
            n = cjk_len("\n".join(buf))
            if n >= lo:
                blk = "\n".join(buf)
                if n <= hi:
                    out.append(blk)
                    buf = []
                else:
                    seg = "\n".join(buf)
                    if lo <= cjk_len(seg) <= hi * 1.6:
                        out.append(seg)
                    buf = []
            if len(out) >= want:
                return out
        if buf and len(out) < want:
            seg = "\n".join(buf)
            if cjk_len(seg) >= lo:
                out.append(seg)
    return out


def vec(texts, fn):
    rows = []
    for t in texts:
        a = fn(t)
        if a is not None:
            rows.append(a)
    return np.array(rows, float)


def lda_w(X, Y):
    S = ((len(X) - 1) * np.cov(X, rowvar=False)
         + (len(Y) - 1) * np.cov(Y, rowvar=False)) / (len(X) + len(Y) - 2)
    return np.linalg.solve(S + np.eye(S.shape[0]) * 1e-6, X.mean(0) - Y.mean(0))


def auc(pos, neg):
    a = np.concatenate([pos, neg])
    r = np.argsort(np.argsort(a)) + 1.0
    rp = r[: len(pos)]
    return (rp.sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def half_auc(A, Bm, reps=200, seed=5):
    rng = np.random.default_rng(seed)
    v = []
    for _ in range(reps):
        ia, ib = rng.permutation(len(A)), rng.permutation(len(Bm))
        w = lda_w(A[ia[: len(A) // 2]], Bm[ib[: len(Bm) // 2]])
        v.append(auc(A[ia[len(A) // 2: ]] @ w, Bm[ib[len(Bm) // 2: ]] @ w))
    return np.array(v)


def main():
    random.seed(20261205)
    a_files = sorted((CORPUS / "何夕科幻小说合集（TXT）").glob("*.txt"))
    human = chroma(a_files, want=200)
    print("何夕块 %d" % len(human))
    if len(human) < 60:
        print("块数不足")
        return 1

    res = {"perturb": {}, "human": {}, "machine": {}}

    def stat(v, key):
        arr = np.array([x[key] for x in v if x[key] is not None], float)
        return {"n": len(arr), "median": round(float(np.median(arr)), 3),
                "mean": round(float(arr.mean()), 3)} if len(arr) else {"n": 0}

    print("\n=== §七.1 验证：同一批块的扰动 ===")
    vecs = {}
    for name, fn in PERTURB:
        mut = [fn(t) for t in human]
        pairs = [d1d2(t) for t in mut]
        v = [{"D1": a, "D2": b} for a, b in pairs]
        vecs[name] = np.array([[x["D1"] if x["D1"] else np.nan,
                                x["D2"] if x["D2"] else np.nan] for x in v], float)
        ok = ~np.isnan(vecs[name]).any(axis=1)
        vecs[name] = vecs[name][ok]
        res["perturb"][name] = {"D1": stat(v, "D1"), "D2": stat(v, "D2")}
        print("%-3s D1 %6s ±   D2 %6s   n=%d" %
              (name, res["perturb"][name]["D1"]["median"], res["perturb"][name]["D2"]["median"],
               len(vecs[name])))

    print("\n=== §七.2 判据 ===")
    d1_p0 = res["perturb"]["P0"]["D1"]["median"]
    d1_p5 = res["perturb"]["P5"]["D1"]["median"]
    c1 = (d1_p0 >= 1.30) and (d1_p5 <= 1.10)
    print("C1 D1(P0)=%.3f>=1.30 且 D1(P5)=%.3f<=1.10 ⇒ %s" % (d1_p0, d1_p5, "过" if c1 else "不过"))

    a05 = half_auc(vecs["P0"], vecs["P5"])
    a03 = half_auc(vecs["P0"], vecs["P3"])
    c2 = a05.mean() >= 0.85
    c3 = a03.mean() <= 0.80
    print("C2 AUC(P0 vs P5) = %.3f >= 0.85 ⇒ %s" % (a05.mean(), "过" if c2 else "不过"))
    print("C3 AUC(P0 vs P3) = %.3f <= 0.80 ⇒ %s" % (a03.mean(), "过" if c3 else "不过"))
    res["criteria"] = {"C1": bool(c1), "C2": float(a05.mean()), "C3": float(a03.mean()),
                       "C1_ok": bool(c1), "C2_ok": bool(c2), "C3_ok": bool(c3)}

    # ---- 应用：平台块 ----
    mach_dir = ROOT / "results" / "pool_n19" / "seam2_1"
    mfiles = sorted(mach_dir.glob("s1c*.md"))[:200]
    mach = [p.read_text(encoding="utf-8-sig") for p in mfiles]
    print("\n=== §七.3 应用：人类 vs 平台（%d 份）===" % len(mach))
    hv = vecs["P0"]
    mv = []
    for t in mach:
        a = d1d2(t)
        mv.append([a[0] if a[0] else np.nan, a[1] if a[1] else np.nan])
    mv = np.array(mv, float)
    ok = ~np.isnan(mv).any(axis=1)
    mv = mv[ok]
    print("人类 D1 中位 %.3f ｜ 平台 D1 中位 %.3f" % (np.median(hv[:, 0]), np.median(mv[:, 0])))
    print("人类 D2 中位 %.3f ｜ 平台 D2 中位 %.3f" % (np.median(hv[:, 1]), np.median(mv[:, 1])))
    j = half_auc(hv, mv)
    print("联合 AUC(人类 vs 平台, D1+D2) = %.3f ± %.3f" % (j.mean(), j.std()))
    res["human"] = {"D1": round(float(np.median(hv[:, 0])), 3),
                    "D2": round(float(np.median(hv[:, 1])), 3), "n": len(hv)}
    res["machine"] = {"D1": round(float(np.median(mv[:, 0])), 3),
                      "D2": round(float(np.median(mv[:, 1])), 3), "n": len(mv),
                      "joint_auc": round(float(j.mean()), 4), "auc_sd": round(float(j.std()), 4)}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
