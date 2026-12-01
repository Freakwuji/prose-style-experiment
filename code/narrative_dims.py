# -*- coding: utf-8 -*-
"""叙事层与韵律层特征（第六轮知识补充后的 P0 实现）。

全部是纯计数或字符统计，不依赖分词器与句法分析器。
每条都是**代理**，不是叙事学的标准操作；用于同语体内部比较，不做跨语体比对。
"""
import re

from metrics import n_chars, paragraphs, sentences, per1k

# ---- 虚词表（作者归属的功能词骨干）----
FUNCWORDS = list("的了着过是在和与而就都也又很不没被把给对从向于之其此那才还便即则虽但却因为以所者地得")

NUM_TOKEN = re.compile(r"\d+(?:\.\d+)?")
UNITS = ["光年", "公里", "千米", "厘米", "毫米", "米", "吨", "千克", "公斤", "克",
         "秒", "分钟", "小时", "摄氏度", "度", "赫兹", "伏", "瓦", "千瓦", "焦", "帕",
         "分贝", "立方米", "平方", "倍", "马赫", "年", "天文单位"]
UNIT_RE = re.compile("|".join(UNITS))

# 中文数字同样算「数量表达」。此前只数阿拉伯数字，导致「凌晨两点十七分」
# 「海拔三千六百四十二米」这类写法完全漏计 —— 把「符号」当成了「功能」。
#
# 只认两种，避免「一个人」「一点点」这类非计量用法被误计：
#   (a) 连续两个以上中文数字：三千六百四十二、四亿八千万、十七、四十七
#   (b) 单个中文数字（不含「一」，它几乎总是非计量）紧跟真正的计量单位
CN_NUM = "零〇一二三四五六七八九十百千万亿两"
CN_SINGLE = "二三四五六七八九十百千万亿两零"
NUM_CN_RE = re.compile(
    r"[" + CN_NUM + r"]{2,}"
    r"|[" + CN_SINGLE + r"](?=(?:" + "|".join(UNITS) + r"))"
)

TIME_JUMP = ["年后", "年前", "第二天", "次日", "多年以后", "几年后", "十年后", "转眼",
             "此后", "那以后", "不知过了多久", "三天后", "一天后", "几个月后", "数年后",
             "一瞬间", "刹那间"]
SUMMARY_MARK = ["在此后的", "在那些年里", "那些年里", "用了几十年", "几十年里", "此后的",
                "接下来的", "往后的", "在随后的", "后来的几年"]
SIMILE = ["仿佛", "宛如", "犹如", "好似", "像是", "似乎", "如同", "好像"]
ACTION_VERB = ["走", "跑", "转", "抬", "抓", "推", "拉", "撞", "冲", "落", "飞", "打",
               "劈", "挥", "扑", "蹲", "踢", "拉", "拽", "爬", "退", "闪"]
DIALOG_VERB = ["说", "问", "喊", "叫", "道", "答", "嚷", "吼", "低语", "嘀咕", "嘟囔"]
# 引号必须覆盖全字形。此前只认弯引号与半角引号，而样本里大量用直角引号「」，
# 导致对白段被判成 0% —— 第五次把「某一种符号」当成「某一种功能」。
QOPEN = "「『“‘\"＂"
QCLOSE = "」』”’\"＂"
QUOTE_SPAN = re.compile("[" + QOPEN + "]([^" + QCLOSE + "]{0,200})[" + QCLOSE + "]")
HAS_QUOTE = re.compile("[" + QOPEN + "]")
_VERB_RE = re.compile("|".join(DIALOG_VERB))


