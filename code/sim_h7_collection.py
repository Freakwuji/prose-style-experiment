# -*- coding: utf-8 -*-
"""h7 收卷预演：往库里灌一批「模拟评者」判断，跑通 h7_report，然后把它们删干净。

为什么做：`plans/78` 只用 h6 的历史数据自检过（读路径），**写路径 + 空表以外的分支**从未在 h7 上跑过。
预演覆盖：插入 → 读回 → 甲乙还原 → 配对检验 → 与预注册预测对照 → 清理。

安全：
- 用独立 tag `h7sim`，uid 以 `sim` 开头；
- 结束时 `DELETE ... WHERE tag='h7sim'` 并**校验剩余 0 行**；
- 只碰 `eval_answers`，不碰 `eval_annotations`。

玩法：模拟 7 位评者，其中 5 位「多数按仪器预测投」，2 位反着投（模拟真实世界的不一致）。

用法：python -X utf8 code/sim_h7_collection.py [--keep]
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of, run_sql     # noqa: E402

TAG = "h7sim"
SPEC = ROOT / "results" / "eval_specs" / "h7.json"
KEYS = ROOT / "results" / "eval_keys" / "h7.json"
SNAP = ROOT / "results" / "h7_snapshot.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留模拟行（默认删掉）")
    ap.add_argument("--n", type=int, default=7)
    a = ap.parse_args()

    keys = json.loads(KEYS.read_text(encoding="utf-8"))
    snap = json.loads(SNAP.read_text(encoding="utf-8"))
    preds = snap["predictions"]

    # 0) 先清掉可能残留的预演数据
    run_sql(f"delete from eval_answers where tag = '{TAG}'")

    rnd = random.Random(2026)
    rows = []
    for i in range(a.n):
        uid = "sim%02d" % (i + 1)
        follow = i < 5          # 前 5 位多数跟仪器，后 2 位反着来
        for pid in ("p1", "p2", "p3", "p4"):
            arm = preds[pid]["arm"]
            if arm == "平":
                arm = keys[pid]["a"] if rnd.random() < 0.5 else keys[pid]["b"]
            if not follow and rnd.random() < 0.7:
                arm = keys[pid]["b"] if arm == keys[pid]["a"] else keys[pid]["a"]
            side = "a" if keys[pid]["a"] == arm else "b"
            ordv = 0 if rnd.random() < 0.5 else 1     # 0: 甲=a；1: 甲=b
            pick = ("甲" if side == "a" else "乙") if ordv == 0 else ("乙" if side == "a" else "甲")
            rows.append((uid, pid, pick, ordv))
    print("准备插入 %d 位评者 × 4 题 = %d 行（tag=%s）" % (a.n, len(rows), TAG))

    vals = ",".join("('%s','%s','%s','%s',%d)" % (TAG, u, p, pk, o) for u, p, pk, o in rows)
    run_sql("insert into eval_answers(tag, uid, item, pick, ord) values " + vals)
    got = rows_of(f"select count(*) as n from eval_answers where tag = '{TAG}'")
    n_ins = int(got[0]["n"])
    print("插入后库内 %d 行" % n_ins)

    # 跑正式报告脚本（spec/keys 用 h7 的，tag 用 h7sim）
    cmd = [sys.executable, "-X", "utf8", str(ROOT / "code" / "h7_report.py"),
           "--tag", TAG, "--spec", str(SPEC), "--keys", str(KEYS),
           "--snapshot", str(SNAP), "--json", str(ROOT / "results" / f"{TAG}_report.json")]
    print("\n$ " + " ".join(Path(c).name if c.endswith(".py") else c for c in cmd))
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(p.stdout[-2200:])
    if p.returncode != 0:
        print("报告脚本失败：\n" + p.stderr[-1500:])

    ok = 0
    checks = [
        ("库内行数 = 期望", n_ins == len(rows)),
        ("报告脚本退出码 0", p.returncode == 0),
        ("报告里出现配对检验", "配对检验" in p.stdout),
        ("报告里出现预测对照", "与预注册仪器预测对照" in p.stdout),
    ]
    for nm, c in checks:
        print(("  ok   " if c else "  FAIL ") + nm)
        ok += 1 if c else 0

    if not a.keep:
        run_sql(f"delete from eval_answers where tag = '{TAG}'")
        left = int(rows_of(f"select count(*) as n from eval_answers where tag = '{TAG}'")[0]["n"])
        print("\n清理后剩余 %d 行" % left)
        ok += 1 if left == 0 else 0
        checks.append(("清理干净", left == 0))
    else:
        print("\n（--keep：模拟行保留在 tag=%s，记得手动删）" % TAG)

    print("\n%d/%d 项通过" % (ok, len(checks)))
    return 0 if ok == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
