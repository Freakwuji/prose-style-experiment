# -*- coding: utf-8 -*-
"""辅助侧 · 独立缺陷检测（不引用主会话 probe_defects.py 的任何代码）。

六项量（附带每千汉字率，便于跨长度比较）：
  A  助词省略     存续态动词（挂/贴/摆/摊/罩/蒙/垂/悬/隔/钉/铺/…）后紧跟「数量+量词+名」却没有「着」
  Bs 无主语整句   ≤15 汉字的整句，句首无人称代词/人名，且以动作动词起句或以完成体（了/满/完/掉）收尾
  Bc 无主语小句   整句偏长时，把逗号/顿号切开后的 ≤10 字小句，同一条件命中（抓「一项一项填满」这类）
  C  比喻物       「像/好像/如同/仿佛/宛如」后取喻体，列清单供人工判读（机器只做候选抽取，不做语感判定）
  Ds 顶针·句级    同段相邻句：前句末 2 字 == 后句首 2 字
  Dc 顶针·小句级  同句内相邻小句：前小句末 2 字 == 后小句首 2 字（R101 的「油温…油温」「折线…折线」多属此类）

用法：python -X utf8 code\aux_defects.py   → 打印对照表 + 写 results/aux_defects.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[^。！？!?]*[。！？!?]?")

VERBS_A = "挂贴摆摊罩蒙垂悬搁钉铺拴系绑围架摞隔压装卸立插塞垫支搭盖扣套封围圈镶夹"
QUANT = "张条块幅片根道层扇排个只把手面"
VERBS_B = set("查填走记抄拧摇滴取开放关拉推抹敲数量算画写看听站坐蹲起停换接拆修洗擦搬抬拎扛递提单按翻")
SUBJ = re.compile(r"(她|他|我|你|您|它|咱|小[\u4e00-\u9fff]|[\u4e00-\u9fff]{2}师傅|老师傅)")

LEX = {
    "器械": "绳铁铜钢管阀机箱表线缆钉轴片螺丝链钩钳桶板皮布纸玻璃刃柄轮杆尺针锤斧锯",
    "自然": "山水云风雨雪火光海星天月河泥土石树花草地雾浪峰谷",
    "身体": "手脸眼骨血皮喉嗓嘴头肩背腰腿脚指掌牙舌",
}


def hz(t: str) -> str:
    return "".join(CJK.findall(t))


def sents_of(par: str) -> list[str]:
    return [m.group(0) for m in SENT.finditer(par) if hz(m.group(0))]


def no_subject(h: str) -> bool:
    if not (1 <= len(h) <= 15) or SUBJ.search(h[:10]):
        return False
    return h[0] in VERBS_B or h.endswith(("了", "满", "完", "掉"))


def overlap(a: str, b: str, lo: int = 2) -> int:
    """顶针口径：前小句的后缀与后小句的前缀最长公共长度（≥lo 才算顶针）。
    固定 2 字的旧口径会漏掉「平衡度，平衡度」这种 3 字衔接。"""
    m = min(len(a), len(b))
    for k in range(m, lo - 1, -1):
        if a[-k:] == b[:k]:
            return k
    return 0


def detect(text: str) -> dict:
    total = len(hz(text))
    hit = {"A": [], "Bs": [], "Bc": [], "C": [], "Ds": [], "Dc": []}

    for i, ch in enumerate(text):
        if ch not in VERBS_A:
            continue
        after = text[i + 1:i + 4]
        if "着" in after:
            continue
        if re.match(r"^[一两三四几半]?[" + QUANT + r"]", after):
            hit["A"].append(text[max(0, i - 8):i + 12].replace("\n", ""))

    for par in [p for p in re.split(r"\n\s*\n", text) if hz(p)]:
        for s in sents_of(par):
            h = hz(s)
            if no_subject(h) and s.strip()[:1] not in "“「‘":
                hit["Bs"].append(h)
            elif len(h) > 8:
                for cl in re.split(r"[，、；]", s):
                    hc = hz(cl)
                    if len(hc) > 1 and no_subject(hc) and cl.strip()[:1] not in "“「‘":
                        hit["Bc"].append(hc)
            # 句级顶针
            ss = [hz(x) for x in sents_of(par)]
        for a, b in zip(ss, ss[1:]):
            k = overlap(a, b)
            if k:
                hit["Ds"].append(f"{a[-(k + 4):]} ‖{k}字‖ {b[:k + 4]}")
        # 小句级顶针
        for s in sents_of(par):
            cls = [hz(c) for c in re.split(r"[，、；]", s)]
            for a, b in zip(cls, cls[1:]):
                k = overlap(a, b)
                if k:
                    hit["Dc"].append(f"{a[-(k + 4):]} ‖{k}字‖ {b[:k + 4]}")

    for m in re.finditer(r"(?:好像|如同|仿佛|宛如|像)", text):
        seg = re.split(r"[，。！？；、“”「」（）\n]", text[m.end():m.end() + 18])[0]
        if not seg or len(hz(seg)) < 2:
            continue
        score = {k: sum(seg.count(c) for c in v) for k, v in LEX.items()}
        cls = max(score, key=lambda k: score[k]) if max(score.values()) else "其他"
        hit["C"].append({"喻体": seg.strip(), "类": cls})

    keys = ("A", "Bs", "Bc", "C", "Ds", "Dc")
    return {"hanzi": total, "n": {k: len(hit[k]) for k in keys},
            "rate": {k: len(hit[k]) * 1000.0 / max(total, 1) for k in keys}, "hit": hit}


def corpus_windows(n: int = 60, win: int = 800) -> list[str]:
    p = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    t = re.sub(r"\s+", "", p.read_text(encoding="utf-8", errors="replace"))
    idx = list(CJK.finditer(t))
    step = max(1, (len(idx) - win) // n)
    return [t[idx[i * step].start(): idx[i * step + win - 1].end()] for i in range(n)]


def main() -> None:
    files = {
        "R101-s1": ROOT / "results/samples_r97/s1n12.md",
        "R101-s2": ROOT / "results/samples_r97/s2n12.md",
        "真人-s1": ROOT / "evals/blind/r6/src/s1.txt",
        "真人-s2": ROOT / "evals/blind/r6/src/s2.txt",
        "真人-s3": ROOT / "evals/blind/r6/src/s3.txt",
        "真人-s4": ROOT / "evals/blind/r6/src/s4.txt",
    }
    keys = ("A", "Bs", "Bc", "C", "Ds", "Dc")
    res = {k: detect(p.read_text(encoding="utf-8", errors="replace")) for k, p in files.items()}
    base = [detect(w) for w in corpus_windows()]
    bmean = {k: sum(b["rate"][k] for b in base) / len(base) for k in keys}

    print(f"{'文本':11s} {'字数':>5s} " + " ".join(f"{k:>4s}" for k in keys))
    for k, v in res.items():
        print(f"{k:11s} {v['hanzi']:5d} " + " ".join(f"{v['n'][x]:4d}" for x in keys))
    print(f"{'刘基线/千字':11s} {'800':>5s} " + " ".join(f"{bmean[x]:4.2f}" for x in keys) + "  (n=60 窗口)")

    for k, v in res.items():
        print(f"\n[{k}] " + " ".join(f"{x}={v['rate'][x]:.2f}" for x in keys))
        print("  A：" + "；".join(v["hit"]["A"][:6]))
        print("  Bs：" + "／".join(v["hit"]["Bs"][:6]) + "  Bc：" + "／".join(v["hit"]["Bc"][:8]))
        print("  C：" + "；".join(f"{c['喻体']}[{c['类']}]" for c in v["hit"]["C"][:9]))
        print("  Ds：" + "；".join(v["hit"]["Ds"][:5]) + "  Dc：" + "；".join(v["hit"]["Dc"][:6]))

    pct = {k: {x: sum(1 for b in base if b["rate"][x] <= v["rate"][x]) / len(base) for x in keys}
           for k, v in res.items()}
    print("\n在 60 个刘慈欣窗口中的分位：")
    for k in ("R101-s1", "R101-s2", "真人-s1", "真人-s2", "真人-s3", "真人-s4"):
        print(f"  {k}: " + " ".join(f"{x}={pct[k][x]:.0%}" for x in keys))

    out = {"files": res, "baseline_mean_rate": bmean, "baseline_n": len(base), "pct": pct}
    (ROOT / "results" / "aux_defects.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_defects.json")


if __name__ == "__main__":
    main()
