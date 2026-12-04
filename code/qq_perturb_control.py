"""plans/241：仪器量程对照。

给人类文本施加**已知强度**的破坏，看 `band_twoside.feat` 的 7 轴联合 AUC 怎么动。
同时给出本地锚点：
  - P0_within：同一作者、不同块的天然差异
  - P0_cross ：不同作者之间（对应报告里的 0.823 人类参照线）

用法：python -X utf8 code/qq_perturb_control.py
输出：results/qq_perturb_control.json
0 次生成调用，纯本地计算。

⚠ 本文件按纪律不使用 ASCII 双引号做字符串内嵌，全部用 「」。
"""
import json
import random
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, "code")
import numpy as np  # noqa: E402

import band_twoside as B  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_perturb_control.json"
CORPUS = ROOT / "作品"
CJK = re.compile(r"[\u4e00-\u9fff]")
WSENT = re.compile(r"[^。！？]+[。！？]?")


def cjk_len(t: str) -> int:
    return len(CJK.findall(t))


def read_any(p):
    """作品/ 里混着 UTF-8 与 GB18030，按能解出最多汉字者胜出。"""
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


def chroma(paths, lo=650, hi=750, want=400):
    """按行累积成 CJK 窗口，尽量落在 [lo,hi]，保留换行（para 类轴需要）。"""
    out = []
    for p in paths:
        txt = read_any(p)
        buf = []
        for line in txt.split("\n"):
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
                    # 太长：在 CJK 上限处切
                    acc, cut = [], 0
                    for ln in buf:
                        acc.append(ln)
                        cut += cjk_len(ln)
                        if cut >= hi:
                            break
                    seg = "\n".join(acc)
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


def sentences(para):
    return [s for s in WSENT.findall(para) if s.strip()]


def paras(t):
    return [p.strip() for p in t.split("\n") if p.strip()]


def p0(t):
    return t


def p1(t):  # 交换相邻两句
    out = []
    for p in paras(t):
        s = sentences(p)
        for i in range(0, len(s) - 1, 2):
            s[i], s[i + 1] = s[i + 1], s[i]
        out.append("".join(s))
    return "\n".join(out)


def p2(t):  # 段内句子逆序
    return "\n".join("".join(sentences(p)[::-1]) for p in paras(t))


def p3(t):  # 逗号→句号
    return t.replace("，", "。").replace("、", "。")


FILLER = "他站在那儿，什么也没说，像一块被雨泡烂的木头。"


def p4(t):  # 每段插入固定模板句（会增长度，单独报）
    return "\n".join(p + FILLER for p in paras(t))


def p5(t):  # 段落整体打乱
    ps = paras(t)
    random.shuffle(ps)
    return "\n".join(ps)


PERTURB = [("P1", p1), ("P2", p2), ("P3", p3), ("P4", p4), ("P5", p5)]


def feats(texts):
    rows, lens = [], []
    for t in texts:
        f = B.feat(t)
        rows.append([f[k] for k in AX])
        lens.append(cjk_len(t))
    return np.array(rows, float), np.array(lens, float)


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
        v.append(auc(A[ia[len(A) // 2:] ] @ w, Bm[ib[len(Bm) // 2:] ] @ w))
    return np.array(v)


AX = ("O3c", "O3", "S1", "C2", "C", "Bc", "ci")

def main():
    random.seed(20261205)
    a_dir = CORPUS / "何夕科幻小说合集（TXT）"
    b_dir = CORPUS / "王晋康"
    a_files = sorted(a_dir.glob("*.txt"))
    b_files = sorted(b_dir.glob("*.txt"))
    print("何夕 %d 文件 / 王晋康 %d 文件" % (len(a_files), len(b_files)))

    cha = chroma(a_files, want=250)
    chb = chroma(b_files, want=250)
    print("块数：何夕 %d / 王晋康 %d" % (len(cha), len(chb)))
    if len(cha) < 80 or len(chb) < 40:
        print("!! 块数不足，退出")
        return 1

    # 何夕 一半参照 / 一半被扰动；王晋康全部作跨作者参照
    n = len(cha) // 2
    ref_txt, probe_txt = cha[:n], cha[n:]
    XA, LA = feats(ref_txt)          # 参照
    XB, LB = feats(probe_txt)        # 将被扰动
    XC, LC = feats(chb)              # 跨作者

    res = {"axes": list(AX), "n_ref": len(XA), "n_probe": len(XB), "n_cross": len(XC),
           "perturb": {}, "anchors": {}}

    def pack(v, lens):
        return {"auc": round(float(v.mean()), 4), "sd": round(float(v.std()), 4),
                "p05": round(float(np.percentile(v, 5)), 4),
                "p95": round(float(np.percentile(v, 95)), 4),
                "median_cjk": int(st.median(lens))}

    res["anchors"]["P0_within"] = pack(half_auc(XA, XB), list(LA) + list(LB))
    res["anchors"]["P0_cross"] = pack(half_auc(XA, XC), list(LA) + list(LC))
    print("\n锚点：within %.3f ｜ cross %.3f" %
          (res["anchors"]["P0_within"]["auc"], res["anchors"]["P0_cross"]["auc"]))

    print("\n%-4s %8s %8s %10s  %s" % ("扰动", "AUC", "sd", "中位字数", "说明"))
    for name, fn in PERTURB:
        mut = [fn(t) for t in probe_txt]
        XM, LM = feats(mut)
        v = half_auc(XA, XM)
        res["perturb"][name] = pack(v, list(LM))
        note = "长度变化 %+d" % int(st.median(LM) - st.median(LB))
        print("%-4s %8.3f %8.3f %10d  %s" % (name, v.mean(), v.std(), st.median(LM), note))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写", OUT)

    # 判据
    p5 = res["perturb"]["P5"]["auc"]
    p1 = res["perturb"]["P1"]["auc"]
    lo = res["anchors"]["P0_within"]["auc"]
    print("\n=== plans/241 判据 ===")
    print("C1 AUC(P5)>=0.90 ? %.3f ⇒ %s" % (p5, "过" if p5 >= 0.90 else "**不过 ⇒ 仪器无量程**"))
    print("C3 AUC(P1)>P0_within(%.3f) ? %.3f ⇒ %s" % (lo, p1, "过" if p1 > lo else "不过"))
    seq = [(k, res["perturb"][k]["auc"]) for k, _ in PERTURB]
    drop = sum(1 for i in range(len(seq) - 1) if seq[i + 1][1] < seq[i][1])
    print("C2 单调（允许1处逆序）：实际逆序 %d 处 ⇒ %s" % (drop, "过" if drop <= 1 else "不过"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
