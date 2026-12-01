# -*- coding: utf-8 -*-
"""生成人工盲测包（v2）：8 题，每题 4 段等长，1 份 AI + 3 段真品。

v1 的两个缺陷已修：
  1) 有段落只有 20–90 字，而真品长 400+ 字 —— 长短本身成了答案线索。
     改为：真品由**同篇连续段落累积**到 450–560 字再截在句号上；AI 样本同样截到同一区间。
  2) 答案里一个 A 都没有（B2/C3/D3），可被猜分布作弊。
     改为：反复打乱直到四个字母各 2 题。

输出：
  docs/human_eval_r6.md           题面
  results/human_eval_r6_key.json  答案键 + 每题 AI 样本数值分
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, metrics             # noqa: E402
from narrative_dims import FUNCWORDS, funcword_vector, narr_dims  # noqa: E402

RES = ROOT / "results"
DOCS = ROOT / "docs"
PROF = json.loads((RES / "score_profile_v3.json").read_text(encoding="utf-8"))
SEL = list(PROF["feats"])
CAP = 3.0
LMIN, LMAX = 450, 560
N_ITEMS = 8
ARMS = ["samples_bon", "samples_anchor", "samples_r2", "samples_r3", "samples_r5"]
LABELS = ["A", "B", "C", "D"]


def feats(text):
    d = narr_dims(text)
    d.update(metrics(text))
    d["fv"] = funcword_vector(text)
    d["dummy"] = 0
    d["fw_delta"] = sum(abs(d["fv"][w] - PROF["funcword_center"][w]) / PROF["funcword_scale"][w]
                        for w in FUNCWORDS) / len(FUNCWORDS)
    return d


def score(text):
    r = feats(text)
    zs = [min(PROF["sign"][k] * (r[k] - PROF["center"][k]) / PROF["scale"][k], CAP) for k in SEL]
    return sum(zs) / len(zs)


def clip_to(text: str, lo: int = LMIN, hi: int = LMAX) -> str:
    """截到 [lo, hi] 字，尽量落在句末标点上。不足 lo 返回空串。"""
    t = text.strip()
    if n_chars(t) < lo:
        return ""
    # 先按 lo 截，再向后找一个句末标点，不超过 hi
    acc, cut = 0, 0
    for ch in t:
        cut += 1
        if ch.strip():
            acc += 1
        if acc >= lo:
            break
    seg = t[:cut]
    # 向后延到句末，但不超过 hi
    best = ""
    run = 0
    for ch in t[cut:]:
        run += 1
        seg2 = t[:cut + run]
        if ch in "。！？」”":
            if n_chars(seg2) <= hi:
                best = seg2
                break
        if n_chars(seg2) > hi:
            break
    if best:
        return best
    # 没有合适句末，退回在 lo 之前最近的一个句末
    for ch_i in range(cut, int(cut * 0.6), -1):
        if t[ch_i - 1] in "。！？」”":
            return t[:ch_i]
    return seg


def held_segments(nums, by, target=LMIN):
    """同篇连续段落累积成一段，再截到区间。"""
    out = []
    for n in nums:
        body, _ = cp.clean(by[n]["body"], n)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= target:
                seg = clip_to(buf)
                if seg:
                    out.append({"num": n, "text": seg})
                buf = ""
    return out


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    held = held_segments(pools["heldout"]["nums"], by)
    print(f"留出池可用片段 {len(held)} 段（{len(pools['heldout']['nums'])} 篇，字数 "
          f"{min(n_chars(h['text']) for h in held)}–{max(n_chars(h['text']) for h in held)}）")

    ai_pool = []
    for a in ARMS:
        d = RES / a
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            if p.name.startswith("_"):
                continue
            seg = clip_to(p.read_text(encoding="utf-8", errors="replace"))
            if seg:
                ai_pool.append({"arm": a, "file": p.name, "text": seg, "score": score(seg)})
    ai_pool.sort(key=lambda x: -x["score"])
    print(f"AI 候选 {len(ai_pool)} 份，分数 {ai_pool[-1]['score']:+.3f} ~ {ai_pool[0]['score']:+.3f}")

    idx = [round(i * (len(ai_pool) - 1) / (N_ITEMS - 1)) for i in range(N_ITEMS)]
    picked, seen = [], set()
    for i in idx:
        j = i
        while j in seen and j < len(ai_pool) - 1:
            j += 1
        seen.add(j)
        picked.append(ai_pool[j])

    # 打乱直到答案四字母各 2 题
    order, answer_letters = None, None
    for attempt in range(4000):
        rnd = random.Random(20261129 + attempt)
        plans, ans = [], []
        ok = True
        prev_nums = set()
        for item in picked:
            cands = [h for h in held if h["num"] not in prev_nums] or held
            rnd.shuffle(cands)
            reals, seen_num = [], set()
            for h in cands:
                if h["num"] in seen_num:
                    continue
                reals.append(h)
                seen_num.add(h["num"])
                if len(reals) == 3:
                    break
            if len(reals) < 3:
                ok = False
                break
            prev_nums = seen_num
            group = [{"kind": "ai", "item": item}] + [{"kind": "real", "seg": r} for r in reals]
            rnd.shuffle(group)
            ans.append(LABELS[next(i for i, g in enumerate(group) if g["kind"] == "ai")])
            plans.append({"item": item, "group": group})
        if not ok:
            continue
        c = Counter(ans)
        if all(c.get(L, 0) == N_ITEMS // 4 for L in LABELS):
            order, answer_letters = plans, ans
            break

    if order is None:
        print("!! 未能生成四字母均衡的排列")
        return 1

    lines = ["# 文风盲测（第 6 轮）", "",
             "下面 8 题。每题 4 段文字，其中**恰好 1 段是 AI 生成的**，另外 3 段出自真人小说，",
             "篇幅相当。请指认每题里哪一段是 AI 写的。凭感觉即可。", "",
             "答题格式任意，例如：`1B 2A 3D ...`", "", "---", ""]
    key = {"items": [], "note": "真品取自留出池 6 篇，全程未参与任何参数估计；四段等长"}
    for k, plan in enumerate(order, start=1):
        lines.append(f"## 第 {k} 题")
        lines.append("")
        for lab, g in zip(LABELS, plan["group"]):
            body = g["item"]["text"] if g["kind"] == "ai" else g["seg"]["text"]
            lines.append(f"**{lab}**　{body}")
            lines.append("")
        lines.append("---")
        lines.append("")
        real_nums = [g["seg"]["num"] for g in plan["group"] if g["kind"] == "real"]
        key["items"].append({"item": k, "answer": answer_letters[k - 1],
                             "ai": {"arm": plan["item"]["arm"], "file": plan["item"]["file"],
                                    "score": round(plan["item"]["score"], 4)},
                             "real_works": real_nums})

    DOCS.mkdir(exist_ok=True)
    (DOCS / "human_eval_r6.md").write_text("\n".join(lines), encoding="utf-8")
    (RES / "human_eval_r6_key.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'题':>3}{'AI来源':>24}{'分数':>9}  答案")
    for it in key["items"]:
        print(f"{it['item']:>3}{it['ai']['arm'] + '/' + it['ai']['file']:>24}"
              f"{it['ai']['score']:>9.3f}  {it['answer']}")
    print(f"\n答案分布 {dict(Counter(it['answer'] for it in key['items']))}")
    print(f"-> {DOCS/'human_eval_r6.md'}")
    print(f"-> {RES/'human_eval_r6_key.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
