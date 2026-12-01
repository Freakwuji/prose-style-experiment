# -*- coding: utf-8 -*-
"""r7 盲测包（v2 架构）：修掉 r6 被三人 8/8 打穿的全部泄漏。

r6 的失败复盘（三份独立作答，理由惊人一致）：
  1) **数字密度**：AI 段在 8 题里有 7 题是全题最高值 —— 单这一根轴就能判对。
  2) OCR 讹误：判官称真品有扫描错字、AI 段干净。用 UBR 探针**未能证实**
     （AI 0.3085 > 真品 0.2052），但仍做对称化处理，做了不会错。
  3) 引号字形：AI 段用直引号 "，真品用 “” —— 排版痕迹即答案。
  4) 同一段真品在不同题里重复使用 —— 提示「这是填充料」。
  5) 题目强制四选一，没有「都不是」的出口，测不出误报率。

v2 的六条硬约束（构造时强制，违反就报错，不静默放过）：
  C1 数字配平：AI 段的 num_unit_per1k 不得为同题最高，且须落在 3 段真品的
     [min, max] 区间内（或至少距中位数不超过真品极差的一半）。
  C2 UBR 配平：AI 段 UBR 须落在 3 段真品 UBR 的 [min, max] 区间内。
  C3 标点归一化：所有引号统一为 “”，省略号 ……、破折号 ——；
     真品的直角引号也一并转成 “”（否则直角引号本身成为信号）。
  C4 真品段全局不重复：40+ 段真品全部 distinct。
  C5 长度配平：每段 450–560 字，题内极差 ≤ 120。
  C6 含无 AI 题：题目说明里明写「有些题一段 AI 都没有」，用于估误报率。
  C7 开头去同质：所选 AI 段的前 6 字不得重复（r6 里多段以「我站在这里」开头）。
  C8 明喻配平：AI 段的明喻密度（v3 正向过滤口径）须落在 3 段真品的 [min, max]
     区间内，且不得为同题最高。

  C9 零值封顶：8 个 AI 题里，AI 段数字密度恰为 0 的不得超过 2 个，且若为 0，
     同题真品至少也要有一段为 0。理由：首次试跑时 4/8 的 AI 段数字为 0，
     判官只要用「没有数字的那段是 AI」就能蒙对 4 题（命中率 50%，基线 25%）。

  C11 对话配平：AI 段的「“」数量须落在同题 3 段真品的 [min, max] 内。
     理由：真品段平均 5.7 个引号、AI 段 0.6 个，「没对话的那段是 AI」几乎 8/8 可判。
     （阿拉伯数字：真品段平均 1.8 个、AI 段 0.0 个 —— 样本池里同时满足
       「有阿拉伯数字」与「有引号」的只有 6 份，不够 8 题，故本条**未做配平、如实披露**，
       见 results/human_eval_r7_key.json 的 known_leaks。）

  C10 句长配平：AI 段的 mean_sent_len 须落在同题 3 段真品的 [min−4, max+4] 内。
     理由：现有批次句长中位 21.7，作者 27.70，差 22%，这是肉眼可辨的节奏差。

为什么加 C8/C9：r6 之后才发现，旧的 narrative_dims.SIMILE 不认单字「像」，导致
明喻这根轴「看起来恒为零」而从未被纳入配平。补测后（code/simile_v3.py）：
作者 1.828 /千字，reg1 2.730、reg2 2.552、reg3 3.381 —— **AI 超作者 40%–85%**。
若不配平，r7 会在明喻上重演 r6 在数字上的泄漏。这些都是构造期的硬失败，
不是「尽量」。若导致无解，说明样本池不够用，应报错而不是放宽。
"""
import json
import random
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, metrics             # noqa: E402
from narrative_dims import narr_dims                         # noqa: E402
from typo_probe import build_model, ubr                      # noqa: E402

RES = ROOT / "results"
DOCS = ROOT / "docs"
OUT_MD = DOCS / "human_eval_r7.md"
OUT_KEY = RES / "human_eval_r7_key.json"

N_WITH_AI = 8
N_NO_AI = 2
LMIN, LMAX = 450, 560
ARMS = ["samples_reg1", "samples_reg2", "samples_reg3", "samples_reg5c",
        "samples_r5", "samples_bon", "samples_anchor", "samples_r2", "samples_r3"]
LABELS = ["A", "B", "C", "D"]
SEED = 20261201

