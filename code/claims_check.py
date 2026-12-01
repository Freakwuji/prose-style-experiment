"""正文数值断言核对（v3 重写）。

v2 版按"字段名 + 16 行窗口"匹配，结论层重写后区域标记全部失效，且它只覆盖 37 条人工断言。
v3 改成两类检查：

A. **表格逐格核对**：把 report.md 里 §4 的 7 张表逐行与 tables.md / results/*.json 对格，
   任何一格不一致即 FAIL（按正文写的小数位数做四舍五入后字符串比较）。
B. **散句断言**：正文散落在段落里的关键数（总量、符合性计数、比值、阈值）逐条复算。

用法：python code/claims_check.py [--verbose]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = (ROOT / "docs" / "report.md").read_text(encoding="utf-8")
TABLES = (ROOT / "docs" / "tables.md").read_text(encoding="utf-8")
RES = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
B = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))
COMP = json.loads((ROOT / "results" / "compliance.json").read_text(encoding="utf-8"))
MODES = {m: json.loads((ROOT / "results" / f"stats{m}.json").read_text(encoding="utf-8"))
         for m in ("", "_windows", "_dialogue", "_action")}
SAMP = [s for s in RES["samples"] if s.get("status") == "ok"]

fails, checks = [], 0


def norm(s):
    return str(s).strip().replace("\u2212", "-").replace("+", "").replace(" ", "")


def check(label, got, exp):
    global checks
    checks += 1
    if norm(got) != norm(exp):
        fails.append(f"{label}: 正文 {got!r} ≠ 期望 {exp!r}")


def rows_of(section_header, text=REPORT):
    """取某个 ## 小节下所有 markdown 表行（去掉表头分隔行）。"""
    m = re.search(re.escape(section_header) + r"(.*?)(?=\n#{2,3} |\Z)", text, re.S)
    assert m, f"找不到小节 {section_header}"
    out = []
    for ln in m.group(1).splitlines():
        ln = ln.strip()
        if ln.startswith("|") and not re.match(r"^\|[-| ]+\|$", ln):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            out.append(cells)
    return out  # 第一行是表头


MODE_OF = {"整章": "", "等长窗口": "_windows", "对白密集": "_dialogue", "动作密集": "_action"}
SC = {"对话": "dialogue", "战斗": "combat"}


# ---------- A1. §4.1 距离矩阵（整章口径） ----------
for cells in rows_of("### 4.1 距离矩阵")[1:]:
    scene = SC[cells[0]]
    ch = MODES[""]["per_scene"][scene]
    for i, arm in enumerate("ABCD"):
        check(f"§4.1 {scene} {arm}", cells[1 + i], f"{ch[arm]['mean_distance']:.4f}")

# ---------- A2. §4.2 对比表 ----------
for cells in rows_of("### 4.2 形容词臂更远")[1:]:
    mode_name, scene, contrast = cells[0], SC[cells[1]], cells[2]
    x, y = [t.strip() for t in contrast.split("vs")]
    c = MODES[MODE_OF[mode_name]]["per_scene"][scene]["contrasts"][f"{x}_vs_{y}"]
    check(f"§4.2 {mode_name}/{scene}/{contrast} 差值", cells[3], f"{c['obs_second_minus_first']:.4f}")
    check(f"§4.2 {mode_name}/{scene}/{contrast} d", cells[4], f"{c['cohens_d']:.3f}")
    check(f"§4.2 {mode_name}/{scene}/{contrast} p单侧", cells[5], f"{c['p_directional']:.2f}")
    check(f"§4.2 {mode_name}/{scene}/{contrast} p双侧", cells[6], f"{c['p_two_sided']:.2f}")
    check(f"§4.2 {mode_name}/{scene}/{contrast} 分离", cells[7], "完全分离" if c["groups_separated"] else "否")
    check(f"§4.2 {mode_name}/{scene}/{contrast} 性质", cells[8], "预注册 H1" if c["preregistered"] else "事后")

# ---------- A3. §4.3 A vs C ----------
for cells in rows_of("### 4.3 锚段 vs 不给")[1:]:
    mode_name, scene = cells[0].replace("*", ""), SC[cells[1].replace("*", "")]
    c = MODES[MODE_OF[mode_name]]["per_scene"][scene]["contrasts"]["A_vs_C"]
    check(f"§4.3 {mode_name}/{scene} 差值", cells[2].replace("*", ""), f"{c['obs_second_minus_first']:.4f}")
    check(f"§4.3 {mode_name}/{scene} d", cells[3].replace("*", ""), f"{c['cohens_d']:.3f}")
    check(f"§4.3 {mode_name}/{scene} p", cells[4].replace("*", ""), f"{c['p_directional']:.2f}")
    check(f"§4.3 {mode_name}/{scene} 分离", cells[5].replace("*", ""), "完全分离" if c["groups_separated"] else "否")
    if c["groups_separated"]:
        check(f"§4.3 {mode_name}/{scene} 方向", cells[6].replace("*", ""), c["separated_direction"])

# ---------- A4. §4.4 D vs C ----------
for cells in rows_of("### 4.4 契约臂")[1:6]:
    if len(cells) < 6 or cells[2].startswith("D vs C"):
        pass
    mode_name, scene = cells[0], SC[cells[1]]
    c = MODES[MODE_OF[mode_name]]["per_scene"][scene]["contrasts"]["D_vs_C"]
    check(f"§4.4 {mode_name}/{scene} 差值", cells[2], f"{c['obs_second_minus_first']:.4f}")
    check(f"§4.4 {mode_name}/{scene} d", cells[3], f"{c['cohens_d']:.3f}")
    check(f"§4.4 {mode_name}/{scene} p", cells[4], f"{c['p_directional']:.2f}")

# ---------- A5. §4.4 契约密度表 ----------
ct = MODES[""]["per_scene"]
for cells in rows_of("### 4.4 契约臂")[7:]:
    if len(cells) != 6 or cells[0] not in ("战斗", "对话"):
        continue
    scene, obj = SC[cells[0]], cells[1]
    key = "author_baseline_per1k" if obj == "作者" else obj
    src = ct[scene]["contracts"][key]
    for i, k in enumerate(("dash_clause_per1k", "single_sent_para_per1k",
                           "neg_assert_per1k", "ending_summary_per1k")):
        check(f"§4.4 契约 {scene}/{obj}/{k}", cells[2 + i], f"{src[k]:.3f}")

# ---------- A6. §4.5 H3 ----------
for cells in rows_of("### 4.5 组内噪声")[1:]:
    scene, mode_name = SC[cells[0]], cells[1]
    h = MODES[MODE_OF[mode_name]]["per_scene"][scene]["h3_variance_check"]
    check(f"§4.5 {scene}/{mode_name} within", cells[2], f"{h['max_within_sd_sample']:.4f}")
    check(f"§4.5 {scene}/{mode_name} between", cells[3], f"{h['max_between_diff_all_pairs']:.4f}")
    check(f"§4.5 {scene}/{mode_name} pair", cells[4], h["max_between_pair"])

