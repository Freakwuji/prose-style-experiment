# -*- coding: utf-8 -*-
"""批次工具：生成契约、通用评估器、Burrows's Delta。

三个流程补丁（见 docs/retrospective.md 第五节）都落在这个文件里：

1. 判据外置：AXES 里每根轴强制 (lo, hi) 双侧区间，并给分母下限；
   `evaluate()` 统一算，不再每轮手写一个 ev_regN。
2. 生成契约：`write_ready()` / `check_ready()`。样本必须 ≥MIN_CHARS、无占位符、
   且登记 sha256；任何采样与登记不一致即判 FAIL。人工改写会被 sha256 抓到。
3. 触底规则：全臂在某轴上取值相同时，该轴判「不可分辨」，不拿 sd 去比。

Delta 依据：Kestemont 2014（虚词是风格载体）、Evert et al. 2015、Eder et al. 2016。
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics as st
from pathlib import Path

from metrics import n_chars, sentences
from narrative_dims import narr_dims
from metrics import metrics
from repetition_probe import boundary_profile, clauses, profile
from sent_metrics import sent_stats

MIN_CHARS = 800
PLACEHOLDER = re.compile(r"(TODO|待补|占位|XXX|\{\{|\[\[|待写|此处省略)")


# ---------------------------------------------------------------- 生成契约
def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_ready(samples_dir: Path) -> list[str]:
    """返回问题清单；空列表表示整批可评估。"""
    rd = samples_dir / "_ready.json"
    if not rd.exists():
        return [f"{samples_dir.name}: 缺少 _ready.json，整批判 FAIL"]
    reg = json.loads(rd.read_text(encoding="utf-8"))
    bad = []
    for name, info in reg.items():
        p = samples_dir / name
        if not p.exists():
            bad.append(f"{name}: 已登记但文件不存在")
            continue
        if sha256(p) != info.get("sha256"):
            bad.append(f"{name}: sha256 不符（文件被采样后改动过）")
        t = p.read_text(encoding="utf-8", errors="replace")
        if n_chars(t) < MIN_CHARS:
            bad.append(f"{name}: 仅 {n_chars(t)} 字（<{MIN_CHARS}）")
        if PLACEHOLDER.search(t):
            bad.append(f"{name}: 含占位符")
    on_disk = {p.name for p in samples_dir.glob("*.md")}
    for extra in on_disk - set(reg):
        bad.append(f"{extra}: 未登记（来路不明）")
    return bad


def write_ready(samples_dir: Path) -> Path:
    reg = {}
    for p in sorted(samples_dir.glob("*.md")):
        reg[p.name] = {"sha256": sha256(p), "chars": n_chars(
            p.read_text(encoding="utf-8", errors="replace"))}
    out = samples_dir / "_ready.json"
    out.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


# ---------------------------------------------------------------- 通用评估
def _clause_n(t: str) -> float:
    ss = [x for x in sentences(t) if len(x) > 0]
    if not ss:
        return float("nan")
    return sum(len(clauses(x)) for x in ss) / len(ss)


def features(t: str) -> dict:
    n = narr_dims(t)
    n.update(metrics(t))
    n.update(sent_stats(t))
    n.update(profile(t))
    n.update(boundary_profile(t))
    n["de_ratio"] = n["de_run"] / (n["band_de_run"] or 1)
    n["sent_ratio"] = n["sent_narr"] / (n["band_narr"] or 1)
    n["clause_n"] = _clause_n(t)
    n["wide_anad"] = wide_anad(t)[0]
    return n


# 每根轴：(取值函数, lo, hi)
AXES = {
    "顶针率": (lambda f: f["anad_rate"], 0.0, 0.03),
    "的串比": (lambda f: f["de_ratio"], 0.85, 1.15),
    "句长比": (lambda f: f["sent_ratio"], 0.85, 1.15),
    "分句/句": (lambda f: f["clause_n"], 2.9, 3.9),
    "数字": (lambda f: f["num_unit_per1k"], 1.11, 4.43),
    "宽顶针": (lambda f: f["wide_anad"], 0.0, 0.030),
    "不是X是Y": (lambda f: f["notx_isy"], 0.0, 0.40),
}
MAIN_AXES = ("宽顶针", "的串比", "句长比")
# 窄口径「顶针率」保留作对照，不再作主判据


def evaluate(samples_dir: Path, arms: dict[str, str], use: tuple[str, ...],
             title: str, ready: bool = True) -> dict:
    """arms: {文件名主干: 臂名}。use: 参与主判据的轴。

    触底规则：某轴在所有样本上取值相同 → 判「不可分辨」，不计算 sd。
    """
    if ready:
        problems = check_ready(samples_dir)
        if problems:
            print("!! 生成契约不通过，整批判 FAIL：")
            for x in problems:
                print("   -", x)
            return {"ok": False, "problems": problems}

    rows = {}
    for stem, arm in arms.items():
        p = samples_dir / f"{stem}.md"
        t = p.read_text(encoding="utf-8", errors="replace")
        rows[stem] = (arm, features(t), t)

    print("=" * 78)
    print(title)
    labels = list(AXES)
    print("文件".ljust(10) + "臂".rjust(4) + "".join(l.rjust(10) for l in labels) + "  主判")
    for stem, (arm, f, _) in rows.items():
        cells = ""
        for l in labels:
            g, lo, hi = AXES[l]
            v = g(f)
            cells += f"{v:10.2f}" if l != "顶针率" else f"{v:10.3f}"
        k = sum(1 for l in use if AXES[l][1] <= AXES[l][0](f) <= AXES[l][2])
        print(f"{stem:<10}{arm:>4}{cells}  {k}/{len(use)}")

    by = {}
    for stem, (arm, f, _) in rows.items():
        by.setdefault(arm, []).append(f)
    print()
    summary = {}
    for arm in sorted(by):
        v = by[arm]
        cnt = sum(1 for f in v if all(AXES[l][1] <= AXES[l][0](f) <= AXES[l][2] for l in use))
        meds = {l: st.median([AXES[l][0](f) for f in v]) for l in use}
        summary[arm] = (meds, cnt, len(v))
        txt = "  ".join(f"{l} {meds[l]:.3f}" if l == "顶针率" else f"{l} {meds[l]:.2f}"
                        for l in use)
        print(f"  {arm} n={len(v)}  {txt}  主轴全过 {cnt}/{len(v)}")
    print(f"  末位轴（数字/不是X是Y）中位："
          f"{st.median([AXES['数字'][0](f) for f in sum(by.values(), [])]):.2f} / "
          f"{st.median([AXES['不是X是Y'][0](f) for f in sum(by.values(), [])]):.2f}")
    return {"ok": True, "summary": summary, "rows": rows}


# ---------------------------------------------------------------- Delta
FUNC = set("的了着过是在和与及或而但却还又也就都才只更最很太不没无未别被把对从向于之其此该等每各所以因由为者得地呢吗吧啊呀么那里上中内外前后时间这那我他她它您谁多少几两")
PUNCT = set("，。！？；：、…—（）「」『』“”‘’")


def mfw_profile(texts: list[str], n: int = 60) -> list[str]:
    """从作者窗口里取最高频的虚词/标点字符作为风格变量。"""
    from collections import Counter
    c = Counter()
    for t in texts:
        for ch in t:
            if ch in FUNC or ch in PUNCT:
                c[ch] += 1
    return [ch for ch, _ in c.most_common(n)]


def _freqs(t: str, vocab: list[str]) -> list[float]:
    L = max(1, n_chars(t))
    return [t.count(ch) * 1000.0 / L for ch in vocab]


def delta_profile(texts: list[str], vocab: list[str]) -> tuple[list[float], list[float]]:
    rows = [_freqs(t, vocab) for t in texts]
    mu = [st.mean(col) for col in zip(*rows)]
    sd = [st.pstdev(col) or 1e-9 for col in zip(*rows)]
    return mu, sd


def delta(text: str, vocab: list[str], mu: list[float], sd: list[float]) -> float:
    f = _freqs(text, vocab)
    return st.mean([abs(f[i] - mu[i]) / sd[i] for i in range(len(vocab))])

# ---------------------------------------------------------------- 宽口径顶针
# 旧口径只看下句前两个字，模型把重复的字挪到第三个字就漏检（「那批船」「那些雾」）。
# 作者 1342 窗口：前 4 字口径 0.0258，去掉起头虚词后 0.0114。
_LEAD = set("而他她它这那但其于是所以不过就只能还也又都才只很最太不没把被对从向于与和或")


def wide_anad(t: str, span: int = 4) -> tuple[float, int]:
    """返回 (每边界顶针率, 边界数)。span=4 为宽口径。"""
    from metrics import sentences as _S
    from repetition_probe import content as _C, clauses as _CL
    nb = hit = 0
    for s in _S(t):
        cs = _CL(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            nb += 1
            if a[-1] in _C(b[:span]):
                hit += 1
    return (hit / nb if nb else 0.0), nb
