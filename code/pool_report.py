# -*- coding: utf-8 -*-
"""池版收卷报告：按「抽中的组」汇总人评，并给装置级「几份里几份」。

与 `h7_report.py` 的差别：h7 是固定 4 组、每题人人相同；池版每人只看到 10 组中的
一套，**组被抽中的次数不等**，所以：
- 先用答案键把 `pick` 翻成「甲/乙哪一边是机器」；
- 按**装置**汇总胜率（人评测的是「哪段更像人」），并报 Wilson 区间；
- 同时报「每组被抽中几次」，避免把 1 票的组当结论；
- 装置级的「几份里几份」在 `--band` 模式下算：对池里每份生成稿直接跑 13 轴 + 顶针。

用法：
    python -X utf8 code/pool_report.py                    # 只看票
    python -X utf8 code/pool_report.py --band             # 附：池内每份的带内读数
    python -X utf8 code/pool_report.py --tag pool --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                        # noqa: E402
from probe_anad_vf import rate_vf            # noqa: E402
from h6_summary import resolve as resolve_arm  # noqa: E402  「甲/乙 + ord → 臂名」的唯一权威实现
from cue_taxonomy import CUES, parse          # noqa: E402  「不像人」的勾选清单（plans/98）


MIN_VOTES = 6      # 判者侧实测：同一配对 6 次读数才稳定（收件箱 Q4 依据 R195）


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def run_sql(sql: str) -> list[dict]:
    from make_board import rows_of as _r  # 复用同一套执行口径（含 Columns/Rows 解析）
    return _r(sql)


def _rate_line(label: str, sub: list[dict], pad: int = 18) -> tuple[str, dict]:
    """一层读数：机器票 k / n + 胜率 + Wilson 95% CI；n<MIN_VOTES 标 pilot。"""
    n = len(sub)
    k = sum(1 for x in sub if x["side"] == "机器")
    p = (k / n) if n else 0.0
    lo, hi = wilson(k, n)
    pilot = "" if n >= MIN_VOTES else "   ← pilot（n<%d）" % MIN_VOTES
    txt = "%-*s %4d %4d %6.1f%%  %5.1f–%5.1f%%%s" % (
        pad, label, k, n, 100 * p, 100 * lo, 100 * hi, pilot)
    return txt, {"k": k, "n": n, "rate": (round(p, 4) if n else None),
                 "ci": [round(lo, 4), round(hi, 4)], "pilot": n < MIN_VOTES}


def sensitivity(dec: list[dict], idx: dict) -> dict:
    """P1 分层回放：位置(ord) / 用时(ms) / A-B 字数差 / 是否勾选 → 机器胜率。

    wave1（首版）与 wave3（去同质化版）**分开报，绝不合并**：两批票来自不同页面与不同评者。
    字数差取自 pool_index 的 n_cjk_a/n_cjk_b（同一组两侧的汉字数），与展示位置无关。
    """
    def cjk_diff(it: str):
        m = idx.get(it) or {}
        a, b = m.get("n_cjk_a"), m.get("n_cjk_b")
        if not a or not b:
            return None
        return abs(a - b) / max(a, b)

    out = {}
    for wave, label in (("wave1", "wave1（首版，20 票）"),
                        ("wave2", "wave2（分层版）"),
                        ("wave3", "wave3（去同质化版，14 票）")):
        sub = [x for x in dec if x.get("wave") == wave]
        if not sub:
            print("\n== 分层回放 · %s：没有票" % label)
            continue
        print("\n== 分层回放 · %s（机器胜率；n<%d 只作 pilot，不作结论）"
              % (label, MIN_VOTES))
        print("   %-18s %4s %4s %7s  %s" % ("层", "机器", "n", "胜率", "95% CI"))
        j = {}

        def emit(name: str, s: list[dict]) -> None:
            txt, d = _rate_line(name, s)
            print("   " + txt)
            j[name] = d

        emit("位置=甲位(ord0)", [x for x in sub if x["ord"] == "0"])
        emit("位置=乙位(ord1)", [x for x in sub if x["ord"] == "1"])
        emit("用时<3s", [x for x in sub if 0 < x["ms"] < 3000])
        emit("用时3–10s", [x for x in sub if 3000 <= x["ms"] < 10000])
        emit("用时≥10s", [x for x in sub if x["ms"] >= 10000])
        emit("用时未知", [x for x in sub if x["ms"] <= 0])

        def in_band(x, lo, hi):
            d = cjk_diff(x["item"])
            return d is not None and lo <= d < hi

        emit("字数差<5%", [x for x in sub if in_band(x, 0.0, 0.05)])
        emit("字数差5–15%", [x for x in sub if in_band(x, 0.05, 0.15)])
        emit("字数差≥15%", [x for x in sub if in_band(x, 0.15, 9.0)])
        emit("勾了原因", [x for x in sub if x["why"]])
        emit("没勾原因", [x for x in sub if not x["why"]])
        out[wave] = j
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="pool")
    ap.add_argument("--wave", default="both", choices=["1", "2", "3", "both"],
                    help="池的版本：1=首版（顺序切块）；2=分层版；3=去同质化版；both=合并读数")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--band", action="store_true")
    ap.add_argument("--per-item", dest="per_item", action="store_true",
                    help="附逐组登记表（默认只出装置级；单组 n<6 一律标 insufficient）")
    ap.add_argument("--by-scene-device", dest="by_scene_device", action="store_true",
                    help="附 场景×装置 表：机器胜率越低=越容易被一眼认出")
    ap.add_argument("--defects", action="store_true",
                    help="附缺陷谱诊断（Bc/Dc/A），只看装置侧、不参与判决")
    ap.add_argument("--why", action="store_true",
                    help="附「为什么觉得不像人」勾选统计（C1–C10，按被判为人的一侧对齐）")
    ap.add_argument("--sensitivity", action="store_true",
                    help="P1 分层回放：位置(ord)/用时(ms)/A-B 字数差/是否勾选 四张表，wave 分开不合并")
    a = ap.parse_args()

    keys, idx = {}, {}
    if a.tag == "pool":
        waves = {"1": ("eval_keys", "pool_index.json", "pool_v*.json"),
                 "2": ("eval_keys_v2", "pool_index_v2.json", "pool2_v*.json"),
                 "3": ("eval_keys_v3", "pool_index_v3.json", "pool3_v*.json")}
        use = list(waves) if a.wave == "both" else [a.wave]
        for w in use:
            kdir, ifile, pat = waves[w]
            f = ROOT / "results" / ifile
            if f.exists():
                idx.update(json.loads(f.read_text(encoding="utf-8"))["index"])
            for kf in (ROOT / "results" / kdir).glob(pat):
                keys.update(json.loads(kf.read_text(encoding="utf-8")))
        rows = run_sql("select uid,item,pick,ord,tag,why,ms from eval_answers "
                       "where tag like 'pool%' order by id")
        # 只保留本 wave 答案键里有的条目：wave=3 时旧 wave1/2 的票不该混进来
        # （早先这里没过滤，reads 出「34 条票」但按装置只有 14 条，看着像矛盾）
        n_all = len(rows)
        rows = [r for r in rows if r["item"] in keys]
        if n_all != len(rows):
            print("（库里另有 %d 条旧 wave 的票，不属于本次 wave，已排除）" % (n_all - len(rows)))
        print("池：变体 %s，组 %d，答案键 %d（wave=%s）"
              % ("/".join(use), len(idx), len(keys), a.wave))
    else:
        # 别的 tag（h6/h7…）答案键是单文件；留这个分支是为了能拿真票做回归
        single = ROOT / "results" / "eval_keys" / (a.tag + ".json")
        if not single.exists():
            raise SystemExit("!! 没有 %s 的答案键：%s" % (a.tag, single))
        keys = json.loads(single.read_text(encoding="utf-8"))
        rows = run_sql("select uid,item,pick,ord,tag,why,ms from eval_answers "
                       "where tag='%s' order by id" % a.tag)
    n_h7 = sum(1 for r in rows if idx.get(r["item"], {}).get("instrument") == "h7")
    print("原始判断 %d 条（其中 h7 固定题 %d 条），评者 %d 人"
          % (len(rows), n_h7, len({r["uid"] for r in rows})))
    if not rows:
        print("还没有票。分享链接：…/eval/pool/")

    per_item = defaultdict(lambda: Counter())
    per_item_u = defaultdict(set)
    dev_u = defaultdict(set)
    uid_pick = defaultdict(lambda: Counter())      # uid → 该人的机器/人类 票数（按人聚合用）
    bad = 0
    h7_votes = 0
    why_counts = defaultdict(Counter)   # 被拒一侧（机器/人类）→ cue code 计数
    why_rows = 0
    dec = []                            # P1 分层回放用的逐票记录（已还原边名）
    for r in rows:
        it = r["item"]
        k = keys.get(it)
        if not k:
            continue
        if idx.get(it, {}).get("instrument") == "h7":   # h7 固定题不混进池的装置表
            h7_votes += 1
            continue
        # 库里 pick 存的是**页面位置**「甲/乙」，不是边名；ord（'0'/'1' 字符串）决定该次展示甲乙是否对调。
        # 还原统一走 h6_summary.resolve（h7_report.py 用的同一条权威实现），别在本文件自己拼：
        # 2026-12-03 的真实缺陷是这里曾把原始 pick 直接与 'a'/'b' 比，等于把每一票都判成「人类」。
        try:
            arm = resolve_arm(keys, it, (r.get("pick") or "").strip(), int(r.get("ord") or 0))
        except (KeyError, ValueError):
            bad += 1
            continue
        side = "机器" if arm != "人类" else "人类"
        u = r.get("uid") or "?"
        per_item[it][side] += 1
        per_item_u[it].add(u)
        dev_u[idx.get(it, {}).get("device", "?")].add(u)
        uid_pick[u][side] += 1
        # 「另一段哪里不像人」的勾选：对齐到**被判为不像人**的那一侧
        # （选了人类 ⇒ 被拒的是机器，勾的正是机器的毛病；选机器 ⇒ 被拒的是人类，作对照）
        rej = "人类" if side == "机器" else "机器"
        codes = parse(r.get("why") or "")
        if codes:
            why_rows += 1
        for c in codes:
            why_counts[rej][c] += 1
        dec.append({"item": it, "uid": u, "side": side,
                    "ord": str(int(r.get("ord") or 0)), "ms": int(r.get("ms") or 0),
                    "why": codes, "tag": r.get("tag") or "",
                    "wave": {"v": "wave1", "w": "wave2", "x": "wave3"}.get(it[:1], "other")})
    if bad:
        print("⚠ %d 条票的 item/pick 与答案键对不上，已跳过（不静默吞掉）" % bad)
    if h7_votes:
        print("另有 %d 票落在 h7 嵌入组（4 组固定题），读数见 `code/h7_from_pool.py`" % h7_votes)

    by_dev = defaultdict(lambda: Counter())
    by_scene = defaultdict(lambda: Counter())
    for it, c in per_item.items():
        meta = idx.get(it, {})
        dev = meta.get("device", "?")
        by_dev[dev]["机器"] += c["机器"]
        by_dev[dev]["人类"] += c["人类"]
        by_scene[meta.get("scene", "?")]["机器"] += c["机器"]
        by_scene[meta.get("scene", "?")]["人类"] += c["人类"]

    # 同人重复（人少时的常态）：票级胜率会把重复的人放大，所以再给一列「按人聚合」——
    # 每个评者先算自己的机器胜率，再对评者取中位/区间，避免一个人投 30 票等于 30 个人。
    per_uid_rate = {}
    for u, c in uid_pick.items():
        n = c["机器"] + c["人类"]
        if n:
            per_uid_rate[u] = c["机器"] / n
    rates = sorted(per_uid_rate.values())
    agg = ("按人聚合 %.1f%%（%d 人；区间 %.0f–%.0f%%）"
           % (100 * sum(rates) / len(rates), len(rates), 100 * rates[0], 100 * rates[-1])
           ) if rates else "按人聚合 —"

    print("\n== 按装置（机器被选 = 更像人？）")
    print("%-6s %5s %5s %7s %6s %14s %s" % ("装置", "机器", "人类", "机器胜率", "评者", "同人重复", "95% CI"))
    for dev, c in sorted(by_dev.items()):
        n = c["机器"] + c["人类"]
        k = c["机器"]
        u = len(dev_u.get(dev, ()))
        lo, hi = wilson(k, n)
        print("%-6s %5d %5d %6.1f%% %6d %14s %s"
              % (dev, k, c["人类"], 100.0 * k / max(n, 1), u,
                 "%.1f 票/人" % (n / u) if u else "—",
                 "%.1f–%.1f%%" % (100 * lo, 100 * hi) if n else "—"))
    if len(rates) > 1:
        print("   " + agg + "（票级胜率被同人重复放大时，以这一行为准）")
    print("\n== 按场景")
    for sc, c in sorted(by_scene.items()):
        n = c["机器"] + c["人类"]
        print("%-8s 机器 %3d / 人类 %3d（机器胜率 %.0f%%）"
              % (sc, c["机器"], c["人类"], 100.0 * c["机器"] / max(n, 1)))

    if a.why:
        tot = {k: sum(c.values()) for k, c in why_counts.items()}
        both = (why_counts["机器"].get("BOTH", 0) + why_counts["人类"].get("BOTH", 0))
        print("\n== 为什么觉得不像人（%d 票有勾选；同一票可多选）" % why_rows)
        print("%-4s %-14s %8s %8s" % ("code", "标签", "机器被拒", "人类被拒"))
        from cue_taxonomy import LABEL as CUE_LABEL
        rows_c = [(c[0], c[1]) for c in CUES] + [("C0", CUE_LABEL["C0"]), ("C9", CUE_LABEL["C9"])]
        for code, label in sorted(rows_c, key=lambda c: -why_counts["机器"].get(c[0], 0)):
            m, h = why_counts["机器"].get(code, 0), why_counts["人类"].get(code, 0)
            if not (m or h):
                continue
            print("%-4s %-14s %8d %8d" % (code, label, m, h))
        print("提示：机器被拒那一列才会是「被看见的机器毛病」；人类被拒列是反向对照。")
        if both:
            print("两段都不像人：%d 票（其中被拒的是机器 %d 票、人类 %d 票）——"
                  "这部分票的「强制二选一」是勉强的，做胜率时应知悉。"
                  % (both, why_counts["机器"].get("BOTH", 0), why_counts["人类"].get("BOTH", 0)))
        legacy_m = {k: v for k, v in why_counts["机器"].items() if k not in {c[0] for c in CUES}}
        legacy_h = {k: v for k, v in why_counts["人类"].items() if k not in {c[0] for c in CUES}}
        if legacy_m or legacy_h:
            print("（旧版页面的自由标签，未能映射到 code，单列备查）")
            for k in sorted(set(legacy_m) | set(legacy_h)):
                print("   %-14s %8d %8d" % (k, legacy_m.get(k, 0), legacy_h.get(k, 0)))

    if a.by_scene_device:
        by_sd = defaultdict(lambda: Counter())
        for it, c in per_item.items():
            meta = idx.get(it, {})
            key = (meta.get("scene", "?"), meta.get("device", "?"))
            by_sd[key]["机器"] += c["机器"]
            by_sd[key]["人类"] += c["人类"]
        print("\n== 场景 × 装置（定位「一眼就假」：机器胜率越低越容易被识别）")
        print("%-10s %-5s %5s %5s %8s %s" % ("场景", "装置", "机器", "人类", "机器胜率", "n"))
        for (sc, dev), c in sorted(by_sd.items(), key=lambda kv: (kv[0][0], kv[0][1])):
            n = c["机器"] + c["人类"]
            print("%-10s %-5s %5d %5d %7.1f%% %s"
                  % (sc, dev, c["机器"], c["人类"], 100.0 * c["机器"] / max(n, 1),
                     "（n<%d，仅供参考）" % MIN_VOTES if n < MIN_VOTES else ""))

    once = [it for it, c in per_item.items() if sum(c.values()) == 1]
    print("\n组覆盖：被抽中过 %d 组，其中只被看到 1 次的有 %d 组" % (len(per_item), len(once)))
    print("单组默认不下结论（收件箱 Q4）：每组需 ≥%d 票才给方向，否则标 insufficient。" % MIN_VOTES)

    if a.per_item:
        print("\n== 逐组（只作登记，不作结论）")
        print("%-9s %4s %4s %4s %4s  %s" % ("组", "机器", "人类", "n", "评者", "状态"))
        for it, c in sorted(per_item.items(), key=lambda kv: -sum(kv[1].values())):
            n = c["机器"] + c["人类"]
            u = len(per_item_u.get(it, ()))
            if n < MIN_VOTES:
                state = "insufficient"
            elif c["机器"] == c["人类"]:
                state = "持平"
            else:
                state = "机器占优" if c["机器"] > c["人类"] else "人类占优"
            meta = idx.get(it, {})
            print("%-9s %4d %4d %4d %4d  %s（%s/%s）"
                  % (it, c["机器"], c["人类"], n, u, state,
                     meta.get("device", "?"), meta.get("scene", "?")))


    if a.band:
        band = {k: {"p10": v["p10"], "p90": v["p90"]}
                for k, v in json.loads((ROOT / "results" / "gate.json")
                                       .read_text(encoding="utf-8"))["bands"]["H"]["stats"].items()}
        print("\n== 池内每份的带内读数（装置级「几份里几份」）")
        stat = defaultdict(Counter)
        for it, meta in idx.items():
            f = ROOT / meta["file"]
            if not f.exists():
                continue
            t = f.read_text(encoding="utf-8", errors="replace")
            ax = G.axes(t)
            n13 = sum(1 for k in G.ALL_AXES if band[k]["p10"] <= ax[k] <= band[k]["p90"])
            anad = rate_vf(t)
            full = n13 == 13 and anad <= 3.5
            stat[meta["device"]][("全过" if full else "未全过")] += 1
            stat[meta["device"]]["n13:" + str(n13)] += 1
        for dev, c in sorted(stat.items()):
            tot = c["全过"] + c["未全过"]
            print("%-6s 全过 H 带 %d/%d 份" % (dev, c["全过"], tot))
            print("       在带数分布：%s" % " ".join(
                "%s:%d" % (k.split(":")[1], v) for k, v in sorted(c.items()) if k.startswith("n13:")))

    if a.defects:
        from defect_axes import rates as d_rates
        from probe_bc_split import split_bc
        from cohesion import rates as coh_rates      # T19：承接词密度 S1（每千句，越大越像人）
        print("\n== 缺陷谱诊断（不参与判决；每千汉字）")
        print("Bc_verb = 只算「动词开头」的真·无主动作；tail% = 命中里「以了结尾的状态句」占比")
        print("%-6s %4s %13s %13s %10s %13s %10s %s"
              % ("装置", "n", "Bc 全口径", "Bc_verb", "tail%", "Dc P50/max", "S1↑像人", "A max"))
        per = defaultdict(list)
        for it, meta in idx.items():
            rel = meta.get("file") or ""
            if not rel or meta.get("instrument"):   # h7 固定题没有池正文文件，跳过
                continue
            f = ROOT / rel
            if not f.exists():
                continue
            t = f.read_text(encoding="utf-8", errors="replace")
            row = d_rates(t)
            row.update(split_bc(t))
            try:
                row["S1"] = float(coh_rates(t).get("S1", 0.0))
            except Exception:
                row["S1"] = 0.0
            per[meta["device"]].append(row)
        for dev, rs in sorted(per.items()):
            def col(k):
                v = sorted(r[k] for r in rs)
                return "%.2f/%.2f" % (v[len(v) // 2], v[-1]) if v else "—"
            tot = sum(r["n_all"] for r in rs) or 1
            tail = 100.0 * sum(r["n_tail_only"] for r in rs) / tot
            s1 = sorted(r["S1"] for r in rs)[len(rs) // 2] if rs else 0.0
            print("%-6s %4d %-13s %-13s %9.0f%% %-13s %10.1f %.2f"
                  % (dev, len(rs), col("Bc"), col("bc_verb"), tail, col("Dc"),
                     s1, max((r["A"] for r in rs), default=0)))
        print("（Bc 只是诊断：>10 会误伤刘慈欣 3.3% 窗口、>14 对 R101 失效，见 plans/90；"
              "口径拆分见 plans/92 §3）")
        print("（S1 = 承接词密度，每千句；**越大越像人**。人锚 40.0、池机器稿 0.0（cohesion_profile.json）；"
              "只作诊断，不进判决，见 plans/107）")

    if a.sensitivity:
        sens = sensitivity(dec, idx)
        p = ROOT / "results" / "pool_sensitivity.json"
        cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        cur["sensitivity"] = sens
        cur["sensitivity_rows"] = len(dec)
        p.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/pool_sensitivity.json（sensitivity 段；已合并写，不动 length/ngram）")

    if a.json:
        (ROOT / "results" / "pool_report.json").write_text(json.dumps(
            {"rows": len(rows), "by_device": {k: dict(v) for k, v in by_dev.items()},
             "by_scene": {k: dict(v) for k, v in by_scene.items()},
             "items_seen": len(per_item), "items_once": len(once)},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ results/pool_report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
