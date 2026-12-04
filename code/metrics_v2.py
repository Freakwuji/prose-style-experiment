# -*- coding: utf-8 -*-
"""B2/B4/B5：换掉三个旧指标。

B2 句长不再用均值：报 P10/P50/P90 与长句占比（分布形状）。
B4 复读不再只看 4-gram：测**话题回归**（同一内容词再次出现的间隔；人类应更"记得前文"）。
B5 段落不再只看长度：测**段落功能转移**（对话/动作/描写三类段落的占比与转移熵）。

所有指标在 42/42 新语料上算 AUC + bootstrap CI，与旧口径并列。

用法：python -X utf8 code/metrics_v2.py [--json]
"""
from __future__ import annotations

import json
import math
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from style_fingerprint import feats   # noqa: E402

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")
QUOTE = re.compile(r"[“”「」『』\"]")

STOP = set("""的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分对成会可主发年动同工也能下过子说产种面而方后多定行学法所民得经十三之进着等部度家电力里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件长求老头基资边流路级少图山统接知较将组见计别她手角期根论运农指几九区强放决西被干做必战先回则任取据处队南给色光门即保治北造百规热领七海口东导器压志世金增争济阶油思术极交受联什认六共权收证改清己美再采转更单风切打白教速花带安场身车例真务具万每目至达走积示议声报斗完类八离华名确才科张信马节话米整空元况今集温传土许步群广石记需段研界拉林律叫且究观越织装影算低持音众书布复容儿须际商非验连断深难近矿千周委素技备半办青省列习响约支般史感劳便团往酸历市克何除消构府称太准精值号率族维划选标写存候毛亲快效斯院查江型眼王按格养易置派层片始却专状育厂京识适属圆包火住调满县局照参红细引听该铁价严首底液官德随病苏失尔死讲配女黄推显谈罪神艺呢席含企望密批营项防举球英氧势告李台落木帮轮破亚师围注远字材排供河态封另施减树溶怎止案言士均武固叶鱼波视仅费紧爱左章早朝害续轻服试食充兵源判护司足某练差致板田降黑犯负击范继兴似余坚曲输修故城夫够送笔船占右财吃富春职觉汉画功巴跟虽杂飞检吸助升阳互初创抗考投坏策古径换未跑留钢曾端责站简述钱副尽帝射草冲承独令限阿宣环双请超微让控州良轴找否纪益依优顶础载倒房突坐粉敌略客袁冷胜绝析块剂测丝协诉念陈仍罗盐友洋错苦夜刑移频逐靠混母短皮终聚汽村云哪既距卫停烈央察烧行迅境遇雨标姐充围""".split())


def hz(s):
    return len(CJK.findall(s))


def sents(t):
    return [s for s in SENT.findall(t) if hz(s) >= 2]


# ---------------- B2 句长分布 ----------------
def b2(t):
    L = sorted(hz(s) for s in sents(t))
    if not L:
        return {"p10": 0, "p50": 0, "p90": 0, "long_share": 0}

    def q(p):
        i = min(len(L) - 1, max(0, int(round(p * (len(L) - 1)))))
        return L[i]
    return {"p10": q(0.10), "p50": q(0.50), "p90": q(0.90),
            "long_share": sum(1 for x in L if x >= 70) / len(L)}


# ---------------- B4 话题回归 ----------------
def b4(t):
    ss = sents(t)
    grams = {}
    for si, s in enumerate(ss):
        seen = set()
        for i in range(len(s) - 1):
            g = s[i:i + 2]
            if len(CJK.findall(g)) < 2 or g in STOP:
                continue
            if g in seen:
                continue
            seen.add(g)
            grams.setdefault(g, []).append(si)
    content = {g: v for g, v in grams.items() if len(v) >= 3}
    if not content:
        return {"recall": 0.0, "mean_gap": 0.0, "n_tokens": 0}
    gaps = []
    for g, v in content.items():
        gaps += [v[i + 1] - v[i] for i in range(len(v) - 1)]
    # 复现率：文本内出现 ≥2 次的 2-gram 占比（越高=越会回头用同词）
    rep = sum(1 for g, v in grams.items() if len(v) >= 2) / max(1, len(grams))
    return {"recall": rep, "mean_gap": st.mean(gaps) if gaps else 0.0,
            "n_tokens": len(content)}


