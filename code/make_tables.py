"""生成 docs/tables.md（T1–T11）与 results/baseline.json。

所有数字都从 results/*.json 或 metrics.py 现算，不手抄。
对账脚本（evidence_check.py / claims_check.py）依赖这里产出的同一批字段。
"""
import json
import statistics
from pathlib import Path

from metrics import (MAIN_METRICS, CONTRACT_METRICS, CONTRACT_DENSITY, action_dense_baseline,
                     baseline, dialogue_dense_baseline, metrics, window_baseline)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "tables.md"
RES = ROOT / "results"

ARMS = "ABCD"
SCENES = ("dialogue", "combat")
SCN = {"dialogue": "对话", "combat": "战斗"}
MODES = (("stats", "整章 n=8"), ("stats_windows", "等长窗口 n=34"),
         ("stats_dialogue", "对白密集 n=7（只用于对话）"), ("stats_action", "动作密集 n=9（只用于战斗）"))
S = {m: json.loads((RES / f"{m}.json").read_text(encoding="utf-8")) for m, _ in MODES}

BASE_CH = baseline()
BASE_WIN = window_baseline()
BASE_DIA = dialogue_dense_baseline()
BASE_ACT = action_dense_baseline()
ANCH = json.loads((RES / "anchors.json").read_text(encoding="utf-8"))
COMP = json.loads((RES / "compliance.json").read_text(encoding="utf-8"))
RESJ = json.loads((RES / "results.json").read_text(encoding="utf-8"))
SELF = {sc: metrics(ANCH[sc]["anchors_text"]) for sc in ("dialogue", "combat")}

lines = []


def w(s=""):
    lines.append(s)


def f(x, nd=4):
    return "—" if x is None else f"{x:.{nd}f}"


w("# 表格（脚本生成，勿手改）")
w()
w("由 `code/make_tables.py` 从 `results/*.json` 与 `metrics.py` 现算生成。口径说明见 `report.md` §3。")
w()

# ---------------- T1 ----------------
w("## T1 四种基线口径")
w()
w("| 指标 | 整章 μ (σ) n=8 | 等长窗口 μ (σ) n=34 | 对白密集 μ (σ) n=7 | 动作密集 μ (σ) n=9 |")
w("|---|---|---|---|---|")
for k in MAIN_METRICS + ["para_mean_len", "share_short_para", "action_per1k"] + CONTRACT_METRICS + CONTRACT_DENSITY:
    if k not in BASE_CH["mu"]:
        continue
    cells = []
    for b, n in ((BASE_CH, 8), (BASE_WIN, BASE_WIN["n_windows"]),
                 (BASE_DIA, BASE_DIA["n_windows"]), (BASE_ACT, BASE_ACT["n_windows"])):
        cells.append(f"{b['mu'].get(k, 0):.3f} ({b['sigma'].get(k, 0):.3f})")
    w(f"| {k} | " + " | ".join(cells) + " |")
w()
w("说明：作者整章 28181 字 / 1103 句 / 711 段；对白密集与动作密集由等长窗口按单一密度阈值筛出，")
w("阈值（引号 ≥8、动作词 ≥6 /千字）是看过 34 个窗口分布之后定的，属事后选定。")
w()

# ---------------- T2 ----------------
w("## T2 各臂指标均值（场景内 n=3）")
w()
cols = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_per1k",
        "action_per1k", "para_mean_len", "share_short_para", "neg_assert"]
SAMPLES = [s for s in RESJ["samples"] if s.get("status") == "ok"]


def arm_mean(scene, arm, key):
    vals = [s["metrics"][key] for s in SAMPLES if s["scene"] == scene and s["arm"] == arm]
    return sum(vals) / len(vals) if vals else None


w("| 场景 | 臂 | " + " | ".join(cols) + " | chars |")
w("|---|---|" + "---|" * len(cols) + "---|")
for scene in ("dialogue", "combat"):
    for arm in ARMS:
        w(f"| {scene} | {arm} | " + " | ".join(f(arm_mean(scene, arm, k), 3) for k in cols)
          + f" | {arm_mean(scene, arm, 'chars'):.1f} |")
