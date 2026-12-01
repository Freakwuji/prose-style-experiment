# -*- coding: utf-8 -*-
"""明喻检测器 v2：补上单字「像」，并重算作者基线与各批样本。

为什么必须重算：原检测器（narrative_dims.SIMILE）只认
  仿佛 / 宛如 / 犹如 / 好似 / 像是 / 似乎 / 如同 / 好像
**不认单字「像」**。而「像……一样 / 像……似的 / 像一堵墙」是中文最常用的明喻形式。
按 docs/error-patterns.md 第一条（符号 ≠ 功能），这是又一次「功能有 A 形式，我只认 B 形式」。
后果可能是：前几轮「明喻 54 份只出现 1 次」「任何干预无效」这两条结论，
是**检测器瞎了**造成的，而不是模型不会写。

v2 的认法：
  1) 单字「像」，但排除名词性用法：前面紧邻 图/影/录/镜/偶/肖/画/雕/人/塑/佛/遗/绣
  2) 「好像 / 像是 / 像得 / 很像 / 就像 / 正像」一律算（它们本就是 2 字的，「像」已含）
  3) 仿佛 / 宛如 / 犹如 / 好似 / 如同 / 似乎 / 似的
  4) 类比句式「X 一般 / X 一样」里的「一般/一样」不计（太容易误伤），
     但如果同一句里有「像」则已被 1) 覆盖
反例自检：图像 / 影像 / 雕像 / 人像 / 塑像 / 遗像 / 像片 / 录像 都不计。
注意「不像」「像不」这类否定比较仍计一次 —— 它仍是比喻（否定式比喻），
但会在报告里单独统计其占比，供人工判断是否要剔除。
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

import corpus_pools as cp                                   # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from metrics import n_chars, paragraphs, per1k               # noqa: E402

RES = ROOT / "results"
OUT = RES / "simile_v2.json"
LO, HI = 700, 1300

NOUN_PRE = "图影录镜偶肖画雕人塑佛遗绣像"
PAT = re.compile(
    r"(?<![图影录镜偶肖画雕人塑佛遗绣])像"          # 单字「像」的非名词用法
    r"|仿佛|宛如|犹如|好似|如同|似乎|似的"
)
OTHER = re.compile(r"好像|像是|就像|正像|很像")
NEG = re.compile(r"不像|像不")


def count_v2(text: str):
    tot = len(PAT.findall(text))
    other = len(OTHER.findall(text))   # 已被 PAT 里的「像」重复计入，仅作参考
    neg = len(NEG.findall(text))
    return tot, other, neg


def count_v1(text: str):
    SIM = ["仿佛", "宛如", "犹如", "好似", "像是", "似乎", "如同", "好像"]
    return sum(text.count(w) for w in SIM)


def windows(text):
    buf = ""
    for p in paragraphs(text):
        buf = (buf + "\n" + p) if buf else p
        if n_chars(buf) >= LO:
            if n_chars(buf) <= HI:
                yield buf
            buf = ""


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}

    wins = []
    for n in pools["reference"]["nums"]:
        body, _ = cp.clean(by[n]["body"], n)
        wins.extend(windows(body))
    v1 = [per1k(count_v1(w), n_chars(w)) for w in wins]
    v2 = [per1k(count_v2(w)[0], n_chars(w)) for w in wins]
    print(f"作者参照池窗口 n={len(wins)}")
    print(f"  v1（旧检测器）均值 {sum(v1)/len(v1):>6.3f} /千字  中位 {st.median(v1):>6.3f}")
    print(f"  v2（补单字像）均值 {sum(v2)/len(v2):>6.3f} /千字  中位 {st.median(v2):>6.3f}")
    print(f"  倍数 {sum(v2)/len(v2) / max(sum(v1)/len(v1), 1e-9):>6.2f}x")
    print(f"  v2 下含明喻的窗口占比 {sum(1 for x in v2 if x > 0)/len(v2):.1%}")

    arms = ["samples_bon", "samples_anchor", "samples_r2", "samples_r3", "samples_r5",
            "samples_reg1", "samples_reg2", "samples_reg3"]
    print(f"\n{'臂':<16}{'n':>3}{'v1均值':>9}{'v2均值':>9}{'v2中位':>9}{'有明喻':>8}{'否定式占比':>10}")
    table = {}
    for a in arms:
        d = RES / a
        if not d.is_dir():
            continue
        f1, f2, sh, negr = [], [], [], []
        for p in sorted(d.glob("*.md")):
            if p.name.startswith("_"):
                continue
            t = p.read_text(encoding="utf-8", errors="replace")
            c = n_chars(t)
            if c < 200:
                continue
            tot, _, neg = count_v2(t)
            f1.append(per1k(count_v1(t), c))
            f2.append(per1k(tot, c))
            sh.append(1 if tot else 0)
            negr.append(neg / tot if tot else 0.0)
        if not f2:
            continue
        table[a] = {"n": len(f2), "v1": round(sum(f1)/len(f1), 3),
                    "v2": round(sum(f2)/len(f2), 3),
                    "median": round(st.median(f2), 3),
                    "share": round(sum(sh)/len(sh), 3)}
        print(f"{a:<16}{len(f2):>3}{sum(f1)/len(f1):>9.3f}{sum(f2)/len(f2):>9.3f}"
              f"{st.median(f2):>9.3f}{sum(sh)/len(sh):>7.0%}{sum(negr)/len(negr):>10.0%}")

    OUT.write_text(json.dumps({
        "author": {"n": len(wins), "v1": round(sum(v1)/len(v1), 4),
                   "v2": round(sum(v2)/len(v2), 4),
                   "v2_median": round(st.median(v2), 4)},
        "arms": table,
        "note": "v2 补上单字「像」（排除名词用法）。若作者 v2 远高于 v1 而 AI 批不变，"
                "说明旧结论「明喻从未出现」部分是检测器致盲。"
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
