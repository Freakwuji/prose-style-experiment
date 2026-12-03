# -*- coding: utf-8 -*-
"""人评页自检：盲性 + 段评框 + 兜底映射（h6 那次漏掉的 bug 要在这里被拦住）。

用法：python -X utf8 code/check_eval_page.py h7
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MIN_TEXT = 500          # 每组每侧至少 500 汉字，防止裁剪 bug 产出空段


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "h7"
    p = ROOT / "cloudbase" / "site" / "eval" / tag / "index.html"
    if not p.exists():
        print("!! 页面不存在：%s" % p)
        return 1
    t = p.read_text(encoding="utf-8")
    fails = []

    # ① 盲性：臂名取自答案键（不硬编码），并把题面从待扫文本里剔掉——
    #    「哪一段更像是真人作家写的」里本来就有「真人」二字，不是泄漏。
    kp = ROOT / "results" / "eval_keys" / ("%s.json" % tag)
    arms = set()
    if kp.exists():
        for v in json.loads(kp.read_text(encoding="utf-8")).values():
            arms.update(v.values())
    q = re.search(r'"question": "([^"]*)"', t)
    scan = t.replace(q.group(1), "") if q else t
    hit = sorted(w for w in arms if w and w in scan)
    print("① 盲性（臂名取自 %s.json，已剔除题面）：%s" % (
        tag, "通过" if not hit else "失败 → %s" % hit))
    if hit:
        fails.append("臂名泄漏")

    # ② 段评框：页面是「一组一渲染」的模板，源码里只有甲乙两个框，组数由数据决定
    n_box = t.count('class="sidenote"')
    sides = set(re.findall(r'data-side="([^"]+)"', t))
    print("② 段评模板：%d 个框，侧标 %s（每组渲染一对）" % (n_box, sorted(sides)))
    if n_box != 2 or sides != {"甲", "乙"}:
        fails.append("段评模板不对")

    has_fix = "note_a:((a.notes" in t
    print("③ 交卷兜底带段评：%s" % ("通过" if has_fix else "失败（done() 又丢了 notes）"))
    if not has_fix:
        fails.append("兜底映射缺 note_a/note_b")

    pairs = re.findall(r'"id": "(p\d+)", "a": \{"text": "(.*?)"\}, "b"', t)
    print("④ 文本装载：%d 组" % len(pairs))
    if not pairs:
        fails.append("正文没装进页面")
    for pid, a in pairs:
        # 粗略量级检查：面板里应当是「几百字」而不是空串或整篇
        n = len(re.sub(r"\\n", "", a))
        if n < MIN_TEXT:
            fails.append("%s 甲侧过短（%d 字符）" % (pid, n))
    print("   各组甲侧字符数：%s" % ", ".join(
        "%s=%d" % (pid, len(re.sub(r"\\n", "", a))) for pid, a in pairs))

    print("\n结论：%s" % ("自检通过" if not fails else "有问题 → " + "；".join(fails)))
    return 0 if not fails else 2


if __name__ == "__main__":
    raise SystemExit(main())