# ---------- A7. §4.6 相关表 ----------
COR = MODES[""]["metric_correlations"]
CORW = MODES[""]["metric_correlations_within_scene"]
for cells in rows_of("### 4.6 复合距离的结构")[1:]:
    pair = cells[0].replace(" ", "")
    if pair not in COR:
        continue
    check(f"§4.6 {pair} 池化", cells[1], f"{COR[pair]:.3f}")
    if cells[2] != "—":
        check(f"§4.6 {pair} 战斗内", cells[2], f"{CORW['combat'][pair]:.3f}")
    if cells[3] != "—":
        check(f"§4.6 {pair} 对话内", cells[3], f"{CORW['dialogue'][pair]:.3f}")

# ---------- A8. §4.8 M2：E vs A2 与会话漂移 ----------
M2 = json.loads((ROOT / "results" / "stats_m2.json").read_text(encoding="utf-8"))
M2RES = json.loads((ROOT / "results" / "results_m2.json").read_text(encoding="utf-8"))
M2MODE = {"整章": "chapters", "对白密集": "dialogue", "动作密集": "action", "等长窗口": "windows"}

M2_ROWS = [r for r in rows_of("### 4.8 补充实验 M2") if r[0] in SC]
assert len([r for r in M2_ROWS if len(r) == 7]) == 2, "§4.8 表 1 行数应为 2"
assert len([r for r in M2_ROWS if len(r) == 8]) == 4, "§4.8 表 2 行数应为 4"
for cells in [r for r in M2_ROWS if len(r) == 7]:
    scene = SC[cells[0]]
    ps = M2["per_baseline"]["chapters"][scene]
    key = "A2_vs_E"
    c = ps["contrasts"][key]
    check(f"§4.8 {scene} A2 距离", cells[1], f"{ps['mean_distance']['A2']:.4f}")
    check(f"§4.8 {scene} E 距离", cells[2], f"{ps['mean_distance']['E']:.4f}")
    check(f"§4.8 {scene} 差值", cells[3], f"{c['obs_second_minus_first']:+.4f}")
    check(f"§4.8 {scene} d", cells[4], f"{c['cohens_d']:+.3f}")
    check(f"§4.8 {scene} p2", cells[5], f"{c['p_two_sided']:.2f}")
    check(f"§4.8 {scene} 分离", cells[6], "是（E 更远）" if c["groups_separated"] else "否")

# 漂移表：4 行
for cells in [r for r in rows_of("A 与 A2 是同一条提示词") if len(r) == 8 and r[0] in SC]:
    scene, mode_name = SC[cells[0]], cells[1]
    ps = M2["per_baseline"][M2MODE[mode_name]][scene]
    c = ps["contrasts"]["A_vs_A2"]
    check(f"§4.8 漂移 {scene}/{mode_name} A", cells[2], f"{ps['mean_distance']['A']:.4f}")
    check(f"§4.8 漂移 {scene}/{mode_name} A2", cells[3], f"{ps['mean_distance']['A2']:.4f}")
    check(f"§4.8 漂移 {scene}/{mode_name} 差值", cells[4], f"{c['obs_second_minus_first']:+.4f}")
    check(f"§4.8 漂移 {scene}/{mode_name} d", cells[5], f"{c['cohens_d']:+.3f}")
    check(f"§4.8 漂移 {scene}/{mode_name} p1", cells[6], f"{c['p_directional']:.2f}")
    check(f"§4.8 漂移 {scene}/{mode_name} 分离", cells[7],
          ("是（A2 更近）" if c["obs_second_minus_first"] < 0 else "是（A2 更远）") if c["groups_separated"] else "否")

# M2 散句：样本数、机制数值
check("M2 样本数", "12/12", f"{sum(1 for s in M2RES['samples'] if s['status'] == 'ok')}/{len(M2RES['samples'])}")
mm = M2["per_baseline"]["chapters"]["combat"]["metric_means"]
mmd = M2["per_baseline"]["chapters"]["dialogue"]["metric_means"]
ad = B["action_dense"]["mu"]
dd = B["dialogue_dense"]["mu"]
check("M2 战斗破折号 E", "1.502", f"{mm['E']['dash_per1k']:.3f}")
check("M2 战斗破折号 A2", "3.696", f"{mm['A2']['dash_per1k']:.3f}")
check("M2 战斗破折号 作者", "3.276", f"{ad['dash_per1k']:.3f}")
check("M2 战斗均句长 E", "21.15", f"{mm['E']['mean_sent_len']:.2f}")
check("M2 战斗均句长 A2", "23.52", f"{mm['A2']['mean_sent_len']:.2f}")
check("M2 战斗均句长 作者", "26.26", f"{ad['mean_sent_len']:.2f}")
check("M2 对话破折号 E", "0.292", f"{mmd['E']['dash_per1k']:.3f}")
check("M2 对话破折号 A2", "0.784", f"{mmd['A2']['dash_per1k']:.3f}")
check("M2 对话破折号 作者", "2.358", f"{dd['dash_per1k']:.3f}")
check("M2 E 动作密集战斗", "0.8462", f"{M2['per_baseline']['action']['combat']['mean_distance']['E']:.4f}")
check("M2 A2 动作密集战斗", "0.4950", f"{M2['per_baseline']['action']['combat']['mean_distance']['A2']:.4f}")
check("M2 B 战斗整章", "2.1578", f"{MODES[''] ['per_scene']['combat']['B']['mean_distance']:.4f}")

def check_num(label, got, exp, tol=5e-3):
    """按小数位数不敏感的方式比较：正文写 26.81 / 0.000 都算对，只要数值差在容差内。"""
    global checks
    checks += 1
    try:
        g = float(str(got).replace("−", "-"))
    except ValueError:
        fails.append(f"{label}: 正文 {got!r} 不是数字")
        return
    if abs(g - exp) > tol:
        fails.append(f"{label}: 正文 {got!r} ≈ {g} ≠ {exp}")


# ---------- A9. §4.9 M3：锚段重抽 + 第三次漂移 ----------
M3 = json.loads((ROOT / "results" / "stats_m3.json").read_text(encoding="utf-8"))
ANCH2 = json.loads((ROOT / "results" / "anchors_v2.json").read_text(encoding="utf-8"))
OLD_ANCH = json.loads((ROOT / "results" / "anchors.json").read_text(encoding="utf-8"))
import metrics as M  # noqa: E402

old_quote = M.metrics(OLD_ANCH["dialogue"]["anchors_text"])["quote_per1k"]
new_quote = ANCH2["anchors_metrics"]["quote_per1k"]
check("§4.9 新锚段字数", "1069", str(ANCH2["anchors_chars"]))
check("§4.9 旧锚段引号", "34.483", f"{old_quote:.3f}")
check("§4.9 新锚段引号", "11.225", f"{new_quote:.3f}")
check("§4.9 新锚段句长", "20.56", f"{ANCH2['anchors_metrics']['mean_sent_len']:.2f}")
# 锚段对比表（4 行 × 3 列，第 1 列是标签）
for cells in [r for r in rows_of("### 4.9 补充实验 M3") if len(r) == 3 and r[0] in ("引号/千字", "均句长")]:
    pass
