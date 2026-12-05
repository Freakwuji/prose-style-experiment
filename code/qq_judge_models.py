"""P1：换判官模型复测（`plans/250`）。

协议、条目、prompt 与 `qq_judge.py`（阶段A v2 双向打分）**完全一致，只换 model**。
目的：区分「位置偏置是 deepseek-flash 的特性」与「是打分协议的固有缺陷」。

key 纪律（`plans/249`）：只从凭据文件读 `WHU_ACTIVITY_API_KEY`；
**不读任何环境变量里的 key**，也不碰官方 key。

用法：
    python -X utf8 code/qq_judge_models.py                 # 三个模型全跑（断点续跑）
    python -X utf8 code/qq_judge_models.py --models glm    # 只跑一个
    python -X utf8 code/qq_judge_models.py --report        # 只出报告，不发请求
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import qq_judge as J  # noqa: E402  复用 prompt / 解析 / personae（只读）

ITEMS = ROOT / "results" / "qq_items.json"
OUT = ROOT / "results" / "qq_votes_models.json"
CRED = Path.home() / ".dsh" / ".credentials.yaml"
BASE = "https://maas.whu.edu.cn/v1"          # 硬编码活动端点，不接受环境变量覆盖
API = BASE + "/chat/completions"
MODELS = ["qwen-flash", "qwen-27b", "glm"]
PERSONA = "pe2"                              # 单一人设（控成本，见 plans/250 §二）
MAX_TOKENS = 512
MODEL_TOKENS = {"glm": 4096}   # glm 是重推理模型：512/2048 都只出推理不出正文，4096 才够（实测，约 30s/次）
PACE = 1.2


def cred(name: str) -> str:
    if not CRED.exists():
        return ""
    for line in CRED.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith(name + ":"):
            return s.split(":", 1)[1].strip().strip('"').strip("'")
    return ""


def call(model: str, key: str, system: str, user: str, retries: int = 5):
    body = json.dumps({"model": model, "temperature": 0, "max_tokens": MODEL_TOKENS.get(model, MAX_TOKENS),
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(
                API, data=body,
                headers={"Authorization": "Bearer " + key,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode("utf-8"))
            if "error" in d:
                last = "api_error: " + json.dumps(d["error"], ensure_ascii=False)[:180]
            else:
                msg = d["choices"][0]["message"]
                content = (msg.get("content") or "").strip()
                if content:
                    return content, (d.get("usage") or {}), ""
                # 注意：**不要**从 reasoning_content 里解析——实测会在推理中途
                # 抓到荒谬数值（如 38/42、4/46）。正文为空一律算失败。
                last = "empty_content(推理未收敛，额度不足)"
        except Exception as exc:                      # noqa: BLE001
            last = "%s: %s" % (type(exc).__name__, exc)
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    txt = exc.read().decode("utf-8", "replace")
                    last += " " + txt[:160]
                    if exc.code in (401, 403):
                        return "", {}, "auth: " + last
                    if exc.code == 429:
                        time.sleep(65)
                except Exception:                      # noqa: BLE001
                    pass
        time.sleep(4.0 * (k + 1))
    return "", {}, last


def load() -> dict:
    if OUT.exists():
        try:
            d = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(d.get("votes"), list):
                return d
        except Exception:                              # noqa: BLE001
            pass
    return {"meta": {"protocol": "v2 双向打分（与 qq_judge 同协议，只换 model）",
                     "persona": PERSONA, "base": BASE,
                     "models": MODELS, "note": "plans/250 P1"},
            "stats": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0},
            "votes": []}


def report(doc: dict) -> int:
    import statistics as st

    forms = {}
    for v in doc["votes"]:
        if not isinstance(v.get("score_a"), (int, float)) or not isinstance(v.get("score_b"), (int, float)):
            continue
        forms.setdefault((v["model"], v["form"]), []).append(v)

    print("%-14s %-8s %5s %7s %7s %8s %9s" % ("model", "form", "n", "P(左胜)", "偏置pp", "换序一致", "Δitem SD"))
    summary = {}
    for (model, form), vs in sorted(forms.items()):
        # 位置偏置：按「左」位得高分的票占比（平局算 0.5）
        left_win = 0.0
        for v in vs:
            sl = v.get("score_left")
            sr = v.get("score_right")
            if not isinstance(sl, (int, float)) or not isinstance(sr, (int, float)):
                sl, sr = (v["score_a"], v["score_b"]) if v["order"] == 0 else (v["score_b"], v["score_a"])
            left_win += 1.0 if sl > sr else (0.5 if sl == sr else 0.0)
        p_left = left_win / len(vs)
        # 换序一致：同一 item 两个顺序下，a−b 的符号是否相同
        byitem = {}
        for v in vs:
            byitem.setdefault(v["item"], {})[v["order"]] = v["score_a"] - v["score_b"]
        both = [x for x in byitem.values() if 0 in x and 1 in x]
        same = sum(1 for x in both if (x[0] > 0) == (x[1] > 0) and x[0] != 0 and x[1] != 0)
        cons = (same / len(both)) if both else float("nan")
        deltas = [st.mean([x[0], x[1]]) for x in both]
        sd = st.pstdev(deltas) if len(deltas) > 1 else 0.0
        print("%-14s %-8s %5d %7.3f %+7.1f %8.3f %9.3f"
              % (model, form, len(vs), p_left, (p_left - 0.5) * 100, cons, sd))
        summary[(model, form)] = {"n": len(vs), "p_left": round(p_left, 3),
                                  "bias_pp": round((p_left - 0.5) * 100, 1),
                                  "order_consistency": None if cons != cons else round(cons, 3),
                                  "delta_sd": round(sd, 3)}

    print("\n=== 判据（plans/250 §三）===")
    verdict = {}
    for model in MODELS:
        rows = {f: s for (m, f), s in summary.items() if m == model}
        if not rows:
            continue
        bias_ok = all(abs(s["bias_pp"]) <= 15 for s in rows.values())
        cons_vals = [s["order_consistency"] for s in rows.values() if s["order_consistency"] is not None]
        cons_ok = bool(cons_vals) and all(c >= 0.70 for c in cons_vals)
        sd_ok = all(s["delta_sd"] >= 0.05 for s in rows.values())
        passed = bias_ok and cons_ok and sd_ok
        verdict[model] = {"C1_bias_ok": bias_ok, "C2_consistency_ok": cons_ok,
                          "C2_sd_ok": sd_ok, "pass": passed}
        print("  %-12s C1(位置<=15pp)=%-5s C2(一致>=0.70)=%-5s C2(SD>=0.05)=%-5s ⇒ %s"
              % (model, bias_ok, cons_ok, sd_ok, "✅ 可用" if passed else "❌ 不可用"))
    doc["summary"] = {("%s|%s" % k): v for k, v in summary.items()}
    doc["verdict"] = verdict
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s（%d 票）" % (OUT.name, len(doc["votes"])))
    return 0


def main(argv: list[str]) -> int:
    doc = load()
    if "--report" in argv:
        return report(doc)

    models = MODELS
    if "--models" in argv:
        models = [x.strip() for x in argv[argv.index("--models") + 1].split(",") if x.strip()]

    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 凭据文件里没有 WHU_ACTIVITY_API_KEY —— 拒绝运行")
        return 2
    if "Bearer" in key:
        key = key.split("Bearer", 1)[1].strip()

    items = json.loads(ITEMS.read_text(encoding="utf-8"))["forms"]
    jobs = []
    for model in models:
        for form, d in items.items():
            for it in d["items"]:
                for order in (0, 1):
                    if any(v["model"] == model and v["form"] == form and v["item"] == it["id"]
                           and v["order"] == order for v in doc["votes"]):
                        continue
                    jobs.append((model, form, it, order))
    print("待跑 %d 次（模型 %s；人设 %s）\n" % (len(jobs), ",".join(models), PERSONA))

    system = J.PERSONAS[PERSONA][1]      # PERSONAS 是 (标签, 系统词) 元组
    for n, (model, form, it, order) in enumerate(jobs, 1):
        user, la, ra = J.build_user(it, order)
        content, usage, err = call(model, key, system, user)
        if err:
            print("[%3d/%3d] %s %s %s order=%d —— 失败：%s" % (n, len(jobs), model, form, it["id"], order, err[:140]))
            continue
        sa, sb = J.parse_scores(content)
        sl, sr = (sa, sb) if order == 0 else (sb, sa)
        doc["votes"].append({"model": model, "form": form, "item": it["id"], "persona": PERSONA,
                             "order": order, "a": la, "b": ra,
                             "score_a": sa, "score_b": sb,
                             "score_left": sl, "score_right": sr,
                             "raw": content[:1200]})
        doc["stats"]["calls"] += 1
        doc["stats"]["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
        doc["stats"]["completion_tokens"] += int(usage.get("completion_tokens") or 0)
        print("[%3d/%3d] %s %s %s order=%d → 甲=%.1f 乙=%.1f" % (n, len(jobs), model, form, it["id"], order, sa, sb))
        if n % 10 == 0:
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(PACE)

    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n累计 %d 票，已落盘 %s" % (len(doc["votes"]), OUT.name))
    return report(doc)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
