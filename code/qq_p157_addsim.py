"""P157：只改 C 的干预——给同一篇文本加比喻，看判官是否觉得「更像人」。

要解决的未解点（`plans/457` §五）：`nosim` 同时动了 C（0.46 SD）、S1（0.19）、ci（0.18）、篇幅（6%），
所以只能说"禁比喻的文本更易被认出"，不能说"比喻密度导致可判别性"。

本轮造一个**只抬 C** 的干预：对 lean6 文本做最小改写，只把平实描写换成明喻，其余不动。

判法用**同批成对比较**（avoid 跨批漂移，见 `plans/453`）：
  同一篇的两个版本（lean6 vs +sim）同时给判官，问「哪一段更像真人作家写的？」
  ⇒ P(选 +sim) 若显著 > 0.5，说明**加比喻把机器文本往人类方向推**，
     这从机制侧面支持"禁比喻使机器更易被认出"（因为禁比喻 = 反向移动）。

预注册判据（写在这里，先于见结果）：
  Y0 干预特异性：加比喻后 C 的均值上升 ≥ +1.0（z 单位），且 S1/ci 的变化 ≤ 0.15 SD；
     若 Y0 不过 ⇒ 干预不干净，本轮只报"未能证明"。
  Y1 P(选 +sim) 的 95%CI 不含 0.5 且点估计 ≥ 0.60 ⇒ 加比喻确实往人类方向推。
  Y2 6/6 或 ≥5/6 配对同向。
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

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c"), ("B", "p140_L6a"), ("C", "p140_L6b"),
         ("D", "p141_L6d"), ("E", "p142_L6e"), ("F", "p142_L6f")]
NITEM = 20
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-flash"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10**9
STAGE = sys.argv[3] if len(sys.argv) > 3 else "gen"   # gen | judge
GEN_OUT = ROOT / "results" / "qq_p157_addsim_texts.json"
JDG_OUT = ROOT / "results" / "qq_p157_2afc.json"

GEN_INSTR = """下面是一段中文小说正文。请只做一件事：找出其中 **3 处**平实的叙述或描写，把它们各自改写成**明喻**
（必须用「像」「好像」「似的」「仿佛」「如同」之一），让这三处带上比喻。

**其余一切都不许改**：不许改情节、不许增减句子、不许调整段落、不许改其他句子的措辞、
不许改字数总量（允许 ±30 字）、不许改对话。只把被选中的三处原句替换成带明喻的版本。

【原文】
%s

【输出】只输出改写后的全文，不要解释。"""

J_INSTR = "哪一段更像真人作家写的？只回答 甲 或 乙，不要解释。"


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
    return {k: float(f.get(k, float("nan"))) for k in ("C", "S1", "ci", "O3", "C2", "O3c", "Bc")}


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
                print("达到上限，本次新增 %d（总 %d）" % (added, len(tx)))
                return 0
            src = read(p)
            try:
                out = P.ask(GEN_INSTR % src, model=MODEL, cap=2000, effort="none")
            except Exception as e:  # noqa: BLE001
                print("!! 改写失败 %s: %r" % (k, e))
                GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                return 0
            new = (out or "").strip()
            if len(new) < 200:
                print("!! 输出过短 %s" % k)
                continue
            a0, a1 = axes(src), axes(new)
            tx[k] = {"pair": name, "item": i, "src_n": cjk(src), "new_n": cjk(new),
                     "src": src, "new": new, "ax_src": a0, "ax_new": a1,
                     "dC": round(a1["C"] - a0["C"], 3)}
            added += 1
            if added % 10 == 0:
                GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("  已改 %d 篇（总 %d）" % (added, len(tx)))
    GEN_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("改写完成：本次 %d，总计 %d / %d" % (added, len(tx), 6 * NITEM))
    return 0


def stage_judge() -> int:
    texts = json.loads(GEN_OUT.read_text(encoding="utf-8"))["texts"]
    state = json.loads(JDG_OUT.read_text(encoding="utf-8")) if JDG_OUT.exists() else {
        "records": {}, "meta": {"model": MODEL, "design": "same-text 2AFC: lean6 vs +sim"}}
    rec = state["records"]
    added = 0
    for k in sorted(texts):
        v = texts[k]
        for order in ("SN", "NS"):
            rk = "%s|%s" % (k, order)
            if rk in rec:
                continue
            if added >= LIMIT:
                JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("判官达到上限，本次新增 %d（总 %d）" % (added, len(rec)))
                return 0
            a, b = (v["src"], v["new"]) if order == "SN" else (v["new"], v["src"])
            prompt = "【甲】\n%s\n\n【乙】\n%s\n\n%s" % (a.strip(), b.strip(), J_INSTR)
            try:
                raw = P.ask(prompt, model=MODEL, cap=16, effort="none")
            except Exception as e:  # noqa: BLE001
                print("!! 判官失败 %s: %r" % (rk, e))
                JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                return 0
            t = (raw or "").strip()
            pick = next((c for c in "甲乙" if c in t[:6]), "?")
            if pick == "?":
                continue
            sim_side = "乙" if order == "SN" else "甲"
            rec[rk] = {"pair": v["pair"], "item": v["item"], "order": order, "pick": pick,
                       "picked_sim": int(pick == sim_side), "model": MODEL}
            added += 1
            if added % 50 == 0:
                JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
                print("  已判 %d 条（总 %d）" % (added, len(rec)))
    JDG_OUT.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("判官完成：本次 %d，总计 %d / %d" % (added, len(rec), 6 * NITEM * 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(stage_gen() if STAGE == "gen" else stage_judge())
