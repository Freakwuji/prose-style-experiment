# -*- coding: utf-8 -*-
"""判官调用落盘包装：**每一次判官响应都留原文**。

    import qq_asklog as A
    raw = A.ask(prompt, model=MODEL, cap=16, effort="none", batch="P170")

为什么要有这一层：八批主设计的记录里只有 `pick` / `correct`，**原始响应没落盘**
（`docs/判官原文不可复核登记.md` 逐条登记了这件事）。后果是外人只能复核到统计层——
他能从 `records` 重算 Δ 与 CI，但无法确认「判官当时到底回复了什么、解析有没有吃掉内容」。
P165–P167 起改成落 `raw_head`，可复核性就上了一个台阶。

本模块把这件事做成默认行为，而不是靠每批自觉：

- 追加写 `results/raw/<batch>.jsonl`，每行一条：`{ts, model, prompt_sha1_16, raw, parsed, hint}`；
- **不吞异常**：调用失败也写一行（`raw` 为空、`error` 有值），否则「没调用」会被当成「调用过」；
- `prompt_sha1_16` 让第三方能核对「同一提示词是否被重复问过」，不暴露全文也能查重；
- 原文不长（判官只回一个字母/一个词），整段保留，不做截断。

底层仍走 `program_r53.P.ask`（A 线文件，不改动），本模块只做旁路记录。
**本身不联网**——联网发生在被包装的那次调用里。
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "results" / "raw"


def _log_path(batch: str) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    return RAW_DIR / ("%s.jsonl" % batch)


def ask(prompt: str, *, batch: str = "batch", parsed: str | None = None, **kw):
    """调判官并把原文写盘；返回原文（与 P.ask 同签名同返回）。"""
    import program_r53 as P                      # A 线：只调用，不修改

    p_sha = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16]
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "model": kw.get("model"), "prompt_sha1_16": p_sha}
    try:
        raw = P.ask(prompt, **kw)
        rec.update({"raw": raw, "parsed": parsed})
        return raw
    except Exception as e:                        # noqa: BLE001
        rec.update({"raw": None, "parsed": parsed, "error": "%s: %s" % (type(e).__name__, e)})
        raise
    finally:
        with _log_path(batch).open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def audit(batch: str) -> dict:
    """看某个批次落了多少条、失败几条。"""
    p = _log_path(batch)
    if not p.exists():
        return {"batch": batch, "lines": 0, "errors": 0, "path": str(p)}
    n = err = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        n += 1
        try:
            if json.loads(line).get("error"):
                err += 1
        except json.JSONDecodeError:
            err += 1
    return {"batch": batch, "lines": n, "errors": err, "path": str(p)}


if __name__ == "__main__":
    import sys
    b = sys.argv[1] if len(sys.argv) > 1 else "batch"
    print(json.dumps(audit(b), ensure_ascii=False))
