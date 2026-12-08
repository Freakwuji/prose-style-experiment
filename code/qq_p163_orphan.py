r"""P163（第五个臂）：把 `simlen` 里的比喻改成**脱离上下文的模板化比喻**，数量与位置不变。

## 要回答的问题（`plans/470 §4`）

Quinn 2026（`doi:10.5281/zenodo.18735463`）发现「比喻缺少支撑网络」（orphaned sophistication）
是 AI 信号 ⇒ **比喻的存在偏向机器**；我们测到「拆掉比喻后机器更好认」⇒ **比喻的存在偏向人类**。

调和假设：起作用的是**比喻是否有支撑**，不是**比喻多少**。

## 设计

- 臂 1（对照）：`simlen`（P162 产物，C≈8.04，5–7 处比喻，贴合具体事物）
- 臂 2（处理）：`simlen_orphan`——把同样的比喻**换成通用模板套话**
  （如「像一幅画」「像一场梦」「仿佛时间静止」），**数量与位置不变**，其余文字尽量原样
- C 应基本不变（比喻词数量相同）⇒ 若 Δacc 显著，说明起作用的是**支撑结构**而非密度

## 判据（暂定，**须在判官启动前锁定**为独立预注册文件）

记 Δ = acc(simlen_orphan) − acc(simlen)。

| 假设 | 判据 | 含义 |
|---|---|---|
| H1 支撑结构才是关键 | **Δ ≥ +0.03 且 CI 不含 0** | 孤立比喻让机器更易被识破 ⇒ 本研究结论应重述为「**孤立比喻**效应」，与 Quinn 合并 |
| H0 数量才是关键 | **\|Δ\| ≤ 0.015** | 支撑结构在中文判官任务上不迁移 ⇒ 记范围限制 |
| 中间带 | 0.015 < Δ < 0.03 | 部分支持，按 Δ/0.03 报 |

## 用法

    python -X utf8 code/qq_p163_orphan.py deepseek-flash 100000000 gen
    python -X utf8 code/qq_p163_orphan.py deepseek-flash 100000000 judge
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
SRC = ROOT / "results" / "qq_p162_simlen_texts.json"
GEN_OUT = ROOT / "results" / "qq_p163_orphan_texts.json"
JDG_OUT = ROOT / "results" / "qq_p163_abs.json"
INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"
BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：", "简介")
SIMWORD = ("像", "好像", "似的", "仿佛", "如同", "宛如", "犹如")

GEN_INSTR = """下面是一段中文小说正文。请**只做一件事**：把其中的比喻句换成**通用套话式的比喻**。

要求：
- 比喻的**个数与位置保持不变**（原来几处、在哪几句，改完还是几处、还在那几句）；
- 只把比喻的**内容**换成放之四海皆可的套话，例如「像一幅画」「像一场梦」「仿佛时间静止」
  「像被什么东西击中」「如同隔着一层雾」这类——**不要**再贴合眼前这件具体的东西；
- **篇幅必须与原文相当（±40 字）**，不要扩写、不要删情节、不要改动对话；
- 除了这几处比喻，其他文字原样保留。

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
        base = src[k]["new"]          # = simlen
        best = None
        for _ in range(3):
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
            # 合格 = 长度按住 + 比喻数量不变 + C 基本不变（这正是本臂要"只动支撑不动密度"的保证）
            score = (abs(dl) <= 60, abs(n_sim(cand) - n_sim(base)) <= 1, abs(a1["C"] - a0["C"]) <= 3.0)
            if best is None or sum(score) > best[0]:
                best = (sum(score), cand, a0, a1, dl)
            if all(score):
                break
        if best is None:
            print("!! 三次都不合格 %s" % k)
            continue
        _s, new, a0, a1, dl = best
        tx[k] = {"pair": src[k]["pair"], "item": src[k]["item"],
                 "src_n": cjk(base), "new_n": cjk(new), "dlen": dl,
                 "base": base, "new": new, "ax_src": a0, "ax_new": a1,
                 "dC": round(a1["C"] - a0["C"], 3),
                 "sim_src": n_sim(base), "sim_new": n_sim(new),
                 "ok_len": abs(dl) <= 60, "ok_sim": abs(n_sim(new) - n_sim(base)) <= 1,
                 "ok_C": abs(a1["C"] - a0["C"]) <= 3.0}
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
    state = json.loads(JDG_OUT.read_text(encoding="utf-8")) if JDG_OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "simlen vs simlen_orphan (支撑结构操纵)"}}
    rec = state["records"]
    added = 0
    for name, _tag in PAIRS:
        for cond in ("simlen", "orphan"):
            for i in range(NITEM):
                k = "%s|%02d" % (name, i)
                if k not in gen:
                    continue
                text = gen[k]["base"] if cond == "simlen" else gen[k]["new"]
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
