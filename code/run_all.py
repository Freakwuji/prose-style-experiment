# -*- coding: utf-8 -*-
"""R308 一键复现入口：从零跑到一页纸。

依次执行：
  1) code/regress.py --json        四条管线重算，与存档比对（回归门）
  2) code/style_fingerprint.py     指纹基线（若需要重算）
  3) code/pipeline_v4.py --json    收官管线 v4
  4) code/ledger_page.py --write   生成 plans/172 一页纸
  5) code/ledger_verify.py         逐条回读校验

用法：python -X utf8 code/run_all.py [--fast]
      --fast 跳过第 2、3 步（只用存档），只跑回归门 + 总账校验。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PY = sys.executable


def run(script: str, *args: str) -> int:
    cmd = [PY, "-X", "utf8", str(ROOT / "code" / script), *args]
    print("\n$ " + " ".join(cmd))
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    tail = [ln for ln in (p.stdout or "").strip().splitlines() if ln.strip()][-6:]
    for ln in tail:
        print("   " + ln)
    if p.returncode != 0:
        err = [ln for ln in (p.stderr or "").strip().splitlines() if ln.strip()][-6:]
        for ln in err:
            print("   ! " + ln)
    return p.returncode


def main() -> int:
    fast = "--fast" in sys.argv
    steps = [("regress.py", "--json")]
    if not fast:
        steps += [("pipeline_v4.py", "--json")]
    steps += [("ledger_page.py", "--write"), ("ledger_verify.py", ""),
              ("judge_precheck.py", "--selftest"), ("claims.py", "--check"),
              ("claims.py", "--render")]
    rc = {}
    for script, flag in steps:
        rc[script] = run(script, flag) if flag else run(script)
    print("\n== 汇总")
    ok = True
    for k, v in rc.items():
        print("   %-18s %s" % (k, "OK" if v == 0 else "FAIL(%d)" % v))
        ok = ok and v == 0
    print("\n%s" % ("全绿：一页纸可直接视为当前状态。" if ok else "有失败项，先修再引用数字。"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