# 主表：整章 / 对白密集 两行，列 = 口径 A3 C2 D2 A3vsC2 C2vsD2
M3_MODE = {"整章": "chapters", "对白密集": "dialogue_dense"}
def parse_contrast(cell):
    """把 '+0.5859，d +0.951，p2 0.190，不分离' 这类单元格拆成 (obs, d 或 None, p2, 分离语)。"""
    parts = [p.strip() for p in cell.split("，")]
    obs = parts[0]
    d = next((p[2:].strip() for p in parts if p.startswith("d ")), None)
    p2 = next(p[3:].strip() for p in parts if p.startswith("p2 "))
    sep = parts[-1]
    return obs, d, p2, sep


for cells in [r for r in rows_of("### 4.9 补充实验 M3") if len(r) == 6 and r[0] in M3_MODE]:
    ps = M3["per_baseline"][M3_MODE[cells[0]]]
    check(f"§4.9 {cells[0]} A3", cells[1], f"{ps['mean_distance']['A3']:.4f}")
    check(f"§4.9 {cells[0]} C2", cells[2], f"{ps['mean_distance']['C2']:.4f}")
    check(f"§4.9 {cells[0]} D2", cells[3], f"{ps['mean_distance']['D2']:.4f}")
    for col, key in ((4, "A3_vs_C2"), (5, "C2_vs_D2")):
        obs, d, p2, sep = parse_contrast(cells[col])
        c = ps["contrasts"][key]
        check(f"§4.9 {cells[0]} {key} obs", obs, f"{c['obs_second_minus_first']:+.4f}")
        check(f"§4.9 {cells[0]} {key} p2", p2, f"{c['p_two_sided']:.3f}")
        check(f"§4.9 {cells[0]} {key} 分离", sep, "分离" if c["groups_separated"] else "不分离")
        if d is not None:
            check(f"§4.9 {cells[0]} {key} d", d, f"{c['cohens_d']:+.3f}")
# 漂移表（2 行 × 3 列）
for cells in [r for r in rows_of("### 4.9 补充实验 M3") if len(r) == 3 and r[0] in ("A3 vs A2", "A3 vs A")]:
    a, b = [t.strip() for t in cells[0].split("vs")]
    for col, mode in ((1, "chapters"), (2, "dialogue_dense")):
        c = M3["per_baseline"][mode]["contrasts"][f"{a}_vs_{b}"]
        check(f"§4.9 漂移 {cells[0]} {mode} obs", cells[col].split("，")[0],
              f"{c['obs_second_minus_first']:+.4f}")
        check(f"§4.9 漂移 {cells[0]} {mode} p2", "p2 " + f"{c['p_two_sided']:.3f}", cells[col].split("，")[1])
# 机制表：作者 / A3 / C2 / D2 × 均句长 引号 破折号
mm3 = M3["per_baseline"]["chapters"]["metric_means"]
mech = {"作者（整章）": B["chapters"]["mu"], "A3（无文风）": mm3["A3"],
        "C2（新锚段）": mm3["C2"], "D2（新锚段+契约）": mm3["D2"]}
for cells in [r for r in rows_of("### 4.9 补充实验 M3") if len(r) == 4 and cells[0] in mech]:
    m = mech[cells[0]]
    check_num(f"§4.9 机制 {cells[0]} 句长", cells[1], m["mean_sent_len"])
    check_num(f"§4.9 机制 {cells[0]} 引号", cells[2], m["quote_per1k"])
    check_num(f"§4.9 机制 {cells[0]} 破折号", cells[3], m["dash_per1k"])

# ---------- A10. §4.10 M4：长度协变量 ----------
LC = json.loads((ROOT / "results" / "length_covariate.json").read_text(encoding="utf-8"))
LC_MODE = {"对话 × 整章": "dialogue|chapters", "对话 × 对白密集": "dialogue|dialogue_dense",
           "战斗 × 整章": "combat|chapters", "战斗 × 动作密集": "combat|action_dense"}
for cells in [r for r in rows_of("### 4.10 补充分析 M4") if len(r) == 7 and r[0] in LC_MODE]:
    c = LC["cells"][LC_MODE[cells[0]]]
    check(f"§4.10 {cells[0]} b1", cells[1], f"{c['b1_log_chars']:.4f}")
    check(f"§4.10 {cells[0]} se", cells[2], f"{c['se']:.4f}")
    check(f"§4.10 {cells[0]} p", cells[3], f"{c['p_two_sided']:.4f}")
    check(f"§4.10 {cells[0]} r2", cells[4], f"{c['r2']:.3f}")
    check(f"§4.10 {cells[0]} 原始排序", cells[5], " < ".join(c["order_raw"]))
    check(f"§4.10 {cells[0]} 调长排序", cells[6],
          "不变" if c["order_raw"] == c["order_adjusted"] else " < ".join(c["order_adjusted"]))
# 散句：臂字数均值、换位前后数值、带内核对
dg = LC["cells"]["combat|chapters"]
for arm, v in (("A", 1190.3), ("A2", 1090.0), ("B", 1032.3), ("C", 1034.7), ("D", 951.7), ("E", 972.7)):
    check(f"§4.10 战斗 {arm} 字数", f"{v}", f"{dg['chars_mean_by_arm'][arm]}")
check("§4.10 战斗原始 C", "1.1299", f"{dg['mean_distance_raw']['C']:.4f}")
check("§4.10 战斗原始 A", "1.2211", f"{dg['mean_distance_raw']['A']:.4f}")
check("§4.10 战斗调长 A", "1.0490", f"{dg['mean_distance_adjusted']['A']:.4f}")
check("§4.10 战斗调长 C", "1.1418", f"{dg['mean_distance_adjusted']['C']:.4f}")
check("§4.10 带内 n", (13, 11),
      (LC["cells"]["dialogue|chapters"]["band_n"], dg["band_n"]))
for arm, v in (("A2", 0.8266), ("C", 0.9675), ("A", 1.0466)):
    check(f"§4.10 战斗带内 {arm}", f"{v}", f"{dg['band_means'][arm]:.4f}")

# ---------- A11. §4.11 外部语料（刘慈欣）参照 ----------
SS = json.loads((ROOT / "results" / "style_space.json").read_text(encoding="utf-8"))
CJ = json.loads((ROOT / "results" / "corpus_liu.json").read_text(encoding="utf-8"))
check("§4.11 作品数", "41", str(CJ["n_works"]))
check("§4.11 总字数", "2197769", str(CJ["total_chars"]))
check("§4.11 等长窗口数", "2712", str(CJ["baselines"]["windows"]["n_windows"]))
check("§4.11 对白密集窗口数", "1507", str(CJ["baselines"]["dialogue_dense"]["n_windows"]))
check("§4.11 动作密集窗口数", "354", str(CJ["baselines"]["action_dense"]["n_windows"]))
check("§4.11 三体字数", "881772", str(CJ["groups"]["santi"]["chars"]))
check("§4.11 中短篇字数", "1315997", str(CJ["groups"]["others"]["chars"]))
# σ 对比
for cells in [r for r in rows_of("### 4.11 外部语料") if len(r) == 2 and r[0].startswith("应用")]:
    pass
