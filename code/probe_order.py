# -*- coding: utf-8 -*-
"""顺序敏感量（C5 语序别扭 / C9 因果断裂）：让「打乱稿更差」变成可验收的命题。

为什么需要它：`plans/103` 证明六轴与 T11 线索对**句子顺序完全不敏感**（Δ 精确为 0）——
它们都是「数局部句法出现次数 ÷ 分母」，把句子洗牌后一个数字都不动。于是
「把稿子打乱它应该变得更差」这句话，用现有仪器**做不出来**，不是因为票不够。
这也解释了一件更严重的事：如果评者骂的「不像人」主要在衔接与语序（C5/C9），
那我们优化的方向与评者看的维度是**错位**的。

三个「越大越差」的量：

  O1 悬空指代：句子以「他/她/它/他们/这/那/此」开头，而**前两句里没有任何人/物指称**
     （没有人称词、没有人物名词）→ 这个指代在文本里找不到落点。
  O3 零重叠邻接：相邻两句之间**一个两字实词都不共享**的相邻对占比 → 句与句之间
     没有词汇上的衔接组织。三个里最宽的一个：不看有没有承接词，只看有没有共享内容。
  S1 句首承接词密度（**反向量**，不是顺序敏感量）：句子以「于是/所以/但是/然后…」开头
     的频率。人写东西靠它组织段落；机器稿几乎不用。它只是登记，不参与验收。

两个 O 都对「句子顺序」敏感（洗牌会把它们抬高），对「句内语序/虚词」不敏感
（那是 A/Bc/C8 的活）。所以它补的是六轴缺的那一维，不是替代它们。

**负对照用哪批稿子，这里改了主意**（记录在案）：原验收（T13 的写法）是拿 **wave1 机器稿**
去打乱，看是否变差。实测相反——机器稿打乱后 O1/O3 反而**变低**（48.8→35.1、925→867）。
原因不是仪器不敏感，而是**机器稿本身已经处在「打乱后」的基线附近**：相邻句零重叠率
高达 92.5%，再打乱当然只会让随机配对凑出几个共享词。
所以负对照改用**人锚**（有衔接可破坏）来验证仪器，机器稿那一路只作为「地板效应」的证据。
这正是负对照该做的事：先在**合格样本**上证明仪器能测出退化，再去看待测样本落在哪。

用法：
    python -X utf8 code/probe_order.py                  # 全量，打印表格
    python -X utf8 code/probe_order.py --json           # 写 results/probe_order.json
    python -X utf8 code/probe_order.py --show 3         # 打印 3 组「原稿/打乱」对照
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import hz          # noqa: E402
from make_controls import machine_side_specs, shuffle_sentences, SEED   # noqa: E402

OUT = ROOT / "results" / "probe_order.json"
SENT_END = "。！？…"

# 指代词：出现在句首时需要上文有人/物可指
ANAPHOR = ("他们", "她们", "它们", "他", "她", "它", "这", "那", "此")
PERSON = set("他她它我你您咱")
PERSON_W = ("男人", "女人", "孩子", "老人", "师傅", "姑娘", "小伙子", "医生", "护士", "工程师",
            "妻子", "丈夫", "母亲", "父亲", "儿子", "女儿", "青年", "中年", "对方", "来人",
            "客人", "人们", "人家", "大伙", "队长", "所长", "主任", "同事", "朋友")
# 承接词：句首出现是「衔接」的标志（S1 正向计数）
CONNECT = ("于是", "所以", "因此", "但是", "可是", "然而", "然后", "接着", "后来", "随即",
           "紧接着", "与此同时", "不过", "而且", "并且", "结果", "果然", "总之")
# 判断「共享内容」时排除的字
FUNC = set("的了着过是在和与把被给对从向就也都很更太挺还又才只不没个一这那有到于而且但所以因为如果虽然"
           "他她它我你您咱其之此上下里中后前时外")


def split_sents(text: str) -> list[str]:
    """按句末标点切句（与 make_controls 同口径）。"""
    out, buf = [], ""
    for ch in text:
        buf += ch
        if ch in SENT_END and len(buf) > 1:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return [s for s in out if hz(s)]


def content(s: str) -> str:
    return "".join(c for c in hz(s) if c not in FUNC)


def bigrams(s: str) -> set[str]:
    c = content(s)
    return {c[i:i + 2] for i in range(len(c) - 1)} if len(c) >= 2 else set()


def starts_with(s: str, words) -> bool:
    return any(s.lstrip("“「‘ \n").startswith(w) for w in words)


def has_person_ref(s: str) -> bool:
    return any(ch in PERSON for ch in s) or any(w in s for w in PERSON_W)


def order_rates(text: str) -> dict:
    """每千句率。O1/O3 越大越差（顺序敏感）；S1 是登记用的正向计数。"""
    ss = split_sents(text)
    n = len(ss)
    if n < 3:
        return {"n_sents": n, "O1": 0.0, "O3": 0.0, "S1": 0.0, "O3long": 0.0, "dlg": 0.0}
    k = 1000.0 / (n - 1)
    o1 = o3 = s1 = o3l = nl = 0
    for i in range(1, n):
        cur, prev1 = ss[i], ss[i - 1]
        prev2 = ss[max(0, i - 2):i]
        if starts_with(cur, ANAPHOR) and len(hz(cur)) >= 5:
            if not any(has_person_ref(x) for x in prev2):
                o1 += 1
        if content(cur) and content(prev1) and not (bigrams(cur) & bigrams(prev1)):
            o3 += 1
            # 稳健性变体：只数「两句都够长」的相邻对，排除碎片/对话句天然不共享词
            if len(hz(cur)) >= 10 and len(hz(prev1)) >= 10:
                o3l += 1
        if len(hz(cur)) >= 10 and len(hz(prev1)) >= 10:
            nl += 1
        if starts_with(cur, CONNECT) and len(hz(cur)) >= 5:
            s1 += 1
    qh = sum(len(hz(q)) for q in re.findall(r"[“「]([^”」]{1,200})[”」]", text))
    tot = max(len(hz(text)), 1)
    return {"n_sents": n, "O1": o1 * k, "O3": o3 * k, "S1": s1 * k,
            "O3long": (o3l * 1000.0 / nl) if nl else 0.0, "dlg": 100.0 * qh / tot}


def composite(r: dict) -> float:
    return r["O1"] + r["O3"]


# ---------------------------------------------------------------- 统计

def sign_test(k: int, n: int) -> float:
    """单侧符号检验：n 组里 k 组「变差」的概率（H0: 各半）。"""
    if n == 0:
        return float("nan")
    from math import comb
    return sum(comb(n, i) for i in range(k, n + 1)) / (2 ** n)


def pct(v: list[float], q: float):
    if not v:
        return None
    s = sorted(v)
    if len(s) == 1:
        return round(s[0], 2)
    x = (len(s) - 1) * q / 100.0
    i = int(x)
    f = x - i
    val = s[i] if i + 1 >= len(s) else s[i] * (1 - f) + s[i + 1] * f
    return round(val, 2)


def auc(pos: list[float], neg: list[float]) -> float:
    """pos 比 neg 高的概率（并列 0.5）。"""
    if not pos or not neg:
        return float("nan")
    allv = sorted([(v, 0) for v in pos] + [(v, 1) for v in neg])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    r1 = sum(r for r, (v, g) in zip(ranks, allv) if g == 0)
    n1, n2 = len(pos), len(neg)
    return (r1 - n1 * (n1 + 1) / 2.0) / (n1 * n2)


def spearman(x: list[float], y: list[float]) -> float:
    def rank(v):
        s = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
                j += 1
            for k in range(i, j + 1):
                r[s[k]] = (i + j) / 2.0 + 1.0
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def load_human() -> list[tuple[str, str]]:
    from build_pool_specs import human_anchors
    return [("人锚%02d" % (i + 1), t) for i, t in enumerate(human_anchors())]


def paired(orig: list[float], shuf: list[float], label: str) -> dict:
    worse = sum(1 for a, b in zip(orig, shuf) if b > a)
    n = len(orig)
    p1 = sign_test(worse, n)
    return {"label": label, "n": n,
            "orig_median": round(st.median(orig), 2), "shuf_median": round(st.median(shuf), 2),
            "d_median": round(st.median(shuf) - st.median(orig), 2),
            "worse_frac": round(worse / n, 3), "sign_p_one_sided": round(p1, 6)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--show", type=int, default=0, help="打印 n 组「原稿/打乱」对照")
    a = ap.parse_args()

    hum = load_human()
    mach = [(x["id"], x["text"]) for x in machine_side_specs()]

    rng = random.Random(SEED)
    hrows, mrows, skipped = [], [], 0
    for _, t in hum:
        sh = shuffle_sentences(t, rng)
        hrows.append({"id": "H", "orig": order_rates(t), "shuf": order_rates(sh), "sh": sh == t})
    for pid, t in mach:
        sh = shuffle_sentences(t, rng)
        if sh == t:
            skipped += 1
            continue
        mrows.append({"id": pid, "orig": order_rates(t), "shuf": order_rates(sh), "sh": sh})

    print("负对照两组：人锚 %d 段（全部打乱）｜wave1 机器侧 %d 段（实际打乱 %d，seed=%d）"
          % (len(hrows), len(mach), len(mrows), SEED))
    print("句数中位：人锚 %d ／ 机器稿 %d"
          % (st.median([r["orig"]["n_sents"] for r in hrows]),
             st.median([r["orig"]["n_sents"] for r in mrows])))

    if a.show:
        print("\n对照（原稿 → 打乱，只列前 2 句）：")
        for r, (_, t) in list(zip(hrows, hum))[:a.show]:
            print("  %s   O %.1f → %.1f" % (r["id"], composite(r["orig"]), composite(r["shuf"])))
            print("    原：%s" % "".join(split_sents(t)[:2])[:56].replace("\n", " "))
            print("    乱：%s" % "".join(split_sents(r["sh"])[:2])[:56].replace("\n", " "))

    summary = {"human": {}, "machine": {}}
    for grp, rows in (("human", hrows), ("machine", mrows)):
        print("\n== %s（n=%d）" % ("人锚：可破坏的衔接" if grp == "human" else "机器稿：已在地板附近",
                                   len(rows)))
        print("  %-6s %9s %9s %9s %9s %10s"
              % ("指标", "原稿中位", "打乱中位", "Δ中位", "变差占比", "符号p单侧"))
        for name in ("O1", "O3", "O3long", "O"):
            f = composite if name == "O" else (lambda r, n=name: r[n])
            o = [f(r["orig"]) for r in rows]
            s = [f(r["shuf"]) for r in rows]
            d = paired(o, s, name)
            summary[grp][name] = d
            print("  %-6s %9.2f %9.2f %+9.2f %8.0f%% %10.2e"
                  % (name, d["orig_median"], d["shuf_median"], d["d_median"],
                     100 * d["worse_frac"], d["sign_p_one_sided"]))
        s1o = [r["orig"]["S1"] for r in rows]
        summary[grp]["S1"] = {"orig_median": round(st.median(s1o), 2)}
        print("  S1 句首承接词密度：中位 %.2f/千句" % st.median(s1o))

    # 三组对照：人锚（原稿）／人锚（打乱）／机器稿（原稿）
    print("\n== 三组落在哪里（O 合计，每千句）")
    H = [composite(r["orig"]) for r in hrows]
    HS = [composite(r["shuf"]) for r in hrows]
    M = [composite(r["orig"]) for r in mrows]
    print("  人锚原稿  中位 %6.1f（p5 %.1f–p95 %.1f）" % (st.median(H), pct(H, 5), pct(H, 95)))
    print("  人锚打乱  中位 %6.1f（p5 %.1f–p95 %.1f）" % (st.median(HS), pct(HS, 5), pct(HS, 95)))
    print("  机器原稿  中位 %6.1f（p5 %.1f–p95 %.1f）" % (st.median(M), pct(M, 5), pct(M, 95)))
    print("  AUC 人锚原稿 vs 人锚打乱 = %.3f（仪器能测出退化吗）"
          % auc(H, HS))
    print("  AUC 人锚原稿 vs 机器原稿 = %.3f（能不能当「像人」的量）" % auc(M, H))

    thr = pct(H, 95)
    fp_h = sum(1 for v in H if v > thr) / len(H)
    hit_hs = sum(1 for v in HS if v > thr) / len(HS)
    fp_m = sum(1 for v in M if v > thr) / len(M)
    print("\n误报校准（阈值 = 人锚原稿 95 分位 = %.1f）：" % thr)
    print("  人锚原稿误报 %4.1f%%（按构造 5%%）｜人锚打乱命中 %4.1f%%｜机器原稿命中 %4.1f%%"
          % (100 * fp_h, 100 * hit_hs, 100 * fp_m))

    # 混杂检查：O3 会不会只是「对话多」或「句子短」的影子
    allr = [(r["orig"], 1) for r in mrows] + [(r["orig"], 0) for r in hrows]
    o3v = [x["O3"] for x, _ in allr]
    dlg = [x["dlg"] for x, _ in allr]
    s1v = [x["S1"] for x, _ in allr]
    lens = [len(hz(t)) / max(len(split_sents(t)), 1) for _, t in hum] + \
           [len(hz(t)) / max(len(split_sents(t)), 1) for _, t in mach]
    print("\n混杂检查（240 篇合池，Spearman）：")
    print("  O3 × 对话占比 %+.3f｜O3 × 句首承接词密度 %+.3f｜O3 × 平均句长 %+.3f"
          % (spearman(o3v, dlg), spearman(o3v, s1v), spearman(o3v, lens)))
    print("  说明：若 O3 与「对话占比」高度相关，它测到的可能是对话体天然不共享词，而非衔接。")

    s1h = [r["orig"]["S1"] for r in hrows]
    s1m = [r["orig"]["S1"] for r in mrows]
    print("\nS1 句首承接词密度（登记项，洗牌不变）：人锚中位 %.1f｜机器中位 %.1f｜"
          "人锚为 0 的占 %d/%d，机器为 0 的占 %d/%d"
          % (st.median(s1h), st.median(s1m),
             sum(1 for v in s1h if v == 0), len(s1h),
             sum(1 for v in s1m if v == 0), len(s1m)))

    dh = summary["human"]["O"]
    ok_order = dh["d_median"] > 0 and dh["sign_p_one_sided"] < 0.05
    ok_fp = fp_h <= 0.05
    print("\n验收：人锚上「打乱更差」Δ中位>0 且符号 p<0.05 → %s；人锚误报≤5%% → %s → 总判定 %s"
          % ("过" if ok_order else "不过", "过" if ok_fp else "不过",
             "通过" if (ok_order and ok_fp) else "未通过"))

    if a.json:
        OUT.write_text(json.dumps(
            {"seed": SEED, "n_human": len(hrows), "n_machine": len(mrows),
             "skipped_machine": skipped, "summary": summary,
             "groups": {"human_orig": {"median": round(st.median(H), 1), "p5": pct(H, 5),
                                       "p95": pct(H, 95)},
                        "human_shuf": {"median": round(st.median(HS), 1), "p5": pct(HS, 5),
                                       "p95": pct(HS, 95)},
                        "machine_orig": {"median": round(st.median(M), 1), "p5": pct(M, 5),
                                         "p95": pct(M, 95)}},
             "auc_human_vs_shuffled": round(auc(H, HS), 3),
             "auc_machine_vs_human": round(auc(M, H), 3),
             "s1": {"human_median": round(st.median(s1h), 1), "machine_median": round(st.median(s1m), 1),
                    "human_zero": "%d/%d" % (sum(1 for v in s1h if v == 0), len(s1h)),
                    "machine_zero": "%d/%d" % (sum(1 for v in s1m if v == 0), len(s1m)),
                    "auc_machine_vs_human": round(auc(s1m, s1h), 3)},
             "confound_spearman": {"O3_vs_dialogue_share": round(spearman(o3v, dlg), 3),
                                   "O3_vs_S1": round(spearman(o3v, s1v), 3),
                                   "O3_vs_mean_sentlen": round(spearman(o3v, lens), 3)},
             "threshold": thr, "fp_human": round(fp_h, 3), "hit_shuffled": round(hit_hs, 3),
             "hit_machine": round(fp_m, 3),
             "verdict": {"order_sensitive_on_human": ok_order, "fp_ok": ok_fp,
                         "pass": bool(ok_order and ok_fp)}},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("→ results/probe_order.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