def is_dialogue_para(p: str) -> bool:
    """判定一段是否含人物对白。

    只认三种情形（引号标术语/专名的不算）：
      1) 引号前 8 字内有对白动词（他说：“……”）
      2) 引号后 8 字内有对白动词（“……”，他说）
      3) 整段以引号开头且不超过 40 字（独立成行的对白）
    """
    spans = list(QUOTE_SPAN.finditer(p))
    if not spans:
        return False
    for m in spans:
        if _VERB_RE.search(p[max(0, m.start() - 8):m.start()]):
            return True
        if _VERB_RE.search(p[m.end():m.end() + 8]):
            return True
    s = p.strip()
    return len(s) <= 40 and HAS_QUOTE.match(s) is not None


def num_expr(text: str) -> int:
    """数量表达次数：阿拉伯数字 + 中文数字（含单位搭配）。"""
    return len(NUM_TOKEN.findall(text)) + len(NUM_CN_RE.findall(text))


def _c(text, words):
    return sum(text.count(w) for w in words)


def funcword_vector(text: str) -> dict:
    C = max(1, n_chars(text))
    return {w: per1k(text.count(w), C) for w in FUNCWORDS}


def narr_dims(text: str) -> dict:
    C = max(1, n_chars(text))
    P = [p for p in paragraphs(text) if n_chars(p) > 0]
    S = sentences(text)
    nP, nS = max(1, len(P)), max(1, len(S))

    dlg = sum(1 for p in P if is_dialogue_para(p))
    term_q = sum(1 for p in P if HAS_QUOTE.search(p) and not is_dialogue_para(p))
    act = sum(1 for p in P if not HAS_QUOTE.search(p) and _c(p, ACTION_VERB) >= 2)
    pause = sum(1 for p in P if not HAS_QUOTE.search(p)
                and _c(p, ACTION_VERB) == 0 and _c(p, DIALOG_VERB) == 0)
    nump = num_expr(text)

    expo = 0
    for p in P:
        if HAS_QUOTE.search(p) or _c(p, DIALOG_VERB) > 0:
            continue
        nu = num_expr(p)
        if nu >= 2:
            expo += 1

    summ = sum(1 for s in S if _c(s, SUMMARY_MARK) > 0)

    # 篇内梯度：十等分的数字+单位密度斜率（每份变化量）
    body = re.sub(r"\s", "", text)
    k = 10
    seg = max(1, len(body) // k)
    dens = []
    for i in range(k):
        chunk = body[i * seg:(i + 1) * seg] if i < k - 1 else body[i * seg:]
        if not chunk:
            continue
        dens.append(per1k(num_expr(chunk), len(chunk)))
    slope = 0.0
    if len(dens) >= 3:
        n = len(dens)
        mx = (n - 1) / 2
        my = sum(dens) / n
        num = sum((i - mx) * (d - my) for i, d in enumerate(dens))
        den = sum((i - mx) ** 2 for i in range(n))
        slope = num / den if den else 0.0

    head = body[:1200]
    head_dens = per1k(num_expr(head), max(1, len(head)))
    whole_dens = per1k(nump, C)

    return {
        "dialogue_line_share": round(100.0 * dlg / nP, 2),
        "term_quote_share": round(100.0 * term_q / nP, 2),
        "action_line_share": round(100.0 * act / nP, 2),
        "pause_para_share": round(100.0 * pause / nP, 2),
        "exposition_para_share": round(100.0 * expo / nP, 2),
        "time_jump_per1k": per1k(_c(text, TIME_JUMP), C),
        "summary_sent_share": round(100.0 * summ / nS, 2),
        "num_unit_per1k": round(whole_dens, 3),
        "simile_per1k": per1k(_c(text, SIMILE), C),
        "de_per1k": per1k(text.count("的"), C),
        "di_per1k": per1k(text.count("地"), C),
        "grad_numeral": round(slope, 4),
        "head_numeral_gap": round(head_dens - whole_dens, 3),
    }


NARR_DIMS = ["dialogue_line_share", "term_quote_share", "action_line_share", "pause_para_share",
             "exposition_para_share", "time_jump_per1k", "summary_sent_share",
             "num_unit_per1k", "simile_per1k", "de_per1k", "di_per1k",
             "grad_numeral", "head_numeral_gap"]
