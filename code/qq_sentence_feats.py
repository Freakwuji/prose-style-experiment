"""P3：句内高阶特征穷尽（`plans/255`）。纯本地，0 次生成调用。

设计调整（写在文件头，避免事后解释）：
原计划用 `qq_human_vs_gen2.json` 里的 2706 个人类块，但该文件只存了七轴 `x`、**没有原文**，
而当初的切块脚本是内联执行的、未入库 ⇒ 无法精确复原那批块。
因此改为：**用本文件的确定性切块器重新切人类原文**，在**同一批块**上同时算
七轴（C0 基线）与 24 项句内特征（C1/C2）——三者口径自洽，可内部比较，
代价是绝对数值不能直接与旧的 0.822 对齐（C0 会重新给出该批块的基线）。

切块规则：按空行/换行分段，累加至 ≥600 汉字即切，超过 900 则在段末截断。
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

WORKS = ROOT / "作品"
MACHINE = ROOT / "results" / "pool_n19" / "seam2_1"
OUT = ROOT / "results" / "qq_sentence_feats.json"

AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
AUTHORS = ["何夕", "王晋康", "韩松"]
REPS = 200
SEED = 31
LO, HI = 600, 900

SENT_SPLIT = re.compile(r"[。！？!?…]+")
PUNCT = {"，": 1, ",": 1, "。": 1, ".": 1, "？": 1, "?": 1, "！": 1, "!": 1,
         "：": 1, "；": 1, "…": 1, "、": 1, "「": 1, "」": 1}
FUNC = ["的", "了", "在", "是", "也", "就", "都"]
PRON_START = set("他她它我你")


def read_any(p: Path) -> str:
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            t = raw.decode(enc)
            if len(re.findall(r"[\u4e00-\u9fff]", t)) > 200:
                return t
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def cjk_only(t: str) -> str:
    return "".join(ch for ch in t if "\u3400" <= ch <= "\u9fff")


def chunk_text(text: str, lo=LO, hi=HI) -> list[str]:
    body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", body) if cjk_only(p).strip()]
    out, buf, n = [], [], 0
    for p in paras:
        c = len(cjk_only(p))
        if n and n + c > hi:
            if n >= lo:
                out.append("\n\n".join(buf))
                buf, n = [p], c
            else:
                buf.append(p)
                n += c
                out.append("\n\n".join(buf))
                buf, n = [], 0
            continue
        buf.append(p)
        n += c
        if n >= lo:
            out.append("\n\n".join(buf))
            buf, n = [], 0
    if n >= lo:
        out.append("\n\n".join(buf))
    # 兜底：单段超长（有文件整篇一段，最长 13009 字）会把 句长/段句数 拉爆
    fixed = []
    for ch in out:
        c = len(cjk_only(ch))
        if c <= hi:
            fixed.append(ch)
            continue
        sents = [s for s in SENT_SPLIT.split(ch) if cjk_only(s).strip()]
        buf2, n2 = [], 0
        for s in sents:
            k = len(cjk_only(s))
            if n2 + k > hi and n2 >= lo:
                fixed.append("。".join(buf2) + "。")
                buf2, n2 = [s], k
            else:
                buf2.append(s)
                n2 += k
        if n2 >= lo:
            fixed.append("。".join(buf2) + "。")
    return fixed


def entropy(counts) -> float:
    tot = sum(counts)
    if tot <= 0:
        return 0.0
    p = [c / tot for c in counts if c > 0]
    return float(-sum(x * math.log(x, 2) for x in p))


def sent_feats(text: str) -> dict:
    body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    sents = [s.strip() for s in SENT_SPLIT.split(body) if cjk_only(s).strip()]
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if cjk_only(p).strip()] or [body]
    cj = cjk_only(body)
    n_chars = max(len(cj), 1)
    per100 = n_chars / 100.0
    lens = [len(cjk_only(s)) for s in sents] or [0]
    mean_len = st.mean(lens)
    sd_len = st.pstdev(lens) if len(lens) > 1 else 0.0
    p10, p90 = (np.percentile(lens, [10, 90]) if len(lens) > 1 else (lens[0], lens[0]))
    per_para = [len([s for s in SENT_SPLIT.split(p) if cjk_only(s).strip()]) for p in paras] or [0]
    pc = Counter()
    for ch in body:
        if ch in PUNCT:
            pc[ch] += 1
    heads = [cjk_only(s)[:2] for s in sents if len(cjk_only(s)) >= 2]
    tail = re.compile(r"[了的着]\s*$")
    tri = Counter(cj[i:i + 3] for i in range(len(cj) - 2))
    periods = pc["。"] + pc["."] or 1
    return {
        "句长均值": mean_len, "句长SD": sd_len, "句长CV": sd_len / mean_len if mean_len else 0.0,
        "句长P90P10": (float(p90) / float(p10)) if p10 else 0.0,
        "句长熵": entropy(Counter(min(int(x // 10), 9) for x in lens).values()),
        "段句数均值": st.mean(per_para),
        "段句数SD": st.pstdev(per_para) if len(per_para) > 1 else 0.0,
        "段句数熵": entropy(Counter(per_para).values()),
        "逗号密度": (pc["，"] + pc[","]) / per100, "句号密度": (pc["。"] + pc["."]) / per100,
        "问号密度": (pc["？"] + pc["?"]) / per100, "叹号密度": (pc["！"] + pc["!"]) / per100,
        "冒分号密度": (pc["："] + pc["；"]) / per100,
        "省略号密度": pc["…"] / per100, "顿号密度": pc["、"] / per100,
        "引号密度": (pc["「"] + pc["」"]) / per100,
        "句号逗号比": (pc["。"] + pc["."]) / ((pc["，"] + pc[","]) or 1),
        "问句占比": (pc["？"] + pc["?"]) / periods,
        "句首多样性": (len(set(heads)) / len(heads)) if heads else 0.0,
        "代词句首占比": (sum(1 for s in sents if cjk_only(s)[:1] in PRON_START) / len(sents)) if sents else 0.0,
        "了着结尾占比": (sum(1 for s in sents if tail.search(s)) / len(sents)) if sents else 0.0,
        "说话句占比": (sum(1 for s in sents if ("说" in s or "道" in s or "问" in s)) / len(sents)) if sents else 0.0,
        "引号起段占比": (sum(1 for p in paras if p.lstrip().startswith(("「", "\u201c"))) / len(paras)) if paras else 0.0,
        "三字格密度": (sum(v for _, v in tri.most_common(20)) / per100) if per100 else 0.0,
        "平均词长": len(cj) / max(len(tri), 1),
        **{"虚词_" + f + "密度": body.count(f) / per100 for f in FUNC},
    }


def rankauc(p, n) -> float:
    a = np.concatenate([p, n])
    r = np.argsort(np.argsort(a)) + 1.0
    rp = r[: len(p)]
    return float((rp.sum() - len(p) * (len(p) + 1) / 2) / (len(p) * len(n)))


def half_auc(A: np.ndarray, Bv: np.ndarray, reps: int = REPS, seed: int = SEED) -> float:
    if len(A) < 8 or len(Bv) < 8:
        return float("nan")
    rng = np.random.default_rng(seed)
    d = A.shape[1]
    ha, hb = len(A) // 2, len(Bv) // 2
    v = []
    for _ in range(reps):
        i, j = rng.permutation(len(A)), rng.permutation(len(Bv))
        a1, b1 = A[i[:ha]], Bv[j[:hb]]
        S = (np.cov(a1.T) + np.cov(b1.T)) / 2 + np.eye(d) * 1e-6
        mu = np.vstack([a1, b1]).mean(0)
        w = np.linalg.solve(S, a1.mean(0) - b1.mean(0))
        v.append(rankauc((A[i[ha:]] - mu) @ w, (Bv[j[hb:]] - mu) @ w))
    return float(np.mean(v))


def collect_human():
    per_author = {}
    for a in AUTHORS:
        d = WORKS / {"何夕": "何夕科幻小说合集（TXT）", "王晋康": "王晋康", "韩松": "韩松"}[a]
        if not d.exists():
            continue
        rows = []
        for p in sorted(d.glob("*.txt")):
            for ch in chunk_text(read_any(p)):
                f = B.feat(ch)
                if not (float(f["C3"]) == 0):
                    continue
                rows.append((f, sent_feats(ch)))
        per_author[a] = rows
    return per_author


def main() -> int:
    print("切块并计算特征（人类原稿）…")
    per_author = collect_human()
    for a, rows in per_author.items():
        print("  %-6s %4d 块" % (a, len(rows)))

    BANDS = {}
    for band, keep in (("全量", lambda f: True),
                       ("干净稿", lambda f: float(f["C3"]) == 0 and LO <= float(f["len"]) <= HI)):
        rows = []
        for p in sorted(MACHINE.glob("*.md")):
            t = p.read_text(encoding="utf-8-sig")
            f = B.feat(t)
            if not keep(f):
                continue
            rows.append((f, sent_feats(t)))
        BANDS[band] = rows
        print("机器批 %s：%d 份" % (band, len(rows)))
    mrows = BANDS["干净稿"]

    names = list(mrows[0][1])
    X7 = lambda rows: np.array([[float(f[k]) for k in AX] for f, _ in rows])
    X24 = lambda rows: np.array([[float(s[k]) for k in names] for _, s in rows])

    HALF = np.vstack([X7(per_author[a]) for a in per_author if a in ("何夕", "韩松")])
    HALF24 = np.vstack([X24(per_author[a]) for a in per_author if a in ("何夕", "韩松")])
    MX7, MX24 = X7(mrows), X24(mrows)

    print("\n--- 主比较：人类(何夕+韩松 池) vs 机器 ---")
    base = half_auc(HALF, MX7)
    ext = half_auc(HALF24, MX24)
    print("  七轴基线 AUC      %.3f" % base)
    print("  24 项扩展 AUC     %.3f   （增益 %+.3f）" % (ext, ext - base))

    print("\n--- 维度效应对照：人类对（何夕 vs 王晋康）---")
    A7, B7 = X7(per_author["何夕"]), X7(per_author["王晋康"])
    A24, B24 = X24(per_author["何夕"]), X24(per_author["王晋康"])
    hb = half_auc(A7, B7)
    he = half_auc(A24, B24)
    print("  七轴 AUC %.3f | 24 项 AUC %.3f （增益 %+.3f）" % (hb, he, he - hb))

    print("\n--- 单特征最大可分性（人类池 vs 机器，rank AUC，不拟合）---")
    singles = {}
    for i, nm in enumerate(names):
        singles[nm] = round(rankauc(HALF24[:, i], MX24[:, i]), 3)
    for nm, v in sorted(singles.items(), key=lambda kv: -kv[1])[:6]:
        print("  %-14s %.3f" % (nm, v))
    print("  …最低：%s" % ", ".join("%s %.3f" % (k, v) for k, v in sorted(singles.items(), key=lambda kv: kv[1])[:3]))

    c0 = abs(base - 0.82) <= 0.03
    c1 = ext >= 0.823
    c2 = (not c1) and max(singles.values()) <= 0.75
    c3 = (ext - base) < 0.02
    print("\n判据(plans/255 §三)：C0 基线 0.82±0.03=%s(%.3f) | C1 扩展≥0.823=%s | C2 单特征≤0.75=%s | C3 增益<0.02=%s"
          % (c0, base, c1, c2, c3))

    OUT.write_text(json.dumps({
        "note": "人类块由本文件重切（原 qq_human_vs_gen2 无原文）⇒ 绝对数值不与旧 0.822 直接对齐",
        "n_human": {a: len(r) for a, r in per_author.items()},
        "n_machine_clean": len(mrows), "features": names,
        "base_7axis_auc": round(base, 3), "ext_24_auc": round(ext, 3),
        "human_pair": {"7axis": round(hb, 3), "ext24": round(he, 3)},
        "singles": singles,
        "criteria": {"C0_baseline_ok": bool(c0), "C1_ext_reaches_0823": bool(c1),
                     "C2_all_singles_low": bool(c2), "C3_gain_small": bool(c3)},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
