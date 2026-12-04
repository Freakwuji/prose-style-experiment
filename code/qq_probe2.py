# -*- coding: utf-8 -*-
"""R343 前置诊断 2：关掉思维链（effort=none + max_tokens=32）是不是判官退化的原因？

诊断 1 的结论：AA 同文 5/5 答「分不出」（会判），但 FLIP 换位 3/3 恒选「甲」
（内容无信号）——即它只判了「是否相同」，没做文风比较。
最可能的原因：`reasoning_effort="none"` + `max_tokens=32` 让它没有推理空间，
只能吐第一个选项。

本脚本对同一批 FLIP 对跑三种配置，看答案是否随内容移动：
  NONE   effort=none,  cap=32        （复现诊断 1，作为基线）
  DFLT   不带 effort 参数, cap=1024   （模型默认推理）
  HIGH   effort=high, cap=2048       （显式高推理）

判据（诊断用）：
  若某配置下 FLIP 两次指向**同一 arm**（same_arm）≥2/3，
  且不再恒选首位 ⇒ 该配置恢复了内容敏感性，正式实验改用该配置。

成本：约 3 配置 × 3 对 × 2 向 = 18 次调用（DEFAULT/HIGH 会带推理 token）。
用法：python -X utf8 code/qq_probe2.py [--only NONE|DFLT|HIGH]
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qq_judge as J                                       # noqa: E402

ITEMS = ROOT / "results" / "qq_items.json"
OUT = ROOT / "results" / "qq_probe2.json"

CONFIGS = {
    "NONE": {"effort": "none", "cap": 32},
    "DFLT": {"effort": None, "cap": 1024},
    "HIGH": {"effort": "high", "cap": 2048},
}


def call_cfg(key: str, system: str, user: str, cfg: dict) -> tuple[str, dict, str]:
    payload = {"model": J.MODEL, "temperature": 0, "max_tokens": cfg["cap"],
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    if cfg["effort"]:
        payload["reasoning_effort"] = cfg["effort"]
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(4):
        try:
            req = urllib.request.Request(
                J.API, data=body,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            msg = d["choices"][0]["message"]
            content = (msg.get("content") or "").strip()
            if content:
                return content, (d.get("usage") or {}), ""
            last = "empty_content"
        except Exception as e:                        # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            wait = 65.0 if "429" in str(e) else 4.0 * (k + 1)
            time.sleep(wait)
    return "", {}, last


def main() -> int:
    argv = sys.argv[1:]
    only = None
    if "--only" in argv:
        i = argv.index("--only")
        only = argv[i + 1] if i + 1 < len(argv) else None
    form = "qq_nq"
    if "--form" in argv:
        i = argv.index("--form")
        form = argv[i + 1] if i + 1 < len(argv) else "qq_nq"

    key = J.cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 3
    doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    system = J.PERSONAS["pe1"][1]
    q = J.QUESTION.split("\n")[0]
    out = []
    total_tok = 0

    for name, cfg in CONFIGS.items():
        if only and name != only:
            continue
        print(f"\n== 配置 {name}（effort={cfg['effort']} cap={cfg['cap']}）==")
        flips = []
        for sid in ("sc1", "sc3", "sc6"):
            it = next(x for x in doc["forms"][form]["items"] if x["id"] == sid)
            res = []
            for order, t1, t2 in ((0, it["text_a"], it["text_b"]),
                                  (1, it["text_b"], it["text_a"])):
                user = (f"【甲】\n{t1.strip()}\n\n【乙】\n{t2.strip()}\n\n"
                        f"{q}\n只输出『甲』或『乙』或『分不出』三者之一，不要解释：")
                t0 = time.time()
                content, usage, err = call_cfg(key, system, user, cfg)
                dt = time.time() - t0
                ans = J.parse(content)
                rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
                total_tok += int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
                res.append({"order": order, "answer": ans, "raw": content[:80],
                            "reasoning_tokens": rt, "sec": round(dt, 1), "err": err[:150]})
                print(f"   {sid} 序{order} → {ans:<4} reason_tok={rt:<5} {dt:5.1f}s"
                      + (f"  ✗{err[:60]}" if err else ""))
                time.sleep(1.5)
            chose_a = [res[0]["answer"] == "甲", res[1]["answer"] == "乙"]
            always_first = res[0]["answer"] == "甲" and res[1]["answer"] == "甲"
            flips.append({"item": sid, "answers": [res[0]["answer"], res[1]["answer"]],
                          "chose_a": chose_a, "same_arm": chose_a[0] == chose_a[1],
                          "always_first": always_first, "detail": res})

        same = sum(1 for f in flips if f["same_arm"])
        first = sum(1 for f in flips if f["always_first"])
        print(f"   → same_arm {same}/{len(flips)} ｜ 恒首位 {first}/{len(flips)}")
        out.append({"config": name, "settings": cfg, "flips": flips,
                    "same_arm": same, "always_first": first})

    print("\n== 汇总：哪个配置恢复了内容敏感性 ==")
    for o in out:
        ok = o["same_arm"] >= 2 and o["always_first"] < 2
        print(f"   {o['config']:<5} same_arm {o['same_arm']}/3 ｜ 恒首位 {o['always_first']}/3 "
              f"⇒ {'可用' if ok else '退化'}")

    out_path = OUT.with_name(f"qq_probe2_{form}.json")
    out_path.write_text(json.dumps({"tag": "qq_probe2", "form": form, "configs": out,
                                    "total_tokens": total_tok}, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(f"\n   合计约 {total_tok:,} tok → {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