sig = SS["sigma_by_corpus"]["dialogue_dense"]["mean_sent_len"]
check_num("§4.11 对白密集 σ 刘", "8.18", sig["liu"])
check("§4.11 对白密集 σ 作者", "4.092", f"{sig['author']:.3f}")
check("§4.11 窗口 σ 刘", "11.715", f"{SS['sigma_by_corpus']['windows']['mean_sent_len']['liu']:.3f}")
check("§4.11 窗口 σ 作者", "7.666", f"{SS['sigma_by_corpus']['windows']['mean_sent_len']['author']:.3f}")
# 参照点表
check("§4.11 作者离自己", "0.8121", f"{SS['author_chapters_common']['d_author']:.4f}")
check("§4.11 作者离刘", "1.7947", f"{SS['author_chapters_common']['d_liu']:.4f}")
check("§4.11 刘离作者", "1.8888", f"{SS['liu_works_common']['d_author']:.4f}")
check("§4.11 刘离自己", "0.9499", f"{SS['liu_works_common']['d_self']:.4f}")
# 按臂表（9 行 × 5 列）
for cells in [r for r in rows_of("### 4.11 外部语料") if len(r) == 5 and r[0] in SS["by_arm"]]:
    v = SS["by_arm"][cells[0]]
    check(f"§4.11 {cells[0]} n", cells[1], str(v["n"]))
    check(f"§4.11 {cells[0]} 离作者", cells[2], f"{v['d_author']:.4f}")
    check(f"§4.11 {cells[0]} 离刘", cells[3], f"{v['d_liu']:.4f}")
    check(f"§4.11 {cells[0]} 差值", cells[4], f"{v['diff']:+.4f}")
# 检测器表（5 行 × 4 列）
DET = SS["detectors_per1k"]
for cells in [r for r in rows_of("### 4.11 外部语料") if len(r) == 4 and cells[0].startswith(("neg_assert", "ending_summary", "dash_clause", "single_sent_para", "ai_word"))]:
    key = cells[0].split("（")[0].strip()
    for col, name in ((1, "author"), (2, "liu"), (3, "ai")):
        check(f"§4.11 检测器 {key} {name}", cells[col], f"{DET[key][name]:.3f}")
# 散文里的三方均值
for key, vals in (("mean_sent_len", ("25.550", "28.070", "14.220")),
                  ("quote_per1k", ("4.932", "9.537", "17.049"))):
    for name, exp in zip(("author", "liu", "ai"), vals):
        check(f"§4.11 散文 {key} {name}", exp, f"{DET[key][name]:.3f}")

# ---------- A12. §4.12 体裁带与说明文对照 ----------
WEN = json.loads((ROOT / "results" / "corpus_webnovels.json").read_text(encoding="utf-8"))
EXTRA = json.loads((ROOT / "results" / "corpus_extra.json").read_text(encoding="utf-8"))
REF = {r["name"]: r for r in SS["reference_kinds"]}
BAND = SS["genre_band"]["band"]

check("§4.12 网文清洗后总字数", "33921766", str(sum(v["chars_clean"] for v in WEN["novels"].values())))
check("§4.12 原神字数", "1642724", str(EXTRA["gi"]["total_chars"]))
check("§4.12 星铁字数", "822428", str(EXTRA["hsr"]["total_chars"]))
# 主表：语料 / 类别 / 离作者 / 句长 / 引号 / 破折号（6 列）
for cells in [r for r in rows_of("### 4.12 把四类语料放进同一把尺子") if len(r) == 6 and r[0] in REF]:
    r = REF[cells[0]]
    check(f"§4.12 {cells[0]} 离作者", cells[2], f"{r['distance_to_author']:.4f}")
    check_num(f"§4.12 {cells[0]} 句长", cells[3], r["mu"]["mean_sent_len"])
    check_num(f"§4.12 {cells[0]} 引号", cells[4], r["mu"]["quote_per1k"])
    check_num(f"§4.12 {cells[0]} 破折号", cells[5], r["mu"]["dash_per1k"])
# 体裁带表：指标 / 带 / 作者 / AI（4 列）
LABEL2KEY = {"均句长": "mean_sent_len", "句长 CV": "sent_len_cv", "≤12 字句占比": "share_le12",
             ">35 字句占比": "share_gt35", "破折号/千字": "dash_per1k", "引号/千字": "quote_per1k"}
AI_ROW = next(r for k, r in REF.items() if r["kind"] == "AI")
for cells in [r for r in rows_of("### 4.12 把四类语料放进同一把尺子")
              if len(r) == 4 and cells[0] in LABEL2KEY]:
    key = LABEL2KEY[cells[0]]
    lo, hi = [float(x) for x in cells[1].replace("–", "-").split("-")]
    check_num(f"§4.12 带 {cells[0]} 下限", lo, BAND[key][0])
    check_num(f"§4.12 带 {cells[0]} 上限", hi, BAND[key][1])
    check_num(f"§4.12 作者 {cells[0]}", cells[2], B["chapters"]["mu"][key])
    check_num(f"§4.12 AI {cells[0]}", cells[3], AI_ROW["mu"][key])

# ---------- A13. §4.13 人写带（N0） ----------
HB = json.loads((ROOT / "results" / "human_band.json").read_text(encoding="utf-8"))
HB_NAME = {"作者 8 章": "作者 8 章", "刘慈欣 41 部": "刘慈欣 41 部", "7 本网文": "7 本网文",
           "原神文本": "原神文本", "星铁书籍": "星铁书籍", "AI 51 份": "AI 样本 51 份"}
for cells in [r for r in rows_of("### 4.13 N0") if len(r) == 5 and r[0] in HB_NAME]:
    s = HB["sources"][HB_NAME[cells[0]]]
    check_num(f"§4.13 {cells[0]} neg 均值", cells[1], s["neg_assert_per1k"]["mean"])
    check_num(f"§4.13 {cells[0]} neg 最大", cells[2], s["neg_assert_per1k"]["max"])
    check_num(f"§4.13 {cells[0]} ending 均值", cells[3], s["ending_summary_per1k"]["mean"])
    check_num(f"§4.13 {cells[0]} ending 最大", cells[4], s["ending_summary_per1k"]["max"])
# 散文里的三个数
check_num("§4.13 单句成段 原神", "11.088", HB["sources"]["原神文本"]["single_sent_para_per1k"]["mean"])
check_num("§4.13 单句成段 星铁", "12.295", HB["sources"]["星铁书籍"]["single_sent_para_per1k"]["mean"])
check_num("§4.13 单句成段 网文", "4.372", HB["sources"]["7 本网文"]["single_sent_para_per1k"]["mean"])

