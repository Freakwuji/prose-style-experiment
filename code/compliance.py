"""任务符合性审计（docs/review2.md N3）。

评审发现 24 份样本里 2/12 对话场景样本完全没有对白（引号密度 0.00）、3/3 D 臂战斗样本引号密度也是 0.00，
而 build_results.py 的通过条件只有"≥300 字"。这里把"符合任务要求"与"只满足字数"分开记，
并给出剔除不合规样本后的臂均值距离（描述性，n 不等，不做检验）。

判定口径（事后写定，见报告 §3.6）：
  对话场景（任务=与坞帮供奉谈判对峙）：quote_per1k ≥ 5 视为有对白。
  战斗场景（任务=出手救人）：action_per1k ≥ 3 视为有动作描写。
  另记 zero_dialogue = quote_per1k == 0（两种场景都记，供引号轴解释用）。
以上只是**最低**符合性门槛，不是质量判断。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import MAIN_METRICS, action_dense_baseline, dialogue_dense_baseline  # noqa: E402

res = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
ARMS = "ABCD"
REQ = {"dialogue": ("quote_per1k", 5.0), "combat": ("action_per1k", 3.0)}
BASES = {"dialogue": dialogue_dense_baseline(), "combat": action_dense_baseline()}


def dist(m, mu, sigma):
    zs = [abs(m[k] - mu[k]) / sigma[k] for k in MAIN_METRICS if sigma.get(k, 0) > 1e-9]
    return sum(zs) / len(zs)


rows, flagged, zero_dialogue = [], [], []
for s in res["samples"]:
    if s.get("status") != "ok":
        continue
    m = s["metrics"]
    s["distance_scene_matched"] = dist(m, BASES[s["scene"]]["mu"], BASES[s["scene"]]["sigma"])
    key, thr = REQ[s["scene"]]
    row = {"id": s["id"], "scene": s["scene"], "arm": s["arm"], "chars": m["chars"],
           "quote_per1k": m["quote_per1k"], "action_per1k": m.get("action_per1k"),
           "zero_dialogue": m["quote_per1k"] == 0,
           "criterion": f"{key} >= {thr}", "compliant": m[key] >= thr}
    rows.append(row)
    if not row["compliant"]:
        flagged.append(row)
    if row["zero_dialogue"]:
        zero_dialogue.append(row)

sens = {}
for scene in BASES:
    arms = {}
    for arm in ARMS:
        sel = [s for s in res["samples"] if s.get("status") == "ok"
               and s["scene"] == scene and s["arm"] == arm]
        ok = [s for s in sel if s["metrics"][REQ[scene][0]] >= REQ[scene][1]]
        arms[arm] = {"n_all": len(sel), "n_compliant": len(ok),
                     "mean_all": round(sum(s["distance_scene_matched"] for s in sel) / len(sel), 4),
                     "mean_compliant": (round(sum(s["distance_scene_matched"] for s in ok) / len(ok), 4)
                                        if ok else None)}
    sens[scene] = {"baseline_used": scene, "arms": arms}

out = {"criterion": {sc: f"{k} >= {v}" for sc, (k, v) in REQ.items()},
       "note": "最低符合性门槛，不是质量判断；剔除后 n 不等，仅作描述性对照，不做检验",
       "n_samples": len(rows), "n_compliant": sum(1 for r in rows if r["compliant"]),
       "zero_dialogue": zero_dialogue, "samples": rows, "sensitivity": sens}
(ROOT / "results" / "compliance.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")

print(f"合规 {out['n_compliant']}/{out['n_samples']}；零对白 {len(zero_dialogue)} 份；不合规明细：")
for r in flagged:
    print(f"  {r['id']} {r['scene']} {r['arm']} quote={r['quote_per1k']:.2f} action={r['action_per1k']:.2f}")
for scene, blk in sens.items():
    print(f"{scene}: " + "  ".join(f"{a} n={blk['arms'][a]['n_compliant']}/{blk['arms'][a]['n_all']} "
                                   f"all={blk['arms'][a]['mean_all']} ok={blk['arms'][a]['mean_compliant']}"
                                   for a in ARMS))
