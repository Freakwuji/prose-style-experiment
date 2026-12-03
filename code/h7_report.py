# -*- coding: utf-8 -*-
"""收卷即出结论：一次调用给出「人评结果 + 与预注册仪器预测的对照」。

用法：
  python -X utf8 code/h7_report.py --tag h7          # 收卷后正式跑
  python -X utf8 code/h7_report.py --tag h6          # 用 h6 的既有数据自检（应当复现 12:2 / 6:8）

做的事：
  1. 从库读判断，按 tag 的 keys 还原臂名（甲乙→a/b 由 ord 决定），出每题票数；
  2. 精确二项检验（题级 + 评者级），给出 Wilson 区间；
  3. 若存在 pre-registered 快照（results/<tag>_snapshot.json），逐对比较「仪器认为更像人」
     与人评多数是否一致；p2 的仪器侧按 plans/70 作废（人类侧样本出界）；
  4. 写 results/<tag>_report.json 并打印收工报告可用的段落。

只读数据库，不写任何表。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of                     # noqa: E402
from h6_summary import binom_two_sided, fmt_p, wilson, resolve   # noqa: E402

# plans/70：p2 的人类侧（真人-s4）对话占比 64.1%，在 H 池 P90 之外 ⇒ 仪器侧作废
VOID_INSTRUMENT = {"h7": {"p2": "人类侧样本出界（对话 64.1% > 池 P90 47.9%），仪器侧不作数"}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="h7")
    ap.add_argument("--json", default=None)
    ap.add_argument("--snapshot", default=None, help="预注册快照路径；省略则用 results/<tag>_snapshot.json")
    ap.add_argument("--spec", default=None, help="spec 路径覆盖（预演/夹具用）")
    ap.add_argument("--keys", default=None, help="keys 路径覆盖（预演/夹具用）")
    a = ap.parse_args()
    tag = a.tag
    out_json = ROOT / (a.json or f"results/{tag}_report.json")

    spec_path = Path(a.spec) if a.spec else ROOT / "results" / "eval_specs" / f"{tag}.json"
    keys_path = Path(a.keys) if a.keys else ROOT / "results" / "eval_keys" / f"{tag}.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    keys = json.loads(keys_path.read_text(encoding="utf-8"))
    items = [p["id"] for p in spec["pairs"]]
    arms = {pid: (keys[pid]["a"], keys[pid]["b"]) for pid in items}

    rows = rows_of(f"select uid, item, pick, ord from eval_answers where tag = '{tag}'")
    print("【%s】判断 %d 条" % (tag, len(rows)))
    if not rows:
        print("还没有人提交。页面：/eval/%s/" % tag)
        return 0

    per_item = {pid: {} for pid in items}
    voters = set()
    for r in rows:
        pid, pick = r["item"], r["pick"]
        if pid not in per_item:
            continue
        voters.add(r["uid"])
        # ord 在库里是字符串 '0'/'1'，必须转 int（否则 resolve 会当成 ord=1，导致甲乙整体颠倒）
        ordv = int(r["ord"]) if r.get("ord") is not None else 0
        arm = resolve(keys, pid, pick, ordv)
        per_item[pid][arm] = per_item[pid].get(arm, 0) + 1

    print("\n每题票数：")
    for pid in items:
        A, B = arms[pid]
        va, vb = per_item[pid].get(A, 0), per_item[pid].get(B, 0)
        print("  %-3s %-6s %2d : %-6s %2d" % (pid, A, va, B, vb))

    # 配对：默认 p1+p2 与 p3+p4（与 plans/62 的设计一致；可被 spec 覆盖）
    pairs = spec.get("pairs_of_pairs") or [["p1", "p2"], ["p3", "p4"]]
    print("\n配对检验（精确二项，双侧 H0=50%）：")
    ptable = []
    for i, grp in enumerate(pairs, 1):
        # 每个配对里「后一臂」定义为该配对第一题 b 侧的臂名（plans/62 的既有约定）
        A0, B0 = arms[grp[0]]
        back = B0
        k = n = 0
        for pid in grp:
            A, B = arms[pid]
            vb = per_item[pid].get(back, 0)
            va = sum(v for arm, v in per_item[pid].items() if arm != back)
            k += vb
            n += va + vb
        p = binom_two_sided(k, n) if n else float("nan")
        lo, hi = wilson(k, n) if n else (float("nan"), float("nan"))
        ptable.append({"pair": i, "items": grp, "back_arm": back, "back": k, "front": n - k,
                       "n": n, "p": None if n == 0 else round(p, 5),
                       "back_share": None if not n else round(100.0 * k / n, 1),
                       "wilson": [round(lo, 1), round(hi, 1)] if n else None})
        print("  配对%d（%s vs 其他，%s 为后一臂）：%d : %d，p=%s，%s 占 %.1f%% [Wilson %.1f–%.1f]" % (
            i, back, back, k, n - k, fmt_p(p) if n else "—", back,
            100.0 * k / n if n else 0, lo, hi))

    # 与预注册仪器预测对照
    snap_path = Path(a.snapshot) if a.snapshot else ROOT / "results" / f"{tag}_snapshot.json"
    compare = []
    if snap_path.exists():
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        preds = snap.get("predictions") or {}
        void = VOID_INSTRUMENT.get(tag, {})
        print("\n与预注册仪器预测对照：")
        for pid in items:
            pv = preds.get(pid) or {}
            pick = pv.get("arm") or pv.get("like_human") or pv.get("更像人") or "?"
            A, B = arms[pid]
            va, vb = per_item[pid].get(A, 0), per_item[pid].get(B, 0)
            human = A if va > vb else (B if vb > va else "平")
            if pick in {"平", "?", ""}:
                verdict = "仪器判平，人评" + ("也平" if human == "平" else "有方向（%s）" % human)
            elif human == "平":
                verdict = "人评打平，仪器倾向 %s" % pick
            else:
                verdict = "✅ 一致" if pick == human else "❌ 相反"
            note = void.get(pid)
            if note:
                verdict += "｜仪器侧作废：" + note
            compare.append({"item": pid, "instrument": pick, "human": human,
                            "verdict": verdict, "void": note})
            print("  %-3s 仪器→%-6s 人评→%-6s %s" % (pid, pick, human, verdict))
        agree = sum(1 for c in compare if c["verdict"].startswith("✅"))
        decidable = [c for c in compare if not c["void"] and c["instrument"] not in {"平", "?", ""}]
        print("\n  显著可判的对数：%d；仪器判对 %d" % (len(decidable), agree))

    result = {"tag": tag, "n_rows": len(rows), "n_voters": len(voters),
              "per_item": per_item, "arms": arms, "pairs": ptable, "compare": compare}
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % out_json.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