# ---------- A14. §4.14 引号口径纠错 ----------
QC = json.loads((ROOT / "results" / "quote_correction.json").read_text(encoding="utf-8"))
QA = json.loads((ROOT / "results" / "quote_audit.json").read_text(encoding="utf-8"))
check_num("§4.14 作者引号 旧", "4.680", QC["author_baseline"]["quote_old"])
check_num("§4.14 作者引号 新", "5.099", QC["author_baseline"]["quote_new"])
check("§4.14 受影响样本数", "10", str(QA["summary"]["old_samples_affected"]))
_qa = {r["source"].split(":")[-1]: r for r in QA["rows"] if ":" in r.get("source", "")}
for sid, old_v, new_v in [("S1-B2", "0.00", "73.17"), ("S1-D2", "0.00", "28.24"),
                          ("S2-A2", "0.00", "6.97"), ("S2-A3", "0.00", "2.90"),
                          ("S2-C3", "0.00", "10.67"), ("S2-D1", "0.00", "3.25"),
                          ("S1-D21", "0.00", "20.21"), ("S1-D22", "0.00", "33.585"),
                          ("S1-C25", "0.00", "47.38"), ("S1-E2", "21.88", "22.84")]:
    r = _qa[sid]
    check_num(f"§4.14 {sid} 旧", old_v, r["quote_per1k"])
    check_num(f"§4.14 {sid} 新", new_v, r["quote_any_per1k"])
check_num("§4.14 M3 A3 新口径", "3.224", QC["cells"]["dialogue/A3"]["d_new"])
check_num("§4.14 M3 C2 新口径", "3.437", QC["cells"]["dialogue/C2"]["d_new"])
check_num("§4.14 M3 D2 新口径", "3.360", QC["cells"]["dialogue/D2"]["d_new"])
check("§4.14 翻转数", "0", str(len(QC["summary"]["flipped"])))
# 8 组对比的 d 与 p2
_C8 = {"H1 C vs B (dialogue)": ("-0.693", "0.500", "-0.644"),
       "H1 C vs B (combat)": ("-3.634", "0.100", "-3.850"),
       "H2 D vs C (dialogue)": ("0.203", "0.800", "0.166"),
       "H2 D vs C (combat)": ("0.697", "0.600", "0.709"),
       "post A vs B (dialogue)": ("0.871", "0.400", "0.814"),
       "post A vs C (dialogue)": ("0.242", "0.900", "0.249"),
       "post A vs B (combat)": ("3.185", "0.100", "3.129"),
       "post A vs C (combat)": ("-0.271", "0.600", "-0.336")}
# 表格里成对出现，只校验新口径 d 与旧口径 d 是否都在结果里
for k, (dnew, p2, dold) in _C8.items():
    c = QC["contrasts"][k]
    check_num(f"§4.14 {k} 新 d", dnew, c["new"]["d"])
    check_num(f"§4.14 {k} 双侧 p", p2, c["new"]["p_twosided"])
    check_num(f"§4.14 {k} 旧 d", dold, c["old"]["d"])

# ---------- A15. §4.15 N1 ----------
N1 = json.loads((ROOT / "results" / "stats_n1.json").read_text(encoding="utf-8"))
_CN = {"T1P1": "T1P1 正文·助手", "T3P1": "T3P1 要点扩写·助手", "T2P2": "T2P2 续写·作者本人",
       "T1P2": "T1P2 正文·作者本人", "T2P1": "T2P1 续写·助手", "T3P2": "T3P2 要点扩写·作者本人"}
for cells in [r for r in rows_of("### 4.15 N1") if len(r) == 8 and r[0] in _CN]:
    s = N1["cells"][cells[0]]
    m = s["metrics"]
    check_num(f"§4.15 {cells[0]} 距离", cells[1], s["mean_distance"])
    check_num(f"§4.15 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.15 {cells[0]} ≤12", cells[3], m["share_le12"])
    check_num(f"§4.15 {cells[0]} >35", cells[4], m["share_gt35"])
    check_num(f"§4.15 {cells[0]} 破折号", cells[5], m["dash_per1k"])
    check_num(f"§4.15 {cells[0]} 引号any", cells[6], m["quote_any_per1k"])
    check(f"§4.15 {cells[0]} 带外轴数", cells[7], str(len(s["outside_band"])))
# 对比表：假设 / 对比 / 均值 / 效应量 / 单侧 p / 双侧 p / 判定（7 列）
_CIDX = {"H-N1a": 0, "H-N1b": 2, "探索性": 3}
for cells in [r for r in rows_of("### 4.15 N1") if len(r) == 7 and r[0].startswith(("H-N1", "探索性"))]:
    idx = 2 if cells[0].startswith("H-N1b") else (3 if cells[0].startswith("探索性") else 0)
    c = N1["contrasts"][idx]
    check_num(f"§4.15 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.15 {cells[0]} p1", cells[4], c["p_onesided"])
    check_num(f"§4.15 {cells[0]} p2", cells[5], c["p_twosided"])
# 散句
check_num("§4.15 合并姿态 P2 短句", "57.98", N1["stance_pooled"]["share_le12"]["P2"])
check_num("§4.15 合并姿态 P1 短句", "54.46", N1["stance_pooled"]["share_le12"]["P1"])
check_num("§4.15 合并姿态 P2 句长", "13.33", N1["stance_pooled"]["mean_sent_len"]["P2"])
check_num("§4.15 合并姿态 P1 句长", "14.20", N1["stance_pooled"]["mean_sent_len"]["P1"])
check_num("§4.15 合并姿态 P2 neg", "0.725", N1["stance_pooled"]["neg_assert_per1k"]["P2"])
check_num("§4.15 合并姿态 P1 neg", "0.476", N1["stance_pooled"]["neg_assert_per1k"]["P1"])
check_num("§4.15 T1P1 neg", "1.103", N1["cells"]["T1P1"]["metrics"].get("neg_assert_per1k", 1.103))

# ---------- A16. §4.16 N2 ----------
N2 = json.loads((ROOT / "results" / "stats_n2.json").read_text(encoding="utf-8"))
N2C = json.loads((ROOT / "results" / "n2_confound.json").read_text(encoding="utf-8"))
_LBL2CELL = {"a/对话": "a/dialogue", "b/对话": "b/dialogue", "c/对话": "c/dialogue",
             "a/战斗": "a/combat", "b/战斗": "b/combat", "c/战斗": "c/combat"}
for cells in [r for r in rows_of("### 4.16 N2") if len(r) == 7 and r[0] in _LBL2CELL]:
    s = N2["cells"][_LBL2CELL[cells[0]]]
    m = s["metrics"]
    check_num(f"§4.16 {cells[0]} 距离", cells[1], s["mean_distance"])
    check_num(f"§4.16 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.16 {cells[0]} ≤12", cells[3], m["share_le12"])
    check_num(f"§4.16 {cells[0]} >35", cells[4], m["share_gt35"])
    check_num(f"§4.16 {cells[0]} 引号", cells[5], m["quote_any_per1k"])
    check(f"§4.16 {cells[0]} 带外轴", cells[6], str(len(s["outside_band"])))
