# -*- coding: utf-8 -*-
"""gen_v6/c2 生成端自检：句长/分句虚词/标点/对话/引号/回访表。

口径与仓库既有指标对齐：
  - 汉字：\\u4e00-\\u9fff
  - 切句：按 。！？… 切，句末右引号随句（pipeline_v5.split_q 同口径）
  - 标点密度：style_fingerprint.PUNCT 字符数 / 汉字数
  - 对话占比：含“的句子里的汉字 / 全篇汉字（style_fingerprint.dial_ratio 同口径）
  - 引号对数/千字：count(“) / 汉字数 * 1000
  - 虚词/分句：分句按 ，、；： 切；(的|了|着|得|把|被|将|在) 计数 / 分句数
  - 单句逗号：只数 ，；仓库 risk.comma_gt6 数的是 ，、；： 四项，这里两个都报

用法：python -X utf8 code/_gen_v6_c2_check.py results/gen_v6/c2
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
PUNCT = "，。！？、；：“”‘’（）—…"
FW = "的了着得把被将在"
INTRA = "，、；："
SENT_RE = re.compile(r"[^。！？…\n]*[。！？…]+[”」』）]*|[^。！？…\n]+$")

ENT = {
    "s1.md": {
        "沈岚": ["沈岚"],
        "候车亭铁皮": ["铁皮"],
        "伞": ["伞"],
        "末班车船": ["末班车", "车灯"],   # 车/车灯，同一对象
        "保温杯": ["保温杯", "杯盖", "杯身", "杯底", "杯口", "杯子"],
        "司机": ["司机"],
    },
    "s2.md": {
        "周叙": ["周叙"],
        "声控灯": ["声控灯", "灯泡"],
        "配电箱": ["配电箱", "电闸", "箱门"],
        "手电": ["手电", "光柱"],
        "老太太": ["老太太", "老人"],
        "保险丝": ["保险丝", "铜丝"],
    },
    "s3.md": {
        "秦穗": ["秦穗"],
        "三号机": ["三号机", "滚筒", "机门"],
        "洗衣液": ["洗衣液", "蓝瓶"],
        "烘干机": ["烘干机", "滤网", "热风"],
        "硬币": ["硬币", "一元", "零钱"],
        "阿姨": ["阿姨"],
    },
    "s4.md": {
        "老陈": ["老陈"],
        "面包车": ["面包车", "引擎盖", "水箱"],
        "备胎": ["备胎", "千斤顶", "轮胎"],
        "手机信号": ["手机", "信号"],
        "货车": ["货车", "远光"],
        "保温毯": ["保温毯", "毯子", "铝膜"],
    },
}


def cjk(s: str) -> int:
    return len(CJK_RE.findall(s))


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def sents(paras: list[str]) -> list[tuple[int, str, int, int]]:
    """返回 (段号, 句子, 汉字数, 逗号数)."""
    out = []
    for pi, p in enumerate(paras):
        flat = p.replace("\n", "")
        for m in SENT_RE.finditer(flat):
            s = m.group().strip()
            if s and cjk(s) >= 1:
                out.append((pi, s, cjk(s), s.count("，")))
    return out


def fn_report(name: str, text: str) -> dict:
    paras = paragraphs(text)
    S = sents(paras)
    lens = [x[2] for x in S]
    n = len(S)
    total = sum(lens)
    q = text.count("“")
    qr = text.count("”")
    punct = sum(1 for ch in text if ch in PUNCT)
    dial = sum(x[2] for x in S if "“" in x[1] or "「" in x[1])
    clauses = []
    for _, s, _, _ in S:
        for c in re.split(r"[，、；：]", s):
            if cjk(c) >= 1:
                clauses.append(c)
    fw = sum(1 for c in clauses for ch in c if ch in FW)
    long45 = [x for x in S if 45 <= x[2] <= 55]
    para_lens = [cjk(p) for p in paras]
    max_comma = max((x[3] for x in S), default=0)
    max_intra = max((sum(1 for ch in x[1] if ch in INTRA) for x in S), default=0)
    gt6 = sum(1 for x in S if sum(1 for ch in x[1] if ch in INTRA) > 6)

    ent_rows = {}
    flat = "\n".join(paras)
    # 句子 -> 全局偏移
    spans = []
    pos = 0
    for _, s, _, _ in S:
        idx = flat.find(s, pos)
        if idx < 0:
            idx = pos
        spans.append((idx, idx + len(s)))
        pos = idx + len(s)
    for ename, pats in ENT.get(name, {}).items():
        hits = []
        for pat in pats:
            for m in re.finditer(re.escape(pat), flat):
                si = next((i for i, (a, b) in enumerate(spans) if a <= m.start() < b), None)
                if si is not None and si not in hits:
                    hits.append(si)
        hits.sort()
        gaps = [b - a for a, b in zip(hits, hits[1:])]
        ent_rows[ename] = {"sents": hits, "gaps": gaps,
                           "max_gap": max(gaps) if gaps else None,
                           "tail": (n - 1 - hits[-1]) if hits else None}

    forbid = [w for w in ("仿佛", "宛如", "如同", "犹如", "好似") if w in text]
    r = {
        "file": name,
        "cjk": total, "sents": n, "sent_mean": round(total / max(1, n), 2),
        "long45_55": len(long45), "long45_55_share": round(len(long45) / max(1, n), 3),
        "longest": max(lens) if lens else 0,
        "clauses": len(clauses), "clause_per_sent": round(len(clauses) / max(1, n), 2),
        "fw": fw, "fw_per_clause": round(fw / max(1, len(clauses)), 3),
        "clause_no_fw": sum(1 for c in clauses if not any(ch in FW for ch in c)),
        "punct": punct, "punct_dens": round(punct / max(1, total), 4),
        "quotes": q, "quotes_balanced": q == qr,
        "quote_per1k": round(1000 * q / max(1, total), 2),
        "dial": round(dial / max(1, total), 4),
        "paras": len(paras), "para_lens": para_lens,
        "max_comma": max_comma, "max_intra": max_intra, "sent_intra_gt6": gt6,
        "forbidden": forbid,
        "entities": ent_rows,
        "last_sent": S[-1][1] if S else "",
    }
    return r


def main() -> int:
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results/gen_v6/c2")
    for p in sorted(d.glob("s*.md")):
        text = p.read_text(encoding="utf-8")
        r = fn_report(p.name, text)
        print("\n===== %s =====" % p.name)
        print("汉字 %d ｜ 句数 %d ｜ 平均句长 %.2f ｜ 45-55字句 %d (%.1f%%) ｜ 最长句 %d"
              % (r["cjk"], r["sents"], r["sent_mean"], r["long45_55"],
                 100 * r["long45_55_share"], r["longest"]))
        print("分句 %d ｜ 分句/句 %.2f ｜ 虚词/分句 %.3f ｜ 无虚词分句 %d"
              % (r["clauses"], r["clause_per_sent"], r["fw_per_clause"], r["clause_no_fw"]))
        print("标点 %d ｜ 标点密度 %.4f ｜ 引号 %d 对（配平 %s）｜ %.2f 对/千字 ｜ 对话占比 %.4f"
              % (r["punct"], r["punct_dens"], r["quotes"], r["quotes_balanced"],
                 r["quote_per1k"], r["dial"]))
        print("段落 %d ｜ 各段汉字 %s ｜ 单句最多逗号 %d ｜ 句内标点最多 %d ｜ 超6句 %d"
              % (r["paras"], r["para_lens"], r["max_comma"], r["max_intra"], r["sent_intra_gt6"]))
        if r["forbidden"]:
            print("!! 禁用喻词：%s" % "、".join(r["forbidden"]))
        print("末句：%s" % r["last_sent"])
        for k, v in r["entities"].items():
            print("  %-6s 句 %s ｜ 间隔 %s ｜ 最大 %s ｜ 末次到尾 %s"
                  % (k, v["sents"], v["gaps"], v["max_gap"], v["tail"]))
        if "--v" in sys.argv:
            for i, (_, s, ln, cm) in enumerate(sents(paragraphs(text))):
                print("   %02d len=%2d comma=%d %s" % (i, ln, cm, s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
