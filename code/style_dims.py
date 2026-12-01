# -*- coding: utf-8 -*-
"""第四层判据：词法 / 标点 / 篇章（在 metrics.py 的六轴之上追加，不改动原口径）。

设计原则：
  - 全部只用正则与字符统计，可被任何人在同一份文本上复现；
  - 每条都注明它是"粗代理"，不是语义判断；
  - 只返回每千字密度或比例，长度可比。
"""
import re

from metrics import metrics, n_chars, paragraphs, per1k

# ---------- B 词法层 ----------
EMPTY_BIG = ["赋能", "重塑", "闭环", "抓手", "颗粒度", "底层逻辑", "组合拳", "护城河",
             "范式", "生态位", "价值链", "认知升级", "迭代", "链路", "维度", "层面", "格局"]
CONNECT = ["首先", "其次", "最后", "总之", "综上所述", "由此可见", "不难看出",
           "值得注意的是", "值得一提的是", "与此同时", "此外", "更重要的是", "换言之",
           "换句话说", "本质上", "事实上"]
TRANS = [r"在某种意义上", r"从某种程度上", r"某种意义上说", r"被[^。！？\n]{1,8}所",
         r"是一个[^。！？\n]{1,10}的存在", r"对于[^。！？\n]{1,8}来说", r"作为一种[^。！？\n]{1,10}"]
CLICHE = ["镜子", "纽带", "种子", "桥梁", "灯塔", "钥匙", "画卷", "诗篇", "航船", "基石", "丰碑"]
OMNI_VERB = ["推进", "实现", "建构", "构建", "打造", "助力", "彰显", "诠释", "承载",
             "勾勒", "交织", "呼唤", "叩问", "锚定"]
NOT_BUT = re.compile(r"(?:不是|并非|不再是)[^。！？\n]{1,30}(?:而是|才是)")

# ---------- C 句法 / 标点层 ----------
COLON_ENUM = re.compile(r"[:：][^。！？\n]{0,10}(?:一是|二是|其一|其二|第一，|第二，|一、|二、)")
PAREN_RU = re.compile(r"[（(][^）)]{0,20}如[^）)]{0,30}[）)]")
QUOTE_COMBO = re.compile(r"[“\"][^”\"]{0,12}[-—×·][^”\"]{0,12}[”\"]|[“\"][^”\"]{0,10}式[”\"]")


def _cnt(text, words):
    return sum(text.count(w) for w in words)


def _cnt_res(text, pats):
    return sum(len(re.findall(p, text)) for p in pats)


def discourse(text: str) -> dict:
    """篇章层：相邻段 3-gram Jaccard 均值 + 段首 6 字重复率。"""
    paras = [re.sub(r"\s", "", p) for p in paragraphs(text)]
    paras = [p for p in paras if p]
    if len(paras) < 2:
        return {"adj_para_sim": 0.0, "para_head_repeat": 0.0}

    def grams(s):
        return {s[i:i + 3] for i in range(0, max(0, len(s) - 2))}

    js, prev = [], None
    for p in paras:
        g = grams(p)
        if prev is not None:
            union = prev | g
            js.append(len(prev & g) / len(union) if union else 0.0)
        prev = g

    heads = [p[:6] for p in paras]
    repeat = 1.0 - len(set(heads)) / len(heads)
    return {"adj_para_sim": round(sum(js) / len(js), 4) if js else 0.0,
            "para_head_repeat": round(100.0 * repeat, 2)}


def style_dims(text: str) -> dict:
    m = metrics(text)
    C = max(1, m["chars"])
    t = text
    m.update({
        "empty_bigword_per1k": per1k(_cnt(t, EMPTY_BIG), C),
        "connective_per1k": per1k(_cnt(t, CONNECT), C),
        "translationese_per1k": per1k(_cnt_res(t, TRANS), C),
        "cliche_metaphor_per1k": per1k(_cnt(t, CLICHE), C),
        "not_but_per1k": per1k(len(NOT_BUT.findall(t)), C),
        "omni_verb_per1k": per1k(_cnt(t, OMNI_VERB), C),
        "colon_enum_per1k": per1k(len(COLON_ENUM.findall(t)), C),
        "paren_ru_per1k": per1k(len(PAREN_RU.findall(t)), C),
        "quote_combo_per1k": per1k(len(QUOTE_COMBO.findall(t)), C),
    })
    m.update(discourse(t))
    return m


NEW_DIMS = ["empty_bigword_per1k", "connective_per1k", "translationese_per1k",
            "cliche_metaphor_per1k", "not_but_per1k", "omni_verb_per1k",
            "colon_enum_per1k", "paren_ru_per1k", "quote_combo_per1k",
            "adj_para_sim", "para_head_repeat"]

BASE_DIMS = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35",
             "dash_per1k", "quote_any_per1k", "para_mean_len", "share_short_para",
             "ai_word_per1k", "neg_assert_per1k"]