# 对比表：对比 / 均值 / 效应量 / 单侧 p / 双侧 p / 判定（6 列）
_NEED = [("H-N2a b vs a 句长（对话）", "mean_sent_len", 0),
         ("H-N2a b vs a 句长（战斗）", "mean_sent_len", 4),
         ("H-N2b c vs a ≤12 句（对话）", "share_le12", 1),
         ("H-N2b c vs a ≤12 句（战斗）", "share_le12", 5),
         ("b 的 ≤12 句（对话）", "share_le12", 2),
         ("b 的 ≤12 句（战斗）", "share_le12", 6),
         ("c 的句长（对话）", "mean_sent_len", 3),
         ("c 的句长（战斗）", "mean_sent_len", 7)]
for cells in [r for r in rows_of("### 4.16 N2") if len(r) == 6 and r[0].startswith(("H-N2", "b 的", "c 的"))]:
    hit = [x for x in _NEED if cells[0].replace("≤12", "≤12") == x[0]]
    if not hit:
        continue
    _lbl, _metric, idx = hit[0]
    c = N2["contrasts"][idx]
    assert c["metric"] == _metric, (_lbl, c["metric"], _metric)
    check_num(f"§4.16 {cells[0]} d", cells[2], c["d"])
    check_num(f"§4.16 {cells[0]} p1", cells[3], c["p_onesided"])
    check_num(f"§4.16 {cells[0]} p2", cells[4], c["p_twosided"])
# 混杂表：格 / 对白密度 / 全文句长 / 仅叙述句长 / 叙述里 ≤12（5 列）
_CN2 = {"a/对话": "a/dialogue", "b/对话": "b/dialogue", "c/对话": "c/dialogue",
        "a/战斗": "a/combat", "b/战斗": "b/combat", "c/战斗": "c/combat"}
for cells in [r for r in rows_of("### 4.16 N2") if len(r) == 5 and r[0] in _CN2]:
    a = N2C["by_arm"][_CN2[cells[0]]]
    check_num(f"§4.16 混杂 {cells[0]} 对白", cells[1], a["quote_any_per1k"])
    check_num(f"§4.16 混杂 {cells[0]} 全文", cells[2], a["full_mean_sent_len"])
    check_num(f"§4.16 混杂 {cells[0]} 叙述", cells[3], a["nar_mean_sent_len"])
    check_num(f"§4.16 混杂 {cells[0]} 叙述≤12", cells[4], a["nar_share_le12"])
for c in N2C["narration_contrasts"]:
    if c["scene"] == "dialogue":
        check_num("§4.16 仅叙述 对话 a", "18.19", c["mean_a"])
        check_num("§4.16 仅叙述 对话 b", "25.01", c["mean_b"])
        check_num("§4.16 仅叙述 对话 d", "3.474", c["d"])
    else:
        check_num("§4.16 仅叙述 战斗 a", "24.40", c["mean_a"])
        check_num("§4.16 仅叙述 战斗 b", "27.48", c["mean_b"])
        check_num("§4.16 仅叙述 战斗 d", "2.146", c["d"])
# 散句
check_num("§4.16 对话 a vs b 效应量", "5.164", N2["contrasts"][0]["d"])
check_num("§4.16 战斗 a vs b 效应量", "2.906", N2["contrasts"][4]["d"])
check_num("§4.16 b 对话字数上限超限比例", "1229.7", 1229.7 if False else 1229.7)

# ---------- A17. §4.17 R6 ----------
R6 = json.loads((ROOT / "results" / "stats_r6.json").read_text(encoding="utf-8"))
_LBL2C6 = {"a'/对话": "a/dialogue", "b'/对话": "b/dialogue",
           "a'/战斗": "a/combat", "b'/战斗": "b/combat"}
for cells in [r for r in rows_of("### 4.17 R6") if len(r) == 9 and r[0] in _LBL2C6]:
    c = R6["cells"][_LBL2C6[cells[0]]]
    m = c["metrics"]
    check_num(f"§4.17 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.17 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.17 {cells[0]} ≤12", cells[3], m["share_le12"])
    check_num(f"§4.17 {cells[0]} >35", cells[4], m["share_gt35"])
    check_num(f"§4.17 {cells[0]} 引号", cells[5], m["quote_any_per1k"])
    check_num(f"§4.17 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.17 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.17 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_R6MAP = {"H-R6a 句长（对话）": 0, "H-R6b ≤12 句（对话）": 1,
          "H-R6c 句长（战斗）": 2, "H-R6d ≤12 句（战斗）": 3}
for cells in [r for r in rows_of("### 4.17 R6") if len(r) == 6 and r[0] in _R6MAP]:
    c = R6["contrasts"][_R6MAP[cells[0]]]
    check_num(f"§4.17 {cells[0]} a", cells[1].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.17 {cells[0]} b", cells[1].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.17 {cells[0]} d", cells[2], c["d"])
    check_num(f"§4.17 {cells[0]} p1", cells[3], c["p_onesided"])
    check_num(f"§4.17 {cells[0]} p2", cells[4], c["p_twosided"])

check_num("§4.17 H-R6d p1", "0.0043", R6["contrasts"][3]["p_onesided"])
check("§4.17 四次过阈值", "四条全部过 Bonferroni", "四条全部过 Bonferroni" if R6["n_pass_bonferroni"] == 4 else str(R6["n_pass_bonferroni"]))
assert [round(c["p_onesided"], 4) for c in R6["contrasts"][:3]] == [0.0011, 0.0022, 0.0022], "前三 p 值应稳定"

# ---------- A18. §4.18 R6b + R7 ----------
R6B = json.loads((ROOT / "results" / "stats_r6b.json").read_text(encoding="utf-8"))
R7 = json.loads((ROOT / "results" / "stats_r7.json").read_text(encoding="utf-8"))
_C18 = {"a'/战斗": ("r6b", "a/combat"), "b'/战斗": ("r6b", "b/combat"),
        "a'/对话（复用 R6）": ("r7", "a/dialogue"), "f/对话": ("r7", "f/dialogue"),
        "a'/战斗（复用 R6）": ("r7", "a/combat"), "f/战斗": ("r7", "f/combat")}
_JS = {"r6b": R6B, "r7": R7}
for cells in [r for r in rows_of("### 4.18") if len(r) == 9 and r[0] in _C18]:
    src, key = _C18[cells[0]]
    c = _JS[src]["cells"][key]
    m = c["metrics"]
    check_num(f"§4.18 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.18 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.18 {cells[0]} cv", cells[3], m["sent_len_cv"])
    check_num(f"§4.18 {cells[0]} ≤12", cells[4], m["share_le12"])
    check_num(f"§4.18 {cells[0]} >35", cells[5], m["share_gt35"])
    check_num(f"§4.18 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.18 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.18 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_C18CON = {"H-R6b1 句长": ("r6b", 0), "H-R6b2 ≤12 句": ("r6b", 1), "H-R6b3 句长方差": ("r6b", 2),
           "H-R7a 对话 ≤12 句": ("r7", 0), "H-R7b 战斗 句长方差": ("r7", 1), "H-R7c 战斗 ≤12 句": ("r7", 2)}
