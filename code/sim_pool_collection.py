# -*- coding: utf-8 -*-
"""池版收卷预演：证明 `eval_answers` 能接住 tag='pool'、item='vNNpKK' 的写入，
并把 `pool_report.py` 的读路径跑一遍，最后删干净。

为什么做：池版换了两个东西——① 一个 tag 下 200 个 item id；② 每人只答其中 10 组。
这和 h7 的「固定 4 题、人人相同」不同，**写路径与汇总口径都必须实际跑一次**。

安全：独立 tag `poolsim`、uid 以 `sim` 开头；结束 DELETE + 校验 0 行；只碰 eval_answers。

用法：python -X utf8 code/sim_pool_collection.py [--keep] [--n 8]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of, run_sql  # noqa: E402

TAG = "poolsim"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--n", type=int, default=8, help="模拟评者数")
    a = ap.parse_args()

    idx = json.loads((ROOT / "results" / "pool_index.json").read_text(encoding="utf-8"))["index"]
    keys = {}
    for f in (ROOT / "results" / "eval_keys").glob("pool_v*.json"):
        keys.update(json.loads(f.read_text(encoding="utf-8")))
    assert len(keys) == 200, len(keys)

    run_sql("delete from eval_answers where tag = '%s'" % TAG)
    rnd = random.Random(2026)
    picks = []
    for i in range(a.n):
        uid = "sim%02d" % (i + 1)
        v = (i % 20) + 1
        ids = ["v%02dp%02d" % (v, j) for j in range(1, 11)]
        for it in ids:
            k = keys[it]
            # 模拟「一半人偏好人类，一半人偏好机器」
            p_human = 0.5 if i % 2 == 0 else 0.35
            choose_human = rnd.random() < p_human
            human_side = "a" if k["a"] == "人类" else "b"
            pick = human_side if choose_human else ("b" if human_side == "a" else "a")
            ordv = rnd.randint(0, 1)
            # 页面里 ord 与甲乙侧的关系：ord 记录的是进入时的侧序
            picks.append((TAG, uid, it, pick, str(ordv)))
    sql = ("insert into eval_answers(tag,uid,item,pick,ord) values "
           + ",".join("('%s','%s','%s','%s','%s')" % p for p in picks))
    run_sql(sql)
    n = rows_of("select count(*) as c from eval_answers where tag='%s'" % TAG)
    print("插入 %d 行，读回 %s 行" % (len(picks), n[0]["c"]))

    # 读路径：pool_report 的汇总口径（此处只验 SQL → 解析 → 分装置聚合不抛错）
    rows = rows_of("select uid,item,pick,ord from eval_answers where tag='%s'" % TAG)
    from collections import Counter, defaultdict
    per = defaultdict(Counter)
    for r in rows:
        k = keys.get(r["item"])
        if not k:
            continue
        mach = "a" if k["a"] != "人类" else "b"
        per[k.get("a") if mach == "a" else k.get("b")][
            "机器" if (r["pick"] or "").lower() == mach else "人类"] += 1
    print("按装置聚合：" + "；".join("%s 机器%d/人类%d" % (d, c["机器"], c["人类"])
                                   for d, c in sorted(per.items())))

    if not a.keep:
        run_sql("delete from eval_answers where tag = '%s'" % TAG)
        left = rows_of("select count(*) as c from eval_answers where tag='%s'" % TAG)
        print("清理后剩 %s 行" % left[0]["c"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
