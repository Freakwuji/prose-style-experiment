# -*- coding: utf-8 -*-
"""事故即评测集：对 11 条事故里**可自动断言**的四条做回归检查。

本轮（S0-D）实现 inc-01 / inc-03 / inc-04 / inc-09。
退出码 = **失败条数**（0 表示全过）。用法：

    python code/check_incidents.py              # 跑全部已实现的
    python code/check_incidents.py --only inc-03
    python code/check_incidents.py --json       # 只吐 JSON（写基线用）

设计要点（对应 preflight / measurement-validation 的教训）：
  - 断言只读**存档产物**（results/audit/*.txt）与**人工声明表**（evals/effect-registry.json），
    不让脚本自己推出「正确答案」——否则断言恒真；
  - 每条 check 返回 (ok, detail)，detail 必须能直接贴进报告；
  - 不修任何东西（本文件只读）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "code"
RES = ROOT / "results"
AUD = RES / "audit"
EV = ROOT / "evals"
REG = EV / "effect-registry.json"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def read(p: Path) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return p.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return p.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- inc-01
# 硬约束 #16：计算参照侧/基线池的脚本不得通配扫样本目录。
# 判据是**组合条件**：既通配读 samples*，又调用参照池构造函数。
REF_CALL = re.compile(
    r"\b(delta_profile|mfw_profile|author_windows|window_baseline)\s*\("
    r"|\bprofile\s*\(\s*\)"
)
BROAD = re.compile(r"glob\s*\(\s*(?:str\()?[^)]*samples\*|\.glob\(\s*[\"']samples\*")


def check_inc01() -> tuple[bool, str]:
    hits = []
    for p in sorted(CODE.glob("*.py")):
        src = read(p)
        m = BROAD.search(src)
        if not m:
            continue
        r = REF_CALL.search(src)
        if r:
            line = src[:m.start()].count("\n") + 1
            hits.append(f"{p.name}:L{line} 通配读样本 + 调用 {r.group(1) or 'profile()'}")
    if hits:
        return False, (f"{len(hits)} 个脚本同时「通配读 samples*」与「构造参照池」"
                       f"（参照侧可能被待测批污染）：\n    " + "\n    ".join(hits))
    return True, "无脚本同时通配读样本并构造参照池"


# ---------------------------------------------------------------- inc-03
E_LINE = re.compile(
    r"^\s*(reg\d+)\s+臂数\s+(\d+)\s+臂间差\s+([\d.]+)\s+同臂sd\s+([\d.]+)\s+比值\s+([\d.]+)\s*$",
    re.M)


def verdict_of(ratio: float) -> str:
    return "未检出" if ratio < 1 else ("弱" if ratio < 2 else "有效应")


def check_inc03() -> tuple[bool, str]:
    f = AUD / "bias.txt"
    if not f.exists():
        return False, "缺 results/audit/bias.txt（先跑 python code/run_audits.py）"
    rows = {m.group(1): float(m.group(5)) for m in E_LINE.finditer(read(f))}
    if not rows:
        return False, "bias.txt §E 解析不出任何批次行（格式变了？）"
    declared = json.loads(read(REG))["effect_verdicts"]
    bad, missing = [], []
    for b, ratio in rows.items():
        want = verdict_of(ratio)
        got = declared.get(b)
        if got is None:
            missing.append(b)
        elif got != want:
            bad.append(f"{b} 比值 {ratio:.2f} 应记「{want}」，声明表写「{got}」")
    n_un = sum(1 for r in rows.values() if r < 1)
    if missing or bad:
        return False, ("声明表与审计不符：\n    " + "\n    ".join(missing + bad))
    return True, (f"{len(rows)} 批判定与阈值表一致；其中「未检出」{n_un} 批"
                  f"（{', '.join(b for b, r in sorted(rows.items()) if r < 1)}）")


# ---------------------------------------------------------------- inc-04
D_ROW = re.compile(
    r"^(reg\d+)\s+(\d+)\s+([\d.]+)\s{2}(.+?)\s+\|\s+去掉第一贡献后 Delta\s+([\d.]+)\s*$",
    re.M)
SHARE = re.compile(r"([^\s%])(\d+)%")


def check_inc04() -> tuple[bool, str]:
    f = AUD / "decomp.txt"
    if not f.exists():
        return False, "缺 results/audit/decomp.txt（先跑 python code/run_audits.py）"
    txt = read(f)
    rows = {}
    for m in D_ROW.finditer(txt):
        b, n, d, top, dw = m.group(1), int(m.group(2)), float(m.group(3)), m.group(4), float(m.group(5))
        shares = [(c, int(s)) for c, s in SHARE.findall(top)]
        rows[b] = {"n": n, "delta": d, "delta_without": dw, "top": shares}
    lines = [ln for ln in txt.splitlines() if ln.startswith("reg")]
    no_removal = [ln.split()[0] for ln in lines if "去掉第一贡献后" not in ln]
    if no_removal:
        return False, f"{len(no_removal)} 行缺「去掉第一贡献后」的数：{no_removal}"
    if not rows:
        return False, "decomp.txt 一行都解析不出（格式变了？）"
    worse = [b for b, r in rows.items() if r["delta_without"] >= r["delta"]]
    if worse:
        return False, f"去掉第一贡献后 Delta 反而变大（算错）：{worse}"
    declared = json.loads(read(REG))["decomp_dominant"]
    want = {k: v for k, v in declared.items() if not k.startswith("_")}
    got = {b: {"char": r["top"][0][0], "share": r["top"][0][1],
               "delta": r["delta"], "delta_without": r["delta_without"]}
           for b, r in rows.items() if r["top"] and r["top"][0][1] >= 15}
    if set(got) != set(want):
        return False, f"单字主导批集合不符：审计 {sorted(got)} vs 声明 {sorted(want)}"
    for b in want:
        if got[b]["char"] != want[b]["char"] or got[b]["share"] != want[b]["share"]:
            return False, (f"{b} 主导字不符：审计 {got[b]['char']}{got[b]['share']}% "
                           f"vs 声明 {want[b]['char']}{want[b]['share']}%")
    detail = "；".join(f"{b} {got[b]['char']}{got[b]['share']}% → {got[b]['delta']:.3f}→"
                      f"{got[b]['delta_without']:.3f}" for b in sorted(got))
    return True, f"{len(rows)} 批全部带「去主导字」数；{len(got)} 批为单字主导：{detail}"


# ---------------------------------------------------------------- inc-09
QUOTES = {"全角双引号": ("“", "”"), "直角引号": ("「", "」"), "双直角": ("『", "』"),
          "直引号": ('"', '"')}


def check_inc09() -> tuple[bool, str]:
    from metrics import metrics as calc
    body = "他说今晚就走别等我回来我们把船票退了以后再也不提这件事"
    bad, ok = [], []
    for name, (l, r) in QUOTES.items():
        t = f"{l}{body}{r}他又补了一句路上小心"
        m = calc(t)
        any_q = m.get("quote_any_per1k", 0.0)
        one_q = m.get("quote_per1k", 0.0)
        if any_q <= 0:
            bad.append(f"{name}：quote_any_per1k=0（该口径没覆盖）")
        else:
            ok.append(f"{name} any={any_q:.1f} 单一={one_q:.1f}")
    if bad:
        return False, "引号口径有洞：\n    " + "\n    ".join(bad)
    return True, "四种引号写法都被 quote_any_per1k 计入：" + "；".join(ok)


CHECKS = {
    "inc-01": ("通配读样本 + 构造参照池（硬约束 #16）", check_inc01),
    "inc-03": ("比值 <1 必须记「未检出」（硬约束 #17）", check_inc03),
    "inc-04": ("报差必附「去第一贡献字」的数（硬约束 #17）", check_inc04),
    "inc-09": ("引号口径须覆盖四种写法（硬约束 #15）", check_inc09),
}

# 已知残留：四条 check 里**没被断言覆盖到**的部分。写进基线，避免「4/4 通过」被读成「四条事故都堵住了」。
RESIDUALS = {
    "inc-01": "静态检查只查「通配读样本 **且** 构造参照池」的组合条件；"
              "code/ 下仍有 10 个脚本通配读 samples*（analyze_round4 / compare_arms / "
              "discriminator / feature_select / scorer / scorer_v2 / scorer_v3 / "
              "validate_narrative / audit_word_layer / 以及 5 个 audit_*）。"
              "它们在样本侧聚合属允许用法，但是**人工判断**，不是自动断言。",
    "inc-03": "§E 表只有 21 批：reg9（五臂未列）与 reg24（单臂）算不出臂间差，"
              "**未被本题覆盖**；「未检出」8 批的结论也只在 D 这一根轴上验证过，"
              "句长 CV / 顶针 的同批比值仍未算。",
    "inc-04": "只核对 decomp.txt 的内部一致性（每行有去字后的数、主导批集合与声明表一致）；"
              "**不检查正文与报告里是否引用了这些数**——引用了才算「报差必附」。",
    "inc-09": "直角/双直角/直引号三种写法下 quote_per1k 恒为 0（原口径只数“），"
              "quote_any_per1k 已覆盖；但**直引号左右同字，同一处对白被计 2 次**"
              "（实测 25.6 → 51.3），口径未归一。该量目前只用于窗口筛选（quote_min=8.0），"
              "影响面小，**未修**，R3 一并处理。",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    keys = [a.only] if a.only else list(CHECKS)
    results, fails = [], 0
    for k in keys:
        if k not in CHECKS:
            print(f"未知条目 {k}；可选 {list(CHECKS)}", file=sys.stderr)
            return 99
        name, fn = CHECKS[k]
        try:
            ok, detail = fn()
        except Exception as e:                      # 断言自身崩了也算失败
            ok, detail = False, f"检查脚本异常：{type(e).__name__}: {e}"
        results.append({"id": k, "what": name, "ok": ok, "detail": detail})
        fails += 0 if ok else 1

    payload = {"n_checks": len(results), "n_fail": fails, "results": results,
               "n_incidents_total": 11, "n_auto_implemented": len(CHECKS),
               "residual_risks": {r["id"]: RESIDUALS.get(r["id"], "") for r in results}}
    (EV / "incident_baseline.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print("=" * 96)
        print("事故回归检查（退出码 = 失败条数）")
        print("=" * 96)
        for r in results:
            print(f"\n[{'PASS' if r['ok'] else 'FAIL'}] {r['id']} — {r['what']}")
            print(f"  {r['detail']}")
        print(f"\n{len(results) - fails}/{len(results)} 通过（11 条事故中已自动断言 {len(CHECKS)} 条）")
        print("\n已知残留（通过 ≠ 堵住）：")
        for r in results:
            if RESIDUALS.get(r["id"]):
                print(f"  {r['id']}: {RESIDUALS[r['id']]}")
        print(f"\n基线已写入 evals/incident_baseline.json")
    return fails


if __name__ == "__main__":
    sys.exit(main())