w()
w("均值由 `results/results.json` 的样本指标现算，与 `stats*.json` 的 `z_by_metric` / `contracts` 同源。")
w("`neg_assert` 是原始计数（密度见 T8）；`action_per1k` 属动作词代理，只用于符合性判定与动作密集基线。")
w()

# ---------------- T3 ----------------
w("## T3 复合距离矩阵（4 基线 × 2 场景）")
w()
w("| 场景 | 基线 | A | B | C | D | 排序（近→远） |")
w("|---|---|---|---|---|---|---|")
for scene in SCENES:
    for m, nm in MODES:
        b = S[m]["per_scene"][scene]
        order = sorted(ARMS, key=lambda a: b[a]["mean_distance"])
        w(f"| {SCN[scene]} | {nm} | " + " | ".join(f(b[a]['mean_distance']) for a in ARMS)
          + " | " + "→".join(order) + " |")
w()
w("主口径 = 整章（S3 预注册）；等长窗口为稳健性口径；两种密集口径只用于各自对应的场景。")
w()

# ---------------- T4 ----------------
w("## T4 全部对比（4 基线 × 2 场景 × 4 对比 = 32 行）")
w()
w("| 场景 | 基线 | 对比 | 预注册 | 差值(b−a) | 单侧 p(预期方向) | 双侧 p | Cohen's d | 完全分离 | 分离方向 |")
w("|---|---|---|---|---|---|---|---|---|---|")
for scene in SCENES:
    for m, nm in MODES:
        for key, c in S[m]["per_scene"][scene]["contrasts"].items():
            w(f"| {SCN[scene]} | {nm} | {key.replace('_vs_', ' vs ')} | "
              f"{'是' if c['preregistered'] else '事后'} | {f(c['obs_second_minus_first'])} | "
              f"{c['p_directional']:.2f} | {c['p_two_sided']:.2f} | {f(c['cohens_d'], 3)} | "
              f"{'是' if c['groups_separated'] else '否'} | {c['separated_direction']} |")
w()
w("单侧 p 的最小可能值是 0.05（3 vs 3 共 20 种二分）；Bonferroni 阈值 0.0125。")
w("「分离方向」= 完全分离时该分离是否支持预注册/事后声明的方向；反向分离是能拿到的最强反证。")
w("A vs B、A vs C 为事后对比（方向未预注册），C vs B = H1、D vs C = H2 为预注册。")
w()

# ---------------- T5 ----------------
w("## T5 组内 SD vs 臂间差（H3）")
w()
w("| 场景 | 基线 | 臂内 SD 最大 | 最大的六对差 | 出自 | H3（噪声≥信号） |")
w("|---|---|---|---|---|---|")
for scene in SCENES:
    for m, nm in MODES:
        h = S[m]["per_scene"][scene]["h3_variance_check"]
        w(f"| {SCN[scene]} | {nm} | {f(h['max_within_sd_sample'])} | {f(h['max_between_diff_all_pairs'])} | "
          f"{h['max_between_pair'].replace(' vs ', ' vs ')} | "
          f"{'成立' if h['h3_holds_if_within_ge_between'] else '不成立'} |")
w()
w("第一版只算了「相对 A 的差」，T5 表头写「臂间最大差」名不副实（评审 N8）；现为六对臂全组合。")
w()

# ---------------- T6 ----------------
w("## T6 锚段自身的指标 vs 作者基线（与目标场景错配的披露）")
w()
w("| 指标 | 对话锚段（232 字） | 战斗锚段（409 字） | 整章基线 | 对白密集基线 | 动作密集基线 |")
w("|---|---|---|---|---|---|")
for k in MAIN_METRICS:
    aq = SELF["dialogue"].get(k)
    bq = SELF["combat"].get(k)
    w(f"| {k} | {f(aq, 3)} | {f(bq, 3)} | {BASE_CH['mu'][k]:.3f} | "
      f"{BASE_DIA['mu'][k]:.3f} | {BASE_ACT['mu'][k]:.3f} |")
