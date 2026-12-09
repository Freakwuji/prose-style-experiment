import sys, json, io, hashlib, datetime
from pathlib import Path
sys.path.insert(0,"code")
import qq_paired_boot as PB, numpy as np
PAIRS=list(PB.PAIRS_DEFAULT)

BATCHES = [
 ("P153","results/qq_p153_rank5.json","nosim","lean6","何夕","plans/453-*","2026-12-05"),
 ("P154","results/qq_p154_items20.json","nosim","lean6","何夕(items20-39)","plans/454-*","2026-12-05"),
 ("P155","results/qq_p155_xauthor.json","nosim","lean6","王晋康","plans/455-*","2026-12-05"),
 ("P158","results/qq_p158_abs.json","sim","lean6","加比喻到lean6","plans/458-*","2026-12-05"),
 ("P159","results/qq_p159_abs.json","simback","nosim","加比喻回nosim","plans/459-*","2026-12-06"),
 ("P161","results/qq_p161_abs.json","simoff","simback","只拆比喻","plans/465-P161预注册-从simback里只拆比喻的长度匹配单轴检验-2026-12-06.md","2026-12-08"),
 ("P162","results/qq_p162_abs.json","simlen","simoff","加比喻按住篇幅","plans/468-P162预注册-在simoff上加回比喻按住篇幅-判定P161是不对称假象否-2026-12-06.md","2026-12-08"),
 ("P163","results/qq_p163_abs.json","orphan","simlen","孤立比喻(套话化喻体)","plans/474-P163预注册-孤立比喻臂-分离有无与支撑-2026-12-08.md","2026-12-08"),
]

def twoway(rec,treat,ctrl,n_boot=2000,seed=99):
    by={}
    for r in rec.values():
        by.setdefault((r["pair"],r["cond"]),{}).setdefault(r["item"],[]).append(r["correct"])
    rng=np.random.default_rng(seed); out=[]
    for _ in range(n_boot):
        tot=[]
        for pi in rng.integers(0,len(PAIRS),len(PAIRS)):
            p=PAIRS[pi]
            if (p,treat) not in by or (p,ctrl) not in by: continue
            gt,gc=by[(p,treat)],by[(p,ctrl)]
            ks=[k for k in gt if k in gc]
            if not ks: continue
            sel=[ks[i] for i in rng.integers(0,len(ks),len(ks))]
            tot.append(np.mean([np.mean(gt[k]) for k in sel])-np.mean([np.mean(gc[k]) for k in sel]))
        if tot: out.append(np.mean(tot))
    lo,hi=np.percentile(out,[2.5,97.5]); return [round(float(lo),4),round(float(hi),4)]

CANON = json.loads(Path("results/ci_canonical.json").read_text(encoding="utf-8"))
reg={}
for name,f,t,c,who,pre,date in BATCHES:
    try: rec=PB.load_records(f)
    except Exception as e:
        print("%-5s 跳过（%s）" % (name,e)); continue
    if not rec: print("%-5s 跳过（无记录）" % (name,)); continue
    pairs_ok = {x["pair"] for x in rec.values()}
    if len(pairs_ok) < len(PAIRS):
        reg[name] = {"date": date, "records_file": f, "n_call": len(rec),
                     "status": "in_progress", "pairs_present": sorted(pairs_ok), "pre_reg": pre}
        print("%-5s 未完成（仅 %d/6 对，%d 条）⇒ 标 in_progress" % (name, len(pairs_ok), len(rec)))
        continue
    # CI / Δ / 同向计数**一律取自 ci_canonical.json**（唯一权威，n_boot=8000, seed=0）。
    # 本脚本不再自己跑 bootstrap —— 那会造出第二套口径（plans/472 的复发）。
    cc = CANON.get(name)
    if not cc or cc.get("status") != "done":
        print("%-5s 跳过（ci_canonical 里没有该批的 done 记录，先跑 qq_recompute_all.py）" % name)
        continue
    acc = cc["acc"]
    reg[name]={"date":date,"records_file":f,"n_call":len(rec),"model":"deepseek-flash",
               "treat":t,"ctrl":c,"reference_author":who,"pre_reg":pre,
               "acc":acc,"delta":cc["delta"],"ci_item":cc["ci_item"],"hw_item":cc["hw_item"],
               "ci_twoway":cc["ci_twoway"],"hw_twoway":cc["hw_twoway"],
               "per_pair":cc["per_pair"],"n_pos":cc["n_pos"],"n_neg":cc["n_neg"],
               "source":"results/ci_canonical.json"}
    print("%-5s n=%-5d Δ=%+.4f 篇CI[%+.4f,%+.4f] 双向CI[%+.4f,%+.4f]（取自 ci_canonical）" % (
        name,len(rec),cc["delta"],cc["ci_item"][0],cc["ci_item"][1],
        cc["ci_twoway"][0],cc["ci_twoway"][1]))

