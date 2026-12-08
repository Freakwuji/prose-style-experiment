"""P161：从 simback 里**拆掉比喻**（长度匹配）—— 比 P160 强得多的 C 因果检验。

## 为什么换掉 P160（`plans/465`）

P160（nosim vs 自由重写不加比喻）的功效不足：
  · 控制组 C 只从 1.73 降到 0.50（Δ −1.23），按受控剂量率 0.013/单位C ⇒ 预期 Δ = **+0.016**，
    而 MDE（80% 功效）= **0.031** ⇒ **即使 C 是主因也检不出来**；
  · 两臂改写幅度不匹配（rewr 字数 −5.6 vs P159 的 simback +58.7）。

## 本设计

拿 P159 已生成好的 `simback`（C≈8.04，已重写过、长度 +58.7），
再让模型**只把比喻拆掉、用直陈句替代、篇幅保持相当（±40 字）、不改情节**，得 `simoff`。

两臂**都已重写过**（改写幅度匹配）、**长度匹配**，理论上只差 C（预期 8.04 → ~1.7）。

预注册判据（先于判官）：
  · H_C（C 驱动可判别性）：acc(simoff) − acc(simback) **≥ +0.04** 且 CI 不含 0
       —— 按 P159 的 −0.069 反向推算，拆掉 C 应把准确率抬回 nosim 水平（0.734 vs 0.665 = +0.069）。
  · H_R（重写本身才是机制）：**|Δ| ≤ 0.02**，即两臂几乎无差别。
  · 中间带（0.02 < Δ < 0.04）⇒ 部分归因，按比例报。

功效：批内配对 SE ≈ 0.011 ⇒ MDE ≈ 0.031。H_C 的预期 +0.069 约为 MDE 的 2.2 倍，功效充足。

用法：
    python -X utf8 code/qq_p161_simoff.py deepseek-flash 100000000 gen     # 生成
    python -X utf8 code/qq_p161_simoff.py deepseek-flash 100000000 judge   # 判官（2400 次）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import program_r53 as P  # noqa: E402
import band_twoside as BS  # noqa: E402
import qq_arrangement_axes as Q  # noqa: E402

PAIRS = [("A", "p128_C"), ("B", "p138_Cn"), ("C", "p139_Cn"),
         ("D", "p141_Nd"), ("E", "p142_Ne"), ("F", "p142_Nf")]
NITEM, NCAP = 20, 5
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
STAGE = sys.argv[3] if len(sys.argv) > 3 else "gen"
SRC = ROOT / "results" / "qq_p159_simback_texts.json"
GEN_OUT = ROOT / "results" / "qq_p161_simoff_texts.json"
JDG_OUT = ROOT / "results" / "qq_p161_abs.json"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")
SIMWORD = ("像", "好像", "似的", "仿佛", "如同", "宛如", "犹如")

GEN_INSTR = """下面是一段中文小说正文。请**只做一件事**：把其中的比喻性表达全部改成直陈的说法。

要求：
- 凡是「像 / 好像 / 似的 / 仿佛 / 如同 / 宛如 / 犹如」这类打比方的说法，一律换成直接陈述，
  不要用任何比喻或拟人；
- **不要改动情节、对话内容、事件顺序**；
- **篇幅与原文相当（±40 字）**，不要压缩细节；
- 除拆比喻外，尽量保留原文的用词与句式，不要整段重写。

【原文】
%s

【输出】只输出改写后的全文，不要解释。"""

AX = ("C", "S1", "ci", "O3", "C2", "O3c", "Bc")


def axes(t: str) -> dict:
    f = BS.feat(t)
    return {k: float(f.get(k, float("nan"))) for k in AX}


def cjk(t: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def n_sim(t: str) -> int:
    return sum(t.count(w) for w in SIMWORD)


def stage_gen() -> int:
    src = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    state = json.loads(GEN_OUT.read_text(encoding="utf-8")) if GEN_OUT.exists() else {"texts": {}}
    tx = state["texts"]
    added = 0
    for k in sorted(src):
        if k in tx:
            continue
        if added >= LIMIT:
            GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
            print("达到上限，本次 %d（总 %d）" % (added, len(tx)))
            return 0
        base = src[k]["new"]
        try:
            out = P.ask(GEN_INSTR % base, model=MODEL, cap=2200, effort="none")
        except Exception as e:  # noqa: BLE001
            print("!! 失败 %s: %r" % (k, e))
            GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
            return 0
        new = (out or "").strip()
        if len(new) < 200:
            print("!! 过短 %s" % k)
            continue
        a0, a1 = axes(base), axes(new)
        tx[k] = {"pair": src[k]["pair"], "item": src[k]["item"],
                 "src_n": cjk(base), "new_n": cjk(new), "base": base, "new": new,
                 "ax_src": a0, "ax_new": a1, "dC": round(a1["C"] - a0["C"], 3),
                 "sim_src": n_sim(base), "sim_new": n_sim(new)}
        added += 1
        if added % 10 == 0:
            GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
            print("  已改 %d（总 %d）" % (added, len(tx)))
    GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完成：本次 %d，总 %d / 120" % (added, len(tx)))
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
    gen = json.loads(GEN_OUT.read_text(encoding="utf-8"))["texts"]
    src = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    state = json.loads(JDG_OUT.read_text(encoding="utf-8")) if JDG_OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "simback vs simback-minus-similes (absolute)"}}
    rec = state["records"]
    added = 0
    for name, tag in PAIRS:
        for cond in ("simback", "simoff"):
            for i in range(NITEM):
                k = "%s|%02d" % (name, i)
                if cond == "simback":
                    mach = src.get(k, {}).get("new")
                else:
                    mach = gen.get(k, {}).get("new")
                if not mach:
                    continue
                for v in range(NCAP):
                    h = hums[i * NCAP + v]
                    for order in ("MH", "HM"):
                        key = "%s|%s|%02d|%d|%s" % (name, cond, i, v, order)
                        if key in rec:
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
                        rec[key] = {"pick": pick, "correct": int(pick == human_side), "pair": name,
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