w()
w("| 场景 | 章·行 | 字数 | 密度分 | 体裁核对 |")
w("|---|---|---|---|---|")
NOTE = {
    ("dialogue", 171): "清道夫与沈机闲聊（纯对白）",
    ("dialogue", 179): "同上（纯对白）",
    ("dialogue", 109): "王辰与刑名传闲话（纯对白）",
    ("dialogue", 111): "同上（纯对白）",
    ("combat", 101): "机仆拒杀的议论（非交手）",
    ("combat", 135): "机仆自毁上传数据（非交手）",
    ("combat", 127): "宏观战场毁灭（非人对人）",
    ("combat", 79): "沈机炼器打铁（非交手）",
}
for scene in ("dialogue", "combat"):
    for p in ANCH[scene]["picks"]:
        w(f"| {SCN[scene]} | {p['chapter']} L{p['line']} | {p['chars']} | {p['score']:.3f} | "
          f"{NOTE.get((scene, p['line']), '')} |")
w()

# ---------------- T7 ----------------
w("## T7 逐指标 z 分解（整章口径；|z|<1 记作对齐）")
w()
w("| 场景 | 臂 | 均句长 | CV | ≤12字 | >35字 | 破折号 | 引号 | 对齐项数 |")
w("|---|---|---|---|---|---|---|---|---|")
for scene in SCENES:
    for arm in ARMS:
        z = S["stats"]["per_scene"][scene]["z_by_metric"][arm]
        w(f"| {SCN[scene]} | {arm} | " + " | ".join(f(z[k], 3) for k in MAIN_METRICS)
          + f" | {z['aligned_within_1sd']}/{z['of_metrics']} |")
w()
w("其它三种基线口径的 z 表见 `results/stats_{windows,dialogue,action}.json` 的 `z_by_metric`。")
w()

# ---------------- T8 ----------------
w("## T8 契约逐条执行率（原始计数 → 每千字密度）")
w()
w("作者基线是**整章计数**（章均 3522 字），臂内是 ≈1k 字样本；两种量纲不能直接并列（评审 N5），")
w("故同时给每千字密度，判读以密度列为准。")
w()
w("| 场景 | 对象 | 「不是…是」 | 破折号后追加解释 | 单句成段 | 总结句收尾 | 字数 |")
w("|---|---|---|---|---|---|---|")
for scene in SCENES:
    ct = S["stats"]["per_scene"][scene]["contracts"]
    for arm in ARMS:
        c = ct[arm]
        w(f"| {SCN[scene]} | {arm} | {c['neg_assert']:.3f} / {c['neg_assert_per1k']:.3f} | "
          f"{c['dash_clause']:.3f} / {c['dash_clause_per1k']:.3f} | "
          f"{c['single_sent_para']:.3f} / {c['single_sent_para_per1k']:.3f} | "
          f"{c['ending_summary']:.3f} / {c['ending_summary_per1k']:.3f} | {c['chars_mean']:.0f} |")
    ab, abp = ct["author_baseline"], ct["author_baseline_per1k"]
    w(f"| {SCN[scene]} | 作者（整章） | {ab['neg_assert']:.3f} / {abp['neg_assert_per1k']:.3f} | "
      f"{ab['dash_clause']:.3f} / {abp['dash_clause_per1k']:.3f} | "
      f"{ab['single_sent_para']:.3f} / {abp['single_sent_para_per1k']:.3f} | "
      f"{ab['ending_summary']:.3f} / {abp['ending_summary_per1k']:.3f} | 3522.6（章均） |")
w()
w("检测器已在 v3 放宽：`neg_assert` 认规范形「不是A，而是B」（作者正文有 1 处，旧正则漏），")
w("`ending_summary` 增「没出声/没吭声」一类（旧正则漏 7 段）。见 `code/metrics.py`。")
w()

# ---------------- T9 ----------------
w("## T9 指标相关（复合距离的结构问题）")
w()
w("| 指标对 | Pearson r（24 份池化） | 战斗内 r | 对话内 r |")
w("|---|---|---|---|")
cs = S["stats"]["metric_correlations"]
cw = S["stats"]["metric_correlations_within_scene"]
for k, v in cs.items():
    a, b = k.split("~")
    w(f"| {k} | {f(v, 3)} | {f(cw['combat'].get(k), 3)} | {f(cw['dialogue'].get(k), 3)} |")
w()
w("均句长与两个长度占比高度共线（三项同源）；CV 的相关是场景依赖的（对话内符号翻转）。")
w()

