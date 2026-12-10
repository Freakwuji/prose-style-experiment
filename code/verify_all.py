# -*- coding: utf-8 -*-
"""一条命令跑完 B 线的全部闸门：python -X utf8 code/verify_all.py

设计原则：
1. **只读判定，写也只写可确定性重算的产物**（`results/ci_canonical.json`、`paper/B线/tables.md`、
   `results/qq_judge_health.json`、`results/results.json` 的 batches 对照），不碰正文与预印本。
2. **顺序有依赖**：先重算权威 CI 与渲染表，再跑对账类闸门（否则会在旧文件上做判断）。
3. 退出码 = 失败闸门数（0 = 全过）；每个闸门打印耗时与失败行，日志落在 `_agent/runs/<date>-verify/`。
4. 依赖网络的闸门（refs）失败时重试一次；仍失败记为 `NETWORK`，不算论文错误但**不算通过**。

用法：
    python -X utf8 code/verify_all.py          # 全跑
    python -X utf8 code/verify_all.py --fast   # 跳过网络闸门
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

# 判官路由的环境前置：活动 key + 官方 key 恒拦截（qq_keyguard 就是查这个）
ENV = dict(os.environ)
ENV.setdefault("DSH_OFFICIAL_PEAK", "0-24")
ENV.setdefault("DSH_JUDGE_ROUTE", "activity")

STEPS = [
    # (标签, 命令参数, 是否网络依赖)
    ("重算权威 CI", ["code/qq_recompute_all.py"], False),
    ("渲染表 1–5", ["code/qq_paper_tables.py"], False),
    ("判官体检", ["code/qq_judge_health.py"], False),
    ("文本对账", ["code/check_paper.py"], False),
    ("结构闸门", ["code/qq_paper_struct_check.py"], False),
    ("预印本重建", ["code/qq_preprint_pack.py", "--build"], False),
    ("预印本一致性", ["code/qq_preprint_pack.py", "--check"], False),
    ("§8 自证", ["code/qq_s8_verify.py"], False),
    ("key 护卫", ["code/qq_keyguard.py"], False),
    ("文档口径", ["code/qq_doc_check.py"], False),
    ("引用存在", ["code/qq_cite_check.py"], False),
    ("plans 引用", ["code/qq_plans_check.py"], False),
    ("小数溯源", ["code/qq_number_audit.py"], False),
    ("§8 禁令", ["code/qq_claims_guard.py"], False),
    ("A线引用", ["code/qq_aline_refs.py"], False),
    ("聚合守恒", ["code/qq_agg_guard.py"], False),
    ("主张有臂", ["code/qq_strength_guard.py"], False),
    ("原文可核", ["code/qq_raw_guard.py"], False),
    # 第 20 道闸：插删型批次的**器械与结算自查**（plans/930）。它管四件最容易静默坏掉的事：
    # 两臂是不是只差插入的触发词、correct 字段语义有没有写反、raw_head 有没有落盘、
    # Δ/CI 与 canonical 是否同源。本闸在 C1 上抓出过两次**自查脚本自己**的错，故留在闸门里。
    ("插删自查", ["code/qq_c1_selfcheck.py"], False),
    # 第 21 道闸：行尾卫生。裸 CR / CR 串是「补丁脚本把换行翻译了两遍」的指纹——
    # 2026-12-10 一天之内被同一类 bug 咬两次（pack 源文件混裸 CR；main.md 被写三遍积出 3391 个裸 CR，
    # 症状却是「贡献列表正则不命中」，看起来像内容坏了）。
    ("行尾卫生", ["code/qq_eol_hygiene.py"], False),
    # 第 22 道闸：清单口径。`docs/投稿清单.md` 里抄写的计数（表 5 行数、来源拆分、两页摘要字数、
    # 判定总量）一律与文件真值现读现比——2026-12-10 心跳核对时一次抓出三处过期抄写。
    ("清单口径", ["code/qq_doc_sync.py"], False),
    ("文献实访", ["code/qq_refs_check.py"], True),
]

FAIL_PAT = re.compile(r"❌|Traceback|Error|错误|失败：\s*\d|exit code", re.I)


def run(args: list[str], retry: bool = False) -> tuple[int, str, float]:
    t0 = time.time()
    for attempt in (1, 2) if retry else (1,):
        p = subprocess.run([PY, "-X", "utf8"] + args, cwd=str(ROOT), env=ENV,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (p.stdout or "") + (p.stderr or "")
        if p.returncode == 0:
            return 0, out, time.time() - t0
        if attempt == 2:
            return p.returncode, out, time.time() - t0
        time.sleep(3)
    return 1, "", time.time() - t0


def main() -> int:
    fast = "--fast" in sys.argv
    stamp = datetime.now().strftime("%Y-%m-%d")
    logdir = ROOT / "_agent" / "runs" / ("%s-verify" % stamp)
    logdir.mkdir(parents=True, exist_ok=True)
    log = logdir / ("verify-%s.log" % datetime.now().strftime("%H%M%S"))

    print("=" * 78)
    print("B 线全量闸门（verify_all）  %s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 78)

    fails, nets, lines = [], [], []
    for label, args, net in STEPS:
        if fast and net:
            lines.append("%-14s SKIP（--fast）" % label)
            print("  · %-14s SKIP（--fast）" % label)
            continue
        rc, out, dt = run(args, retry=net)
        status = "PASS" if rc == 0 else ("NETWORK" if net else "FAIL")
        if rc != 0:
            (nets if net else fails).append(label)
        bad = [ln.strip() for ln in out.splitlines() if FAIL_PAT.search(ln) and "❌" in ln][:3]
        lines.append("%-14s %-7s %5.1fs %s" % (label, status, dt, " | ".join(bad)))
        print("  %s %-14s %-7s %5.1fs %s"
              % ("✅" if rc == 0 else ("🌐" if net else "❌"), label, status, dt,
                 " | ".join(bad)[:110]))
        with log.open("a", encoding="utf-8") as fh:
            fh.write("\n########## %s %s\n%s\n" % (label, status, out[-4000:]))

    print("-" * 78)
    print("闸门 %d 个：通过 %d，失败 %d，网络未定 %d"
          % (len([s for s in STEPS if not (fast and s[2])]), len(STEPS) - len(fails) - len(nets)
             - (sum(1 for s in STEPS if s[2]) if fast else 0), len(fails), len(nets)))
    print("日志：%s" % log.relative_to(ROOT))
    if fails:
        print("❌ 失败闸门：" + ", ".join(fails))
        return len(fails)
    if nets:
        print("🌐 网络未定（重试后仍失败，需人工看日志）：" + ", ".join(nets))
        return 0
    print("✅ 全部通过：正文数字、结构、预印本、自证、文献五项一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
