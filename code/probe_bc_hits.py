# -*- coding: utf-8 -*-
"""Bc 命中抽样：人锚 / N13 / 装置 各抽 15 条，看命中的是什么句型。

问题：`defect_axes.SUBJ` 只认人称代词（她他我你您它咱、小X、XX师傅），
**名词主语不算**。所以「柜面凉了」「灯还亮着」这类会被判成无主分句。
"""
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, "code")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import defect_axes as D
from build_pool_specs import human_anchors


def read(p):
    return p.read_text(encoding="utf-8-sig")


def hits(texts):
    out = []
    for t in texts:
        out.extend(D.detect(t)["hit"]["Bc"])
    return out


hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
n13 = [read(f) for f in sorted(Path("results/pool_200").glob("s*n13_*.md"))]
dev = [read(f) for t in ("r26", "r29", "r30") for f in sorted(Path("results/pool_n19", t).glob("s*c*.md"))]

random.seed(3)
for name, texts in [("人锚", hum), ("N13", n13), ("装置(110份)", dev)]:
    h = hits(texts)
    hz = sum(len(D.hz(t)) for t in texts)
    print("\n=== %s：%d 条（%.1f/千字，%d 字）" % (name, len(h), 1000.0 * len(h) / max(1, hz), hz))
    for s in random.sample(h, min(15, len(h))):
        print("   ", s)

# 命中的「首二字是否像名词」的粗判：首字属于常见名词性字表（人物/物件/处所/时间）
NOUNISH = set("柜窗门墙桌床椅灯雨雪风夜天人手脚眼脸头嘴声光车马桥河山地屋院楼厂房仓机箱屏板带饼纸布"
              "绳索钉锤刀碗杯盘壶绳桌椅板柜子玻璃塑料金属铁铜铝水管阀泵齿轮轴片条块根张幅")
for name, texts in [("人锚", hum), ("N13", n13), ("装置(110份)", dev)]:
    h = hits(texts)
    noun = sum(1 for c in h if c and c[0] in NOUNISH)
    print("%s：命中 %d 条里，首字像名词的 %d 条（%.0f%%）" % (name, len(h), noun, 100.0 * noun / max(1, len(h))))