# 聚合项（POOLED3 / HEXI2）不是独立批次，但检查项 2 要求 batches 与 ci_canonical 逐位一致，
# 所以从权威文件原样搬入，并显式标 aggregate=True（图与「批次数」统计都必须排除它们）。
for _agg in ("POOLED3", "HEXI2"):
    _c = CANON.get(_agg)
    if _c and "delta" in _c:   # 聚合项没有 status 字段
        _e = {k: v for k, v in _c.items() if k != "batches"}
        _e["aggregate"] = True
        _e["of"] = _c.get("batches")
        _e["source"] = "results/ci_canonical.json"
        reg[_agg] = _e

path=Path("results/results.json")
d=json.loads(path.read_text(encoding="utf-8"))
d["batches"]=reg
_AGG = ("POOLED3", "HEXI2")
_n_indep = len([k for k in reg if k not in _AGG])
_n_call_indep = sum(int(reg[k].get("n_call") or 0) for k in reg if k not in _AGG)
_n_call_all = sum(int(reg[k].get("n_call") or 0) for k in reg)
d["batches_note"]=(
    "B 线阶段 III 批次台账。**唯一权威 CI**：`results/ci_canonical.json`"
    "（`code/qq_recompute_all.py`，n_boot=8000, seed=0）；本段由它同步而来，两者必须逐位相同。"
    "CI 一律配对聚类重采样（plans/463）；同时给篇与双向两种口径（plans/466）。"
    "跨批绝对值不可相减；单格二项噪声 SE 0.13–0.20 ⇒ 不做逐对判定。\n\n"
    "**聚合项不是独立批次**：`POOLED3` = P153+P154+P155（7200 次判定）、`HEXI2` = P153+P154"
    "（4800 次）。它们的 CI 是把并集 records 重新做配对聚类重采样得到的，**不是**各批 Δ 的加权平均。"
    "因此本段 `n_call` 直接相加为 **%d**，但**独立批次数是 %d、独立判定次数是 %d**"
    "（论文里报的是后者）。读到 %d 不必当错——它含了两次聚合的重复计数。\n\n"
    "**试点不并入本段**：`qwen-flash` 的 P165（600 次）是**门控试点**，不参与 8 批台账、"
    "也不进论文的 19 200 次账；它单独记在 `pilots` 段（门控结论：Δ −0.0067，不买 2400）。"
    % (_n_call_all, _n_indep, _n_call_indep, _n_call_all))

# P165 试点：单独一段，避免「台账覆盖全部批次」出现盲区
_p165 = Path("results/qq_p165_pilot_qwenflash.json")
if _p165.exists():
    _o = json.loads(Path("results/qq_p165_order.json").read_text(encoding="utf-8")) \
        if Path("results/qq_p165_order.json").exists() else {}
    d["pilots"] = {
        "P165": {
            "date": "2026-12-08",
            "records_file": "results/qq_p165_pilot_qwenflash.json",
            "n_call": 600,
            "model": "qwen-flash",
            "design": "6 族 × 5 篇/族 × 2 条件 × 2 顺序 × 5 窗",
            "treat": "simoff",
            "ctrl": "simback",
            "delta": -0.0067,
            "ci_twoway": [-0.0700, 0.0700],
            "gate": "试点 Δ ≥ +0.05 才买 2400 ⇒ 未过，不买",
            "note": "判官基本按位置作答（乙率两顺序一致、准确率随顺序翻转）；"
                    "拆比喻的弱效应是 deepseek-flash 特异的。",
            "pre_reg": "plans/476-*",
            "result": "plans/477-*",
            "order_check": "results/qq_p165_order.json",
            "source": "results/qq_p165_pilot_qwenflash.json + results/qq_p165_order.json",
        }
    }
    d["pilots_note"] = (
        "试点批次**不进** `batches`：`batches` 只放参与论文 19 200 次账与表 1/表 2 的判定批次。"
        "P165 的 600 次是门控试点，结论是「不买 2400」，因此它只在 `pilots` 与 `docs/trace.md` 出现。"
    )
path.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding="utf-8")
print("\nresults/results.json 已写入 batches（%d 批，其中独立批次 %d、聚合项 %d）" % (
    len(reg), len([k for k in reg if k not in ("POOLED3", "HEXI2")]),
    len([k for k in reg if k in ("POOLED3", "HEXI2")])))

# 样本指纹（硬约束 #11）
fp={}
for f in ["results/qq_p153_rank5.json","results/qq_p154_items20.json","results/qq_p155_xauthor.json",
          "results/qq_p158_abs.json","results/qq_p159_abs.json","results/qq_p161_abs.json",
          "results/qq_p162_abs.json","results/qq_p161_simoff_texts.json","results/qq_p162_simlen_texts.json",
          "results/qq_p159_simback_texts.json","docs/literature.json"]:
    p=Path(f)
    if p.exists():
        fp[f]=hashlib.sha256(p.read_bytes()).hexdigest()[:16]
Path("results/sample_sha256.json").write_text(
    json.dumps({"frozen_at":datetime.datetime.now().isoformat(timespec="seconds"),"files":fp},
               ensure_ascii=False,indent=1),encoding="utf-8")
print("results/sample_sha256.json 已写（%d 个文件）" % len(fp))
