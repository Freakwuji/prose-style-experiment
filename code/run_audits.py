"""把五个审计脚本的输出落盘存档（零生成，重跑一次）。

背景：`plans/11` 里每个数字都能复算，但复算结果只往 stdout 打印、事后无存档（docs/trace.md §五 的缺口）。
本脚本跑一遍五个 audit_*，把 stdout 原样存到 results/audit/<name>.txt，并写一份索引 results/audit/_index.json
（含脚本 sha256、开始/结束时间、退出码、行数），使任何一个数字都有机器可复核的落点。

用法：
    python code/run_audits.py            # 全部跑
    python code/run_audits.py peers bias # 只跑指定几支
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "code"
OUT = ROOT / "results" / "audit"

SCRIPTS = {
    "bias": "audit_bias.py",
    "validity": "audit_validity.py",
    "decomp": "audit_decomp.py",
    "variants": "audit_metric_variants.py",
    "peers": "audit_peers.py",
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    want = [a for a in sys.argv[1:] if not a.startswith("-")] or list(SCRIPTS)
    unknown = [w for w in want if w not in SCRIPTS]
    if unknown:
        print(f"unknown: {unknown}; choose from {list(SCRIPTS)}")
        return 2

    index = {"generated": datetime.now().isoformat(timespec="seconds"), "python": sys.version.split()[0], "runs": []}
    for key in want:
        script = CODE / SCRIPTS[key]
        t0 = time.time()
        print(f"[run] {SCRIPTS[key]} ...", flush=True)
        p = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), capture_output=True)
        dt = time.time() - t0
        text = p.stdout.decode("utf-8", "replace")
        err = p.stderr.decode("utf-8", "replace")
        dest = OUT / f"{key}.txt"
        header = (
            f"# {SCRIPTS[key]} — archived {datetime.now().isoformat(timespec='seconds')}\n"
            f"# exit={p.returncode}  elapsed={dt:.1f}s  sha256={hashlib.sha256(script.read_bytes()).hexdigest()[:16]}\n"
            f"# 复现: python code/{SCRIPTS[key]}\n\n"
        )
        dest.write_text(header + text + (("\n\n[stderr]\n" + err) if err.strip() else ""), encoding="utf-8")
        index["runs"].append(
            {
                "key": key,
                "script": f"code/{SCRIPTS[key]}",
                "script_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
                "output": f"results/audit/{key}.txt",
                "exit": p.returncode,
                "elapsed_s": round(dt, 1),
                "lines": text.count("\n") + 1,
                "at": datetime.now().isoformat(timespec="seconds"),
            }
        )
        print(f"      exit={p.returncode} {dt:.1f}s -> {dest.relative_to(ROOT)} ({len(text)} bytes)", flush=True)

    (OUT / "_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = sum(1 for r in index["runs"] if r["exit"] != 0)
    print(f"\narchived {len(index['runs'])} runs, {bad} non-zero exit -> results/audit/_index.json")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
