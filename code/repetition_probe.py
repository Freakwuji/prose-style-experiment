# -*- coding: utf-8 -*-
"""重复与堆砌：用户盲测判据的量化（第 15 条实验的前置测量）。

来源不是我的假设，是用户 2026-11-30 对 r7 盲测包的实际判断理由。原话要点：

  1. 「十分喜欢第一人称」
  2. 「经常使用『刻得浅，被尘填满，得侧着头借光才认得出』这种短句」
  3. 「『还是那种迟钝的、旧式的、会让人缩一下的痛』『是算得清、排得开的麻烦事』
      这类短句堆砌形成的形容句式」
  4. 「十分经典的『麻烦的不是包住它，是包住它之后』这种『不是,,是』句式」
  5. 「『被我望穿，也被我望忘』，这里面『望忘』这种不明所以的生造词」
  6. 「『它是一寸一寸退的，退了很多年，退到我以为它会一直这样退下去』，
      一个『退』字在三个被逗号隔开的短句中都出现了」
  7. 「『我在这里站了多久，我没有算。算过，后来不算了。』这里也是『算』出现过多次」
  8. 「平时的创作中可能会偶尔使用这种重复的句式来作为某种表达，
      但不会这样过分使用，以至于过于频繁出现」

对应的可测口径（全部按千字归一）：
  chain3      同一实字在连续三个逗号分句中出现（第 6、7 条）
  anadiplo    顶针：上一分句末字在下一分句开头复现
  notx_isy    「不是……，是……」句式（第 4 条）
  de_list     「的、」列举式定语（第 3 条前半）
  de_run      连续两个「的」字定语紧邻（A的B的）
  first_person 我/我们 密度（第 1 条）

为什么必须先量作者：
用户说的是「平时创作不会这样过分使用」。若作者本人也高频这么写，
那用户识别的其实不是 AI 味，而是他自己没有意识到的作者特征 ——
这两种解释的应对完全相反，所以不能先改再验。
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, sentences, per1k    # noqa: E402

RES = ROOT / "results"
OUT = RES / "repetition_probe.json"
LO, HI = 700, 1300

CLAUSE = re.compile(r"[，,、；;：:]")
STOP = set("的了是在有和就不都一个上也很到说要去你会着没有看好这那么什么"
           "自己因为所以但是如果可是而且然后已经还再又才只最更被把给让对从向")
NOTX = re.compile(r"不是[^。！？]{1,28}?[，,]?\s*是")
DE_LIST = re.compile(r"的[、，]")
DE_RUN = re.compile(r"的[^，。！？、]{1,10}的")
FIRST = re.compile(r"我")


def clauses(sent: str):
    return [c.strip() for c in CLAUSE.split(sent) if c.strip()]


def content(s: str):
    return [c for c in s if "\u4e00" <= c <= "\u9fff" and c not in STOP]


def _head(b: str, span: int):
    """下一分句开头 span 个字里的汉字（**不扣 STOP**，R3 修正）。"""
    return [c for c in b[:span] if "\u4e00" <= c <= "\u9fff"]


def anadiplosis(t: str, span: int = 2) -> int:
    """顶针：上一分句末字复现在下一分句开头 span 字内。

    **R3 修正（2026-12-01）**：原实现两侧都过 `content()`（扣 STOP 表），
    于是末字是「了/的/看」的顶针（`他来了，来了就不肯走`）永远数不到——
    STOP 表在符号层抹掉了功能层最常被顶针的字。现在只认「末字是汉字」
    +「下一分句开头 span 字里有同一个字」，不再扣 STOP。
    旧口径保留为 `anadiplosis_stopfiltered()`，历史数字可复现。
    """
    hits = 0
    for s in sentences(t):
        cs = clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            last = a[-1]
            if not ("\u4e00" <= last <= "\u9fff"):
                continue
            if last in _head(b, span):
                hits += 1
    return hits


def anadiplosis_stopfiltered(t: str, span: int = 2) -> int:
    """旧口径（扣 STOP 表）。**已停用**，仅为复现历史数字。"""
    hits = 0
    for s in sentences(t):
        cs = clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            if a[-1] in content(b[:span]):
                hits += 1
    return hits


def chain3(t: str) -> int:
    """同一实字出现在连续三个分句里，记一次。"""
    hits = 0
    for s in sentences(t):
        cs = clauses(s)
        if len(cs) < 3:
            continue
        sets = [set(content(c)) for c in cs]
        for i in range(len(cs) - 2):
            hits += len(sets[i] & sets[i + 1] & sets[i + 2])
    return hits


def degree_comp(t: str) -> int:
    """程度补语型顶针：上一分句末字在下一分句带「到／得」处复现。

    R3 同样去掉 STOP 扣字（理由同 `anadiplosis`）。作者实测 0.01/千字、
    99.1% 的窗口为 0，是最主要的残余来源（见 plans/09 第 17 条）。"""
    hits = 0
    for s in sentences(t):
        cs = clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or len(b) < 2 or b[1] not in "到得":
                continue
            last = a[-1]
            if "\u4e00" <= last <= "\u9fff" and last in _head(b, 2):
                hits += 1
    return hits


def profile(t: str) -> dict:
    c = n_chars(t) or 1
    return {
        "chain3": per1k(chain3(t), c),
        "anadiplo": per1k(anadiplosis(t), c),
        "degcomp": per1k(degree_comp(t), c),
        "notx_isy": per1k(len(NOTX.findall(t)), c),
        "de_list": per1k(len(DE_LIST.findall(t)), c),
        "de_run": per1k(len(DE_RUN.findall(t)), c),
        "first_person": per1k(len(FIRST.findall(t)), c),
        "clauses_per_sent": (st.mean([len(clauses(s)) for s in sentences(t)])
                             if sentences(t) else 0.0),
    }


KEYS = ["chain3", "anadiplo", "notx_isy", "de_list", "de_run",
        "first_person", "clauses_per_sent"]


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    wins = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= LO:
                if n_chars(buf) <= HI:
                    wins.append(buf)
                buf = ""

    rows = [profile(w) for w in wins]
    print(f"作者参照池 n={len(rows)} 窗口（700–1300 字）\n")
    print(f"{'口径':<18}{'均值':>9}{'中位':>9}{'p75':>9}{'p95':>9}{'恰为0占比':>11}")
    for k in KEYS:
        v = sorted(r[k] for r in rows)
        q = lambda p: v[min(int(p * len(v)), len(v) - 1)]
        print(f"{k:<18}{st.mean(v):>9.2f}{st.median(v):>9.2f}"
              f"{q(0.75):>9.2f}{q(0.95):>9.2f}"
              f"{sum(1 for x in v if x == 0)/len(v):>11.1%}")

    table = {"author": {k: round(st.mean(r[k] for r in rows), 4) for k in KEYS}}
    arms = ["samples_bon", "samples_anchor", "samples_r5", "samples_reg1",
            "samples_reg2", "samples_reg3", "samples_reg5c"]
    print(f"\n{'批次':<16}{'n':>4}" + "".join(f"{k[:9]:>10}" for k in KEYS))
    print(f"{'作者':<16}{len(rows):>4}" +
          "".join(f"{st.mean(r[k] for r in rows):>10.2f}" for k in KEYS))
    for a in arms:
        d = RES / a
        if not d.is_dir():
            continue
        ps = []
        for p in sorted(d.glob("*.md")):
            t = p.read_text(encoding="utf-8", errors="replace")
            if n_chars(t) < 300:
                continue
            ps.append(profile(t))
        if not ps:
            continue
        table[a] = {k: round(st.mean(x[k] for x in ps), 4) for k in KEYS}
        print(f"{a:<16}{len(ps):>4}" +
              "".join(f"{st.mean(x[k] for x in ps):>10.2f}" for k in KEYS))

    OUT.write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# ── 边界口径（第 19 条起使用）──────────────────────────────────────────
# 为什么换口径：顶针链条在句子内部，分句多既拉长句子又多出交接点，
# 所以「每千字顶针数」与句长正相关（+0.428），与直觉相反。
# 正确口径是**每个分句边界上的顶针率**。
# 作者：边界 57.22 个/千字，顶针 0.622 个/千字，每边界顶针率 0.0107。
# 各批：reg9 0.0645 / reg11 0.1072 / reg12 0.1351 / reg10 0.2813。
PRON_START = set("他她它我你其此该这那谁您")
CONJ_START = set("但可所因于而且并则虽如或还就")
TIME_START = set("后前当现今次一每过上下里外内中间终始")
NUM_START = set("一二三四五六七八九十百千万亿几多少")


def boundary_profile(t: str) -> dict:
    """每边界顶针率、以及交界处各类开头词的比例。

    作者实测（60271 个边界）：名词/其他 61.4%｜代词 21.4%｜连词 10.2%
    ｜时间方位 4.8%｜顶针 1.1%｜数量 1.0%。
    我们（reg11/reg12）：名词/其他 71.9%｜代词 8.7–10.2%｜连词 1.3–3.1%
    ｜时间方位 4%｜顶针 10.9–13.6%。即作者用代词和连词顶替了顶针的位置。
    """
    c = n_chars(t) or 1
    bound = 0
    hit = 0
    pron = conj = time_ = num = 0
    for s in sentences(t):
        cs = clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not b:
                continue
            bound += 1
            if a and a[-1] in content(b[:2]):
                hit += 1
                continue
            h = b[0]
            if h in PRON_START:
                pron += 1
            elif h in CONJ_START:
                conj += 1
            elif h in TIME_START:
                time_ += 1
            elif h in NUM_START:
                num += 1
    return {"bound_per1k": bound / c * 1000,
            "anad_rate": (hit / bound) if bound else 0.0,
            "pron_share": (pron / bound) if bound else 0.0,
            "conj_share": (conj / bound) if bound else 0.0,
            "time_share": (time_ / bound) if bound else 0.0,
            "num_start_share": (num / bound) if bound else 0.0}

RESIDUAL_KINDS = ("程度补语", "名词+方位", "名词+虚词", "动词接续", "名词+助词", "名词裸接")


def residual_kind(a: str, b: str) -> str:
    if len(b) >= 2 and b[1] in "到得":
        return "程度补语"
    if len(b) >= 2 and b[1] in "里上下的中内边外口":
        return "名词+方位"
    if len(b) >= 2 and b[1] in "是就又也还全再":
        return "名词+虚词"
    if len(b) >= 2 and b[1] in "着过了开起进出来去":
        return "动词接续"
    if len(b) >= 2 and b[1] in "的了着过":
        return "名词+助词"
    return "名词裸接"


def residual_types(t: str) -> dict:
    """把顶针按「接到什么结构」分类。第 21 条实测：名词裸接占 78.8%，
    因为「而涨」「但核」「而泵柄」这类先把连词垫上去再重复的绕行。"""
    c = {k: 0 for k in RESIDUAL_KINDS}
    for s in sentences(t):
        cs = clauses(s)
        for a, b in zip(cs, cs[1:]):
            if a and b and a[-1] in content(b[:2]):
                c[residual_kind(a, b)] += 1
    return c
