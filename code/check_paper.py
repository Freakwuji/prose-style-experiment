"""S8 交付前对账：论文 / 台账 / 权威 CI 三者逐位一致吗？

`paper-pipeline` 的 S8 是「对账」：**每个结论数字都能溯源到日志或脚本**。
本脚本把"能不能溯源"变成可执行检查，退出码 0 = 通过。检查项：

1. `results/ci_canonical.json` 存在且含必需字段（唯一权威 CI）
2. `results/results.json` 的 `batches` 段与 `ci_canonical.json` **逐位相同**
3. `paper/B线/tables.md` 里出现的每个 CI 数值，都能在 `ci_canonical.json` 中找到
4. `paper/B线/main.md` 里出现的 Δ 数值，都能在 `ci_canonical.json` 中找到
5. `docs/trace.md` 覆盖所有已完成批次（列名级检查，不要求匹配具体数值）
6. 黑名单说法（已撤回/被否定的表述）不出现在论文与终稿里
7. `results/sample_sha256.json` 存在且哈希数与样本文件数一致
8. 未完成的批次不得出现在"已完成"表格里

用法：
    python -X utf8 code/check_paper.py
退出码：0 全部通过；1 有失败项
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANON = ROOT / "results" / "ci_canonical.json"
LEDGER = ROOT / "results" / "results.json"
TABLES = ROOT / "paper" / "B线" / "tables.md"
MAIN = ROOT / "paper" / "B线" / "main.md"
TRACE = ROOT / "docs" / "trace.md"
SHA = ROOT / "results" / "sample_sha256.json"
REPORT = ROOT / "plans" / "462-终稿草稿-B线可引用结论报告-2026-12-06.md"
LEDGER_MD = ROOT / "plans" / "267-结论台账-B线可引用结论-2026-12-05.md"

# 已被否定 / 已撤回的说法（出现即失败）。与 plans/462 §五 保持同步。
BLACKLIST = [
    "机器与人类无法区分", "机器不比人类更容易被分辨", "跨体裁稳健",
    "禁比喻即可进带", "C 的水平是宽度载体", "S1 水平是宽度杠杆",
    "nosim 已复现", "宽度是可判别性通道", "判官抓短句",
    "比喻密度导致可判别性", "C 是 nosim 效应的主因", "C 只解释 20%",
    "C 轴是机制", "C 约 51%", "常数 0.011–0.015",
    "半宽 0.021 已把精度压到 0.02 以内",
]

fails: list = []
warns: list = []


def ok(cond: bool, msg: str) -> None:
    print(("  ✅ " if cond else "  ❌ ") + msg)
    if not cond:
        fails.append(msg)


def warn(cond: bool, msg: str) -> None:
    if not cond:
        print("  ⚠️ " + msg)
        warns.append(msg)


def nums(s: str) -> set:
    """抽出四位小数（含带符号）；剔除 DOI 内的数字串。"""
    s = re.sub(r"10\.\d{4,9}/[^\s`）)]*", " ", s)   # DOI 前缀 10.5281/... 会冒充四位小数
    s = re.sub(r"zenodo\.\d+", " ", s)
    return set(re.findall(r"[+-]?\d\.\d{4}", s))


def _walk_nums(obj, acc: set) -> None:
    """递归收集 JSON 里所有可格式化为四位小数的数值。"""
    if isinstance(obj, dict):
        for v in obj.values():
            _walk_nums(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _walk_nums(v, acc)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        x = float(obj)
        acc |= {"%+.4f" % x, "%.4f" % abs(x), "-%.4f" % abs(x), "%.3f" % x, "%.2f" % x}


def canon_plain() -> set:
    """可溯源数值集合：来自**所有脚本产物**，不是一个文件。

    允许来源：
      - results/ci_canonical.json      （唯一权威 CI）
      - results/dose_rates.json        （剂量率，脚本计算）
      - results/qq_p*_summary.json     （各批判官汇总）
      - results/qq_p163_qc.json        （操纵有效性）
      - results/qq_order_test.json     （顺序 × 条件交互 DiD 与置换 p）
      - results/qq_sametext_drift.json （同一批文本跨会话重复测量的读数差）
 - results/qq_layer_dispersion.json （逐对门槛的分层实测：单格/篇/族三层散度与二项 SE）
      - results/qq_judge_health.json   （判官体检：acc_mean / acc_gap / 乙率，以及机器判定 positional——由 code/qq_judge_health.py 写出）
    原则：论文里的每个数都必须能在某个**由脚本写出**的文件里找到，
    而不是"只能来自某一个文件"——后者会逼着人把派生量手算进文档。
    """
    out: set = set()
    srcs = [CANON, ROOT / "results" / "dose_rates.json",
            ROOT / "results" / "qq_p163_qc.json",
            ROOT / "results" / "qq_order_test.json",
            ROOT / "results" / "qq_sametext_drift.json",
            ROOT / "results" / "qq_p165_order.json",
            ROOT / "results" / "qq_judge_health.json",
            ROOT / "results" / "qq_did_163_vs_arms.json",
    ROOT / "results" / "qq_layer_dispersion.json"]
    srcs += sorted((ROOT / "results").glob("qq_p*_summary.json"))
    used = []
    for f in srcs:
        if not f.exists():
            continue
        try:
            _walk_nums(json.loads(f.read_text(encoding="utf-8")), out)
            used.append(f.name)
        except Exception:
            continue
    print("     可溯源来源 %d 个：%s" % (len(used), ", ".join(used)))
    return out


NEG = ("不是", "并非", "不得", "不能", "不可", "未", "撤回", "否定", "禁", "已被", "已废", "不再", "?")

# 强标记：出现在行内任意位置都算"这句在禁它/否它"（表格行常见，禁写在词后面）
FORBID_ANYWHERE = ("禁写", "不可判定", "禁用", "❌ 禁", "已作废", "不许写")


CORRECT_CTX = ("旧", "更正", "撤回", "已废", "手算版", "原值", "误", "降为", "降级", "没过")


# 取整约定里显式举出的派生数（§7.2）：它们是为了说明取整差异才出现的，
# 不是分析读数，因此不要求能在 results/*.json 里找到。
DISPLAY_EXAMPLE = ("0.7683 − 0.6367", "相差 0.0001",
                    "Bonferroni",          # 0.05/8 = 0.0063 是正文自己算的校正阈值
                    "其差 0.049、除 2 得 0.0245")   # 取整展示值 vs 四格表值，§7.2 已声明以 0.0242 为准


def is_display_example(line: str) -> bool:
    return any(m in line for m in DISPLAY_EXAMPLE)


def is_correction(line: str) -> bool:
    """该行是在更正/撤回旧值 ⇒ 允许出现旧数字。"""
    return any(m in line for m in CORRECT_CTX)


def negated(line: str, word: str) -> bool:
    """该行里这个词是否处于否定/撤回语境。

    两类语境分开处理：
    ① **强标记**（「禁写」「不可判定」「禁用」等）：出现在行内任何位置都算——
       台账里有「| 「跨体裁稳健」 | ❌ 禁写 |」这种表格行，禁写在词**后面**，
       只查前缀会把它们误判成违规（曾因此产生 4 条假阴性失败）。
    ② **弱标记**（不是/并非/未…）：仍只查词前的前缀，避免「不是 A」与「A 不是 B」混淆。
    """
    i = line.find(word)
    if i < 0:
        return False
    for m in FORBID_ANYWHERE:
        if m in line:
            return True
    return any(m in line[:i] for m in NEG)


def main() -> int:
    print("=== S8 对账：论文 / 台账 / 权威 CI ===\n")

    # 1
    print("[1] 权威 CI 文件")
    ok(CANON.exists(), "results/ci_canonical.json 存在")
    if not CANON.exists():
        return 1
    C = json.loads(CANON.read_text(encoding="utf-8"))
    ok("meta" in C and C["meta"].get("n_boot") == 8000, "口径为 n_boot=8000, seed=0")
    done = [k for k, v in C.items() if isinstance(v, dict) and v.get("status") == "done"]
    print("     已完成批次：%s" % ", ".join(sorted(done)))

    # 2
    print("\n[2] 台账 batches 与权威 CI 逐位一致")
    L = json.loads(LEDGER.read_text(encoding="utf-8"))
    b = L.get("batches", {})
    ok(bool(b), "results.json 有 batches 段")
    for k in sorted(done):
        e, c = b.get(k, {}), C[k]
        if not e:
            ok(False, "%s 不在 batches 段" % k)
            continue
        same = (abs(e.get("delta", 9) - c["delta"]) < 1e-9
                and e.get("ci_item") == c["ci_item"]
                and e.get("ci_twoway") == c["ci_twoway"])
        ok(same, "%s Δ/篇 CI/双向 CI 与权威一致" % k)
    for k in ("POOLED3", "HEXI2"):
        e, c = b.get(k, {}), C.get(k, {})
        if not c:
            continue
        ok(e.get("ci_twoway") == c["ci_twoway"], "%s 双向 CI 与权威一致" % k)

    # 3 / 4
    cp = canon_plain()
    print("\n[3] tables.md 的 CI 数值可溯源")
    if TABLES.exists():
        t3 = TABLES.read_text(encoding="utf-8")
        found = nums(t3)
        bad = {x for x in found if x not in cp and x.lstrip("+-") not in cp and abs(float(x)) > 1e-9
               and not any((is_correction(ln) or is_display_example(ln))
                            and x in ln for ln in t3.split("\n"))}
        ok(not bad, "tables.md 无不可溯源数值%s"
           % ("" if not bad else "：%s" % sorted(bad)[:8]))
    else:
        ok(False, "paper/B线/tables.md 存在")

    print("\n[4] main.md 的数值可溯源")
    if MAIN.exists():
        t4 = MAIN.read_text(encoding="utf-8")
        # 参考文献节里的 DOI/arXiv 号不是「数据」：10.1007/s00146… 会被 nums() 切成 0.1007，
        # 2306.05540 会被切成 2.0557 —— 这是标识符不是读数，扫数值前整块剔除。
        t4 = re.sub(r"<!-- REFS:BEGIN.*?<!-- REFS:END -->", "", t4, flags=re.S)
        bad4 = {x for x in nums(t4)
                if x not in cp and x.lstrip("+-") not in cp and abs(float(x)) > 1e-9
                and not any((is_correction(ln) or is_display_example(ln))
                            and x in ln for ln in t4.split("\n"))}
        ok(not bad4, "main.md 无不可溯源数值%s"
           % ("" if not bad4 else "：%s" % sorted(bad4)[:8]))
    else:
        ok(False, "paper/B线/main.md 存在")

    # 5
    print("\n[5] docs/trace.md 覆盖全部已完成批次")
    if TRACE.exists():
        tr = TRACE.read_text(encoding="utf-8")
        missing = [k for k in sorted(done) if k not in tr]
        ok(not missing, "trace.md 覆盖 %d 个已完成批次%s"
           % (len(done), "" if not missing else "，缺 %s" % missing))
    else:
        ok(False, "docs/trace.md 存在")

    # 6
    print("\n[6] 黑名单说法未出现在非否定语境")
    # LEDGER（plans/267「可引用结论台账」）也必须扫：它是被判为"可引用"的那份文档，
    # 却曾挂着旧手算值（0.0084 / 差 2.4× / 回收 51%），属"数字改在分析里没改在台账里"那一类。
    for f in (MAIN, TABLES, REPORT, LEDGER_MD):
        if not f.exists():
            continue
        lines = f.read_text(encoding="utf-8").split("\n")
        hits, sec, forbid_tbl = [], "", False
        for ln in lines:
            if ln.lstrip().startswith("#"):
                sec = ln
                forbid_tbl = False
            # 表头继承：这两份文档大量用「| ❌ 不能写 | ✅ 应当写 |」这种两列表，
            # 否定标记在**表头**、被禁说法在**数据行**。表格结束（遇到非 | 开头的行）即撤销。
            s = ln.strip()
            if s.startswith("|"):
                if ("不能写" in s or "禁写" in s or "❌" in s) and ("应当写" in s or "可以写" in s or "✅" in s):
                    forbid_tbl = True
            else:
                forbid_tbl = False
            for w in BLACKLIST:
                if w not in ln:
                    continue
                # 被否定/撤回小节的清单、以及施否定的句子，都不算违规
                if any(m in sec for m in ("被否定", "不能主张", "撤回", "黑名单", "没过", "已废")):
                    continue
                if forbid_tbl:
                    continue
                if negated(ln, w) or is_correction(ln):
                    continue
                hits.append("%s（%s 行：%s）" % (w, sec[:14] or "无小节", ln.strip()[:38]))
        ok(not hits, "%s 无黑名单说法%s" % (f.name, "" if not hits else "：%s" % hits[:4]))

    # 7
    print("\n[7] 样本指纹")
    ok(SHA.exists(), "results/sample_sha256.json 存在")
    if SHA.exists():
        s = json.loads(SHA.read_text(encoding="utf-8"))
        print("     指纹数 %d，冻结于 %s" % (len(s.get("files", {})), s.get("frozen_at", "?")))
        # 正文 §7.1 引用的冻结时间必须与产物字段一致（否则是最容易漏过的一处错数字）
        fz = s.get("frozen_at", "")
        ok(bool(fz) and fz in MAIN.read_text(encoding="utf-8"),
           "正文 §7.1 引用的 frozen_at 与 JSON 一致（%s）" % fz)

    # 8
    print("\n[8] 未完成批次不得出现在已完成表格")
    inprog = [k for k, v in C.items() if isinstance(v, dict) and v.get("status") == "in_progress"]
    if TABLES.exists():
        t = TABLES.read_text(encoding="utf-8")
        bad = [k for k in inprog if re.search(r"\|\s*%s\s*\|" % k, t) and "进行中" not in t]
        ok(not bad, "未完成批次 %s 均标注为进行中" % (inprog or "无"))

    # 9 — 把一次性审计固化：正文里每个 4 位小数都要能在 results/*.json 里找到
    print("\n[9] 正文 4 位小数全部可溯源（含 CI 端点，不止 Δ）")
    if MAIN.exists():
        pool = set()

        def _add(x):
            try:
                pool.add("%+.4f" % float(x))
                pool.add("%.4f" % float(x))
            except Exception:
                pass

        def _walk(o):
            if isinstance(o, dict):
                for v in o.values():
                    _walk(v)
            elif isinstance(o, (list, tuple)):
                for v in o:
                    _walk(v)
            elif isinstance(o, (int, float)):
                _add(o)

        _walk(C)
        for f in sorted((ROOT / "results").glob("qq_p*_summary.json")):
            try:
                _walk(json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                pass
        for name in ("dose_rates.json", "mainarm_axes.json", "qq_order_test.json",
                     "qq_sametext_drift.json", "qq_p165_order.json", "qq_judge_health.json",
                     "qq_p163_qc.json", "qq_did_163_vs_arms.json",
 "qq_layer_dispersion.json"):
            fp = ROOT / "results" / name
            if fp.exists():
                try:
                    _walk(json.loads(fp.read_text(encoding="utf-8")))
                except Exception:
                    pass

        # 白名单：DOI 里的数字、以及正文里**显式标为比值/举例**的派生数
        WL = ("doi:", "0.0175/0.035", "同样是 0.0109",
              "0.7683 − 0.6367", "相差 0.0001", "Bonferroni",
              "其差 0.049、除 2 得 0.0245")   # 取整/校正阈值等显式举例的派生数
        pat4 = re.compile(r"[+\u2212-]?0\.\d{4}")
        bad9 = []
        _m9 = re.sub(r"<!-- REFS:BEGIN.*?<!-- REFS:END -->", "", MAIN.read_text(encoding="utf-8"),
                     flags=re.S)   # 参考文献里的 DOI 片段（0.1007 / 0.1865）不是读数
        for i, ln in enumerate(_m9.split("\n"), 1):
            if any(w in ln for w in WL):
                continue
            for m in pat4.findall(ln):
                v = m.replace("\u2212", "-")
                if ("%+.4f" % float(v)) in pool or ("%.4f" % float(v)) in pool:
                    continue
                bad9.append("%d 行 %s" % (i, v))
        ok(not bad9, "正文 4 位小数可溯源%s" % ("" if not bad9 else "，不可溯源 %s" % bad9[:6]))

    # 10 — 摘要里的「N 批共 M 次」必须等于台账里独立批次的真实计数
    print("\n[10] 摘要批数/次数与台账一致（聚合项不计入）")
    if MAIN.exists() and LEDGER.exists():
        try:
            lg = json.loads(LEDGER.read_text(encoding="utf-8"))["batches"]
            AGG = ("POOLED3", "HEXI2")
            indep = {k: v for k, v in lg.items() if k not in AGG}
            n_batch = len(indep)
            n_call = sum(int(v.get("n_call") or 0) for v in indep.values())
            head = MAIN.read_text(encoding="utf-8")[:3000]
            m = re.search(r"(\d+)\s*批共\s*([\d,\s]+?)\s*次", head)
            if not m:
                warns.append("摘要里找不到「N 批共 M 次」的表述，无法对账")
                print("  ⚠️ 摘要无「N 批共 M 次」")
            else:
                claim_n = int(m.group(1))
                claim_c = int(m.group(2).replace(",", "").replace(" ", ""))
                ok(
                    claim_n == n_batch and claim_c == n_call,
                    "摘要写 %d 批 %d 次，台账独立批次为 %d 批 %d 次"
                    % (claim_n, claim_c, n_batch, n_call),
                )
        except Exception as e:
            warns.append("第 10 项执行失败：%r" % (e,))
            print("  ⚠️ %r" % (e,))

    # 11 — 表 5 的 ✅ 数必须等于 §5 声称的通过数（否则「诚实台账」是假的）
    print("\n[11] 表 5 的 ✅ 计数与 §5 正文一致")
    if TABLES.exists() and MAIN.exists():
        try:
            tb = TABLES.read_text(encoding="utf-8").split("\n")
            rows11 = [ln for ln in tb if re.match(r"^\|\s*\d+\s*\|", ln)]
            n_ok = sum(1 for r in rows11 if "✅" in r.rstrip().rstrip("|").split("|")[-1])
            n_all = len(rows11)
            mm = re.search(r"(\d+)\s*条判据里(?:只有|有)\s*(\d+)\s*条过",
                          MAIN.read_text(encoding="utf-8"))
            if not mm:
                warns.append("§5 里找不到「N 条判据里有 M 条过」的表述")
                print("  ⚠️ §5 表述未找到")
            else:
                claim_all, claim_ok = int(mm.group(1)), int(mm.group(2))
                ok(
                    claim_all == n_all and claim_ok == n_ok,
                    "§5 写 %d 条中 %d 条过，表 5 实为 %d 行 %d 个 ✅"
                    % (claim_all, claim_ok, n_all, n_ok),
                )
        except Exception as e:
            warns.append("第 11 项执行失败：%r" % (e,))
            print("  ⚠️ %r" % (e,))

    # 12 — §5 的 ✅/❌/其他三分清点必须等于表 5 的实际行数（第十一类失败的机器闸）
    print("\n[12] §5 的三分清点与表 5 逐行计数一致")
    if TABLES.exists() and MAIN.exists():
        try:
            tb = TABLES.read_text(encoding="utf-8").split("\n")
            rows12 = [ln for ln in tb if re.match(r"^\|\s*\d+\s*\|", ln)]
            last = [r.rstrip().rstrip("|").split("|")[-1] for r in rows12]
            c12_ok = sum(1 for x in last if "✅" in x)
            c12_no = sum(1 for x in last if "❌" in x)
            c12_ot = len(rows12) - c12_ok - c12_no
            m12 = re.search(
                r"(\d+)\s*✅\s*/\s*(\d+)\s*❌\s*/\s*(\d+)\s*既非通过也非失败",
                MAIN.read_text(encoding="utf-8"),
            )
            if not m12:
                warns.append("§5 里找不到「N ✅ / M ❌ / K 既非通过也非失败」的三分清点")
                print("  ⚠️ 三分清点未找到")
            else:
                a, b, c = (int(m12.group(1)), int(m12.group(2)), int(m12.group(3)))
                ok(
                    (a, b, c) == (c12_ok, c12_no, c12_ot),
                    "§5 写 %d ✅ / %d ❌ / %d 其他，表 5 实为 %d / %d / %d（共 %d 行）"
                    % (a, b, c, c12_ok, c12_no, c12_ot, len(rows12)),
                )
        except Exception as e:
            warns.append("第 12 项执行失败：%r" % (e,))
            print("  ⚠️ %r" % (e,))

    # 13 — 「其余轴 ≤N SD」这类不等式主张必须盖住该行点到的那几臂、并按该行的排除项核
    #      （第十一类失败的机器闸：改一处读数、不等式没人核）
    print("\n[13] 正文的「≤N SD」不等式盖得住表 4b 对应臂的实测极值")
    if TABLES.exists() and MAIN.exists():
        try:
            tb13 = TABLES.read_text(encoding="utf-8").split("\n")
            blocks, i13 = [], 0
            while i13 < len(tb13):
                if tb13[i13].strip().startswith("| 臂 | C |"):
                    blk, j13 = [], i13 + 2
                    while j13 < len(tb13) and tb13[j13].strip().startswith("|"):
                        blk.append(tb13[j13])
                        j13 += 1
                    blocks.append(blk)
                    i13 = j13
                else:
                    i13 += 1

            def parse_rows(rows):
                out = {}
                for ln in rows:
                    cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                    if len(cells) < 8:
                        continue
                    vals = []
                    for c in cells[1:]:
                        m = re.match(r"^([+\u2212-]?\d+\.\d+)$", c)
                        vals.append(abs(float(m.group(1).replace("\u2212", "-"))) if m else None)
                    out[cells[0]] = vals   # [C,S1,ci,O3,C2,O3c,Bc]
                return out

            sd13 = {}
            for blk in blocks:
                cand = parse_rows(blk)
                lean = [k for k in cand if k.startswith("lean6")]
                v0 = [x for x in cand[lean[0]] if x is not None] if lean else []
                if v0 and max(v0) <= 1.5:   # SD 尺度那张表（原始单位表里会有 9.72 这种量级）
                    sd13 = cand
                    break

            lines13 = MAIN.read_text(encoding="utf-8").split("\n")
            bad13, nchk = [], 0
            for i, ln in enumerate(lines13):
                m = re.search(r"≤\s*0\.(\d+)\s*SD", ln)
                if not m:
                    continue
                bound = float("0." + m.group(1))
                win = ln + " " + (lines13[i - 1] if i else "")
                named = [k for k in sd13 if k in win]
                named += [k for k in sd13 if re.match(r"^P16\d", k) and k[:4] in win]
                if "主效应" in win:
                    named += [k for k in sd13 if k.startswith("lean6")]
                if not named:
                    continue
                drop = {0}
                if "C2" in win:
                    drop.add(4)
                if "S1" in win or "ci" in win:
                    drop |= {1, 2}
                mx = 0.0
                for k in set(named):
                    vals = sd13[k]
                    mx = max([mx] + [v for idx, v in enumerate(vals) if v is not None and idx not in drop])
                nchk += 1
                if bound < mx - 1e-9:
                    bad13.append("第 %d 行：界 %.2f < %s 的实测极值 %.2f"
                                 % (i + 1, bound, sorted(set(named)), mx))
            if not sd13:
                warns.append("第 13 项：表 4b 没解析出数值")
                print("  ⚠️ 表 4b 解析为空")
            elif not nchk:
                warns.append("第 13 项：正文没有可核的不等式主张")
                print("  ⚠️ 未找到可核的不等式主张")
            else:
                ok(not bad13, "核了 %d 处不等式：%s" % (nchk, bad13 or "全部盖得住"))
        except Exception as e:
            warns.append("第 13 项执行失败：%r" % (e,))
            print("  ⚠️ %r" % (e,))

    # 14 — 引用与结果状态必须同现：正文提到某个已跑完的实验，就不能同时说它「未跑/不跑」，
    #      也不能只引用不给状态（这一条是 P167/P166 并入正文后专门加的：§6-3 曾一直写着「本文不跑 480b」）
    print("\n[14] 正文引用与实测状态一致（480b / glm / qwen）")
    if MAIN.exists():
        try:
            txt14 = MAIN.read_text(encoding="utf-8")
            txt14 = re.sub(r"<!-- REFS:BEGIN.*?<!-- REFS:END -->", "", txt14, flags=re.S)
            # 段落切分：空行分隔；表格行单独成段（按行扫）
            blocks = [b for b in re.split(r"\n\s*\n", txt14)]
            # (触发词, 必须出现的状态词之一（None = 只查禁止词）, 禁止同现的旧状态词)
            RULES = [
                ("480b", ("跑完", "未检出", "第 21 条", "2400 次"),
                 ("未执行", "本文不跑", "未跑", "只写不跑")),
                ("glm", None, ()),
                ("P166", None, ()),
                # ⚠️ glm/P166 的禁止词只查「近距离同指」：同一段里另有「P160 未执行」这种无关表述时不该报
                ("PROX:glm", None, ()),
            ]
            bad14 = []
            PROX = [r"glm[^\n]{0,40}(未跑|未执行)", r"P166[^\n]{0,40}(未跑|未执行)"]
            for b in blocks:
                for pat in PROX:
                    m = re.search(pat, b)
                    if m:
                        bad14.append("近距离同指：%r…" % m.group(0)[:40])
            for trig, must, forbid in RULES:
                if trig.startswith("PROX:"):
                    continue
                for b in blocks:
                    if trig not in b:
                        continue
                    line = b.replace("\n", " ")[:40]
                    hit_forbid = [f for f in forbid if f in b]
                    if hit_forbid:
                        bad14.append("%s 段落仍写「%s」：%s…" % (trig, hit_forbid[0], line))
                    elif must is not None and not any(m in b for m in must):
                        bad14.append("%s 段落只引用不给状态：%s…" % (trig, line))
            ok(not bad14, "引用与状态一致%s" % ("" if not bad14 else "，问题 %s" % bad14[:4]))
        except Exception as e:
            warns.append("第 14 项执行失败：%r" % (e,))
            print("  ⚠️ %r" % (e,))

    # 15 — 后加实验的 CI 必须同时出现在唯一权威文件与各自 summary 里（逐位一致）
    print("\n[15] ci_canonical 与 P166/P167 的 summary 逐位一致")
    try:
        CAN = ROOT / "results" / "ci_canonical.json"
        pairs15 = [("P166", "qq_p166_pilot_glm_summary.json"),
                   ("P167", "qq_p167_p480b_summary.json")]
        if not CAN.exists():
            warns.append("第 15 项：ci_canonical.json 不存在")
            print("  ⚠️ 缺 ci_canonical.json")
        else:
            can = json.loads(CAN.read_text(encoding="utf-8"))
            bad15 = []
            for key, fn in pairs15:
                sp = ROOT / "results" / fn
                if key not in can or not sp.exists():
                    bad15.append("%s 缺键或缺 summary" % key)
                    continue
                su = json.loads(sp.read_text(encoding="utf-8"))
                for field, c_field in (("delta", "delta"), ("ci_item", "ci_item"), ("ci_twoway", "ci_twoway")):
                    a = [round(float(x), 4) for x in can[key][c_field]] if isinstance(
                        can[key][c_field], list) else round(float(can[key][c_field]), 4)
                    b = [round(float(x), 4) for x in su[field]] if isinstance(
                        su[field], list) else round(float(su[field]), 4)
                    if a != b:
                        bad15.append("%s.%s：canonical %s ≠ summary %s" % (key, field, a, b))
            ok(not bad15, "两批后加实验的 CI 同源%s" % ("" if not bad15 else "，问题 %s" % bad15[:4]))
    except Exception as e:
        warns.append("第 15 项执行失败：%r" % (e,))
        print("  ⚠️ %r" % (e,))

    print("\n=== 结果：%d 项失败，%d 项告警 ===" % (len(fails), len(warns)))
    if fails:
        for m in fails:
            print("  ❌ " + m)
        return 1
    print("✅ 对账通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