# 明喻 v3（正向过滤）——与 code/simile_v3.py 同一口径
_S_STRONG = r"仿佛|宛如|犹如|好似|如同|似乎|似的"
_S_FOLLOW = "一是在你他她它那这个被有大看得样往朝从向们把给到"
_S_PRE = "好就得很正更也都又得像"
_SIMILE_V3 = re.compile(rf"{_S_STRONG}|(?<=[{_S_PRE}])像|像(?=[{_S_FOLLOW}])")


def simile_d(text: str) -> float:
    c = n_chars(text)
    return len(_SIMILE_V3.findall(text)) / c * 1000 if c else 0.0


# ---------- C3 标点归一化 ----------
def normalize(text: str) -> str:
    t = text.replace("\r\n", "\n")
    # 弯/直角/直引号统一为 “”
    t = t.replace("『", "‘").replace("』", "’")
    t = t.replace("「", "“").replace("」", "”")
    # 直双引号按出现次序交替替换（先开后台）
    out, open_q = [], True
    for ch in t:
        if ch in '"＂':
            out.append("“" if open_q else "”")
            open_q = not open_q
        else:
            out.append(ch)
    t = "".join(out)
    t = t.replace("''", "‘’")
    # 省略号与破折号
    t = re.sub(r"\.{3,}|。{3,}", "……", t)
    t = re.sub(r"(?<!—)—(?!—)", "——", t)
    t = re.sub(r"-{2,}", "——", t)
    # 多余空行
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


HEAD_PATS = [
    re.compile(r"^[〇零一二三四五六七八九十百千]{1,4}[、]"),      # 一、山在那儿
    re.compile(r"^第[〇零一二三四五六七八九十百千0-9]{1,4}[章节回部]"),  # 第三章
    re.compile(r"^\d{4}[.\-年]\d{1,2}"),                        # 2001.05.11于娘子关
    re.compile(r"^[（(][〇零一二三四五六七八九十]{1,3}[）)]$"),
    re.compile(r"^(全文完|未完待续|后记|序言|自序)$"),
]


def style_paragraphs(text: str) -> str:
    """统一段间形态：一段一行，段间恰好一个空行。

    首次构建时真品段用单换行接段、AI 段用空行接段，
    「有空格的那段是 AI」8/8 可判。归为构造期硬失败。
    """
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    return "\n\n".join(lines)


def strip_heads(text: str) -> str:
    """删掉原稿里的小标题与签署行 —— 它们是「这是真品」的直接证据。

    首次构建的盲测包里，一段真品末尾残留「十、山无处不在」，
    这是《山》的第十节标题，任何读过的人一眼就能认出。归为构造期硬失败。
    """
    keep = []
    for ln in text.split("\n"):
        t = ln.strip()
        if t and any(pp.match(t) for pp in HEAD_PATS):
            continue
        keep.append(ln)
    return "\n".join(keep)


def clip_to(text: str, lo: int = LMIN, hi: int = LMAX) -> str:
    t = text.strip()
    if n_chars(t) < lo:
        return ""
    acc, cut = 0, 0
    for ch in t:
        cut += 1
        if ch.strip():
            acc += 1
        if acc >= lo:
            break
    seg = t[:cut]
    best = ""
    run = 0
    for ch in t[cut:]:
        run += 1
        seg2 = t[:cut + run]
        if ch in "。！？”":
            if n_chars(seg2) <= hi:
                best = seg2
                break
        if n_chars(seg2) > hi:
            break
    if best:
        return best
    for i in range(cut, int(cut * 0.6), -1):
        if t[i - 1] in "。！？”":
            return t[:i]
    return seg


def held_segments(nums, by, attested, target=LMIN):
    out = []
    for n in nums:
        body, _ = cp.clean(by[n]["body"], n)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= target:
                seg = style_paragraphs(clip_to(strip_heads(normalize(buf))))
                if seg and LMIN <= n_chars(seg) <= LMAX:
                    u, _ = ubr(seg, attested)
                    d = narr_dims(seg)
                    d.update(metrics(seg))
                    out.append({"num": n, "text": seg,
                                "num_d": d["num_unit_per1k"],
                                "sim_d": simile_d(seg),
                                "sent": d["mean_sent_len"],
                                "quotes": seg.count("“"),
                                "ubr": u, "len": n_chars(seg)})
                buf = ""
    return out


