# -*- coding: utf-8 -*-
"""r7 盲测包评分器：把自由格式的作答变成命中率、误报率与「判据归因」。

用法（作答存在文件或直接给字符串）：
    python code/score_human_eval.py "1B 2无 3D 4A 5C 6D 7无 8无 9A 10B"
    python code/score_human_eval.py --file docs/human_eval_r7_answer.txt

为什么要有「判据归因」：
r6 的教训是——判官说出的理由（OCR 错字）与真正让他判对的东西（数字密度）不是一回事。
所以这里不问你理由，直接算：你的选择与各根轴「最高值那一段」的重合率。
若你的选择与 num_d 最高那一项重合 8/8，说明这一包仍在考数字，命中率再高也不能算文风识别。
重合率接近 25%（随机水平）才说明你是凭整体感觉判的。

三条已知口径（与 make_human_eval_v2.py 一致）：
  num_d   数字+单位密度
  sim_d   明喻密度（v3 正向过滤，含单字「像」）
  der     的/千字
另有两根未配平的次要轴：句长、引号数，一并算出来供参考。
"""
import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars, metrics                      # noqa: E402
from narrative_dims import narr_dims                       # noqa: E402

RES = ROOT / "results"
DOCS = ROOT / "docs"
KEY = RES / "human_eval_r7_key.json"
MD = DOCS / "human_eval_r7.md"
LABELS = "ABCD"

_S_STRONG = r"仿佛|宛如|犹如|好似|如同|似乎|似的"
_S_FOLLOW = "一是在你他她它那这个被有大看得样往朝从向们把给到"
_S_PRE = "好就得很正更也都又得像"
_SIM = re.compile(rf"{_S_STRONG}|(?<=[{_S_PRE}])像|像(?=[{_S_FOLLOW}])")


def parse_answer(raw: str) -> dict:
    """从任意格式里抽 {题号: 字母或'无'}。"""
    t = raw.replace("，", " ").replace("、", " ").replace(",", " ")
    out = {}
    for m in re.finditer(r"(\d{1,2})\s*[:：\.\)]?\s*([A-Da-d]|无|無|none|N)", t):
        k, v = int(m.group(1)), m.group(2)
        if 1 <= k <= 10 and k not in out:
            out[k] = "无" if v in "无無" or v.lower() == "none" else v.upper()
    if len(out) < 10:
        # 退化写法：只给连写的字母与「无」，按顺序对应第 1–10 题，如 CABDAD无无CB
        seq = [m.group(0) for m in re.finditer(r"[A-Da-d]|无|無", t)]
        if len(seq) == 10:
            out = {i + 1: ("无" if v in "无無" else v.upper())
                   for i, v in enumerate(seq)}
    return out


def segment_features():
    """重新解析盲测包正文，算每段的各根轴。"""
    md = MD.read_text(encoding="utf-8")
    blocks = re.split(r"^## 第 \d+ 题$", md, flags=re.M)[1:]
    feats = {}
    for i, blk in enumerate(blocks, start=1):
        parts = re.split(r"^\*\*([A-D])\*\*　", blk, flags=re.M)[1:]
        for lab, txt in zip(parts[0::2], parts[1::2]):
            t = txt.strip().rstrip("-").strip()
            d = narr_dims(t)
            d.update(metrics(t))
            c = n_chars(t) or 1
            feats[(i, lab)] = {
                "num_d": d["num_unit_per1k"],
                "sim_d": len(_SIM.findall(t)) / c * 1000,
                "der": d["de_per1k"],
                "sent": d.get("mean_sent_len", 0.0),
                "quotes": t.count("“"),
                "len": c,
            }
    return feats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("answer", nargs="?")
    ap.add_argument("--file")
    a = ap.parse_args()
    raw = a.answer or ""
    if a.file:
        raw = Path(a.file).read_text(encoding="utf-8", errors="replace")
    if not raw.strip():
        print("没有收到作答。用法：score_human_eval.py \"1B 2无 3D ...\"")
        return 2

    key = json.loads(KEY.read_text(encoding="utf-8"))
    items = {it["item"]: it for it in key["items"]}
    ans = parse_answer(raw)
    missing = [k for k in items if k not in ans]
    if missing:
        print(f"!! 缺题号 {missing}，先把这 {len(missing)} 题补上再评分。")
        return 2

    feats = segment_features()
    ai_items = [k for k, v in items.items() if v["has_ai"]]
    no_items = [k for k, v in items.items() if not v["has_ai"]]

    hit = [k for k in ai_items if ans[k] == items[k]["answer"]]
    fp = [k for k in no_items if ans[k] != "无"]
    n_ai, n_no = len(ai_items), len(no_items)
    hr = len(hit) / n_ai
    fpr = len(fp) / n_no if n_no else 0.0

    print("=" * 62)
    print(f"含 AI 题 {n_ai} 道  命中 {len(hit)} 道  -> 命中率 {hr:.0%}（随机基线 {1/4:.0%}）")
    print(f"无 AI 题 {n_no} 道  误报 {len(fp)} 道  -> 误报率 {fpr:.0%}（完美为 0%）")
    print(f"判别力 = 命中率 − 误报率 = {hr - fpr:+.0%}")
    two = 2 * (1 / 4)  # 二项检验单侧 p 值基线
    from math import comb
    p = sum(comb(n_ai, k) * (1 / 4) ** k * (3 / 4) ** (n_ai - k) for k in range(len(hit), n_ai + 1))
    print(f"二项检验（H0: 命中率=25%）单侧 p = {p:.4f}"
          f"  {'显著' if p < 0.05 else '不显著——与瞎猜不可区分'}")
    print("=" * 62)

    # 判据归因：你的选择与各根轴「最高那一段」的重合
    print("\n判据归因（你选的那一段，是否恰为该轴在同题的最高值）")
    axes = ["num_d", "sim_d", "der", "sent", "quotes"]
    names = {"num_d": "数字密度", "sim_d": "明喻密度", "der": "的/千字",
             "sent": "句长", "quotes": "引号数"}
    for ax in axes:
        agree, valid = 0, 0
        for k in ai_items:
            if ans[k] == "无":
                continue
            vals = {L: feats[(k, L)][ax] for L in LABELS}
            top = max(vals, key=vals.get)
            if len({round(v, 4) for v in vals.values()}) == 1:
                continue          # 四个相同，这一题对该轴无区分力
            valid += 1
            if ans[k] == top:
                agree += 1
        if valid:
            print(f"  {names[ax]:<8}{agree}/{valid} = {agree/valid:.0%}"
                  f"   {'← 疑似按这根轴判的' if agree/valid >= 0.75 else ''}")

    print("\n逐题明细")
    print(f"{'题':>3}{'你选':>5}{'答案':>5}{'结果':>5}"
          f"{'AI数字':>8}{'真品数字':>22}{'AI明喻':>8}{'真品明喻':>20}")
    for k in sorted(items):
        it = items[k]
        your = ans[k]
        if not it["has_ai"]:
            res = "对" if your == "无" else "误报"
            print(f"{k:>3}{your:>5}{'无':>5}{res:>5}{'-':>8}"
                  f"{str(it['real_num_d']):>22}")
        else:
            res = "对" if your == it["answer"] else "错"
            print(f"{k:>3}{your:>5}{it['answer']:>5}{res:>5}"
                  f"{it['ai']['num_d']:>8.2f}{str(it['real_num_d']):>22}"
                  f"{it['ai']['sim_d']:>8.2f}{str(it['real_sim_d']):>20}")

    print("\n已知残余泄漏（作答前就登记过的）：")
    for s in key.get("known_leaks", []):
        print("  · " + s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
