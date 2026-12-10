# -*- coding: utf-8 -*-
"""一键闸门（`A617`）：六层交付校验合成**一条命令**，只给一行总判 + 退出码。

原来复现要按顺序敲九条命令（`plans/961` 的复现块），任何一条忘记跑都等于没校验。
本脚本把它们串起来，输出是**确定性**的（不含时间戳、不含耗时），所以全绿时重复运行
字节完全一致——`qa_truthguard` 会据此跳过写盘，不会制造脏文件。

层次与脚本（顺序固定，前层失败也继续跑完后层，便于一次看全）：

    ⓪a 真值完整性      code/qa_truthintegrity964.py     172 个被引真值：存在 / 已入库 / 未被后批覆写
    ⓪b 稿件层完整性    code/qa_manuscript965.py          540 份交付稿件全部已入库且与已提交一致
    ⓪c 引用完整性      code/qa_refintegrity966.py        被引代码脚本 + 被引 plans 编号
    ⓪d 真值删除审计    code/qa_truthindex.py            入库清单快照里 0 删除（守卫不拦删除的补丁）
    ①  数字存在性      code/qa_audit959.py               文档里每个数字都能溯源（unexplained=0）
    ②  断言级闸门      code/qa_claimgate962.py           13 条对外结论逐条复核 + D0/D1/D2
    ③  纪律收口        code/qa_closeout926.py            18 项纪律自查

用法：
    python -X utf8 code/qa_gate_all.py            # 六层全跑（约 5–7 分钟，0 calls），**默认不落盘**
    python -X utf8 code/qa_gate_all.py --json     # 同上，并把本次读数写入 results/qa_gate_all.json
    python -X utf8 code/qa_gate_all.py --fast     # 只跑 ⓪a/⓪b/⓪c/⓪d（秒级，心跳哨兵用）
    python -X utf8 code/qa_gate_all.py --list     # 只列层次与脚本

为什么默认不落盘：`results/qa_gate_all.json` 被活文档引用 ⇒ 会进 ⓪a 真值清单；若每次运行都重写它，
它自己就会天天变成「已被后批覆盖」的脏真值，一键闸门永远红。落盘只在**要留证据时**显式加 `--json`。

退出码：0 = 全绿；1 = 有层失败；2 = 有脚本缺失。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.getcwd()
OUT = os.path.join(ROOT, "results", "qa_gate_all.json")

GATES = [
    ("0a", "真值完整性", "code/qa_truthintegrity964.py", ("判据", "缺失", "未入库", "覆盖")),
    ("0b", "稿件层完整性", "code/qa_manuscript965.py", ("判据", "判据 V3", "已入库")),
    ("0c", "引用完整性", "code/qa_refintegrity966.py", ("判据", "悬空")),
    ("0d", "真值删除审计", "code/qa_truthindex.py", ("判据 V5", "删除")),
    ("1", "数字存在性", "code/qa_audit959.py", ("总判", "unexplained")),
    ("2", "断言级闸门", "code/qa_claimgate962.py", ("D2", "D1", "失败")),
    ("3", "纪律收口", "code/qa_closeout926.py", ("项检查", "失败")),
]


def run_one(script, keys):
    """跑一层，返回 (exit, verdict)。verdict = 命中关键词的最后一行（去空白）。"""
    if not os.path.exists(os.path.join(ROOT, script)):
        return 2, "脚本缺失：%s" % script
    r = subprocess.run([sys.executable, "-X", "utf8", script], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    verdict = ""
    for l in reversed(lines):
        if any(k in l for k in keys):
            verdict = l
            break
    if not verdict and lines:
        verdict = lines[-1]
    tail = (r.stderr or "").strip().splitlines()
    if r.returncode != 0 and tail:
        verdict = (verdict + " ｜ stderr: " + tail[-1])[:400]
    return r.returncode, verdict[:400]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__)
        return 0
    if "--list" in args:
        for gid, name, script, _ in GATES:
            print("  %-3s %-12s %s" % (gid, name, script))
        return 0
    fast = "--fast" in args
    gates = [g for g in GATES if (not fast or g[0].startswith("0"))]

    rows = []
    bad = 0
    missing = 0
    for gid, name, script, keys in gates:
        code, verdict = run_one(script, keys)
        if code == 2:
            missing += 1
        if code != 0:
            bad += 1
        flag = "✅" if code == 0 else ("⛔" if code == 2 else "❌")
        rows.append({"id": gid, "name": name, "script": script, "exit": code, "verdict": verdict})
        print("%s %-3s %-10s exit=%d ｜ %s" % (flag, gid, name, code, verdict))

    ok = bad == 0 and missing == 0
    out = {"ok": ok, "fast": fast, "gates": rows}
    action = "未写（默认不落盘：本文件被活文档引用，天天重写会把它变成脏真值）"
    if "--json" in args:
        try:
            sys.path.insert(0, os.path.join(ROOT, "code"))
            from qa_truthguard import save_json
            action = save_json(OUT, out, force=True, tag="gate-rerun")   # 测量类：按本次实际读数写
        except Exception as e:                                # 守卫不可用不应掩盖总判
            with open(OUT, "w", encoding="utf-8", newline="") as fh:
                fh.write(json.dumps(out, ensure_ascii=False, indent=1))
            action = "write（直接写，守卫异常：%s）" % e

    print("总判：%s ｜ %d 层全绿 ｜ 失败 %d ｜ 缺失 %d ｜ 读数 %s（%s）"
          % ("✅ 全绿" if ok else "❌ 未通过", sum(1 for r in rows if r["exit"] == 0),
             bad - missing, missing, os.path.relpath(OUT, ROOT).replace("\\", "/"), action))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