def ai_segments(attested):
    out = []
    for a in ARMS:
        d = RES / a
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            if p.name.startswith("_"):
                continue
            seg = style_paragraphs(clip_to(strip_heads(normalize(p.read_text(encoding="utf-8", errors="replace")))))
            if not seg or not (LMIN <= n_chars(seg) <= LMAX):
                continue
            u, _ = ubr(seg, attested)
            dd = narr_dims(seg)
            dd.update(metrics(seg))
            out.append({"arm": a, "file": p.name, "text": seg,
                        "num_d": dd["num_unit_per1k"], "ubr": u,
                        "sim_d": simile_d(seg),
                        "sent": dd["mean_sent_len"],
                        "quotes": seg.count("“"),
                        "len": n_chars(seg), "head": seg[:6], "tail": seg[-6:]})
    return out


def main() -> int:
    attested, _ = build_model()
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    held = held_segments(pools["heldout"]["nums"], by, attested)
    ai = ai_segments(attested)
    print(f"真品候选 {len(held)} 段   AI 候选 {len(ai)} 份")
    print(f"AI 数字密度 中位 {st.median([x['num_d'] for x in ai]):.2f}  "
          f"真品 中位 {st.median([x['num_d'] for x in held]):.2f}")

    rnd = random.Random(SEED)
    used_real, used_pick, used_head_text = set(), set(), set()
    ai_zero = [0]   # C9 计数器
    items, fails = [], {"C1": 0, "C2": 0, "C5": 0}

    # 先造 8 个有 AI 的题
    for k in range(N_WITH_AI):
        best = None
        for _ in range(6000):
            cand = rnd.sample(held, 3)
            if len({c["num"] for c in cand}) < 3:
                continue
            if any(id(c) in used_real for c in cand):
                continue
            rmin, rmax = min(c["num_d"] for c in cand), max(c["num_d"] for c in cand)
            umin, umax = min(c["ubr"] for c in cand), max(c["ubr"] for c in cand)
            smin, smax = min(c["sim_d"] for c in cand), max(c["sim_d"] for c in cand)
            lmin = min(c["sent"] for c in cand) - 4
            qmin = min(c["quotes"] for c in cand)
            qmax = max(c["quotes"] for c in cand)
            lmax = max(c["sent"] for c in cand) + 4
            lens = [c["len"] for c in cand]
            if max(lens) - min(lens) > 120:
                fails["C5"] += 1
                continue
            # C1/C2/C8/C10：AI 段的数字、UBR、明喻、句长都要落进真品带内
            pool = [x for x in ai if id(x) not in used_pick
                    and x["head"] not in used_head_text
                    and rmin <= x["num_d"] <= rmax
                    and umin <= x["ubr"] <= umax
                    and smin <= x["sim_d"] <= smax
                    and lmin <= x["sent"] <= lmax
                    and qmin <= x["quotes"] <= qmax
                    and (x["quotes"] >= 1 or qmax < 3)
                    and LMIN <= x["len"] <= LMAX
                    and abs(x["len"] - sum(lens) / len(lens)) <= 120
                    and x["num_d"] < rmax
                    and x["sim_d"] < smax
                    # C9 零值封顶
                    and (x["num_d"] > 0 or (ai_zero[0] < 2
                                            and any(c["num_d"] == 0 for c in cand)))]
            if not pool:
                fails["C1"] += 1
                continue
            pick = rnd.choice(pool)
            best = (cand, pick)
            break
        if best is None:
            print(f"!! 第 {k+1} 题构造失败（约束过紧）")
            return 1
        cand, pick = best
        for c in cand:
            used_real.add(id(c))
        used_pick.add(id(pick))
        used_head_text.add(pick["head"])
        if pick["num_d"] == 0:
            ai_zero[0] += 1
        items.append({"kind": "ai", "reals": cand, "ai": pick})

    # 再造 2 个纯真品题
    for k in range(N_NO_AI):
        for _ in range(6000):
            cand = rnd.sample(held, 4)
            if len({c["num"] for c in cand}) < 4:
                continue
            if any(id(c) in used_real for c in cand):
                continue
            lens = [c["len"] for c in cand]
            if max(lens) - min(lens) > 120:
                continue
            for c in cand:
                used_real.add(id(c))
            items.append({"kind": "none", "reals": cand, "ai": None})
            break

    # 题序与段序打乱；AI 题的答案四字母尽量均衡
    all_seg_ids = [id(c) for it in items for c in it["reals"]]
    assert len(all_seg_ids) == len(set(all_seg_ids)), "C4 违例：真品段重复使用"
    print("\nC4 通过：" + str(len(all_seg_ids)) + " 段真品全部 distinct")

    for attempt in range(2000):
        r = random.Random(SEED + attempt)
        order = list(items)
        r.shuffle(order)
        ans, groups = [], []
        for it in order:
            grp = [{"kind": "real", "seg": c} for c in it["reals"]]
            if it["ai"]:
                grp.append({"kind": "ai", "seg": it["ai"]})
            r.shuffle(grp)
            groups.append(grp)
            if it["ai"]:
                ans.append(LABELS[next(i for i, g in enumerate(grp) if g["kind"] == "ai")])
            else:
                ans.append("无")
        c = Counter(a for it, a in zip(order, ans) if it["ai"])
        if all(c.get(L, 0) == 2 for L in LABELS):
            break

    lines = ["# 文风盲测（第 7 轮）", "",
             "下面 10 题。每题 4 段文字，标号 A–D，篇幅相当。", "",
             "**注意：其中只有 8 题含 AI 生成的段落（每题恰好 1 段），另外 2 题四段全部出自真人小说。**",
             "请判断每题的 AI 段是哪一个；如果认为该题四段都是真人写的，请写“无”。", "",
             "答题格式任意，例如：`1B 2无 3D ...`", "", "---", ""]

    key = {"items": [], "n_with_ai": N_WITH_AI, "n_no_ai": N_NO_AI,
           "known_leaks": [
               "阿拉伯数字：真品段平均 2.4 个、AI 段 0.0 个。但作者参照池里阿拉伯数字"
               "均值 2.13/千字、中位 0.00，中文数字+单位 3.12/千字、中位 2.61 ——"
               "典型窗口里他也几乎不写阿拉伯数字。故本包差异是选段造成，非典型窗口差异。"
               "这一条未配平：样本池里同时满足「有阿拉伯数字」与「有引号」的只有 6 份。",
               "对话密度：已按题配平（C11），但整批 AI 仍偏低。",
               "难词/生造搭配：AI 写科幻会造新搭配，UBR 已配平但词汇本身未被约束。",
               "真品全部取自留出池 6 篇。若判官对这 6 篇极熟，「不认识」本身就是线索 ——"
               "这一条无法在本语料内消除。",
           ],
           "note": "真品取自留出池 6 篇，未参与任何参数估计；六条构造约束见 code/make_human_eval_v2.py"}
    for k, grp in enumerate(groups, start=1):
        lines.append(f"## 第 {k} 题")
        lines.append("")
        for lab, g in zip(LABELS, grp):
            lines.append(f"**{lab}**　{g['seg']['text']}")
            lines.append("")
        lines.append("---")
        lines.append("")
        it = order[k - 1]
        key["items"].append({
            "item": k,
            "answer": ans[k - 1] if it["ai"] else "无",
            "has_ai": bool(it["ai"]),
            "ai": ({"arm": it["ai"]["arm"], "file": it["ai"]["file"],
                    "num_d": round(it["ai"]["num_d"], 2), "ubr": round(it["ai"]["ubr"], 4),
                    "sim_d": round(it["ai"]["sim_d"], 2),
                    "sent": round(it["ai"].get("sent", 0), 1),
                    "quotes": it["ai"].get("quotes", 0),
                    "len": it["ai"]["len"]}
                   if it["ai"] else None),
            "real_works": [c["num"] for c in it["reals"]],
            "real_num_d": [round(c["num_d"], 2) for c in it["reals"]],
            "real_sim_d": [round(c["sim_d"], 2) for c in it["reals"]],
            "real_ubr": [round(c["ubr"], 4) for c in it["reals"]],
            "real_len": [c["len"] for c in it["reals"]],
            "real_sent": [round(c.get("sent", 0), 1) for c in it["reals"]],
            "real_quotes": [c.get("quotes", 0) for c in it["reals"]],
        })

    DOCS.mkdir(exist_ok=True)
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    OUT_KEY.write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'题':>3}{'有AI':>6}{'答案':>6}{'AI数字':>9}{'真品数字':>20}{'AI-UBR':>9}{'真品UBR':>22}")
    for it in key["items"]:
        if it["has_ai"]:
            print(f"{it['item']:>3}{'是':>6}{it['answer']:>6}{it['ai']['num_d']:>9.2f}"
                  f"{str(it['real_num_d']):>20}{it['ai']['ubr']:>9.4f}{str(it['real_ubr']):>22}")
        else:
            print(f"{it['item']:>3}{'否':>6}{'无':>6}{'-':>9}{str(it['real_num_d']):>20}")
    print(f"\n答案分布（仅 AI 题）{dict(Counter(it['answer'] for it in key['items'] if it['has_ai']))}")
    print(f"构造期被拒次数 {fails}")
    print(f"-> {OUT_MD}\n-> {OUT_KEY}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
