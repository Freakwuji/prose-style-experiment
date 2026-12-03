# -*- coding: utf-8 -*-
"""段评字段自测：note_a / note_b 能不能真的落库、读回、清掉。

背景：段评框在这一轮才上线，库里的 note_a/note_b **一条真实数据都没有**。
用 selftest tag 做一次最小往返，证明三件事：字段能存中文长句、能按 tag 读回、能被清干净。
不碰任何真实 tag。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from make_board import rows_of, run_sql

TAG = "selftest-20261203"
A = "甲段自测：这一段像机器写的，主语跳来跳去" * 3      # 约 60 字，测长度
B = "乙段自测：这一段像人写的，没什么可挑"

run_sql("DELETE FROM eval_answers WHERE tag='%s'" % TAG)
run_sql(
    "INSERT INTO eval_answers(tag,uid,item,pick,ord,ms,note,note_a,note_b) "
    "VALUES ('%s','uSelftest1','p1','甲',0,1234,NULL,'%s','%s')" % (TAG, A, B)
)
row = rows_of("SELECT item,pick,ord,note_a,note_b FROM eval_answers WHERE tag='%s'" % TAG)
print("读回行数：", len(row))
ok = False
for r in row:
    print("  ", r)
    na, nb = r.get("note_a") or "", r.get("note_b") or ""
    print("  note_a 长度=%d 一致=%s" % (len(na), na == A))
    print("  note_b 长度=%d 一致=%s" % (len(nb), nb == B))
    ok = ok or (na == A and nb == B)
run_sql("DELETE FROM eval_answers WHERE tag='%s'" % TAG)
left = rows_of("SELECT id FROM eval_answers WHERE tag='%s'" % TAG)
print("清理后剩余：", len(left))
print("结论：%s" % ("字段可用，往返无损" if ok and not left else "有问题，见上"))
