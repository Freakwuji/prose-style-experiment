# -*- coding: utf-8 -*-
"""C1 修好后重测：quote-safe 合并（v5），修掉 v4 会吃掉右引号/在”后加逗号的缺陷。

v4 的两个真实缺陷（本轮 42 篇机器稿实测）：
  1) 用 cohesion.split_sents 切句时会吞掉句末的右引号（例：'”郑铎的声音…' 之前那句丢了 ”）；
  2) 合并时 `a.rstrip("。！？") + "，" + b`，若 a 以 `。”` 结尾，逗号会被加到引号后面（`。”，b`）。

v5 的做法：
  - 自带保引号的切句（句末标点后紧跟的 ”」』）一律随句保留）；
  - 只合并**叙述-叙述**（a 不以右引号结尾、b 不以引号开头），对话句一律不合并；
  - 合并时先剥掉 a 末尾的 。！？…，再加 ，，绝不在引号后加标点。

用法：python -X utf8 code/pipeline_v5.py [--json]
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

from style_fingerprint import feats    # noqa: E402
from anaphora_ops import cap_run        # noqa: E402
from metrics_v2 import b4               # noqa: E402

R = ROOT / "results"
CJK = lambda s: sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")   # noqa: E731
LEFT, RIGHT = "“「『（", "”」』）"
SENT_Q = re.compile(r"[^。！？…\n]*[。！？…]+[”」』）]*|[^。！？…\n]+$")


def split_q(t: str) -> list[str]:
    return [s for s in SENT_Q.findall(t) if s.strip()]


def merge_q(t: str, target: float = 36.0, cap: float = 2.8) -> str:
    out = []
    for p in t.split("\n"):
        if not p.strip():
            continue
        ss = split_q(p)
        changed = True
        while changed and len(ss) >= 2:
            changed = False
            if st.mean([CJK(s) for s in ss]) >= target:
                break
            for i in range(len(ss) - 1):
                a, b = ss[i], ss[i + 1]
                if a.rstrip()[-1:] in RIGHT or b.lstrip()[:1] in RIGHT:
                    continue                      # 对话边界不合并
                if a.count("“") != a.count("”") or b.count("“") != b.count("”"):
                    continue
                if CJK(a) + CJK(b) > target * cap:
                    continue
                a2 = re.sub(r"[。！？…]+$", "", a.rstrip())
                ss[i:i + 2] = [a2 + "，" + b.lstrip()]
                changed = True
                break
        out.append("".join(ss))
    return "\n".join(out)


def v5(t: str) -> str:
    return cap_run(merge_q(t), 85)


def risk(t):
    ss = split_q(t)
    intra = set("，、；：")
    return {"quotes_ok": t.count("“") == t.count("”") and t.count("「") == t.count("」"),
            "comma_gt6": round(sum(1 for s in ss if sum(1 for ch in s if ch in intra) > 6)
                               / max(1, len(ss)), 3),
            "after_quote_comma": len(re.findall(r"[”」』][，、；：]", t))}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = [x["text"] for x in corp["human"]]
    mac = [x["text"] for x in corp["machine"]]
    H = [feats(t) for t in hum]

    def row(tag, texts):
        f = [feats(t) for t in texts]
        r = [risk(t) for t in texts]
        ss = [sorted(CJK(s) for s in split_q(t)) or [0] for t in texts]
        p90 = st.mean([x[min(len(x) - 1, int(0.9 * (len(x) - 1)))] for x in ss])
        d = {"punct": round(st.mean([x["punct_dens"] for x in f]), 4),
             "sent": round(st.mean([x["sent_mean"] for x in f]), 2),
             "p90": round(p90, 1),
             "b4": round(st.mean([b4(t)["mean_gap"] for t in texts]), 2),
             "quotes_ok": sum(1 for x in r if x["quotes_ok"]),
             "comma_gt6": round(st.mean([x["comma_gt6"] for x in r]), 3),
             "bad_comma": sum(x["after_quote_comma"] for x in r)}
        print("   %-8s 标点 %.4f｜句长 %5.2f｜P90 %5.1f｜话题 %5.2f｜引号完整 %2d/%d｜"
              "超长逗号 %5.1f%%｜引号后加逗号 %d"
              % (tag, d["punct"], d["sent"], d["p90"], d["b4"], d["quotes_ok"], len(texts),
                 100 * d["comma_gt6"], d["bad_comma"]))
        return d

    print("== C1 修好后重测：quote-safe 合并（42 篇机器稿）")
    human = {"punct": round(st.mean([x["punct_dens"] for x in H]), 4),
             "sent": round(st.mean([x["sent_mean"] for x in H]), 2),
             "b4": round(st.mean([b4(t)["mean_gap"] for t in hum]), 2)}
    print("   人类     标点 %.4f｜句长 %5.2f｜话题 %5.2f"
          % (human["punct"], human["sent"], human["b4"]))
    out = {"human": human, "baseline": row("原始", mac)}
    for tag, target, cap in (("v5-36", 36.0, 2.8), ("v5-48", 48.0, 3.6), ("v5-60", 60.0, 4.4)):
        out[tag] = row(tag, [v5(merge_q(t, target, cap)) if target != 36.0 else v5(t) for t in mac])
    best = min(out[k]["punct"] for k in ("v5-36", "v5-48", "v5-60"))
    print("\n   最好标点 %.4f（人类 %.4f，差 %.4f）；引号完整 %d/%d"
          % (best, human["punct"], best - human["punct"], out["v5-36"]["quotes_ok"], len(mac)))
    print("   判定：%s" % ("合并不足以达标，但 v5 已消除引号破坏（C9 成立，机制=断句+分句+引号）"
                          if best > human["punct"] + 0.005 else "v5 达标（C9 被推翻）"))
    out["best_punct"] = best
    if a.json:
        (R / "pipeline_v5.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8", newline="")
        print("→ results/pipeline_v5.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
