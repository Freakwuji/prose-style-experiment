# -*- coding: utf-8 -*-
"""`plans/389`：A 网文分区稳定性 / B 非小说语域（技术教科书）。

用法：python -X utf8 code/qa_p3_register.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS   # noqa: E402
import cohesion as K             # noqa: E402
import qa_p3_cvgate as G         # noqa: E402
from qa_p3_webnovel import read_any, windows   # noqa: E402

NOVELS = {
    "神秘复苏": Path(r"D:\My World\Study\Program Practise\小说\神秘复苏\神秘复苏_精校版.txt"),
    "超神机械师": Path(r"D:\My World\Study\Program Practise\小说\超神机械师\超神机械师_精校版.txt"),
}
TEXTBOOK = Path(r"D:\My World\Study\Program Practise\学习\资料底本\计算机网络\习题\释疑与习题解答_第8版_全文.txt")
SEPS = "，、；：,;:"


def zone_windows(text, nzones=4, per=30, win=800):
    """按全篇位置分区取窗。返回 {zone: [window,...]}。"""
    ss = K.split_sents(text)
    lens = [len(K.hz(s)) for s in ss]
    total, cum, idx = sum(lens), 0, []
    for L in lens:
        cum += L
        idx.append(cum)
    out = {}
    for z in range(nzones):
        lo, hi = total * z / nzones, total * (z + 1) / nzones
        ws = []
        for k in range(per):
            target = lo + (hi - lo) * (k + 0.5) / per
            i = 0
            while i < len(idx) and idx[i] < target:
                i += 1
            buf, j = "", i
            while j < len(ss) and len(K.hz(buf)) < win:
                buf += ss[j]
                j += 1
            if len(K.hz(buf)) >= 400:
                ws.append(buf)
        out[z] = ws
    return out


def main() -> int:
    print("=== A. 网文四区稳定性（每区 30 窗）===")
    per_novel = {}
    for name, p in NOVELS.items():
        zs = zone_windows(read_any(p))
        meds = {}
        for z, ws in zs.items():
            vals = [G.edge_cv(w, SEPS) for w in ws]
            meds[z] = st.median(vals)
        per_novel[name] = [v for z in sorted(zs) for v in (G.edge_cv(w, SEPS) for w in zs[z])]
        print("  %-6s 区中位 %s  极差 %.3f  全 120 窗中位 %.3f"
              % (name, " / ".join("%.3f" % meds[z] for z in sorted(meds)),
                 max(meds.values()) - min(meds.values()), st.median(per_novel[name])))
    for name in per_novel:
        zs = zone_windows(read_any(NOVELS[name]))
        mins = min(st.median([G.edge_cv(w, SEPS) for w in ws]) for ws in zs.values())
        print("  A1 %s：最低区中位 %.3f ⇒ %s" % (name, mins,
              "有区 ≤0.45，位置依赖" if mins <= 0.45 else "四区都 >0.45"))

    print("\n=== B. 非小说语域（技术教科书）===")
    if not TEXTBOOK.exists():
        print("  教科书缺失")
        return 0
    tb = read_any(TEXTBOOK)
    ws = windows(tb, N_WIN if (N_WIN := 60) else 60)
    vals = [G.edge_cv(w, SEPS) for w in ws]
    print("  全文汉字 %d，取窗 %d，edge_cv 均 %.3f 中 %.3f SD %.3f"
          % (len(K.hz(tb)), len(vals), st.mean(vals), st.median(vals),
             st.stdev(vals) if len(vals) > 1 else 0))
    mach_d = ROOT / "results" / "pool_n19" / "a_p12_v2"
    fs = [f for f in sorted(mach_d.glob("s1c*.md")) if ".skel" not in f.name and ".meta" not in f.name][:200]
    mach = [G.edge_cv(f.read_text(encoding="utf-8-sig"), SEPS) for f in fs]
    a, raw, ci = G.sym_auc_ci(mach, vals)
    print("  B2：教科书 vs 机器 对称 AUC %.3f（原始 %.3f）CI[%.2f,%.2f]" % (a, raw, *ci))
    med = st.median(vals)
    print("  B1：中位 %.3f ⇒ %s" % (med, "不限于叙事文本（≥0.50）" if med >= 0.50 else
                                   ("该性质是叙事文本的（≤0.45）" if med <= 0.45 else "未能证明（0.45–0.50）")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
