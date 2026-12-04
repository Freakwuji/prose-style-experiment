# -*- coding: utf-8 -*-
"""P3 判官复核结果汇总：42/42 新语料上的六维绝对评分。

读 results/judge42/out_human.json 与 out_machine.json，按 key 对齐算每维
人/机均值、差值、AUC，并与旧 12 篇结论并排（旧值写在 OLD 里，注明来源）。

用法：python -X utf8 code/judge42_score.py [--json]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
OUT = R / "judge42"
DIMS = ("detail", "selection", "voice", "intent", "natural", "overall")
# 旧 12 篇语料的 named 组结论（results/judge_abs.json），仅用于并排展示
OLD = {"detail": (2.5, 4.25, 0.969), "selection": (2.58, 3.75, 0.927),
       "voice": (2.67, 4.0, 0.917), "intent": (3.08, 4.0, 0.854),
       "natural": (2.58, 3.67, 0.903), "overall": (5.25, 7.08, 0.972)}


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def load(p: Path):
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    return {x["id"]: x for x in d}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    H, M = load(OUT / "out_human.json"), load(OUT / "out_machine.json")
    if not H or not M:
        print("缺文件：out_human.json / out_machine.json 尚未生成")
        return 1
    print("== P3 判官复核（新 12+12，盲评，队列分离）")
    print("   %-10s %7s %7s %7s %8s │ %7s %7s %8s" % ("维度", "人", "机", "差值", "AUC", "旧人", "旧机", "旧AUC"))
    res = {}
    for d in DIMS:
        h = [H[k][d] for k in H if d in H[k]]
        m = [M[k][d] for k in M if d in M[k]]
        hh, mm = st.mean(h), st.mean(m)
        v = auc(m, h)
        oh, om, ov = OLD[d]
        print("   %-10s %7.2f %7.2f %+7.2f %8.3f │ %7.2f %7.2f %8.3f"
              % (d, hh, mm, mm - hh, v, oh, om, ov))
        res[d] = {"human": round(hh, 2), "machine": round(mm, 2),
                  "diff": round(mm - hh, 2), "auc": round(v, 3),
                  "old": {"human": oh, "machine": om, "auc": ov}}
    ov_new = res["overall"]["auc"]
    print("\n   overall：新 AUC %.3f（旧 .972）⇒ %s"
          % (ov_new, "旧结论成立" if ov_new > 0.85 else "旧结论在新语料上**减弱**"))
    print("   分数方向：1=不像人写，7=很像人写；机 > 人 表示判官更能识别机器稿的「人味」不足。")
    if a.json:
        (OUT / "score.json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                        encoding="utf-8", newline="")
        print("→ results/judge42/score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
