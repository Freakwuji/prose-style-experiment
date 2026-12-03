# -*- coding: utf-8 -*-
"""辅助侧：可核验细节密度（零成本客观量）。

动机：判者对「R101 vs N4」与人评一致（R101 胜），却在「真人刘 vs R101」上反着来。
两件事的共同点可能不是「文风」而是**可核验的具体细节密度**——R101 满篇是操作票、
五秒间隔、流量计红线、七十五度，这类文本对一个 LLM 判者极像「有生活经验的真实记录」，
而刘慈欣选段常是抽象/抒情。本轮先量出这个差异，再决定是否值得用判者验证。

四组指标（每千汉字）：
  num     阿拉伯数字与中文数字
  unit    计量单位（度/毫米/毫升/公斤/秒/分/米/吨/伏/安/赫兹…）
  instr   器械部件名词（阀门/流量计/开关/泵/仪表/导线/管子/螺丝…）
  proc    操作动词（拧/拧紧/复诵/记录/填写/检查/操作/合闸/断开…）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u4e00-\u9fff]")
NUM = re.compile(r"[0-9]+|[一二三四五六七八九十百千万零两]{1,3}(?=[度秒分毫厘公斤吨米伏安])")
UNIT = re.compile(r"(?:度|秒|分钟|小时|毫米|厘米|米|公里|毫升|升|公斤|克|吨|伏|安|千瓦|赫兹|毫安|毫米汞柱|帕|兆帕|分贝|格)")
INSTR = re.compile(r"阀门|阀|流量计|开关|断路器|隔离开关|刀闸|泵|仪表|表计|导线|母线|管子|管道|螺丝|螺母|螺栓|"
                   r"变压器|电表|水表|接头|法兰|垫片|滤网|投氯机|比色计|试剂|瓶阀|加氯机|接线|端子|继电器|保险")
PROC = re.compile(r"拧|拧紧|复诵|记录|填写|检查|核对|操作|合闸|断开|投运|停运|摇匀|比色|取样|取样点|"
                  r"抄表|巡检|交接班|验收|倒闸|签字|盖章|登记|复核|测量|读数")

GROUPS = {
    "真人刘·r6 源": [ROOT / "evals/blind/r6/src" / f"s{i}.txt" for i in (1, 2, 3, 4)],
    "R101": [ROOT / "results/samples_r97" / f"s{i}n12.md" for i in (1, 2)],
    "N4": [ROOT / "results/eval_texts_h6" / f"n4_s{i}.md" for i in (1, 2)],
    "刘慈欣已发表(60窗口)": [],
}


def rate(t: str) -> dict:
    h = len(CJK.findall(t)) or 1
    return {k: 1000 * len(p.findall(t)) / h
            for k, p in (("num", NUM), ("unit", UNIT), ("instr", INSTR), ("proc", PROC))}


def corpus_windows(n: int = 60, win: int = 800) -> list[str]:
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    t = CJK.findall(src.read_text(encoding="utf-8", errors="replace"))
    # 只用汉字序列会丢标点，重建会失真；改为按段落切
    paras = [p for p in src.read_text(encoding="utf-8", errors="replace").split("\n") if len(CJK.findall(p)) >= win]
    out = []
    for p in paras:
        for i in range(0, len(p) - win, win):
            out.append(p[i:i + win])
            if len(out) >= n:
                return out
    return out


def main() -> None:
    res = {}
    for name, files in GROUPS.items():
        if name.startswith("刘慈欣已发表"):
            ws = corpus_windows(60)
            rs = [rate(w) for w in ws]
        else:
            rs = [rate(p.read_text(encoding="utf-8")) for p in files if p.exists()]
        if not rs:
            continue
        agg = {k: sum(r[k] for r in rs) / len(rs) for k in rs[0]}
        res[name] = agg
        print(f"{name:22s} n={len(rs):2d}  num={agg['num']:6.2f}  unit={agg['unit']:6.2f}  "
              f"instr={agg['instr']:6.2f}  proc={agg['proc']:6.2f}  "
              f"合计={sum(agg.values()):6.2f}")

    print("\n相对刘慈欣已发表基线的倍数（>1 表示更「具体可核验」）：")
    base = res.get("刘慈欣已发表(60窗口)")
    if base:
        for name, agg in res.items():
            if name.startswith("刘慈欣"):
                continue
            print(f"  {name:22s} " + "  ".join(f"{k}={agg[k] / base[k] if base[k] else float('inf'):.1f}×"
                                               for k in base))
    (ROOT / "results" / "aux_detail_density.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_detail_density.json")


if __name__ == "__main__":
    main()
