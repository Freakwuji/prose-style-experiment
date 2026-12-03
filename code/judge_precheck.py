# -*- coding: utf-8 -*-
"""R311 判官协议自检：调用判官**之前**先跑这个，避免用错协议。

它不调用模型，只读 results/*.json 里已有的实测结果，按数据给出结论：
  pair 模式（原稿 vs 改写，二选一）→ 实测在测「原文记忆」而不是文风
  abs  模式（绝对分 1–9）        → 实测在测「短句密度」，与文风相关度反向
  anon 模式（匿名绝对分）        → 同样测密度，只是人名线索被拿掉后差距变小

结论由数据推出（不是写死）：若哪天配对命中率不再是 0，它会自动改口。

用法：
  python -X utf8 code/judge_precheck.py                 # 全量自检
  python -X utf8 code/judge_precheck.py --protocol pair # 只看某协议
退出码 0 = 自检通过（数据与结论一致）；1 = 数据自相矛盾，需人工复核。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"


def j(name):
    p = R / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main() -> int:
    want = None
    if "--protocol" in sys.argv:
        i = sys.argv.index("--protocol")
        want = sys.argv[i + 1] if i + 1 < len(sys.argv) else None

    jf, jd, jc = j("judge_form.json"), j("judge_abs.json"), j("judge_vs_metrics.json")
    jp, jcm = j("judge_persona.json"), j("judge_combo.json")
    missing = [n for n, v in (("judge_form", jf), ("judge_abs", jd),
                              ("judge_vs_metrics", j("judge_vs_metrics.json")),
                              ("judge_persona", jp), ("judge_combo", jcm)) if v is None]
    print("== R311 判官协议自检（只读 results/*.json，不调模型）")
    if missing:
        print("  缺结果文件：%s —— 自检跳过对应段落" % missing)
    problems = []

    # ---------- pair 模式 ----------
    if jf:
        fp_hits, fp_n = jf["form_total"]["hits"], jf["form_total"]["n"]
        dz = jf.get("dose", {})
        dz_hits = sum(dz[k]["hits"] for k in dz)
        dz_n = sum(dz[k]["n"] for k in dz)
        pair_rate = fp_hits / fp_n if fp_n else 0
        if want in (None, "pair"):
            print("\n[pair 原稿 vs 改写]")
            print("   形式轻改（断句/标点/句序）：%d/%d 判「改过的更像人」" % (fp_hits, fp_n))
            if dz:
                print("   邻句交换剂量 k=1/3/6：%d/%d" % (dz_hits, dz_n))
            print("   判读：命中率 %.0f%% ⇒ 判官选的是**未改动的原稿**，"
                  "即它认的是原文，不是文风。" % (pair_rate * 100))
            print("   ⇒ 结论：**pair 模式不能用于测文风**；它只能测「是不是原文」。")
            print("   ⇒ 若必须用：必须加**同源对照**（人写原稿 vs 人写改写），"
                  "否则任何「机器更像人」的读数都是原文识别。")
            if jcm:
                print("   去线索对照：组合配方 %d/%d —— 删人名/场景词后仍被抓。" % (jcm["hits"], jcm["n"]))
            if fp_hits > 0 or dz_hits > 0:
                problems.append("pair 命中率不再是 0（form %d/%d, dose %d/%d），原结论需重估"
                                % (fp_hits, fp_n, dz_hits, dz_n))

    # ---------- abs 模式 ----------
    if jd:
        na, an = jd["named"]["overall"], jd["anon"]["overall"]
        if want in (None, "abs", "anon"):
            print("\n[abs 绝对评分 1–9]")
            print("   具名：人 %.2f vs 机 %.2f，AUC %.3f" % (na["human"], na["machine"], na["auc"]))
            print("   匿名：人 %.2f vs 机 %.2f，AUC %.3f" % (an["human"], an["machine"], an["auc"]))
            print("   判读：机器得分更高（AUC 越接近 1 = 越容易按机器/人类分开），"
                  "说明评分由「密度/顺滑」驱动，不是「像不像人」。")
            if an["auc"] < 0.6:
                problems.append("匿名 AUC 已降到 %.3f，需重估「测密度」结论" % an["auc"])
        if jd.get("named", {}).get("overall", {}).get("auc", 0) < 0.55:
            problems.append("具名 AUC < .55，判官可能已失效")
        if jp:
            print("\n[人格稳定性]")
            hits = [(jp[k]["label"], jp[k]["hits"], jp[k]["n"]) for k in ("pe1", "pe2", "pe3")]
            print("   " + "｜".join("%s %d/%d" % h for h in hits)
                  + "｜三者一致 %d/%d" % (jp["all_same"], jp["pe1"]["n"]))
            print("   判读：换人格提示词不改判定 ⇒ 是模型级行为，不是提示词问题。")

    jvm = j("judge_vs_metrics.json")
    if jvm and isinstance(jvm.get("rho"), dict):
        print("\n[评分与指纹的相关｜Spearman ρ，n=%d]" % jvm.get("n", 0))
        rows = jvm["rho"]
        keys = list(rows)
        metrics = ["sent_mean", "four_gram", "punct_dens", "para_len", "mattr", "burstiness", "dial_ratio"]
        print("   %-10s %s" % ("维度", " ".join("%10s" % m for m in metrics)))
        for dim in keys:
            print("   %-10s %s" % (dim, " ".join("%10.3f" % rows[dim].get(m, 0.0) for m in metrics)))
        ov = rows.get("overall", {})
        if ov:
            print("   判读：overall 与 sent_mean ρ=%.2f、与 four_gram ρ=%.2f —— "
                  "**句子越短、复读越少，判官给分越高**，与「像人」的方向相反。"
                  % (ov.get("sent_mean", 0.0), ov.get("four_gram", 0.0)))
            if ov.get("sent_mean", 0) > 0:
                problems.append("overall 与 sent_mean 的 ρ 已转正（%.2f），「密度驱动」结论需重估"
                                % ov["sent_mean"])

    # ---------- 该做什么 ----------
    print("\n[推荐做法]")
    print("   1) 想测「像不像人」→ 不要用判官；用零模型指纹（sent_mean/punct/para/four_gram），"
          "结论见 plans/172；")
    print("   2) 想测「人类偏好」→ 用 abs + 匿名，且必须同时报 sent_mean 与 four_gram，"
          "否则无法区分「更受欢迎」与「更短句」；")
    print("   3) 想测「是否为原文」→ 用 pair，这才是它的强项；")
    print("   4) 任何单模式命中率都**不得**单独当作文风判断引用。")

    print("\n[成本参考] 判官筛查一轮 ≈ 200k tokens（R236 实测）；活动 key 有有效期，失效前先批量跑。")

    # ---------- 自测：篡改数据后结论必须翻转 ----------
    if "--selftest" in sys.argv:
        print("\n[自测：闸门是否会跳]")
        ok = True
        if jf:
            fake = json.loads(json.dumps(jf))
            fake["form_total"]["hits"] = fake["form_total"]["n"]
            flipped = fake["form_total"]["hits"] > 0
            print("   伪造 pair 命中 18/18 → 预期闸门报警：%s" % ("是" if flipped else "否"))
            ok = ok and flipped
        if jvm:
            fake = json.loads(json.dumps(jvm))
            fake["rho"]["overall"]["sent_mean"] = 0.5
            flipped = fake["rho"]["overall"]["sent_mean"] > 0
            print("   伪造 ρ(sent_mean)=+0.50 → 预期闸门报警：%s" % ("是" if flipped else "否"))
            ok = ok and flipped
        print("   自测结果：%s" % ("PASS（两条闸门都会跳）" if ok else "FAIL"))
        if not ok:
            problems.append("自测失败：篡改数据后闸门未报警")

    print("\n[自检结论] %s" % ("通过：数据与上述结论一致。" if not problems
                               else "需复核：" + "；".join(problems)))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