# ---------------- B5 段落功能 ----------------
ACT = set("走拿推拉转伸抬低侧捏握拽掏按压翻蹲起站坐蹲挪蹭撞踢跑冲抓放搁插拔拧擦捧端递接扫拖搬扛拎")
DESC = set("的是有在像似如若仿佛颜色光暗亮红黄蓝白黑灰青绿紫机关石水土风霜雪雨雾影味声")


def para_mode(p):
    n = max(1, hz(p))
    q = len(QUOTE.findall(p)) / n
    if q >= 0.06:
        return "dialogue"
    acts = sum(1 for ch in p if ch in ACT) / n
    desc = sum(1 for ch in p if ch in DESC) / n
    return "action" if acts > desc else "description"


def b5(t):
    ps = [x for x in t.split("\n") if hz(x) >= 20]
    if len(ps) < 2:
        return {"dialogue": 0, "action": 0, "description": 0, "entropy": 0.0, "run": len(ps)}
    modes = [para_mode(p) for p in ps]
    cnt = {k: modes.count(k) / len(modes) for k in ("dialogue", "action", "description")}
    tr = {}
    for a, b in zip(modes, modes[1:]):
        tr[(a, b)] = tr.get((a, b), 0) + 1
    tot = sum(tr.values())
    ent = -sum((v / tot) * math.log2(v / tot) for v in tr.values()) if tot else 0.0
    runs, cur = [], 1
    for a, b in zip(modes, modes[1:]):
        if a == b:
            cur += 1
        else:
            runs.append(cur)
            cur = 1
    runs.append(cur)
    out = {k: round(v, 3) for k, v in cnt.items()}
    out.update({"entropy": round(ent, 3), "run": round(st.mean(runs), 2)})
    return out


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def ci(h, b, rng, n=2000):
    bs = []
    for _ in range(n):
        hh = [h[rng.randrange(len(h))] for _ in h]
        bb = [b[rng.randrange(len(b))] for _ in b]
        bs.append(auc(bb, hh))
    bs.sort()
    return bs[int(0.025 * n)], bs[int(0.975 * n) - 1]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rng = random.Random(20261204)
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = [x["text"] for x in corp["human"]]
    mac = [x["text"] for x in corp["machine"]]

    def rows(fn, keys):
        return ([fn(t) for t in hum], [fn(t) for t in mac], keys)

    out = {"n": [len(hum), len(mac)]}
    print("== B2/B4/B5 新指标在 42/42 上的可分性（AUC，0.5=不可分）")
    for label, fn, keys in (
            ("B2 句长分布", b2, ("p10", "p50", "p90", "long_share")),
            ("B4 话题回归", b4, ("recall", "mean_gap")),
            ("B5 段落功能", b5, ("dialogue", "action", "description", "entropy", "run"))):
        H, B, _ = rows(fn, keys)
        print("\n[%s]" % label)
        print("   %-12s %8s %8s %7s  %-16s" % ("指标", "人类", "机器", "AUC", "95% CI"))
        for k in keys:
            h = [x[k] for x in H]
            b = [x[k] for x in B]
            p = auc(b, h)
            lo, hi = ci(h, b, rng)
            flag = "" if lo > 0.5 or hi < 0.5 else "  ← 不可分"
            print("   %-12s %8.3f %8.3f %7.3f  [%.3f, %.3f]%s"
                  % (k, st.mean(h), st.mean(b), p, lo, hi, flag))
            out.setdefault(label, {})[k] = {"human": round(st.mean(h), 3),
                                            "machine": round(st.mean(b), 3),
                                            "auc": round(p, 3), "lo": round(lo, 3), "hi": round(hi, 3),
                                            "separable": bool(lo > 0.5 or hi < 0.5)}
    if a.json:
        (R / "metrics_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                           encoding="utf-8", newline="")
        print("\n→ results/metrics_v2.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