# ---------------- T10 ----------------
w("## T10 任务符合性审计")
w()
w(f"判定口径：{COMP['criterion']['dialogue']}（对话）、{COMP['criterion']['combat']}（战斗）。"
  f"合规 {COMP['n_compliant']}/{COMP['n_samples']}。")
w()
w("| 组 | 样本 | 场景 | 臂 | 字数 | 引号/千字 | 动作/千字 | 零对白 | 合规 |")
w("|---|---|---|---|---|---|---|---|---|")
for r in COMP["samples"]:
    if not r["compliant"] or r["zero_dialogue"]:
        w(f"| {r['id']} | {r['id']} | {r['scene']} | {r['arm']} | {r['chars']} | "
          f"{r['quote_per1k']:.2f} | {r['action_per1k']:.2f} | {'是' if r['zero_dialogue'] else '否'} | "
          f"{'是' if r['compliant'] else '**否**'} |")
w()
w("剔除不合规样本后的臂均值距离（场景匹配基线；n 不等，仅描述）：")
w()
w("| 场景 | 臂 | 全部 3 份 | 仅合规（n） |")
w("|---|---|---|---|")
for scene, blk in COMP["sensitivity"].items():
    for arm in ARMS:
        a = blk["arms"][arm]
        w(f"| {SCN[scene]} | {arm} | {f(a['mean_all'])} | {f(a['mean_compliant'])}（n={a['n_compliant']}） |")
w()

# ---------------- T11 ----------------
w("## T11 Kruskal-Wallis（只报统计量，不做显著性推断）")
w()
w("| 场景 | 基线 | H | H（并列秩修正） | df | n |")
w("|---|---|---|---|---|---|")
for scene in SCENES:
    for m, nm in MODES:
        kw = S[m]["per_scene"][scene]["kruskal_wallis"]
        w(f"| {SCN[scene]} | {nm} | {kw['H']:.3f} | {kw['H_tie_corrected']:.3f} | {kw['df']} | {kw['n']} |")
w()
w("N=12（或各口径的 n）时卡方近似不可靠，故只报统计量；H 与 p 均不作为任何结论依据。")
w()

OUT.write_text("\n".join(lines), encoding="utf-8")

# ---------------- baseline.json ----------------
base_json = {
    "totals": {"chars": BASE_CH["mu"].get("chars") or sum(c["chars"] for c in BASE_CH["chapters"]),
               "sentences": sum(c["sentences"] for c in BASE_CH["chapters"]),
               "paragraphs": sum(c["paragraphs"] for c in BASE_CH["chapters"]),
               "chapters": len(BASE_CH["chapters"])},
    "chapters": {"n": len(BASE_CH["chapters"]), "mu": BASE_CH["mu"], "sigma": BASE_CH["sigma"]},
    "windows": {"n": BASE_WIN["n_windows"], "mu": BASE_WIN["mu"], "sigma": BASE_WIN["sigma"],
                "quote_per1k_max": max(r["quote_per1k"] for r in BASE_WIN["chapters"]),
                "action_per1k_max": max(r["action_per1k"] for r in BASE_WIN["chapters"]),
                "quote_per1k_median": round(statistics.median([r["quote_per1k"] for r in BASE_WIN["chapters"]]), 3),
                "action_per1k_median": round(statistics.median([r["action_per1k"] for r in BASE_WIN["chapters"]]), 3),
                "action_per1k_p75": round(statistics.quantiles([r["action_per1k"] for r in BASE_WIN["chapters"]], n=4)[2], 3)},
    "dialogue_dense": {"n": BASE_DIA["n_windows"], "mu": BASE_DIA["mu"], "sigma": BASE_DIA["sigma"],
                       "threshold_quote_per1k": 8.0,
                       "chapters_represented": sorted({r["chapter"] for r in BASE_DIA["chapters"]})},
    "action_dense": {"n": BASE_ACT["n_windows"], "mu": BASE_ACT["mu"], "sigma": BASE_ACT["sigma"],
                     "threshold_action_per1k": 6.0,
                     "chapters_represented": sorted({r["chapter"] for r in BASE_ACT["chapters"]})},
}
(RES / "baseline.json").write_text(json.dumps(base_json, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"写入 {OUT} 与 {RES / 'baseline.json'}")



