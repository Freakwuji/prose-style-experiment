# -*- coding: utf-8 -*-
"""四类人评缺陷的逐篇检测器：顶针 / 助词省略 / 无主语 / 比喻物，附带人类带 P10–P90。

为什么要独立实现：`docs/判者复核-R101缺陷-2026-12-03.md` 已有辅助侧的
`code/aux_defects.py`。同一件事写两遍、再逐例对拍，才能知道「检出」是现象还是口径。
本文件**不 import aux_defects**，四项量各自取不同口径，差异写进输出：

  anad_per1k   顶针：直接复用项目既有量 `repetition_probe.anadiplosis`（每千字），
               这也是 `audit_peers.py` 表里「顶针 0.42/6.46」那一行的来源。
  wide_rate    宽顶针：`batch.wide_anad(span=4)` 的每边界命中率。
  e_per1k      助词省略：置放类动词 + 数量量词，且动词后 3 字内无「着/了/过」。
               辅助侧用 15 词白名单；这里用「动词 × 量词」正则，白名单更宽。
  s_ratio      无主小句：给的是**占比**（无主小句/总小句），不是每千字计数。
  m_per1k      比喻物：「像/仿佛/如同…」后取喻体并判域，只抽候选、不判语感。

人类带 = 刘慈欣语料均匀切 60 个 800 字窗口，取各量的 P10/P50/P90。

用法：
    python -X utf8 code/probe_defects.py            # 打印表 + 写 results/probe_defects.json
    python -X utf8 code/probe_defects.py --no-band  # 跳过基线（调参时省时间）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from batch import wide_anad                                    # noqa: E402
from metrics import n_chars                                    # noqa: E402
from repetition_probe import anadiplosis                        # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")

# --- 助词省略：置放/存续类动词 + 数量量词，且后面没有体标记 ---
# 只收「让东西留在某处」这一类动词：挂贴隔罩盖包装塞嵌钉铺拴绑围架摞压垫插
E_VERBS = "挂贴隔罩盖包装塞嵌钉铺拴绑围架摞压垫插摆摊蒙悬搁"
E_QUANT = "一两三四五六七八九十几数半满整"
E_MEAS = "张条块幅片根道层扇排个只把手面圈节段截粒颗座间套对双"
E_RE = re.compile(
    "(?<![着了过去])[%s](?P<q>[%s])?(?P<m>[%s])(?P<n>[\\u4e00-\\u9fff]{1,4})"
    % (E_VERBS, E_QUANT, E_MEAS)
)
# 紧跟这些字时视为构词（隔离/盖住/包装…），不算省略
E_BLOCK = set("包隔断离盖住装备配押签")

# --- 无主语小句：首字是动词或处置介词，且句首 2 字里没有施事 ---
S_SUBJ = re.compile(
    r"^(我|你|他|她|它|您|咱|我们|你们|他们|她们|它们|大家|两人|二人|"
    r"小[\u4e00-\u9fff]|老[\u4e00-\u9fff]|这|那|其|此)"
)
S_VERB_START = set(
    "查填走记抄拧摇滴取开放关拉推抹敲数量算画写看听站坐蹲起停换接拆修洗擦搬抬"
    "拎扛递提单按翻抱抓握捏摸踩跨退进到来去送拿放摆挂隔罩盖包装塞嵌钉铺拴绑围"
    "架摞压垫插跳跑扔丢甩碰撞敲打磨削切剁搅拌撒洒浇灌"
)
S_PREP_START = set("把将被给从在对向用拿")

# --- 比喻物：只抽候选，按喻体域分类 ---
M_RE = re.compile(r"(?:好像|如同|仿佛|宛如|恍如|像|似)")
M_DOMAIN = {
    "器械": "机阀管线缆齿轮轴螺丝弹簧铁钢铜铝焊钳锤锯刃刀表盘针玻璃塑料绳索链泵缸电极芯",
    "自然": "山河海云雨雪风火光星月天土沙泥石树叶花草浪潮雾冰日阳",
    "身体": "手脸眼骨血喉嘴头肩背腰腿脚指掌牙舌皮肉心肺",
    "日常": "纸布衣桌椅床门窗碗杯瓶盒箱袋梯钟书笔灯",
    "抽象": "数模型逻辑计算概率函数结构秩序规则系统程序信息时间命运",
}


def hanzis(t: str) -> str:
    return "".join(CJK.findall(t))


def split_clauses(text: str) -> list[str]:
    """按句末标点与小逗号/分号切小句（顿号不切：并列成分不是独立小句）。"""
    out = []
    for seg in re.split(r"[。！？；，]", text):
        h = hanzis(seg)
        if h:
            out.append(h)
    return out


def e_hits(text: str) -> list[str]:
    """助词省略命中，返回「动词+数量+量词+后接字」核心串。"""
    hits = []
    for m in E_RE.finditer(text):
        verb = m.group(0)[0]
        nxt = text[m.end():m.end() + 1]
        # 构词排除：动词后紧跟量词却其实是合成词（隔离/包装/盖住…）
        if nxt in E_BLOCK:
            continue
        hits.append(m.group(0))
    return hits


def s_ratio(text: str) -> tuple[float, int, int, list[str]]:
    """无主小句占比：(占比, 命中数, 总小句数, 命中样本)。"""
    cls = split_clauses(text)
    hits = []
    for c in cls:
        if not (2 <= len(c) <= 14):
            continue
        if S_SUBJ.match(c):
            continue
        if c[0] in S_VERB_START or c[0] in S_PREP_START:
            hits.append(c)
    return (len(hits) / len(cls) if cls else 0.0, len(hits), len(cls), hits)


def m_list(text: str) -> list[dict]:
    """比喻物候选：取「像…」后到下一个标点、且 ≤12 汉字的片段。"""
    out = []
    for m in M_RE.finditer(text):
        seg = re.split(r"[，。！？；、：\n“”「」（）]", text[m.end():])[0]
        seg = seg.strip()
        if not (2 <= len(hanzis(seg)) <= 12):
            continue
        score = {k: sum(1 for ch in seg if ch in v) for k, v in M_DOMAIN.items()}
        best = max(score, key=lambda k: score[k])
        out.append({"喻体": seg, "域": best if score[best] else "其他"})
    return out


def rate_of_text(text: str) -> float:
    """单篇顶针率（每千汉字）。供 gate_calibration 的「未入闸」提示行复用。"""
    n = max(len(hanzis(text)), 1)
    return anadiplosis(text) * 1000.0 / n


def measure(text: str) -> dict:
    """一篇文本的六项读数。"""
    t = hanzis(text)
    n = max(len(t), 1)
    eh = e_hits(text)
    ratio, s_n, s_tot, s_sample = s_ratio(text)
    ml = m_list(text)
    return {
        "hanzi": len(t),
        "anad_per1k": rate_of_text(text),
        "wide_rate": wide_anad(text)[0],
        "e_per1k": len(eh) * 1000.0 / n,
        "e_hits": eh,
        "s_ratio": ratio,
        "s_n": s_n,
        "s_total": s_tot,
        "s_hits": s_sample[:12],
        "m_per1k": len(ml) * 1000.0 / n,
        "m_list": ml,
    }


KEYS = ["anad_per1k", "wide_rate", "e_per1k", "s_ratio", "m_per1k"]


def liu_windows(n: int = 60, win: int = 800) -> list[str]:
    """刘慈欣语料均匀取 n 个 win 汉字窗口（与 audit_peers 的基线段同源）。"""
    p = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    t = re.sub(r"\s+", "", p.read_text(encoding="utf-8", errors="replace"))
    idx = list(CJK.finditer(t))
    step = max(1, (len(idx) - win) // n)
    return [t[idx[i * step].start(): idx[i * step + win - 1].end()] for i in range(n)]


def pct_rank(band: list[float], v: float) -> float:
    return sum(1 for b in band if b <= v) / len(band)


def quantile(xs: list[float], q: float) -> float:
    ys = sorted(xs)
    if not ys:
        return float("nan")
    pos = (len(ys) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ys) - 1)
    return ys[lo] + (ys[hi] - ys[lo]) * (pos - lo)


FILES = {
    "R101-s1": "results/samples_r97/s1n12.md",
    "R101-s2": "results/samples_r97/s2n12.md",
    "N4-s1": "results/samples_r25/s1n4.md",
    "N4-s2": "results/samples_r25/s2n4.md",
    "真人-s1": "evals/blind/r6/src/s1.txt",
    "真人-s2": "evals/blind/r6/src/s2.txt",
    "真人-s3": "evals/blind/r6/src/s3.txt",
    "真人-s4": "evals/blind/r6/src/s4.txt",
}


def compare_aux(res: dict) -> None:
    """与辅助侧 `results/aux_defects.json` 逐例对拍（集合交集/并集，不比绝对值）。

    只在能对齐的三项上比：助词省略（A vs E）、无主小句（Bc vs s_hits）、顶针条数。
    助词省略把辅助侧的上下文片段重新过一遍本文件的 E_RE，两边的「核心串」才可比。
    """
    p = ROOT / "results" / "aux_defects.json"
    if not p.exists():
        print("\n（未找到 results/aux_defects.json，跳过对拍）")
        return
    aux = json.loads(p.read_text(encoding="utf-8"))["files"]
    print("\n与辅助侧对拍（集合级：交集/并集）：")
    print("%-9s %-18s %s" % ("文本", "项", "aux / mine / 交集 / 并集"))
    for name, a in aux.items():
        mine = res.get(name)
        if not mine:
            continue
        # 助词省略：把 aux 的片段重新抽核心
        aux_cores = []
        for snip in a["hit"]["A"]:
            aux_cores.extend(e_hits(snip))
        mine_cores = mine["e_hits"]
        inter = len(set(aux_cores) & set(mine_cores))
        union = len(set(aux_cores) | set(mine_cores))
        print("%-9s %-18s %d / %d / %d / %d" % (
            name, "助词省略", len(aux_cores), len(mine_cores), inter, union))
        # 无主小句
        ab = set(a["hit"]["Bc"])
        mb = set(mine["s_hits"])
        print("%-9s %-18s %d / %d / %d / %d" % (
            name, "无主小句(前12)", len(ab), len(mb), len(ab & mb), len(ab | mb)))
        print("%-9s %-18s aux Dc=%d Ds=%d ｜ mine 顶针/千=%.2f（口径不同，不比条数）" % (
            name, "顶针", len(a["hit"]["Dc"]), len(a["hit"]["Ds"]), mine["anad_per1k"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-band", action="store_true", help="跳过刘慈欣基线（调参用）")
    ap.add_argument("--compare-aux", action="store_true", help="与辅助侧 aux_defects.json 对拍")
    ap.add_argument("--add", action="append", default=[],
                    metavar="标签=相对路径", help="追加待测文本，可重复")
    ap.add_argument("--json", default="results/probe_defects.json")
    a = ap.parse_args()

    files = dict(FILES)
    for spec in a.add:
        if "=" not in spec:
            raise SystemExit("!! --add 需要 标签=路径 形式：%s" % spec)
        label, rel = spec.split("=", 1)
        files[label] = rel

    res = {}
    for k, rel in files.items():
        p = ROOT / rel
        if not p.exists():
            print("!! 缺文件 %s" % rel)
            continue
        res[k] = measure(p.read_text(encoding="utf-8", errors="replace"))

    band = {}
    if not a.no_band:
        windows = liu_windows()
        base = [measure(w) for w in windows]
        for key in KEYS:
            vals = [b[key] for b in base]
            band[key] = {
                "p10": quantile(vals, 0.10),
                "p50": quantile(vals, 0.50),
                "p90": quantile(vals, 0.90),
            }

    print("%-9s %5s %9s %8s %8s %7s %6s" % ("文本", "字数", "顶针/千", "宽顶针", "助词省/千", "无主占比", "比喻/千"))
    for k, v in res.items():
        print("%-9s %5d %9.2f %8.3f %8.2f %7.1f%% %6.2f" % (
            k, v["hanzi"], v["anad_per1k"], v["wide_rate"], v["e_per1k"],
            v["s_ratio"] * 100, v["m_per1k"]))
    if band:
        print("%-9s %5s %9.2f %8.3f %8.2f %7.1f%% %6.2f  (P50)" % (
            "刘基线", 800, band["anad_per1k"]["p50"], band["wide_rate"]["p50"],
            band["e_per1k"]["p50"], band["s_ratio"]["p50"] * 100, band["m_per1k"]["p50"]))
        print("  带（P10–P90）：" + "  ".join(
            "%s=%.2f–%.2f" % (k, band[k]["p10"], band[k]["p90"]) for k in KEYS))

    if band:
        print("\n在各量上的分位（对照 60 个刘慈欣 800 字窗口）：")
        print("%-9s %8s %8s %8s %8s %8s" % ("文本", "顶针", "宽顶针", "助词省", "无主", "比喻"))
        for k, v in res.items():
            cells = []
            for key in KEYS:
                vals = [b[key] for b in base]
                cells.append("%.0f%%" % (pct_rank(vals, v[key]) * 100))
            print("%-9s " % k + " ".join("%7s" % c for c in cells))

    print("\n命中明细（前 8 条）：")
    for k, v in res.items():
        print("  [%s] 助词省略：%s" % (k, "／".join(v["e_hits"][:8]) or "—"))
        print("        无主样本：%s" % ("／".join(v["s_hits"][:8]) or "—"))
        print("        比喻：%s" % ("；".join("%s[%s]" % (m["喻体"], m["域"]) for m in v["m_list"][:8]) or "—"))

    out = {"files": {k: v for k, v in res.items()},
           "band": band, "band_source": "刘慈欣 60 × 800 字窗口", "keys": KEYS}
    dst = ROOT / a.json
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)

    if a.compare_aux:
        compare_aux(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
