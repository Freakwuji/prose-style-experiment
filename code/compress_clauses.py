# -*- coding: utf-8 -*-
"""C1 语法感知压缩：删**整个分句**而不是删逗号——看标点密度能否降到人类水平且不产病句。

两档：
  safe  ：只删冗余分句（连接词/时间副词/拟声起头、且不含人名数字的短分句）
  aggr  ：再删状语型短分句（以 在/从/向/朝/顺着/隔着/用手/轻声 等起头的分句）

每档都测：
  标点密度、句长均值、P90、four_gram、话题回归间隔（B4），
  以及**语法与事实代价**：引号成对、句首非法字、数字/人名保留率、高频 4-gram 保留率。

判定标准（C1 的成败）：标点密度 ≤0.14（人类 0.128）且 数字/人名保留 1.00、无引号破损。

用法：python -X utf8 code/compress_clauses.py [--json]
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from metrics_v2 import b4                      # noqa: E402
from style_fingerprint import feats            # noqa: E402
from subject_stats import NAMES                # noqa: E402

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？…\n]+[。！？…]*")
CLAUSE = re.compile(r"[^，、；：。！？…\n]+[，、；：。！？…]*")
NUM = re.compile(r"[零一二三四五六七八九十百千万亿两0-9]+")
CONN = ("这时", "此时", "随后", "继而", "于是", "接着", "然后", "同时", "片刻",
        "过了一会", "过了一会儿", "半晌", "紧接着", "而后", "不久", "眨眼", "转眼",
        "啪", "咔", "砰", "哐", "哗", "嗡", "叮", "嘶", "咚", "嚓")
ADV = ("在", "从", "向", "朝", "沿着", "顺着", "隔着", "用手", "轻声", "低声", "慢慢",
       "缓缓", "轻轻", "忽然", "突然", "依旧", "仍然", "还是", "只是", "只有")
ILLEGAL_HEAD = set("的了地而并且或与和与、，。！？…")
TAIL = "，、；："


def hz(s):
    return len(CJK.findall(s))


def keep_quotes(t):
    return t.count("“") == t.count("”") and t.count("「") == t.count("」")


def clauses_of(sent):
    return [c for c in CLAUSE.findall(sent) if c.strip()]


def is_redundant(c, allow_adv):
    body = c.strip().rstrip(TAIL)
    if hz(body) < 3 or hz(body) > 14:
        return False
    if any(n in body for n in NAMES) or NUM.search(body):
        return False
    if any(body.startswith(k) for k in CONN):
        return True
    if allow_adv and any(body.startswith(k) for k in ADV):
        return True
    return False


def compress(t, allow_adv=False):
    out = []
    for sent in SENT.findall(t):
        cl = clauses_of(sent)
        if len(cl) <= 1:
            out.append(sent)
            continue
        kept = [c for c in cl if not is_redundant(c, allow_adv)]
        if not kept:
            kept = cl
        s = "".join(kept)
        s = s.replace("，，", "，").strip()
        tail = sent[len(sent.rstrip()):] if sent.strip() else ""
        if s and s[-1] in TAIL:
            s = s[:-1] + ("。" if "。" in sent else "，")
        out.append(s + tail)
    txt = "".join(out)
    # 行内清理：行首非法字
    lines = []
    for ln in txt.split("\n"):
        s = ln.lstrip("".join(ILLEGAL_HEAD))
        lines.append(s)
    return "\n".join(lines)


def fidelity(orig, new):
    on = set(NUM.findall(orig))
    nn = set(NUM.findall(new))
    num_keep = len(on & nn) / len(on) if on else 1.0
    onm = {n: orig.count(n) for n in NAMES if n in orig}
    nm = {n: new.count(n) for n in NAMES if n in new}
    name_keep = (sum(min(onm[n], nm.get(n, 0)) for n in onm) / sum(onm.values())) if onm else 1.0
    og = [orig[i:i + 4] for i in range(len(orig) - 4) if hz(orig[i:i + 4]) == 4]
    from collections import Counter
    oc = Counter(og)
    top = [g for g, _ in oc.most_common(20)]
    newc = Counter([new[i:i + 4] for i in range(len(new) - 4) if hz(new[i:i + 4]) == 4])
    key4 = sum(min(oc[g], newc.get(g, 0)) for g in top) / sum(oc[g] for g in top) if top else 1.0
    return {"num_keep": round(num_keep, 3), "name_keep": round(name_keep, 3),
            "key4_keep": round(key4, 3), "quotes_ok": keep_quotes(new),
            "suspicious_head": sum(1 for ln in new.split("\n") if ln[:1] and ln[0] in ILLEGAL_HEAD)}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = [x["text"] for x in corp["human"]]
    mac = [x["text"] for x in corp["machine"]]
    hf = [feats(t) for t in hum]
    out = {"human": {"punct_dens": round(st.mean([x["punct_dens"] for x in hf]), 4),
                     "sent_mean": round(st.mean([x["sent_mean"] for x in hf]), 3),
                     "b4_mean_gap": round(st.mean([b4(t)["mean_gap"] for t in hum]), 3)}}
    print("== C1 语法感知压缩（目标：标点密度 → 人类 %.3f）" % out["human"]["punct_dens"])
    base = {"punct": st.mean([x["punct_dens"] for x in [feats(t) for t in mac]]),
            "sent": st.mean([x["sent_mean"] for x in [feats(t) for t in mac]]),
            "b4": st.mean([b4(t)["mean_gap"] for t in mac])}
    print("   原始机器稿：标点 %.4f｜句长 %.2f｜话题间隔 %.2f 句" % (base["punct"], base["sent"], base["b4"]))
    out["baseline"] = {k: round(v, 4) for k, v in base.items()}

    for tag, adv in (("safe", False), ("aggr", True)):
        new = [compress(t, adv) for t in mac]
        nf = [feats(t) for t in new]
        fid = [fidelity(o, n) for o, n in zip(mac, new)]
        punct = st.mean([x["punct_dens"] for x in nf])
        sent = st.mean([x["sent_mean"] for x in nf])
        gap = st.mean([b4(t)["mean_gap"] for t in new])
        num = st.mean([x["num_keep"] for x in fid])
        nm = st.mean([x["name_keep"] for x in fid])
        k4 = st.mean([x["key4_keep"] for x in fid])
        qok = sum(1 for x in fid if x["quotes_ok"])
        bad = sum(x["suspicious_head"] for x in fid)
        print("\n   [%s] 标点 %.4f（%+.4f）｜句长 %.2f｜话题间隔 %.2f"
              % (tag, punct, punct - base["punct"], sent, gap))
        print("        数字保留 %.3f｜人名保留 %.3f｜高频4gram %.3f｜引号完整 %d/%d｜行首非法 %d"
              % (num, nm, k4, qok, len(new), bad))
        ok = punct <= 0.14 and num >= 0.99 and nm >= 0.99 and qok == len(new) and bad == 0
        print("        判定：%s" % ("✅ 达人类水平且无语法破坏（C9 被推翻）" if ok
                                    else "❌ 未达目标（%s）" % (
                                        "密度仍高" if punct > 0.14 else "有代价")))
        out[tag] = {"punct_dens": round(punct, 4), "sent_mean": round(sent, 2),
                    "b4_mean_gap": round(gap, 2), "num_keep": round(num, 3),
                    "name_keep": round(nm, 3), "key4_keep": round(k4, 3),
                    "quotes_ok": qok, "n": len(new), "suspicious_head": bad, "pass": ok}
    if a.json:
        (R / "compress_clauses.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                 encoding="utf-8", newline="")
        print("\n→ results/compress_clauses.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
