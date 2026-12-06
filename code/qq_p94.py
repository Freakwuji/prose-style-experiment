"""P94：强制选择（2AFC）判官（`plans/361` 预注册）。

12 对「机器 vs 人类」× 正反两序 × 2 判官（qwen-27b / qwen-flash）
+ 6 对「人类 vs 人类」× 正反两序 × 1 判官（位置/恒定偏置检测）。
「认出」= 同一对正反两次都正确。

用法：
    python -u -X utf8 code/qq_p94.py            # 跑（断点续跑）
    python -u -X utf8 code/qq_p94.py --report   # 只出报告
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import qq_judge_models as V  # noqa: E402

PACK = ROOT / "results" / "qq_blind_pack2.json"
OUT = ROOT / "results" / "qq_p94.json"
MODELS = ["qwen-27b", "qwen-flash"]
SYS = ("你是中文文学编辑。下面给出甲乙两段小说片段，其中一段出自人类作家，一段由 AI 生成。"
       "请判断哪一段更可能是 **AI 生成**。必须选一个，只输出一个字：甲 或 乙。不要解释。")


def build_pairs() -> list[dict]:
    items = json.loads(PACK.read_text(encoding="utf-8"))["items"]
    hum = [i for i in items if i["cls"] == "human"]
    close = [i for i in items if i["group"] == "close"]
    far = [i for i in items if i["group"] == "far"]
    pairs = []
    for k, (m, h) in enumerate(zip(close, hum[:6])):
        pairs.append({"pid": "C%d" % (k + 1), "kind": "close",
                      "ai": m["text"], "hu": h["text"], "src_ai": m["src"], "src_hu": h["src"]})
    for k, (m, h) in enumerate(zip(far, hum[6:12])):
        pairs.append({"pid": "F%d" % (k + 1), "kind": "far",
                      "ai": m["text"], "hu": h["text"], "src_ai": m["src"], "src_hu": h["src"]})
    for k, (a, b) in enumerate(combinations(hum[:6], 2)):
        if k >= 6:
            break
        pairs.append({"pid": "H%d" % (k + 1), "kind": "human_human",
                      "ai": b["text"], "hu": a["text"],
                      "src_ai": b["src"], "src_hu": a["src"]})
    return pairs


def ask_user(p: dict, ai_first: bool) -> str:
    a, b = (p["ai"], p["hu"]) if ai_first else (p["hu"], p["ai"])
    return "甲：\n%s\n\n乙：\n%s" % (a, b)


def parse(txt: str) -> str:
    t = txt.strip()
    for lab, keys in (("甲", ("甲",)), ("乙", ("乙",))):
        if t.startswith(lab) or ("答案是" + lab) in t[:40] or (lab + "段") in t[:40]:
            return lab
    for lab in ("甲", "乙"):
        if lab in t[:30]:
            return lab
    return "?"


def load() -> dict:
    if OUT.exists():
        try:
            d = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(d.get("votes"), list):
                return d
        except Exception:  # noqa: BLE001
            pass
    return {"meta": {"note": "plans/361 P94", "models": MODELS, "base": V.BASE},
            "stats": {"calls": 0}, "votes": []}


def run() -> int:
    d = load()
    pairs = build_pairs()
    key = V.cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("缺 key")
        return 2
    have = {(v["model"], v["pid"], v["order"]) for v in d["votes"]}
    for m in MODELS:
        for p in pairs:
            if p["kind"] == "human_human" and m != "qwen-27b":
                continue
            for order in (0, 1):                    # 0 = AI 在甲；1 = AI 在乙
                if (m, p["pid"], order) in have:
                    continue
                txt, usage, err = V.call(m, key, SYS, ask_user(p, order == 0))
                if err:
                    print("  !! %s %s o%d %s" % (m, p["pid"], order, err[:90]))
                    continue
                pick = parse(txt)
                d["votes"].append({"model": m, "pid": p["pid"], "kind": p["kind"],
                                   "order": order, "pick": pick, "raw": txt[:80],
                                   "usage": {"p": usage.get("prompt_tokens", 0),
                                             "c": usage.get("completion_tokens", 0)}})
                d["stats"]["calls"] += 1
                print("  %-10s %-3s o%d → %s" % (m, p["pid"], order, pick))
                OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s（%d 票）" % (OUT.name, len(d["votes"])))
    return 0


def report() -> int:
    d = load()
    v = d["votes"]
    if not v:
        print("无票")
        return 1
    print("=== P94 2AFC 判官（`plans/361`）===")
    for m in MODELS:
        mv = [x for x in v if x["model"] == m]
        if not mv:
            continue
        print("\n[%s] %d 票" % (m, len(mv)))
        # 位置：控制对左选率
        ctl = [x for x in mv if x["kind"] == "human_human" and x["pick"] in ("甲", "乙")]
        if ctl:
            left = sum(1 for x in ctl if x["pick"] == "甲") / len(ctl)
            print("  SP1 控制对左选率 %.2f（要求 0.25–0.75）⇒ %s"
                  % (left, "✅" if 0.25 <= left <= 0.75 else "❌"))
        # 认出：同一对正反两次都对
        ids = {}
        for x in mv:
            if x["kind"] == "human_human" or x["pick"] not in ("甲", "乙"):
                continue
            # order 0 ⇒ AI 在甲；order 1 ⇒ AI 在乙
            correct = (x["pick"] == "甲") if x["order"] == 0 else (x["pick"] == "乙")
            ids.setdefault(x["pid"], {})[x["order"]] = correct
        for kind in ("close", "far"):
            ks = [k for k in ids if k.startswith("C" if kind == "close" else "F")]
            both = sum(1 for k in ks if ids[k].get(0) and ids[k].get(1))
            anyc = sum(1 for k in ks if ids[k].get(0) or ids[k].get(1))
            print("  %-6s %d 对：两次都对 %d ／ 至少一次对 %d" % (kind, len(ks), both, anyc))
            if kind == "close":
                cb = both
            else:
                fb = both
        tot = cb + fb
        print("  M1 认出 %d/12 ⇒ %s" % (tot, "可辨" if tot >= 10 else ("不可辨" if tot <= 7 else "灰色")))
        print("  M2 远−近 = %+d/6 ⇒ %s" % (fb - cb, "AUC 预测读者侧" if fb - cb >= 3
                                          else ("与 AUC 无关" if fb - cb <= 1 else "灰色")))
    return 0


if __name__ == "__main__":
    raise SystemExit(report() if "--report" in sys.argv else run())
