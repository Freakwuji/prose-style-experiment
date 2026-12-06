"""P93：**大模型盲判**（`plans/359` 预注册）。

24 条（12 人类 / 6 近人类组 / 6 远人类组）× 2 个判官模型。
任务：逐条判「人类写 / AI 写 / 不确定」。提示词不含分组/AUC/长度信息。

用法：
    python -u -X utf8 code/qq_p93.py            # 跑（断点续跑）
    python -u -X utf8 code/qq_p93.py --report   # 只出报告
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import qq_judge_models as V  # noqa: E402  复用 cred()/call()/BASE（只读）

PACK = ROOT / "results" / "qq_blind_pack2.json"
OUT = ROOT / "results" / "qq_p93.json"
MODELS = ["qwen-flash", "qwen-27b"]

SYS = ("你是中文文学编辑。你会读到一段小说片段（约 400 字）。"
       "请判断它更可能出自人类作家还是 AI 生成。"
       "只输出一行：先给结论（人类／AI／不确定），再用一句话说明理由。"
       "不要复述原文，不要给分数。")


def parse(txt: str) -> str:
    head = txt.strip().split("\n")[0]
    for lab, keys in (("AI", ("AI", "ai", "机器", "人工智能")),
                      ("human", ("人类", "人写", "作家")),
                      ("unsure", ("不确定", "无法判断", "难以判断"))):
        if any(k in head for k in keys):
            return lab
    t = txt.strip()
    for lab, keys in (("AI", ("AI", "机器")), ("human", ("人类",)), ("unsure", ("不确定",))):
        if any(k in t for k in keys):
            return lab
    return "unparsed"


def load() -> dict:
    if OUT.exists():
        try:
            d = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(d.get("votes"), list):
                return d
        except Exception:  # noqa: BLE001
            pass
    return {"meta": {"note": "plans/359 P93", "models": MODELS, "base": V.BASE},
            "stats": {"calls": 0}, "votes": []}


def run() -> int:
    d = load()
    items = json.loads(PACK.read_text(encoding="utf-8"))["items"]
    key = V.cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("缺 WHU_ACTIVITY_API_KEY")
        return 2
    have = {(v["model"], v["id"]) for v in d["votes"]}
    for m in MODELS:
        for it in items:
            if (m, it["id"]) in have:
                continue
            txt, usage, err = V.call(m, key, SYS, it["text"])
            if err:
                print("  !! %s #%d %s" % (m, it["id"], err[:110]))
                continue
            lab = parse(txt)
            d["votes"].append({"model": m, "id": it["id"], "cls": it["cls"],
                               "group": it["group"], "src": it["src"],
                               "judge": lab, "raw": txt[:200],
                               "usage": {"p": usage.get("prompt_tokens", 0),
                                         "c": usage.get("completion_tokens", 0)}})
            d["stats"]["calls"] += 1
            print("  %-9s #%02d %-7s → %-7s" % (m, it["id"], it["cls"], lab))
            OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s（%d 票）" % (OUT.name, len(d["votes"])))
    return 0


def report() -> int:
    d = load()
    votes = d["votes"]
    if not votes:
        print("无票")
        return 1
    print("=== P93 大模型盲判（`plans/359`）===")
    agg = {}
    for m in MODELS:
        vs = [v for v in votes if v["model"] == m]
        if not vs:
            continue
        correct = sum(1 for v in vs
                      if (v["cls"] == "machine" and v["judge"] == "AI")
                      or (v["cls"] == "human" and v["judge"] == "human"))
        unsure = sum(1 for v in vs if v["judge"] == "unsure")
        unparsed = sum(1 for v in vs if v["judge"] == "unparsed")
        print("\n[%s] n=%d 判对 %d/%d (%.0f%%) 不确定 %d 未解析 %d"
              % (m, len(vs), correct, len(vs), 100.0 * correct / len(vs), unsure, unparsed))
        for grp in ("human", "close", "far"):
            g = [v for v in vs if v["group"] == grp]
            if not g:
                continue
            c = sum(1 for v in g
                    if (v["cls"] == "machine" and v["judge"] == "AI")
                    or (v["cls"] == "human" and v["judge"] == "human"))
            print("   %-6s %2d 条 判对 %2d (%.0f%%)" % (grp, len(g), c, 100.0 * c / len(g)))
            agg.setdefault(m, {})[grp] = (c, len(g))
    print("\n=== 判据（`plans/359 §三`）===")
    for m, g in agg.items():
        far = g.get("far", (0, 6))
        close = g.get("close", (0, 6))
        print("[%s] V1 远人类组 %d/%d ⇒ %s" % (m, far[0], far[1],
              "✅ 判官有效" if far[0] >= 5 else ("❌ 判官无效" if far[0] <= 3 else "⚠️ 灰色")))
        if far[0] >= 5:
            v3 = far[0] - close[0]
            print("      V3 远−近 = %d/6 ⇒ %s" % (
                v3, "✅ AUC 能预测读者侧难度" if v3 >= 3
                else ("❌ AUC 与读者侧无关" if v3 <= 1 else "⚠️ 灰色")))
    tot = len(votes)
    cor = sum(1 for v in votes
              if (v["cls"] == "machine" and v["judge"] == "AI")
              or (v["cls"] == "human" and v["judge"] == "human"))
    print("\n合计 %d/%d = %.0f%%（判据：≥17/24 可辨，≤13/24 不可辨）"
          % (cor, tot, 100.0 * cor / tot))
    return 0


if __name__ == "__main__":
    raise SystemExit(report() if "--report" in sys.argv else run())
