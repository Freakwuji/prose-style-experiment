# -*- coding: utf-8 -*-
"""语料清洗 + 分池。

清洗规则（依据 step 1 探测结果，全部有据可查）：
  1. 去掉每篇开头的出处行「（《科幻世界》杂志 1999年6月第6期）」——杂志元信息，不是正文。
  2. 48《三体》开头的「前言」是刘慈欣的创作谈、50《三体Ⅲ》开头的「序·心事浩渺连广宇」是严锋写的评论
     ——不是刘慈欣正文，按锚点切掉。
  3. 剔除 33《海水高山》（作者自注「本文是《山》的一部分」，与 32 重复）、
     44《超新星纪元》作家出版社版（与 45 完整版同书两版）、42《雷霆战机的故事》（游戏企划脚本）。
  4. 12《全频带》俄罗斯版 与 13 中国版 10-gram 重合 77%，同书两版，只留 12。

输出 results/corpus_pools.json（逐篇指标 + 分池 + 池级统计）。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metrics import metrics, _sd, MAIN_METRICS, SUB_METRICS, CONTRACT_METRICS, CONTRACT_DENSITY  # noqa: E402
from split_liucixin import split_works, SRC  # noqa: E402

OUT = Path(r"D:\My World\Study\项目\文风\results\corpus_pools.json")

DROP = {33: "《山》的一部分（作者自注），与 32 重复",
        44: "与 45 同为《超新星纪元》，只留完整版",
        42: "游戏企划脚本（第一话），非独立小说",
        13: "与 12 同为《全频带阻塞干扰》，10-gram 重合 77%，只留俄罗斯版"}

# 前言/序 的切点锚（切点必须在开头 6000 字内，否则不切并报警）
CUT_AT = {48: "第一章——疯狂年代",   # 前 642 字是刘慈欣的《三体》创作谈
          50: "第一部"}              # 前 3804 字是严锋写的序（他人文字）

BAND = (23.5, 32.0)        # 主目标带：中段簇
HOLD_OUT = [50, 47, 28, 32, 25, 34]   # 留出：三体Ⅲ、球状闪电、镜子、山、思想者、2018年4月1日


def clean(body: str, num: int):
    t = body.strip()
    t = re.sub(r"^（[^）]{0,120}）\s*", "", t, count=1)   # 出处行
    note = ""
    if num in CUT_AT:
        anchor = CUT_AT[num]
        idx, pos = -1, 0
        for ln in t.splitlines(True):
            if ln.strip().startswith(anchor):
                idx = pos
                break
            pos += len(ln)
        if 0 < idx < 8000:
            note = f"cut_front={idx}"
            t = t[idx:]
        else:
            note = f"cut_front=SKIPPED(idx={idx})"
    return t, note


def agg(rows):
    out = {"n_works": len(rows), "chars": sum(r["chars"] for r in rows), "mu": {}, "sigma": {}}
    for k in MAIN_METRICS + SUB_METRICS + CONTRACT_METRICS + CONTRACT_DENSITY:
        xs = [r[k] for r in rows if k in r]
        if not xs:
            continue
        out["mu"][k] = round(sum(xs) / len(xs), 3)
        out["sigma"][k] = round(_sd(xs), 3)
    return out


def main() -> int:
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = split_works(text)

    rows, dropped = [], []
    for w in works:
        if w["num"] in DROP:
            dropped.append({"num": w["num"], "title": w["title"], "why": DROP[w["num"]]})
            continue
        body, note = clean(w["body"], w["num"])
        if re.search(r"(后记|附录|创作谈|访谈)", body[-3000:]):
            note = (note + " " if note else "") + "tail_has_postscript"
        m = metrics(body)
        m.update({"num": w["num"], "title": w["title"], "suffix": w["suffix"], "clean_note": note})
        rows.append(m)

    for r in rows:
        ms = r["mean_sent_len"]
        if r["num"] in HOLD_OUT:
            r["pool"] = "heldout"
        elif BAND[0] <= ms <= BAND[1]:
            r["pool"] = "reference"
        elif ms < BAND[0]:
            r["pool"] = "short_edge"
        else:
            r["pool"] = "long_edge"

    pools = {p: [r for r in rows if r["pool"] == p] for p in ("reference", "heldout", "short_edge", "long_edge")}
    payload = {
        "band": BAND,
        "hold_out_nums": HOLD_OUT,
        "dropped": dropped,
        "cleaned": [{"num": r["num"], "note": r["clean_note"]} for r in rows if r["clean_note"]],
        "works": rows,
        "pools": {p: {"nums": sorted(r["num"] for r in v), "titles": [r["title"] for r in v],
                      **agg(v)} for p, v in pools.items()},
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"kept={len(rows)} dropped={len(dropped)}")
    for d in dropped:
        print(f"  DROP {d['num']:>2} {d['title'][:14]:<16} {d['why']}")
    for c in payload["cleaned"]:
        print(f"  CLEAN {c['num']!s:>2} {c['note']}")
    print()
    for p in ("reference", "heldout", "short_edge", "long_edge"):
        v = payload["pools"][p]
        mu = v["mu"]
        print(f"[{p}] n={v['n_works']} chars={v['chars']} "
              f"mean_sent_len={mu.get('mean_sent_len')}±{v['sigma'].get('mean_sent_len')} "
              f"cv={mu.get('sent_len_cv')} le12={mu.get('share_le12')} gt35={mu.get('share_gt35')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
