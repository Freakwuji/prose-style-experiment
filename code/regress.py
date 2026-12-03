# -*- coding: utf-8 -*-
"""R306 回归门：重算四条管线与指纹基线，与既有结果文件比对，任何漂移即 FAIL。

覆盖：
  指纹基线（R266）    vs results/style_fingerprint.json
  v2 删逗号（R272）   vs results/humanize.json
  v3 只合句（R277）   vs results/humanize_v3.json
  v4 收官（R296）     vs results/pipeline_v4.json
不覆盖（不可重算，属外部产物）：内容层改写稿 results/content_out_*（LLM 输出，只存档）

用法：python -X utf8 code/regress.py --json    # 退出码 0=全绿
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import humanize_ops as H              # noqa: E402
from humanize_eval import humanize2
from pipeline_v4 import v4            # noqa: E402
from style_fingerprint import feats   # noqa: E402

TOL = 0.002
KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def load(name):
    return json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))


def v3(t: str) -> str:
    from anaphora_ops import cap_run
    return cap_run(H.psplit(H.merge(t, 38.0, 2.8), 70.0), 85)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = load("judge_abs_inputs.json")["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    content = {}
    for p in sorted((ROOT / "results").glob("content_out_*.json")):
        if p.name.endswith("_all.json"):
            continue
        for it in json.loads(p.read_text(encoding="utf-8"))["items"]:
            content[it["rid"]] = it["text"]
    res = {"checks": [], "tol": TOL}

    def check(tag, key, got, want):
        ok = abs(got - want) <= TOL
        res["checks"].append({"group": tag, "key": key, "got": round(got, 4),
                              "want": round(want, 4), "ok": ok})
        return ok

    fp = load("style_fingerprint.json")["summary"]
    hf = [feats(t) for t in hum]
    bf = [feats(t) for t in mac]
    for k in KEYS:
        check("指纹", k + ".human", st.mean([x[k] for x in hf]), fp[k]["human"])
        check("指纹", k + ".machine", st.mean([x[k] for x in bf]), fp[k]["machine"])

    h3 = load("humanize_v3.json")
    v3f = [feats(v3(t)) for t in mac]
    for k in KEYS:
        check("v3", k, st.mean([x[k] for x in v3f]), h3["metric"][k]["after"])

    v4d = load("pipeline_v4.json")
    ctexts = [content[r] for r in sorted(content)]
    v4f = [feats(v4(t)) for t in ctexts]
    for k in KEYS:
        check("v4", k, st.mean([x[k] for x in v4f]), v4d["metric"][k]["v4"])

    hu = load("humanize.json")
    v2f = [feats(humanize2(t)) for t in mac]
    for k in KEYS:
        check("v2", k, st.mean([x[k] for x in v2f]), hu["metric"][k]["after"])

    print("== R306 回归门（容差 ±%.3f）" % TOL)
    group = None
    for c in res["checks"]:
        if c["group"] != group:
            group = c["group"]
            print("\n  [%s]" % group)
        print("    %-22s 重算 %8.4f｜存档 %8.4f｜%s"
              % (c["key"], c["got"], c["want"], "PASS" if c["ok"] else "**FAIL**"))
    bad = [c for c in res["checks"] if not c["ok"]]
    res["pass"] = len(res["checks"]) - len(bad)
    res["total"] = len(res["checks"])
    print("\n  %d/%d 通过%s" % (res["pass"], res["total"], "" if not bad else "；漂移项 %s" % bad))
    if a.json:
        (ROOT / "results" / "regress.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/regress.json")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
