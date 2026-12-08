"""P162（第四个臂）：在 simoff 上加回比喻、**按住篇幅**——判定 P161 的 +0.035 是真·C 效应还是不对称假象。

## 为什么需要这一臂（`plans/468`）

P161 把比喻从 simback 里拆掉，得到 Δ = +0.0350（C 8.04→0.37，字数 −5.5）。
但 P159（nosim→加比喻，字数 +58.7）的总效应是 −0.069，是它的两倍。
差额 0.034 有三个候选，现有数据不能区分：
  ① 长度（P159 +58.7）；② 一般性改写；③ 加/拆比喻的不对称。

本臂把 ③ 与 ①② 分开：**从 simoff 出发，只加回 3–5 处比喻，篇幅保持 ±40 字**。
这样"改写动作"（加比喻）与 P161 的"拆比喻"对称，而长度不动。

## 预注册判据（先于判官）

记 Δ = acc(simoff_sim) − acc(simoff)。

| 假设 | 判据 | 含义 |
|---|---|---|
| **C 效应确认为约 −0.035** | **Δ ≤ −0.03 且 CI 不含 0** | 加比喻与拆比喻对称有效 ⇒ C 是真实机制，P159 多出的 0.034 归长度/一般性改写 |
| **P161 是不对称假象** | **\|Δ\| ≤ 0.015** | 只有"拆"有效、"加"无效 ⇒ 效应来自拆比喻伴随的句式变化，C 的因果地位须下调 |
| 中间带 | −0.03 < Δ < −0.015 | 部分确认，按比例报 |

## 干预特异性目标

C 应从 0.37 升到 ~5–8；**字数变化必须 ≤±40**；S1/ci/O3/C2/O3c/Bc 的不动是次要目标（记实测值）。

用法：
    python -X utf8 code/qq_p162_simbacklen.py deepseek-flash 100000000 gen
    python -X utf8 code/qq_p162_simbacklen.py deepseek-flash 100000000 judge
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
SRC = ROOT / "results" / "qq_p161_simoff_texts.json"
GEN_OUT = ROOT / "results" / "qq_p162_simlen_texts.json"
JDG_OUT = ROOT / "results" / "qq_p162_abs.json"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")
SIMWORD = ("像", "好像", "似的", "仿佛", "如同", "宛如", "犹如")

GEN_INSTR = """下面是一段中文小说正文。请**只做一件事**：把其中 5–7 处直陈的描述改写成比喻句。

要求：
- 用「像 / 好像 / 似的 / 仿佛 / 如同 / 宛如 / 犹如」给某个具体的物、动作或感觉打比方，**5 到 7 处**；
- **篇幅必须与原文相当（±40 字）**：只把原来的直陈句换掉，不要新增情节、不要扩写、不要删减；
- 除这几处比喻外，其他文字尽量原样保留，不要整段重写；
- 不要改动情节、对话内容、事件顺序。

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
        best = None
        for attempt in range(3):
            try:
                out = P.ask(GEN_INSTR % base, model=MODEL, cap=2200, effort="none")
            except Exception as e:  # noqa: BLE001
                print("!! 失败 %s: %r" % (k, e))
                GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                return 0
            cand = (out or "").strip()
            if len(cand) < 200:
                continue
            a0, a1 = axes(base), axes(cand)
            dl = cjk(cand) - cjk(base)
            score = (abs(dl) <= 60, a1["C"] - a0["C"] >= 3.5)
            if best is None or sum(score) > best[0]:
                best = (sum(score), cand, a0, a1, dl)
            if all(score):
                break
        if best is None:
            print("!! 三次都不合格 %s" % k)
            continue
        _s, new, a0, a1, dl = best
        tx[k] = {"pair": src[k]["pair"], "item": src[k]["item"],
                 "src_n": cjk(base), "new_n": cjk(new), "base": base, "new": new,
                 "ax_src": a0, "ax_new": a1, "dC": round(a1["C"] - a0["C"], 3),
                 "dlen": dl, "ok_len": abs(dl) <= 60, "ok_dose": (a1["C"] - a0["C"]) >= 3.5,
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
        "records": {}, "meta": {"model": MODEL, "design": "simoff vs simoff+similes length-matched"}}
    rec = state["records"]
    added = 0
    for name, _tag in PAIRS:
        for cond in ("simoff", "simlen"):
            for i in range(NITEM):
                k = "%s|%02d" % (name, i)
                if k not in gen:
                    continue
                # 臂1 = simoff（P161 的产物，= 本批的 base）；臂2 = 加回比喻但长度不变
                text = gen[k]["base"] if cond == "simoff" else gen[k]["new"]
                if not text:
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
                        a, b = (text, h) if order == "MH" else (h, text)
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
