# -*- coding: utf-8 -*-
"""缺陷谱诊断轴（A / Bs / Bc / C / Ds / Dc，每千汉字）——**只作诊断，不参与判决**。

为什么需要它：顶针闸门（3.5‰ / 8‰）只盯一种痕迹。实测发现本会话装置的
「无主小句 Bc」中位是 6.7–7.7，而刘慈欣是 2.81（2.4–2.7 倍）——顶针放过的那批文本，
在**句法省略**上仍然很像机器。这条轴能把这种泄漏量化出来、逐份记录。

为什么不当判据（三条实测依据，见 `plans/90` 与 `plans/88` §4）：
1. 阈值 `>10` 会把刘慈欣本人 3.3% 的窗口判成不合格；
2. 压到不误伤真人（`>14`）时，对已知最差装置 R101（Bc=13.35）**完全失效**；
3. 方向与人评不一致：R101 的 Bc 高、人评却不输 N4（`docs/判者复核-R101缺陷` §8.4）。

口径来源：判者线 `code/aux_defects.py`（`detect()` 与全部词表逐字移植，2026-12-03）。
本模块为**自足实现**（不 import 判者线文件，避免仓库外的未跟踪依赖）；
`code/check_defect_axes.py` 会在该文件存在时做逐文本一致性回验。

轴的语义：
  A   助词省略：「挂了张纸」这类省略「着/了」+量词的组合
  Bs  无主整句：整句 ≤15 汉字且前 10 字无主语词、首字为动作动词或以「了/满/完/掉」结尾
  Bc  无主小句：同上，但按小句切（`，、；`）——本项目的诊断主看这条
  C   比喻：好像/如同/仿佛/宛如/像 之后 18 字内的喻体
  Ds  句级顶针：相邻两句后/前缀重叠 ≥2 字
  Dc  小句级顶针：相邻小句后/前缀重叠 ≥2 字（判者线认为最干净的一条）

用法：
    from defect_axes import rates, detect
    rates("……正文……")   # {'A': 1.2, 'Bs': 0.0, 'Bc': 6.7, ...} 每千汉字
"""
from __future__ import annotations

import re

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

AXES = ("A", "Bs", "Bc", "C", "Ds", "Dc")


def hz(t: str) -> str:
    return "".join(CJK.findall(t))


def sents_of(par: str) -> list[str]:
    return [m.group(0) for m in SENT.finditer(par) if hz(m.group(0))]


def no_subject(h: str) -> bool:
    if not (1 <= len(h) <= 15) or SUBJ.search(h[:10]):
        return False
    return h[0] in VERBS_B or h.endswith(("了", "满", "完", "掉"))


def overlap(a: str, b: str, lo: int = 2) -> int:
    """顶针口径：前小句后缀与后小句前缀的最长公共长度（≥lo 才算）。"""
    m = min(len(a), len(b))
    for k in range(m, lo - 1, -1):
        if a[-k:] == b[:k]:
            return k
    return 0


def detect(text: str) -> dict:
    """逐文本缺陷计数（移植自判者线 aux_defects.detect，行为逐字一致）。"""
    total = len(hz(text))
    hit = {k: [] for k in AXES}

    for i, ch in enumerate(text):
        if ch not in VERBS_A:
            continue
        after = text[i + 1:i + 4]
        if "着" in after:
            continue
        if re.match(r"^[一两三四几半]?[" + QUANT + r"]", after):
            hit["A"].append(text[max(0, i - 8):i + 12].replace("\n", ""))

    for par in [p for p in re.split(r"\n\s*\n", text) if hz(p)]:
        ss = [hz(x) for x in sents_of(par)]
        for s in sents_of(par):
            h = hz(s)
            if no_subject(h) and s.strip()[:1] not in "“「‘":
                hit["Bs"].append(h)
            elif len(h) > 8:
                for cl in re.split(r"[，、；]", s):
                    hc = hz(cl)
                    if len(hc) > 1 and no_subject(hc) and cl.strip()[:1] not in "“「‘":
                        hit["Bc"].append(hc)
        for a, b in zip(ss, ss[1:]):
            k = overlap(a, b)
            if k:
                hit["Ds"].append(f"{a[-(k + 4):]} ‖{k}字‖ {b[:k + 4]}")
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

    return {"hanzi": total,
            "n": {k: len(hit[k]) for k in AXES},
            "rate": {k: len(hit[k]) * 1000.0 / max(total, 1) for k in AXES},
            "hit": hit}


def rates(text: str) -> dict:
    """每千汉字的六轴密度（短文本返回全 0，避免除以极小分母炸开）。"""
    r = detect(text)
    if r["hanzi"] < 200:
        return {k: 0.0 for k in AXES}
    return r["rate"]


def main() -> None:
    import sys
    from pathlib import Path
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if not p:
        print(__doc__)
        return
    r = detect(p.read_text(encoding="utf-8", errors="replace"))
    print("%s  %d 汉字" % (p.name, r["hanzi"]))
    for k in AXES:
        print("  %-2s %4d  %.2f/千字" % (k, r["n"][k], r["rate"][k]))


if __name__ == "__main__":
    main()
