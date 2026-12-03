# -*- coding: utf-8 -*-
"""R276 语义型复读 + 长句约束：v2 人化管线。

新增两个组件：
  anaphora(t, k)   回指复读——挑文中已出现的具体名词（2–3 字），在段内加一句纯语法回指
                   （「还是那只X，没有动。」「X 还搁在原处。」），只增加"同一事物的再次提及"，
                   不新增事实。可选 4 种句式，随机但确定性（seed）。
  cap_run(t, limit) 长句约束——把超过 limit 字仍无句号的片段，在最后一个逗号处断句。

配合上一批的 merge / dilute / psplit 形成 v2 管线：
  humanize3(t) = cap_run(anaphora(psplit(dilute(merge(t,45,2.6),0.30),55), k), 85)

用法：python -X utf8 code/anaphora_ops.py
"""
from __future__ import annotations

import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import humanize_ops as H              # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
STOP = set("的了着过是在有和与就都也很不没这那一个些里上下来去说道他她它我你您咱")


def _nouns(t: str) -> list[str]:
    """粗取具体名词：2–3 字，去掉虚词/代词，按频次排序。"""
    body = "".join(ch if "\u4e00" <= ch <= "\u9fff" else " " for ch in t)
    cnt = Counter()
    for w in body.split():
        for n in (3, 2):
            for i in range(len(w) - n + 1):
                g = w[i:i + n]
                if any(ch in STOP for ch in g):
                    continue
                cnt[g] += 1
    return [g for g, c in cnt.most_common(60)]


PATTERNS = ("那只{0}还搁在原处。", "{0}没有动。", "那只{0}一直在。", "{0}没有变。")

BAD_HEAD = set("林周沈陈方郑苗雷他她你我信赵孙李吴徐胡朱高何郭马罗梁宋唐许韩冯邓曹彭曾萧田董袁潘于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤")


NAMES = ("林砚", "沈岚", "陈默", "方兰", "周德海", "郑铎", "老雷", "苗青",
         "楚光", "殷方", "克莱恩", "邓肯", "李火旺", "王崎", "颜冬")


def _ok(g: str, t: str) -> bool:
    if any(g in nm or nm in g for nm in NAMES):
        return False
    if any(ch in BAD_HEAD for ch in g):
        return False
    if g[0] in "的一是在了不和有大这":
        return False
    # 只保留"真的复现过"的片段，且不是孤立人名
    return t.count(g) >= 2


def anaphora(t: str, k: int = 4, rng: random.Random | None = None) -> str:
    rng = rng or random.Random(SEED)
    cands = [g for g in _nouns(t)[:60] if _ok(g, t)][:12]
    if not cands:
        return t
    paras = [p for p in t.split("\n") if p.strip()]
    done = 0
    for pi in range(len(paras)):
        if done >= k:
            break
        p = paras[pi]
        if len(hz(p)) < 40:
            continue
        g = cands[done % len(cands)]
        if g not in p:
            continue
        pat = PATTERNS[rng.randrange(len(PATTERNS))]
        ins = pat.format(g)
        ss = split_sents(p)
        idx = [i for i, s in enumerate(ss) if g in s]
        if not idx:
            continue
        j = idx[rng.randrange(len(idx))]
        ss.insert(j + 1, ins)
        paras[pi] = "".join(ss)
        done += 1
    return "\n".join(paras)


def cap_run(t: str, limit: int = 85) -> str:
    res, cur = [], 0
    for ch in t:
        res.append(ch)
        if ch in "。！？\n":
            cur = 0
        elif "\u4e00" <= ch <= "\u9fff":
            cur += 1
            if cur >= limit:
                # 回退到最近的逗号处断句
                for j in range(len(res) - 1, max(0, len(res) - 30), -1):
                    if res[j] == "，":
                        res[j] = "。"
                        cur = len(res) - j - 1
                        break
    return "".join(res)


def humanize3(t: str, target: float = 45.0, p_dil: float = 0.30,
              para: float = 55.0, k_rep: int = 4, run_limit: int = 85) -> str:
    x = H.merge(t, target, 2.6)
    x = H.dilute(x, p_dil)
    x = H.psplit(x, para)
    x = anaphora(x, k_rep)
    x = cap_run(x, run_limit)
    return x


def main() -> int:
    import mix_dose as M
    from style_fingerprint import feats
    texts = [m["text"] for m in M.machine_texts(M.scene_of_id())][:3]
    for i, t in enumerate(texts, 1):
        b, h = feats(t), feats(humanize3(t))
        print("#%d 句长 %.1f→%.1f｜复读 %.3f→%.3f｜标点 %.3f→%.3f｜段长 %.0f→%.0f"
              % (i, b["sent_mean"], h["sent_mean"], b["four_gram"], h["four_gram"],
                 b["punct_dens"], h["punct_dens"], b["para_len"], h["para_len"]))
    print("\n样例（人化后前 320 字）：\n" + humanize3(texts[0])[:320])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