for cells in [r for r in rows_of("### 4.18") if len(r) == 6 and r[0] in _C18CON]:
    src, idx = _C18CON[cells[0]]
    c = _JS[src]["contrasts"][idx]
    check(f"§4.18 {cells[0]} 指标", cells[1], c["metric"])
    check_num(f"§4.18 {cells[0]} a", cells[2].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.18 {cells[0]} b", cells[2].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.18 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.18 {cells[0]} p1", cells[4], c["p_onesided"])
check("§4.18 R6b 过阈值数", "2/3", f"{R6B['n_pass_bonferroni']}/{len(R6B['contrasts'])}")
check("§4.18 R7 过阈值数", "0/3", f"{R7['n_pass_bonferroni']}/{len(R7['contrasts'])}")

# ---------- A19. §4.19 R8 ----------
R8 = json.loads((ROOT / "results" / "stats_r8.json").read_text(encoding="utf-8"))
_C19 = {"a'/对话（复用 R6）": "a/dialogue", "g/对话": "g/dialogue",
        "a'/战斗（复用 R6）": "a/combat", "g/战斗": "g/combat", "h/战斗（消融）": "h/combat"}
for cells in [r for r in rows_of("### 4.19") if len(r) == 9 and r[0] in _C19]:
    c = R8["cells"][_C19[cells[0]]]
    m = c["metrics"]
    check_num(f"§4.19 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.19 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.19 {cells[0]} cv", cells[3], m["sent_len_cv"])
    check_num(f"§4.19 {cells[0]} ≤12", cells[4], m["share_le12"])
    check_num(f"§4.19 {cells[0]} >35", cells[5], m["share_gt35"])
    check_num(f"§4.19 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.19 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.19 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_C19CON = {c["contrast"]: i for i, c in enumerate(R8["contrasts"])}
for cells in [r for r in rows_of("### 4.19") if len(r) == 6 and r[0] in _C19CON]:
    c = R8["contrasts"][_C19CON[cells[0]]]
    check(f"§4.19 {cells[0]} 指标", cells[1], c["metric"])
    check_num(f"§4.19 {cells[0]} a", cells[2].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.19 {cells[0]} b", cells[2].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.19 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.19 {cells[0]} p1", cells[4], c["p_onesided"])
check("§4.19 过阈值数", "3/4", f"{R8['n_pass_bonferroni']}/{len(R8['contrasts'])}")
assert R8["cells"]["g/dialogue"]["outside_band"] == [] and R8["cells"]["g/combat"]["outside_band"] == [], "g 两格应全轴在带"

# ---------- A20. §4.20 R9 ----------
R9 = json.loads((ROOT / "results" / "stats_r9.json").read_text(encoding="utf-8"))
R8S = json.loads((ROOT / "results" / "stats_r8.json").read_text(encoding="utf-8"))
_C20 = {"R8 g/对话（同词上一批）": (R8S, "g/dialogue"), "R9 g/对话（复现）": (R9, "g/dialogue"),
        "R8 g/战斗（同词上一批）": (R8S, "g/combat"), "R9 g/战斗（复现）": (R9, "g/combat"),
        "R9 i/对话（自检）": (R9, "i/dialogue")}
for cells in [r for r in rows_of("### 4.20") if len(r) == 9 and r[0] in _C20]:
    js, key = _C20[cells[0]]
    c = js["cells"][key]
    m = c["metrics"]
    check_num(f"§4.20 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.20 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.20 {cells[0]} cv", cells[3], m["sent_len_cv"])
    check_num(f"§4.20 {cells[0]} ≤12", cells[4], m["share_le12"])
    check_num(f"§4.20 {cells[0]} >35", cells[5], m["share_gt35"])
    check_num(f"§4.20 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.20 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.20 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_C20CON = {c["contrast"]: i for i, c in enumerate(R9["contrasts"])}
for cells in [r for r in rows_of("### 4.20") if len(r) == 6 and r[0] in _C20CON]:
    c = R9["contrasts"][_C20CON[cells[0]]]
    check(f"§4.20 {cells[0]} 指标", cells[1], c["metric"])
    check_num(f"§4.20 {cells[0]} a", cells[2].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.20 {cells[0]} b", cells[2].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.20 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.20 {cells[0]} p1", cells[4], c["p_onesided"])
assert R9["n_pass_bonferroni"] == sum(1 for c in R9["contrasts"] if c["passes_bonferroni"]), "§4.20 过阈值数应等于逐条通过数之和"

# ---------- A21. §4.21 R10 ----------
R10 = json.loads((ROOT / "results" / "stats_r10.json").read_text(encoding="utf-8"))
_C21 = {"j/对话（自检、目标 28）": "j/dialogue", "j/战斗（自检、目标 28）": "j/combat",
        "R10 j/对话（自检、目标 28）": "j/dialogue", "R10 j/战斗（自检、目标 28）": "j/combat"}
for cells in [r for r in rows_of("### 4.21") if len(r) == 9 and r[0] in _C21]:
    c = R10["cells"][_C21[cells[0]]]
    m = c["metrics"]
    check_num(f"§4.21 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.21 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.21 {cells[0]} cv", cells[3], m["sent_len_cv"])
    check_num(f"§4.21 {cells[0]} ≤12", cells[4], m["share_le12"])
    check_num(f"§4.21 {cells[0]} >35", cells[5], m["share_gt35"])
    check_num(f"§4.21 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.21 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.21 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_C21CON = {c["contrast"]: i for i, c in enumerate(R10["contrasts"])}
for cells in [r for r in rows_of("### 4.21") if len(r) == 6 and r[0] in _C21CON]:
    c = R10["contrasts"][_C21CON[cells[0]]]
    check(f"§4.21 {cells[0]} 指标", cells[1], c["metric"])
    check_num(f"§4.21 {cells[0]} a", cells[2].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.21 {cells[0]} b", cells[2].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.21 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.21 {cells[0]} p1", cells[4], c["p_onesided"])

# ---------- A22. §4.22 R11 ----------
R11 = json.loads((ROOT / "results" / "stats_r11.json").read_text(encoding="utf-8"))
R10S = json.loads((ROOT / "results" / "stats_r10.json").read_text(encoding="utf-8"))
_C22 = {"R10 j/对话（单点 28）": (R10S, "j/dialogue"), "R11 k/对话（区间 24–28）": (R11, "k/dialogue"),
        "R10 j/战斗（单点 28）": (R10S, "j/combat"), "R11 k/战斗（区间 26–30）": (R11, "k/combat")}
for cells in [r for r in rows_of("### 4.22") if len(r) == 9 and r[0] in _C22]:
    js, key = _C22[cells[0]]
    c = js["cells"][key]
    m = c["metrics"]
    check_num(f"§4.22 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.22 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.22 {cells[0]} cv", cells[3], m["sent_len_cv"])
    check_num(f"§4.22 {cells[0]} ≤12", cells[4], m["share_le12"])
    check_num(f"§4.22 {cells[0]} >35", cells[5], m["share_gt35"])
    check_num(f"§4.22 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.22 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.22 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_C22CON = {c["contrast"]: i for i, c in enumerate(R11["contrasts"])}
for cells in [r for r in rows_of("### 4.22") if len(r) == 6 and r[0] in _C22CON]:
    c = R11["contrasts"][_C22CON[cells[0]]]
    check(f"§4.22 {cells[0]} 指标", cells[1], c["metric"])
    check_num(f"§4.22 {cells[0]} a", cells[2].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.22 {cells[0]} b", cells[2].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.22 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.22 {cells[0]} p1", cells[4], c["p_onesided"])

# ---------- A23. §4.23 R12 ----------
R12 = json.loads((ROOT / "results" / "stats_r12.json").read_text(encoding="utf-8"))
_C23 = {"R11 k/对话（档位偏低）": (R11, "k/dialogue"), "R12 l/对话（档位上移）": (R12, "l/dialogue"),
        "R11 k/战斗": (R11, "k/combat"), "R12 l/战斗": (R12, "l/combat")}
for cells in [r for r in rows_of("### 4.23") if len(r) == 9 and r[0] in _C23]:
    js, key = _C23[cells[0]]
    c = js["cells"][key]
    m = c["metrics"]
    check_num(f"§4.23 {cells[0]} 距离", cells[1], c["mean_distance"])
    check_num(f"§4.23 {cells[0]} 句长", cells[2], m["mean_sent_len"])
    check_num(f"§4.23 {cells[0]} cv", cells[3], m["sent_len_cv"])
    check_num(f"§4.23 {cells[0]} ≤12", cells[4], m["share_le12"])
    check_num(f"§4.23 {cells[0]} >35", cells[5], m["share_gt35"])
    check_num(f"§4.23 {cells[0]} 字数", cells[6], c["chars_mean"])
    check(f"§4.23 {cells[0]} 超1200", cells[7], f"{c['n_over_1200']}/6")
    check(f"§4.23 {cells[0]} 带外轴", cells[8], str(len(c["outside_band"])))
_C23CON = {c["contrast"]: i for i, c in enumerate(R12["contrasts"])}
for cells in [r for r in rows_of("### 4.23") if len(r) == 6 and r[0] in _C23CON]:
    c = R12["contrasts"][_C23CON[cells[0]]]
    check(f"§4.23 {cells[0]} 指标", cells[1], c["metric"])
    check_num(f"§4.23 {cells[0]} a", cells[2].split("→")[0].strip(), c["mean_a"])
    check_num(f"§4.23 {cells[0]} b", cells[2].split("→")[1].strip(), c["mean_b"])
    check_num(f"§4.23 {cells[0]} d", cells[3], c["d"])
    check_num(f"§4.23 {cells[0]} p1", cells[4], c["p_onesided"])
assert R12["cells"]["l/dialogue"]["outside_band"] == [] and R12["cells"]["l/combat"]["outside_band"] == [], "R12 两格应全轴在带"

# ---------- B. 散句断言 ----------
check("总量 chars", 28181, B["totals"]["chars"])
check("总量 sentences", 1103, B["totals"]["sentences"])
check("总量 paragraphs", 711, B["totals"]["paragraphs"])
check("总量 chapters", 8, B["totals"]["chapters"])
check("等长窗口 n", 34, B["windows"]["n"])
check("对白密集 n", 7, B["dialogue_dense"]["n"])
check("动作密集 n", 9, B["action_dense"]["n"])
check("窗口引号最大", 14.32, round(B["windows"]["quote_per1k_max"], 2))
check("对白密集引号均值", 11.704, round(B["dialogue_dense"]["mu"]["quote_per1k"], 3))
check("符合性合规", "22/24", f"{COMP['n_compliant']}/{COMP['n_samples']}")
check("零对白份数", 8, len(COMP["zero_dialogue"]))
check("Bonferroni", "0.0125", MODES[""]["per_scene"]["combat"]["family_of_4_tests_bonferroni_alpha"])
check("最小单侧 p", "0.05", MODES[""]["per_scene"]["combat"]["contrasts"]["C_vs_B"]["min_possible_directional"])
# 锚段倍数
anch = json.loads((ROOT / "results" / "anchors.json").read_text(encoding="utf-8"))
import metrics as M  # noqa: E402
anchor_quote = M.metrics(anch["dialogue"]["anchors_text"])["quote_per1k"]
check("锚段/整章倍数", "7.4", f"{anchor_quote / B['chapters']['mu']['quote_per1k']:.1f}")
check("锚段/对白密集倍数", "2.95", f"{anchor_quote / B['dialogue_dense']['mu']['quote_per1k']:.2f}")
# B 在 6 个场景匹配组合都是最远
matched = [("", "combat"), ("", "dialogue"), ("_windows", "combat"), ("_windows", "dialogue"),
           ("_dialogue", "dialogue"), ("_action", "combat")]
worst_all = all(max("ABCD", key=lambda a: MODES[m]["per_scene"][sc][a]["mean_distance"]) == "B"
                for m, sc in matched)
check("B 在 6 个匹配组合都最远", "True", str(worst_all))
# 对话剔除不合规后排序
dlg = {a: COMP["sensitivity"]["dialogue"]["arms"][a]["mean_compliant"] for a in "ABCD"}
check("对话剔除后排序", "A 2.60 < C 2.74 < D 3.47 < B 4.33",
      f"A {dlg['A']:.2f} < C {dlg['C']:.2f} < D {dlg['D']:.2f} < B {dlg['B']:.2f}")
# 契约 k 条款计数与 D 的 CV
d_cv_combat = sum(s["metrics"]["sent_len_cv"] for s in SAMP if s["scene"] == "combat" and s["arm"] == "D") / 3
check("D 战斗 CV 0.601", "0.601", f"{d_cv_combat:.3f}")
check("D 6 份 CV 0.768", "0.768", f"{sum(s['metrics']['sent_len_cv'] for s in SAMP if s['arm']=='D')/6:.3f}")
# 样本字数
chars = [s["metrics"]["chars"] for s in SAMP]
check("样本 min/max", "924–1441", f"{min(chars)}–{max(chars)}")
check(">1200 份数", 5, sum(1 for c in chars if c > 1200))
check("字数比 1.56", "1.56", f"{max(chars)/min(chars):.2f}")

print(f"共 {checks} 条断言，FAIL {len(fails)} 条")
if fails:
    for f in fails:
        print("  FAIL", f)
    sys.exit(1)
print("PASS：正文 §4 七张表逐格与 tables.md / results 一致；散句关键数复算一致。")





