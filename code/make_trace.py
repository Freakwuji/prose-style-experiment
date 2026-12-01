"""S0 欠账一步：把 results/ 下的批次目录做成可核对的清单（零生成）。

产出 results/trace_inventory.json，并打印 markdown 表。
只做"文件系统事实"，不做任何解释性判断：
  - 每批样本数、字数、首末写入时间（=可对齐的现场证据）
  - prompts 目录是否存在、mtime
  - _ready.json 覆盖与 sha256 是否仍然对得上（这是 #2 唯一能自证的东西）
  - 负责生成提示词的脚本 / 负责统计的脚本是否存在

用法：
    python code/make_trace.py            # 打印 + 写 json
    python code/make_trace.py --check    # 只做 sha256 校验，退出码=失配数
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
CODE = ROOT / "code"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def zh_chars(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def batch_sort_key(name: str):
    m = re.search(r"reg(\d+)", name)
    if m:
        return (0, int(m.group(1)))
    return (1, name)


def scan_samples(d: Path) -> dict:
    md = sorted(p for p in d.glob("*.md"))
    chars = []
    rows = []
    for p in md:
        t = p.read_text(encoding="utf-8", errors="replace")
        c = zh_chars(t)
        chars.append(c)
        rows.append({"file": p.name, "chars": c, "mtime": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")})
    mts = sorted(p.stat().st_mtime for p in md) if md else []
    arms = sorted({p.stem.split("_")[0] for p in md})
    return {
        "n": len(md),
        "arms": arms,
        "chars_min": min(chars) if chars else None,
        "chars_max": max(chars) if chars else None,
        "chars_sum": sum(chars),
        "first_write": datetime.fromtimestamp(mts[0]).isoformat(timespec="seconds") if mts else None,
        "last_write": datetime.fromtimestamp(mts[-1]).isoformat(timespec="seconds") if mts else None,
        "files": rows,
    }


def check_ready(d: Path) -> dict:
    rp = d / "_ready.json"
    if not rp.exists():
        return {"has_ready": False, "n_entries": 0, "mismatch": [], "missing": []}
    try:
        man = json.loads(rp.read_text(encoding="utf-8"))
    except Exception as e:
        return {"has_ready": True, "error": str(e), "n_entries": 0, "mismatch": [], "missing": []}
    mismatch, missing = [], []
    for name, rec in man.items():
        p = d / name
        if not p.exists():
            missing.append(name)
            continue
        want = rec.get("sha256") if isinstance(rec, dict) else rec
        if want and sha256(p) != want:
            mismatch.append(name)
    extra = [p.name for p in d.glob("*.md") if p.name not in man]
    return {
        "has_ready": True,
        "n_entries": len(man),
        "mismatch": mismatch,
        "missing": missing,
        "extra": extra,
        "ok": not mismatch and not missing and not extra,
    }


def main() -> int:
    only_check = "--check" in sys.argv
    out = {"generated": datetime.now().isoformat(timespec="seconds"), "root": str(ROOT), "batches": []}

    for d in sorted((p for p in RES.iterdir() if p.is_dir() and p.name.startswith("samples")), key=lambda p: batch_sort_key(p.name)):
        suffix = d.name[len("samples"):].lstrip("_") or "base"
        prompts = RES / f"prompts_{suffix}"
        st = CODE / f"stats_{suffix}.py"
        rj = RES / f"results_{suffix}.json"
        meta = (prompts / "_meta.json")
        rec = {
            "batch": suffix,
            "dir": str(d.relative_to(ROOT)),
            **scan_samples(d),
            "ready": check_ready(d),
            "prompts_dir": str(prompts.relative_to(ROOT)) if prompts.exists() else None,
            "prompts_n": len([p for p in prompts.glob("*") if p.is_file() and p.name != "_meta.json"]) if prompts.exists() else 0,
            "prompts_mtime": datetime.fromtimestamp(prompts.stat().st_mtime).isoformat(timespec="seconds") if prompts.exists() else None,
            "stats_script": str(st.relative_to(ROOT)) if st.exists() else None,
            "results_json": str(rj.relative_to(ROOT)) if rj.exists() else None,
            "meta_json": str(meta.relative_to(ROOT)) if meta.exists() else None,
        }
        out["batches"].append(rec)

    if only_check:
        bad = 0
        for b in out["batches"]:
            r = b["ready"]
            if r.get("has_ready") and not r.get("ok", False):
                bad += 1
                print(f"[FAIL] {b['batch']}: mismatch={r['mismatch']} missing={r['missing']} extra={r.get('extra')}")
        print(f"checked {sum(1 for b in out['batches'] if b['ready'].get('has_ready'))} frozen batches, {bad} failing")
        return bad

    (RES / "trace_inventory.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    tot = sum(b["n"] for b in out["batches"])
    print(f"batches={len(out['batches'])} samples={tot}")
    print()
    print("| 批次 | n | 臂 | 字/份 | 首写 | 末写 | _ready | 提示词脚本 | 统计脚本 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for b in out["batches"]:
        r = b["ready"]
        rdy = "—" if not r.get("has_ready") else ("ok" if r.get("ok") else "**失配**")
        mp = CODE / f"make_prompts_{b['batch']}.py"
        print("| {b} | {n} | {arms} | {lo}-{hi} | {fw} | {lw} | {rdy} | {mp} | {sp} |".format(
            b=b["batch"], n=b["n"], arms="/".join(b["arms"]), lo=b["chars_min"], hi=b["chars_max"],
            fw=(b["first_write"] or "—")[5:16], lw=(b["last_write"] or "—")[5:16], rdy=rdy,
            mp=("`code/make_prompts_%s.py`" % b["batch"]) if mp.exists() else "无",
            sp=("`code/stats_%s.py`" % b["batch"]) if b["stats_script"] else "无",
        ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
