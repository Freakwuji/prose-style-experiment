"""P160（W5）：自由重写但不加比喻 —— 分离「重写本身」与「C」的对照。

为什么要这一批（`plans/460` §六）：
P159 把 nosim 文本自由重写并补回比喻 ⇒ acc 0.734 → 0.665（Δ −0.069，6/6，CI 不含 0）。
但那次改写**同时改了措辞与长度**（+58.7 字），不只动了 C。替代解释：
  「模型把文字重新组织一遍」本身就能抹掉机器痕迹，与比喻无关。

对照设计：对**同一批** nosim 文本做**同样幅度的自由重写，但明确禁止使用比喻**，
得到 `rewr`（C 应基本不变，≈1.7~2.0）。
同批判三个臂？成本考虑只判两个臂：`nosim`（重判，与 P159 同批基线）+ `rewr`。

  · 若 acc(rewr) ≈ 0.665（和 simback 一样低）⇒ **P159 的效应来自"重写"，不是 C** ⇒ C 的因果被削弱
  · 若 acc(rewr) ≈ 0.734（和 nosim 一样高）⇒ **C 的因果成立**，P159 的 −0.069 归给 C
  · 若介于两者 ⇒ 部分归 C，按比例分摊

预注册判据（先于见结果）：
  V1 干预特异性：`rewr` 的 C 相对 nosim 变化 |ΔC| ≤ 0.5（真的没加比喻），
     且长度与 P159 的 simback 相当（|Δ字数 − 58.7| ≤ 30，保证"重写幅度"可比）。
  V2 归因判据（比较本批 Δ_C = acc(rewr) − acc(nosim) 与 P159 的 −0.0692）：
       · |Δ_C| ≤ 0.02 ⇒ 重写本身无效 ⇒ P159 的效应归 C（C 因果成立）；
       · |Δ_C| ≥ 0.05 ⇒ 重写本身就有效 ⇒ P159 归因失败，需重写"C 导致可判别性"的叙述；
       · 0.02 < |Δ_C| < 0.05 ⇒ 部分归因，按 (Δ_C / −0.0692) 报"重写贡献占比"。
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
         ("D", "p141_Nd"), ("E", "p142_Ne"), ("F", "p142_Nf")]
NITEM, NCAP = 20, 5
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
STAGE = sys.argv[3] if len(sys.argv) > 3 else "gen"
GEN_OUT = ROOT / "results" / "qq_p160_rewr_texts.json"
JDG_OUT = ROOT / "results" / "qq_p160_abs.json"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")
SIMWORD = ("像", "好像", "似的", "仿佛", "如同", "宛如", "犹如")

GEN_INSTR = """下面是一段中文小说正文。请把它**重写一遍**：调整措辞与句子组织，让文字读起来更自然流畅。

要求：
- **不许使用任何比喻**：不要出现「像」「好像」「似的」「仿佛」「如同」「宛如」「犹如」这些字眼；
- **不许增加或删除情节**、不许改变对话内容、不许改事件顺序；
- 篇幅与原文相当（±80 字）。

【原文】
%s

【输出】只输出重写后的全文，不要解释。"""

AX = ("C", "S1", "ci", "O3", "C2", "O3c", "Bc")


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def cjk(t: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def axes(t: str) -> dict:
    f = BS.feat(t)
    return {k: float(f.get(k, float("nan"))) for k in AX}


def n_sim(t: str) -> int:
    return sum(t.count(w) for w in SIMWORD)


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
                     "dC": round(a1["C"] - a0["C"], 3),
                     "sim_src": n_sim(src), "sim_new": n_sim(new)}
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
    rw = json.loads(GEN_OUT.read_text(encoding="utf-8"))["texts"]
    state = json.loads(JDG_OUT.read_text(encoding="utf-8")) if JDG_OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "nosim vs nosim-rewritten-nosimile (absolute)"}}
    rec = state["records"]
    added = 0
    for name, tag in PAIRS:
        for cond in ("nosim", "rewr"):
            for i, p in enumerate(sorted((POOL / tag).glob("s1c*.md"))[:NITEM]):
                if cond == "nosim":
                    mach = read(p)
                else:
                    key = "%s|%02d" % (name, i)
                    if key not in rw:
                        continue
                    mach = rw[key]["new"]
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
