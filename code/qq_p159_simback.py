"""P159：反向单轴干预——给 nosim 文本把比喻补回去，效应是否撤销？

P158 的发现（`plans/459`）：只给 lean6 加比喻（C +2.84）⇒ Δacc = −0.043，
按剂量率 0.015/单位C，而 nosim 的剂量率是 0.082/单位C —— **差 5.5 倍**。
两种解释：
  H1（自然度）：P158 是"给本来没比喻的文本硬塞"，读起来生硬，所以效果弱；
  H2（C 不是主因）：nosim 的 +0.090 主要不来自 C，而来自 S1/ci/篇幅。

**本轮做反向干预来判定**：取 nosim 文本（C≈1.73），让模型**把比喻自然地加回去**（自由改写、可调措辞、
但情节与信息不变、篇幅近似），得到 simBack（C 应回到 ≈2.8）。
然后在**同一批**里判两个臂：nosim 原文（重判）vs simBack。

预测（预注册）：
  W1 干预特异性：simBack 的 C 相对 nosim 上升 ≥ +1.0，且其余六轴 ≤0.15 SD。
  W2 若 C 是主因 ⇒ Δ = acc(simBack) − acc(nosim) 应显著为负，且剂量率 ≈ 0.082/单位C
     （即随 C 回升，准确率应回到 lean6 水平或更低）；
  W3 若 Δ 显著为负但剂量率仍 ≈0.015（远低于 0.082）⇒ 两种"加比喻"都弱，nosim 的优势不在 C（H2 成立）；
  W4 若 Δ ≈ 0 ⇒ C 在 nosim 上不起作用，H2 更强。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402
import band_twoside as BS  # noqa: E402
import qq_arrangement_axes as Q  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p128_C"), ("B", "p138_Cn"), ("C", "p139_Cn"),
         ("D", "p141_Nd"), ("E", "p142_Ne"), ("F", "p142_Nf")]   # nosim 臂
NITEM, NCAP = 20, 5
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
STAGE = sys.argv[3] if len(sys.argv) > 3 else "gen"
GEN_OUT = ROOT / "results" / "qq_p159_simback_texts.json"
JDG_OUT = ROOT / "results" / "qq_p159_abs.json"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")

GEN_INSTR = """下面是一段中文小说正文。请在**不改变情节、信息与事件顺序**的前提下重写它，
让其中**自然地出现 3 到 5 个明喻**（用「像」「好像」「似的」「仿佛」「如同」之一）。

要求：
- 比喻要**贴合眼前的具体事物**（不是装饰性套话），读起来像作者本来就会这样写；
- 可以调整措辞、可以合并或拆分句子，但**不许增加或删除情节**、不许改变对话内容；
- 篇幅与原文相当（±80 字）。

【原文】
%s

【输出】只输出重写后的全文，不要解释。"""


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def cjk(t: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", t))


AX = ("C", "S1", "ci", "O3", "C2", "O3c", "Bc")


def axes(t: str) -> dict:
    f = BS.feat(t)
    return {k: float(f.get(k, float("nan"))) for k in AX}


def stage_gen() -> int:
    state = json.loads(GEN_OUT.read_text(encoding="utf-8")) if GEN_OUT.exists() else {"texts": {}}
    tx = state["texts"]
    added = 0
    for name, tag in PAIRS:
        for i, p in enumerate(sorted((POOL / tag).glob("s1c*.md"))[:NITEM]):
            k = "%s|%02d" % (name, i)
            if k in tx:
                continue
            if added >= LIMIT:
                GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("达到上限，本次 %d（总 %d）" % (added, len(tx)))
                return 0
            src = read(p)
            try:
                out = P.ask(GEN_INSTR % src, model=MODEL, cap=2200, effort="none")
            except Exception as e:  # noqa: BLE001
                print("!! 改写失败 %s: %r" % (k, e))
                GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                return 0
            new = (out or "").strip()
            if len(new) < 200:
                print("!! 过短 %s" % k)
                continue
            a0, a1 = axes(src), axes(new)
            tx[k] = {"pair": name, "item": i, "src_n": cjk(src), "new_n": cjk(new),
                     "src": src, "new": new, "ax_src": a0, "ax_new": a1,
                     "dC": round(a1["C"] - a0["C"], 3)}
            added += 1
            if added % 10 == 0:
                GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("  已改 %d（总 %d）" % (added, len(tx)))
    GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("改写完成：本次 %d，总 %d / 120" % (added, len(tx)))
    return 0


def human_pool(n: int):
    files = sorted((ROOT / "作品" / "何夕科幻小说合集（TXT）").rglob("*.txt"))
    raw = Q.chroma(files, want=max(600, n * 6))
    keep = [x for x in raw if not any(b in x[:400] for b in BAD) and len(x) >= 400]
    return keep[:n]


def stage_judge() -> int:
    need = NITEM * NCAP
    hums = human_pool(need)
    if len(hums) < need:
        print("!! 人类窗不足")
        return 1
    sims = json.loads(GEN_OUT.read_text(encoding="utf-8"))["texts"]
    state = json.loads(JDG_OUT.read_text(encoding="utf-8")) if JDG_OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "nosim vs nosim+simback (absolute)"}}
    rec = state["records"]
    added = 0
    for name, tag in PAIRS:
        for cond in ("nosim", "simback"):
            for i, p in enumerate(sorted((POOL / tag).glob("s1c*.md"))[:NITEM]):
                if cond == "nosim":
                    mach = read(p)
                else:
                    key = "%s|%02d" % (name, i)
                    if key not in sims:
                        continue
                    mach = sims[key]["new"]
                if not mach:
                    continue
                for v in range(NCAP):
                    h = hums[i * NCAP + v]
                    for order in ("MH", "HM"):
                        k = "%s|%s|%02d|%d|%s" % (name, cond, i, v, order)
                        if k in rec:
                            continue
                        if added >= LIMIT:
                            JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("达到上限，本次 %d（总 %d）" % (added, len(rec)))
                            return 0
                        a, b = (mach, h) if order == "MH" else (h, mach)
                        prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), INSTR)
                        try:
                            raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
                        except Exception as e:  # noqa: BLE001
                            print("!! 调用失败 %r" % (e,))
                            JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            return 0
                        t = (raw or "").strip()
                        pick = next((c for c in "甲乙" if c in t[:6]), "?")
                        if pick == "?":
                            continue
                        human_side = "甲" if order == "HM" else "乙"
                        rec[k] = {"pick": pick, "correct": int(pick == human_side), "pair": name,
                                  "cond": cond, "item": i, "win": v, "order": order, "model": MODEL}
                        added += 1
                        if added % 50 == 0:
                            JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                            print("  已落 %d（总 %d）" % (added, len(rec)))
    JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("本次新增 %d，总计 %d / 2400" % (added, len(rec)))
    return 0


if __name__ == "__main__":
    raise SystemExit(stage_gen() if STAGE == "gen" else stage_judge())
