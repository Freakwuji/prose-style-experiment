# -*- coding: utf-8 -*-
"""D1 判官档案化：每次判官实验的「输入 / prompt / 输出 / 元信息」四件套快照入库。

判官用的是活动 key（有有效期），事后无法重跑，所以必须留档。本工具：
  python -X utf8 code/judge_snapshot.py --name abs --input results/judge_abs_inputs.json \
      --output results/judge_abs.json [--prompt "prompt 全文或文件路径"]

产出 `results/snapshots/<name>/`：
  input.json   判官看到的全部输入（原样复制）
  output.json  判官原始输出（原样复制）
  prompt.txt   提示词全文（缺失时写 UNRECORDED 并记入 meta.issues）
  meta.json    sha256（输入/输出/prompt）、条目数、时间、缺失项

另可 `--audit`：扫描已知判官结果，列出哪些缺 prompt/输入，生成 `results/snapshot_audit.json`。
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
SNAP = R / "snapshots"
TZ = timezone(timedelta(hours=8))

KNOWN = [("abs", "judge_abs_inputs.json", "judge_abs.json"),
         ("form", None, "judge_form.json"),
         ("persona", None, "judge_persona.json"),
         ("combo", None, "judge_combo.json"),
         ("vs_metrics", None, "judge_vs_metrics.json")]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else "MISSING"


def snapshot(name: str, inp: Path | None, outp: Path, prompt: str | None) -> dict:
    d = SNAP / name
    d.mkdir(parents=True, exist_ok=True)
    issues = []
    if inp and inp.exists():
        shutil.copy2(inp, d / "input.json")
    else:
        issues.append("输入文件缺失（判官输入未留档：违规，以后必须留）")
    if outp.exists():
        shutil.copy2(outp, d / "output.json")
    else:
        issues.append("输出文件缺失")
    if prompt:
        (d / "prompt.txt").write_text(prompt, encoding="utf-8", newline="")
    else:
        (d / "prompt.txt").write_text("UNRECORDED\n", encoding="utf-8", newline="")
        issues.append("提示词未记录（历史遗留，无法补齐）")
    meta = {"name": name, "created_at": datetime.now(TZ).isoformat(timespec="seconds"),
            "sha256_16": {"input": sha(d / "input.json"), "output": sha(d / "output.json"),
                          "prompt": hashlib.sha256(
                              (d / "prompt.txt").read_text(encoding="utf-8").encode()).hexdigest()[:16]},
            "issues": issues}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                 encoding="utf-8", newline="")
    return meta


def main() -> int:
    if "--audit" in sys.argv:
        rows = []
        for name, inp, outp in KNOWN:
            d = SNAP / name
            rows.append({"name": name,
                         "snapshot_exists": (d / "meta.json").exists(),
                         "input_recorded": bool(inp and (R / inp).exists()),
                         "prompt_recorded": (d / "prompt.txt").exists()
                         and "UNRECORDED" not in (d / "prompt.txt").read_text(encoding="utf-8"),
                         "output_present": (R / outp).exists()})
        (R / "snapshot_audit.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                               encoding="utf-8", newline="")
        print("== D1 判官档案审计")
        for r in rows:
            print("   %-11s 快照%s｜输入%s｜prompt%s｜输出%s"
                  % (r["name"], "有" if r["snapshot_exists"] else "无",
                     "有" if r["input_recorded"] else "**缺**",
                     "有" if r["prompt_recorded"] else "**缺**",
                     "有" if r["output_present"] else "缺"))
        miss = [r["name"] for r in rows if not r["prompt_recorded"]]
        print("\n   prompt 未记录：%s ⇒ 这些判官实验**不可复现**，只能引用汇总。" % ("、".join(miss) or "无"))
        print("→ results/snapshot_audit.json")
        return 0

    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--input")
    ap.add_argument("--output", required=True)
    ap.add_argument("--prompt")
    a = ap.parse_args()
    prompt = a.prompt
    if prompt and Path(prompt).exists():
        prompt = Path(prompt).read_text(encoding="utf-8")
    meta = snapshot(a.name, R / a.input if a.input else None, R / a.output, prompt)
    print("== 快照写入 results/snapshots/%s" % a.name)
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
