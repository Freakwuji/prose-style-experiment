# -*- coding: utf-8 -*-
"""把「人看得见的线索」（C1–C13）做成保守探测器，并测它们能不能分开人与机器。

为什么做这件事：`plans/97` 的投影结果说得很清楚——评者划线批注的那些句子，
在我们六个缺陷轴（A/Bs/Bc/C/Ds/Dc）上**几乎零命中**（14 句里 13 句全零）。
也就是说我们量的是「机器痕迹」，人骂的是别的东西。`cue_taxonomy.py` 把这些
「别的东西」收成 C1–C13 供评者勾选，但**勾选≠仪器**：勾出来的票只能事后统计，
不能进判决，也不能在生成时把稿子拦下来。这一步把其中能可靠形式化的 7 条
变成可计算量，用同一套人／机对照检验：

- AUC 高（机器稿显著更密）→ 有资格进下一版仪器；
- AUC 低（机器稿不比人更密）→ **这条线索靠浅规则抓不住**：要么需要句法分析，
  要么它其实是评者的整体印象而非文本性质。两种结论都有用，都要写进报告。

保守的含义：宁可漏（recall 低）也不能误伤（precision 高）。每条规则只认评者
原话里点名的形态（例：C6 只认「屋里冷」这种**单字**形容词裸用结句，不认「平静」
这类双字形容词），因为一条规则若在人锚上大量触发，它测的就不是机器味了。

语料（两侧等长裁到 680 汉字，与测评页给评者看的口径一致）：
  机器 200 份 —— `results/pool_v3/*.md`，`make_h7_spec.clip` 裁切（wave3 池）
  真人  40 段 —— `build_pool_specs.human_anchors()`（四位作者语料，≥600 汉字）
长度差因此不足以解释 AUC。

用法：
    python -X utf8 code/cue_detect.py                  # 全量跑，写 results/cue_auc.json
    python -X utf8 code/cue_detect.py --show x01p01    # 看某份稿的逐条命中
    python -X utf8 code/cue_detect.py --cue C2         # 只报一条线索

输出：results/cue_auc.json（统计量 + 口径敏感性 + 线索间相关 + 命中样例）
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import hz, sents_of, overlap, SUBJ, VERBS_B   # noqa: E402

MACHINE_DIR = ROOT / "results" / "pool_v3"
OUT = ROOT / "results" / "cue_auc.json"
TARGET = 680                      # 与 build_pool_specs.TARGET 一致

# ---------------------------------------------------------------- 规则用词表

# 虚词/代词/指示词：出现在小句首或充当重叠字时不算「内容」
STOP = set("的了着过是在和与把被给对从向就也都很更太挺还又才只不没个一这那有到于而且但所以因为如果虽然"
           "他她它我你您咱其之此")
DEGREE = ("很", "十分", "极", "太", "挺", "非常", "有些", "比较", "更", "最", "特别", "略", "稍", "颇", "蛮")

# C6：单字形容词裸用结句。只收评者点名的那些「状态」字，双字形容词（平静/干净）不算。
# 注意 破/干/净/齐/匀/乱/熟/淡 不能收：它们大量充当动词的结果补语（「侦破」「擦干」「凑齐」
# 「搅匀」），收到表里就会把正常动宾当形容词谓语。复核样例时发现并剔除，见 variants。
ADJ1 = set("冷热厚薄平暗亮湿脏旧静吵潮凉暖滑黏粘腥黄红黑灰绿蓝白甜苦酸涩软硬浓稀")
ADJ1_OLD = ADJ1 | set("破干净齐匀乱熟淡")
# C7：量词 + 裸形容词（「一层湿」）
QTY = "层片股道丝抹点滴"
ADJ_Q = "潮湿凉暖亮暗滑黏粘腥黄红黑白灰蓝甜苦酸涩软硬薄厚浓淡"
# C1：量词重叠（「一项一项填满」）
REDUP = re.compile(r"[一两三四五六七八九十几半]?([项件个层道条片块步遍])[一每]")
# C8：动词 + 量词（「墙面挂一张表」缺「着」）——与缺陷轴 A 同口径
PLACE_VERBS = "挂贴摆搁立插塞压垫支搭盖扣套镶夹悬垂钉铺拴系绑围架摞"
QTY2 = "张条块幅片根道层扇排个只把手面"
A_RE = re.compile(r"^[一两三四几半]?[" + QTY2 + "]")
# C12：引号内口语标记。人说话有停顿/试探（吧呢啊嘛…），机器对话倾向平铺直叙。
PTC = set("吧呢啊嘛哦呀啦呗哇哈唉嘿嗯么")
UTT = re.compile(r"[^，。！？；…]+")
WRITTEN = ("由于", "因此", "然而", "并且", "于是", "从而", "以便", "予以", "尚未", "给予",
           "使得", "不仅", "况且", "固然", "亦", "均", "进行")
DIALOG = re.compile(r"[“「]([^”」]{1,200})[”」]")

CUES = ("C1", "C2", "C3", "C6", "C7", "C8", "C12")
CUES_UNIMPL = ("C4", "C5", "C10", "C11", "C13")
WHY_UNIMPL = {
    "C4": "比喻生硬：要判断喻体与本体是否同域，浅规则只能找到「像」字位置，判不了「生硬」",
    "C5": "语序别扭：「孩子被放上长椅，她用棉袄裹住」依赖事件结构常识，规则写不出",
    "C10": "多余描写：涉及「这段细节推进了什么」，是篇章功能判断，不是句法特征",
    "C11": "搭配怪：「养机器」这类需要动宾搭配知识库，词表覆盖不了开放搭配",
    "C13": "逻辑性差：与 C5 同因，且评者举的例（「换了别人早就报废了」）句法本身完全正常",
}


# ---------------------------------------------------------------- 切句工具

def iter_par(text: str):
    for para in re.split(r"\n\s*\n", text):
        if hz(para):
            yield para


def clause_lists(para: str) -> list[list[str]]:
    """按句切，每句给一组小句汉字串（去标点）。"""
    out = []
    for sent in sents_of(para):
        cl = [hz(c) for c in re.split(r"[，、；：]", sent)]
        cl = [c for c in cl if c]
        if cl:
            out.append(cl)
    return out


def para_clauses(para: str) -> list[str]:
    """整段的小句序列（跨句号拉平）——「连续成串」这件事不认句号。"""
    out = []
    for sent in sents_of(para):
        for c in re.split(r"[，、；：]", sent):
            h = hz(c)
            if h:
                out.append(h)
    return out


def n_clauses(text: str) -> int:
    return sum(len(para_clauses(p)) for p in iter_par(text))


def brief(s: str, n: int = 24) -> str:
    s = s.replace("\n", "").strip()
    return s if len(s) <= n else s[:n] + "…"


# ---------------------------------------------------------------- 探测器（主口径）
# 每个探测器返回 (命中数, 分母, 样例)。分母单位按线索性质选：
# 结构性线索（C1/C2/C3/C6/C7/C8）用「小句数」，让长文短文可比；
# C12 用「引号内小句数」，没有对话的稿子不参与比较（分母 0）。

def cue_c1(text: str):
    """主干缺主/宾：小句没有主语且读不出宾语（量词重叠+动词，或动词带结果补语收尾）。"""
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for h in cl:
                if len(h) < 2 or len(h) > 12 or SUBJ.search(h):
                    continue
                if REDUP.search(h) and any(c in VERBS_B for c in h):
                    n += 1
                    ex.append(h)
                elif len(h) <= 8 and h[0] in VERBS_B and h.endswith(("满", "完", "掉", "住", "开", "净", "光")):
                    n += 1
                    ex.append(h)
    return n, den, ex


def cue_c2(text: str):
    """短句排比罗列：同一段里连续 ≥3 个 3–8 汉字的短小句，中间没有长句打断。

    「连续成串」不认句号——评者举的「屋里冷／桌上摊着半碗结冰碴的粥／旁边搁着对讲机」
    本身就是跨句号的一串，所以按段落拉平再找串。
    """
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        cls = para_clauses(para)
        den += len(cls)
        run: list[str] = []
        for h in cls:
            if 3 <= len(h) <= 8:
                run.append(h)
            else:
                if len(run) >= 3:
                    n += len(run)
                    ex.append("｜".join(run))
                run = []
        if len(run) >= 3:
            n += len(run)
            ex.append("｜".join(run))
    return n, den, ex


def _c2_sentence(text: str):
    """变体：只在同一句内找串（更保守，但会漏掉跨句号的串）。"""
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            run: list[str] = []
            for h in cl:
                if 3 <= len(h) <= 8:
                    run.append(h)
                else:
                    if len(run) >= 3:
                        n += len(run)
                    run = []
            if len(run) >= 3:
                n += len(run)
    return n, den, ex


def _c2_len10(text: str):
    """变体：短句上限放到 10 汉字（「短句」的另一种先验口径）。"""
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        cls = para_clauses(para)
        den += len(cls)
        run: list[str] = []
        for h in cls:
            if 3 <= len(h) <= 10:
                run.append(h)
            else:
                if len(run) >= 3:
                    n += len(run)
                run = []
        if len(run) >= 3:
            n += len(run)
    return n, den, ex


def cue_c3(text: str):
    """词语顶针：相邻小句尾/首重叠。1 字重叠只在重叠字是实词时才算（「椅子/椅脚」）。"""
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for a, b in zip(cl, cl[1:]):
                k = overlap(a, b, 1)
                if not k:
                    continue
                if k == 1 and (a[-1] in STOP or b[0] in STOP):
                    continue
                n += 1
                ex.append("%s ‖%d‖ %s" % (a[-4:], k, b[:4]))
    return n, den, ex


def cue_c6(text: str):
    """形容词裸用结句：短小句以**单字**形容词收尾、且没有程度词（「屋里冷」「语气平」）。"""
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for h in cl:
                if not (2 <= len(h) <= 6):
                    continue
                if any(d in h for d in DEGREE):
                    continue
                if h[-1] not in ADJ1:
                    continue
                if h[-2] in ADJ1:                     # 「平静」这类双字形容词不算
                    continue
                if h[0] in STOP:
                    continue
                n += 1
                ex.append(h)
    return n, den, ex


def cue_c7(text: str):
    """形容词当名词：量词直接接裸形容词（「一层湿」「一股腥」）。"""
    n, den, ex = 0, 0, []
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for h in cl:
                for m in re.finditer("[" + QTY + "]([" + ADJ_Q + "])", h):
                    tail = h[m.end():]
                    if tail and tail[0] not in STOP:
                        continue          # 量词后是形容词、但后面又接了名词 → 不算
                    n += 1
                    ex.append(h)
                    break
    return n, den, ex


def cue_c8(text: str):
    """虚词被省：动词后直接接量词短语、中间没有「着/了」（「墙面挂一张表」）。"""
    n, ex = 0, []
    for i, ch in enumerate(text):
        if ch not in PLACE_VERBS:
            continue
        after = text[i + 1:i + 4]
        if "着" in after or "了" in after:
            continue
        if not A_RE.match(after):
            continue
        n += 1
        ex.append(brief(text[max(0, i - 6):i + 12], 20))
    return n, n_clauses(text), ex


def cue_c12(text: str):
    """人物对话怪：引号内哪部分话语**没有**语气词（没有口语的停顿与试探）。

    口径是「引号内小句里、一个语气词都不带的占比」。没有对话（引号内 <40 汉字）
    的稿子不参与比较——否则没写对话的稿子会被算成「完美合格」。
    """
    qs = [q for q in DIALOG.findall(text) if hz(q)]
    if sum(len(hz(q)) for q in qs) < 40:
        return None, 0, []
    tot = flat = 0
    ex = []
    for q in qs:
        for u in UTT.findall(q):
            h = hz(u)
            if not h:
                continue
            tot += 1
            if not any(c in PTC for c in h):
                flat += 1
                if len(ex) < 6:
                    ex.append(brief(u.strip(), 18))
    return flat, tot, ex


FUNCS = {"C1": cue_c1, "C2": cue_c2, "C3": cue_c3, "C6": cue_c6,
         "C7": cue_c7, "C8": cue_c8, "C12": cue_c12}

# 口径敏感性：每条线索额外试 1–2 种「同样有先验理由」的写法。
# 目的不是挑一个 AUC 最高的用（那是拿测试集调参），而是看结论**对口径是否稳健**：
# 若所有写法都在 0.5 附近，说明是现象不成立，不是规则没写好。
VARIANTS = {
    "C2": [("只在同一句内找串", None), ("短句上限放到 10 汉字", None)],
    "C1": [("放宽：无主+量词重叠，长度≤15", None), ("只收动词收尾那一半", None)],
    "C6": [("形容词表含结果补语字（旧表）", None)],
    "C7": [("不要求位于小句末", None)],
    "C8": [("分母换成每千汉字", None), ("放宽到裸动宾", None)],
    "C12": [("引号内书面连接词（原设）", None), ("无停顿长句", None)],
}
VARIANT_NOTE = {
    ("C2", "只在同一句内找串"): "更保守，但漏掉跨句号的串",
    ("C2", "短句上限放到 10 汉字"): "",
    ("C1", "放宽：无主+量词重叠，长度≤15"): "",
    ("C1", "只收动词收尾那一半"): "",
    ("C7", "不要求位于小句末"): "",
    ("C8", "分母换成每千汉字"): "同一批命中换个分母，检验是不是归一化造成的",
    ("C8", "放宽到裸动宾"): "伪信号：命中的是人锚里的正常动宾（「担任」「调集」），不是虚词缺失",
    ("C12", "引号内书面连接词（原设）"): "全零：这批稿子的对话本身很口语，原设不成立",
    ("C12", "无停顿长句"): "",
    ("C6", "形容词表含结果补语字（旧表）"): "误抓「侦破」「擦干」这类动补，已从主表剔除",
}


def _c1_loose(text: str):
    n, den = 0, 0
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for h in cl:
                if len(h) < 2 or len(h) > 15 or SUBJ.search(h):
                    continue
                if REDUP.search(h):
                    n += 1
    return n, den, []


def _c1_verbfinal(text: str):
    n, den = 0, 0
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for h in cl:
                if 2 <= len(h) <= 8 and not SUBJ.search(h) and h[0] in VERBS_B \
                        and h.endswith(("满", "完", "掉", "住", "净", "光")):
                    n += 1
    return n, den, []


def _c6_old(text: str):
    """变体：形容词表含「破/干/净/齐/匀/乱」等可作结果补语的字（会误抓「侦破」「擦干」）。"""
    n, den = 0, 0
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            for h in cl:
                if not (2 <= len(h) <= 6) or any(d in h for d in DEGREE):
                    continue
                if h[-1] not in ADJ1_OLD or h[-2] in ADJ1_OLD or h[0] in STOP:
                    continue
                n += 1
    return n, den, []


def _c7_notail(text: str):
    n, den = 0, 0
    for para in iter_par(text):
        for cl in clause_lists(para):
            den += len(cl)
            n += sum(1 for _ in re.finditer("[" + QTY + "]([" + ADJ_Q + "])", "".join(cl)))
    return n, den, []


def _c8_per_hz(text: str):
    n, _, ex = cue_c8(text)
    return n, max(len(hz(text)), 1), ex


def _c8_bare_vo(text: str):
    n = 0
    for i, ch in enumerate(text):
        if ch not in PLACE_VERBS:
            continue
        after = text[i + 1:i + 3]
        if not after or "着" in after or "了" in after:
            continue
        if A_RE.match(after) or (after[0] not in STOP and hz(after[0])):
            n += 1
    return n, n_clauses(text), []


def _c12_written(text: str):
    qs = [q for q in DIALOG.findall(text) if hz(q)]
    qh = sum(len(hz(q)) for q in qs)
    if qh < 40:
        return None, 0, []
    n = 0
    ex = []
    for q in qs:
        hit = [w for w in WRITTEN if w in q]
        if hit:
            n += len(hit)
            ex.append(brief("「%s」← %s" % (q.strip(), "/".join(hit)), 30))
    return n, qh, ex


def _c12_mono(text: str):
    qs = [q for q in DIALOG.findall(text) if hz(q)]
    qh = sum(len(hz(q)) for q in qs)
    if qh < 40:
        return None, 0, []
    n = 0
    ex = []
    for q in qs:
        if len(hz(q)) >= 10 and not re.search(r"[，、；：]", q):
            n += 1
            ex.append(brief(q.strip(), 20))
    return n, qh, ex


def _c12_per_qhz(text: str):
    flat, tot, ex = cue_c12(text)
    return flat, tot, ex


VARIANT_FUNCS = {
    ("C2", "只在同一句内找串"): _c2_sentence,
    ("C2", "短句上限放到 10 汉字"): _c2_len10,
    ("C1", "放宽：无主+量词重叠，长度≤15"): _c1_loose,
    ("C1", "只收动词收尾那一半"): _c1_verbfinal,
    ("C6", "形容词表含结果补语字（旧表）"): _c6_old,
    ("C7", "不要求位于小句末"): _c7_notail,
    ("C8", "分母换成每千汉字"): _c8_per_hz,
    ("C8", "放宽到裸动宾"): _c8_bare_vo,
    ("C12", "引号内书面连接词（原设）"): _c12_written,
    ("C12", "无停顿长句"): _c12_mono,
}

# 每条线索的显示标尺：C12 是「占比」，所以乘 100 显示成百分数
SCALE = {"C12": 100.0}
UNIT = {"C12": "无语气词小句占引号内小句的比例（%）"}


def rate_of(c: str, n, den) -> float | None:
    if n is None or not den:
        return None
    return SCALE.get(c, 1000.0) * n / den


def score(text: str) -> dict:
    out = {}
    for c in CUES:
        n, den, ex = FUNCS[c](text)
        out[c] = {"n": n, "den": den, "rate": rate_of(c, n, den), "ex": ex}
    return out


# ---------------------------------------------------------------- 统计

def auc(pos: list[float], neg: list[float]) -> float:
    """Mann-Whitney AUC：pos（机器）的值大于 neg（人）的概率趋势。并列算 0.5。"""
    if not pos or not neg:
        return float("nan")
    allv = sorted([(v, 0) for v in pos] + [(v, 1) for v in neg])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    r1 = sum(r for r, (v, g) in zip(ranks, allv) if g == 0)
    n1, n2 = len(pos), len(neg)
    return (r1 - n1 * (n1 + 1) / 2.0) / (n1 * n2)


def boot_ci(pos: list[float], neg: list[float], b: int = 2000, seed: int = 7):
    rng = random.Random(seed)
    vals = []
    for _ in range(b):
        p = [pos[rng.randrange(len(pos))] for _ in range(len(pos))]
        q = [neg[rng.randrange(len(neg))] for _ in range(len(neg))]
        vals.append(auc(p, q))
    vals.sort()
    return vals[int(0.025 * b)], vals[int(0.975 * b) - 1]


def perm_p(pos: list[float], neg: list[float], b: int = 2000, seed: int = 11) -> float:
    """双侧置换检验：观测 AUC 偏离 0.5 的程度有多少随机就能达到。"""
    obs = auc(pos, neg)
    if obs != obs:
        return float("nan")
    d = abs(obs - 0.5)
    rng = random.Random(seed)
    pool = pos + neg
    n1 = len(pos)
    cnt = 0
    for _ in range(b):
        rng.shuffle(pool)
        if abs(auc(pool[:n1], pool[n1:]) - 0.5) >= d - 1e-12:
            cnt += 1
    return (cnt + 1) / (b + 1)


def verdict(a: float, lo: float) -> str:
    if a != a:
        return "无数据"
    if a >= 0.75 and lo > 0.6:
        return "仪器化"
    if a >= 0.65:
        return "弱"
    if a >= 0.55:
        return "方向对但弱"
    if a < 0.5:
        return "反向"
    return "无区分"


def pct(v: list[float], q: float):
    """线性插值分位数（q 用百分数）。"""
    if not v:
        return None
    s = sorted(v)
    if len(s) == 1:
        return round(s[0], 2)
    x = (len(s) - 1) * q / 100.0
    i = int(x)
    f = x - i
    val = s[i] if i + 1 >= len(s) else s[i] * (1 - f) + s[i + 1] * f
    return round(val, 2)


def rank_list(v: list[float]) -> list[float]:
    s = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
            j += 1
        for k in range(i, j + 1):
            r[s[k]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return r


def spearman(x: list[float], y: list[float]) -> float:
    rx, ry = rank_list(x), rank_list(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


# ---------------------------------------------------------------- 语料

def load_machine() -> list[tuple[str, str]]:
    from make_h7_spec import clip
    out = []
    for f in sorted(MACHINE_DIR.glob("*.md")):
        t = clip(f.read_text(encoding="utf-8", errors="replace"), TARGET)
        out.append((f.stem, t))
    return out


def load_human() -> list[tuple[str, str]]:
    from build_pool_specs import human_anchors       # 与 wave1/2/3 用同一批锚段
    return [("人锚%02d" % (i + 1), t) for i, t in enumerate(human_anchors())]


# ---------------------------------------------------------------- 主流程

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", default="", help="打印某份稿的逐条命中（机器稿 stem 或 人锚NN）")
    ap.add_argument("--cue", default="", help="只报一条线索")
    ap.add_argument("--top", type=int, default=4, help="每条线索存几条样例")
    a = ap.parse_args()

    mach = load_machine()
    hum = load_human()
    print("机器稿 %d 份（%s，裁到 %d 汉字）｜真人锚段 %d 段"
          % (len(mach), MACHINE_DIR.name, TARGET, len(hum)))
    mh = sorted(len(hz(t)) for _, t in mach)
    hh = sorted(len(hz(t)) for _, t in hum)
    print("汉字数 中位：机器 %d ／ 真人 %d｜小句数 中位：机器 %d ／ 真人 %d"
          % (mh[len(mh) // 2], hh[len(hh) // 2],
             sorted(n_clauses(t) for _, t in mach)[len(mach) // 2],
             sorted(n_clauses(t) for _, t in hum)[len(hum) // 2]))

    if a.show:
        target = [(k, t) for k, t in mach + hum if k == a.show]
        if not target:
            print("找不到 %s（机器稿例：%s）" % (a.show, " ".join(k for k, _ in mach[:4])))
            return 1
        k, t = target[0]
        print("\n== %s  %d 汉字 ==" % (k, len(hz(t))))
        sc = score(t)
        for c in CUES:
            r = sc[c]
            print("  %-3s n=%-3d den=%-4d rate=%s"
                  % (c, r["n"] if r["n"] is not None else -1, r["den"],
                     "—" if r["rate"] is None else "%.1f" % r["rate"]))
            for e in r["ex"][:6]:
                print("       - %s" % e)
        return 0

    ms = {k: score(t) for k, t in mach}
    hs = {k: score(t) for k, t in hum}

    report = {
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "corpus": {
            "machine": {"n": len(mach), "dir": str(MACHINE_DIR.relative_to(ROOT)),
                        "clip": TARGET, "median_hz": mh[len(mh) // 2]},
            "human": {"n": len(hum), "src": "build_pool_specs.human_anchors()",
                      "median_hz": hh[len(hh) // 2]},
        },
        "cues": {},
        "variants": {},
        "corr_with_c2": {},
        "unimplemented": {c: WHY_UNIMPL[c] for c in CUES_UNIMPL},
    }

    rows = []
    for c in CUES:
        pos = [ms[k][c]["rate"] for k in ms if ms[k][c]["rate"] is not None]
        neg = [hs[k][c]["rate"] for k in hs if hs[k][c]["rate"] is not None]
        A = auc(pos, neg)
        lo, hi = boot_ci(pos, neg) if pos and neg else (float("nan"), float("nan"))
        p = perm_p(pos, neg) if pos and neg else float("nan")
        exs = []
        for k in ms:
            if ms[k][c]["ex"]:
                exs.append({"src": k, "s": brief(ms[k][c]["ex"][0], 30)})
            if len(exs) >= a.top:
                break
        report["cues"][c] = {
            "n_machine": len(pos), "n_human": len(neg),
            "mean_rate_machine": round(sum(pos) / len(pos), 2) if pos else None,
            "mean_rate_human": round(sum(neg) / len(neg), 2) if neg else None,
            "median_machine": pct(pos, 50), "median_human": pct(neg, 50),
            "human_p95": pct(neg, 95), "machine_p5": pct(pos, 5),
            "machine_below_human_p95": round(
                sum(1 for v in pos if v < (pct(neg, 95) or 0)) / len(pos), 3) if pos and neg else None,
            "zero_share_machine": round(sum(1 for v in pos if v == 0) / len(pos), 3) if pos else None,
            "zero_share_human": round(sum(1 for v in neg if v == 0) / len(neg), 3) if neg else None,
            "auc": round(A, 3) if A == A else None,
            "ci95": [round(lo, 3), round(hi, 3)] if lo == lo else None,
            "cliff_delta": round(2 * A - 1, 3) if A == A else None,
            "perm_p": round(p, 4) if p == p else None,
            "verdict": verdict(A, lo if lo == lo else 0.0),
            "examples_machine": exs,
        }
        rows.append((c, report["cues"][c]))

    # 口径敏感性
    for c in CUES:
        if c not in VARIANTS:
            continue
        vs = []
        for label, _ in VARIANTS[c]:
            fn = VARIANT_FUNCS[(c, label)]
            pw, nw, mw = [], [], {}
            for k, t in mach:
                n, den, _ = fn(t)
                r = 1000.0 * n / den if (n is not None and den) else None
                if r is not None:
                    pw.append(r)
                    mw[k] = r
            for k, t in hum:
                n, den, _ = fn(t)
                r = 1000.0 * n / den if (n is not None and den) else None
                if r is not None:
                    nw.append(r)
            va = auc(pw, nw)
            # 与主口径 C2 的相关（检验「是不是短句密度换个名字」）
            xs = [ms[k]["C2"]["rate"] for k in mw if ms[k]["C2"]["rate"] is not None]
            ys = [mw[k] for k in mw if ms[k]["C2"]["rate"] is not None]
            rc = spearman(xs, ys) if (c != "C2" and len(xs) > 4) else float("nan")
            vs.append({"label": label,
                       "auc": round(va, 3) if va == va else None,
                       "n_machine": len(pw), "n_human": len(nw),
                       "mean_machine": round(sum(pw) / len(pw), 1) if pw else None,
                       "mean_human": round(sum(nw) / len(nw), 1) if nw else None,
                       "corr_c2": round(rc, 3) if rc == rc else None,
                       "note": VARIANT_NOTE.get((c, label), "")})
        report["variants"][c] = vs

    # 线索之间的冗余：以 C2（短句密度，机器味最强的一条）为基准
    for c in CUES:
        if c == "C2":
            continue
        x = [ms[k]["C2"]["rate"] for k in ms if ms[k]["C2"]["rate"] is not None
             and ms[k][c]["rate"] is not None]
        y = [ms[k][c]["rate"] for k in ms if ms[k]["C2"]["rate"] is not None
             and ms[k][c]["rate"] is not None]
        r = spearman(x, y) if len(x) > 4 else float("nan")
        report["corr_with_c2"][c] = round(r, 3) if r == r else None

    # 组合仪器：三条过线的线索等权合成（每维先在全样本内取秩、再平均）。
    # 没有拟合参数——权重是等权、入选是「单条 AUC≥0.75」这一条事先定的规则；
    # 但它毕竟是在这 200/40 上选出来的组合，只能当上线前的参考。
    COMB = ("C2", "C3", "C6")
    allk = [k for k, _ in mach] + [k for k, _ in hum]
    allsc = dict(ms)
    allsc.update(hs)

    def combo_auc(cols):
        vals = {}
        for c in cols:
            v = [allsc[k][c]["rate"] for k in allk]
            v = [0.0 if x is None else x for x in v]
            r = rank_list(v)
            for k, x in zip(allk, r):
                vals.setdefault(k, []).append(x)
        score_ = {k: sum(v) / len(v) for k, v in vals.items()}
        pos = [score_[k] for k in allk if k in ms]
        neg = [score_[k] for k in allk if k in hs]
        return auc(pos, neg)

    report["composite"] = {"members": list(COMB), "auc": round(combo_auc(COMB), 3),
                           "leave_one_out": {c: round(combo_auc([x for x in COMB if x != c]), 3)
                                               for c in COMB}}

    if a.cue:
        rows = [r for r in rows if r[0] == a.cue]

    print("\n%-4s %-5s %-5s %-7s %-11s %-8s %-16s %-6s %-6s %s"
          % ("线索", "n机", "n人", "AUC", "机器", "真人", "95%CI", "δ", "p", "判定"))
    for c, r in rows:
        print("%-4s %5d %5d %7s %11s %8s %-16s %6s %6s %s"
              % (c, r["n_machine"], r["n_human"],
                 "—" if r["auc"] is None else "%.3f" % r["auc"],
                 "—" if r["mean_rate_machine"] is None else "%.1f" % r["mean_rate_machine"],
                 "—" if r["mean_rate_human"] is None else "%.1f" % r["mean_rate_human"],
                 "—" if not r["ci95"] else "%.3f–%.3f" % tuple(r["ci95"]),
                 "—" if r["cliff_delta"] is None else "%+.2f" % r["cliff_delta"],
                 "—" if r["perm_p"] is None else "%.3f" % r["perm_p"],
                 r["verdict"]))
    print("\n密度口径：C1/C2/C3/C6/C7/C8 = 每千小句；C12 = 无语气词小句占引号内小句的比例（%）")
    print("判定：AUC≥0.75 且 CI 下界>0.6 → 仪器化；≥0.65 → 弱；0.55–0.65 → 方向对但弱；<0.5 → 反向")

    if report["variants"]:
        print("\n口径敏感性（AUC｜机器/真人均值｜与 C2 的 Spearman）：")
        for c, vs in report["variants"].items():
            print("  %-4s 主口径 %.3f" % (c, report["cues"][c]["auc"] or float("nan")))
            for v in vs:
                print("       %-26s %s  %s/%s  ρC2=%s %s"
                      % (v["label"], v["auc"], v["mean_machine"], v["mean_human"],
                         v["corr_c2"], ("← " + v["note"]) if v["note"] else ""))

    if report["corr_with_c2"]:
        print("\n与 C2（短句密度）的 Spearman（机器稿 n≈%d）：" % len(mach))
        for c, r in report["corr_with_c2"].items():
            print("  %-4s %s" % (c, r))

    cp = report["composite"]
    print("\n组合仪器（%s 等权秩平均）：AUC=%.3f" % ("+".join(cp["members"]), cp["auc"]))
    print("  逐条剔除：%s" % "，".join("去掉%s→%.3f" % (c, v)
                                      for c, v in cp["leave_one_out"].items()))
    print("  注：成员是按「单条 AUC≥0.75」事先定的，等权无拟合参数；但组合本身是在这批"
          " 200/40 上挑的，只能当上线前参考，真值要等新票或新人锚。")

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n-> %s" % OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
