"""词面独立复核：`C`（比喻）与 `S1`（连词首）轴是否真的成立——用原始文本计数，不信指标。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "results" / "pool_n19"

SIM = re.compile(r"仿佛|宛如|犹如|[像似][^。！？]{0,14}(一般|一样|似的)")
CONN = re.compile(r"^(于是|因此|所以|然而|但是|不过|而|接着|随后|这时|此时)", re.M)
CJK = re.compile(r"[\u4e00-\u9fff]")


def prof(tag: str, n: int = 80) -> dict:
    fs = sorted((POOL / tag).glob("*.md"))[:n]
    T = [f.read_text(encoding="utf-8-sig") for f in fs]
    cjk = sum(len(CJK.findall(t)) for t in T)
    sim = sum(len(SIM.findall(t)) for t in T)
    conn = sum(len(CONN.findall(t)) for t in T)
    ps = sum(len(re.findall(r"[？。！]", t)) for t in T)
    return {"tag": tag, "n": len(T), "cjk": cjk,
            "sim_k": 1000.0 * sim / max(cjk, 1),
            "conn_k": 1000.0 * conn / max(cjk, 1),
            "sent_len": cjk / max(ps, 1)}


def main() -> int:
    print("%-16s %4s %9s %10s %9s" % ("批", "n", "比喻/千字", "连词首/千字", "平均句长"))
    rows = {}
    for t in ("p64L_200", "p72L_200", "s1_lean6_200", "p76_qwen_200", "p76_glm_200"):
        if not (POOL / t).is_dir() or not list((POOL / t).glob("*.md")):
            print("%-16s 缺" % t)
            continue
        p = prof(t)
        rows[t] = p
        print("%-16s %4d %9.2f %10.2f %9.1f" % (t, p["n"], p["sim_k"], p["conn_k"], p["sent_len"]))
    if "p76_qwen_200" in rows:
        ds = [rows[t] for t in ("p64L_200", "p72L_200", "s1_lean6_200") if t in rows]
        if ds:
            base_sim = np.mean([d["sim_k"] for d in ds])
            base_conn = np.mean([d["conn_k"] for d in ds])
            print("\ndeepseek-flash 组均值：比喻 %.2f / 连词首 %.2f" % (base_sim, base_conn))
            print("qwen-flash：比喻 %.2f（%.1f×）/ 连词首 %.2f（%.1f×）"
                  % (rows["p76_qwen_200"]["sim_k"], rows["p76_qwen_200"]["sim_k"] / max(base_sim, 1e-9),
                     rows["p76_qwen_200"]["conn_k"], rows["p76_qwen_200"]["conn_k"] / max(base_conn, 1e-9)))
            print("⇒ 词面独立复核：%s"
                  % ("✅ 与 `C`/`S1` 轴方向一致" if rows["p76_qwen_200"]["sim_k"] > base_sim
                     else "❌ 与轴方向矛盾，需查指标实现"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
