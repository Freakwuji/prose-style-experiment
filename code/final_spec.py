# -*- coding: utf-8 -*-
"""第二十三轮五轮（R116–R120）：定稿一套验收规范——O3long 绝对线 + 同作者 z 综合。

今晚得到两个可用的尺子：
  - O3long 单轴（AUC .967，绝对阈值 824）：主判据，但依赖窗口长度与语料；
  - 同作者 z 综合（人写 73.3% / 机器 5.8%，长度极差 8.4 点）：长度稳健，但绝对水平不可比。
本批把它们合成一套「双闸门」，并在所有队列上复核。

  R116 双闸门在人写 6 书 / 机器 60 篇上的通过率
  R117 c18b 基线与配方后的通过率（三种口径并列）
  R118 长度稳健性（300/500/700/900 字）
  R119 定稿规范（写进 prompts/acceptance_spec.md）
  R120 交付 plans/134

用法：python -X utf8 code/final_spec.py --round all --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP               # noqa: E402
import metric_sensitivity as MS      # noqa: E402
import mix_dose as M                 # noqa: E402
import multi_corpus as MC            # noqa: E402
import recipe_migrate as RM          # noqa: E402
import rewrite_spec as RS            # noqa: E402
import z_gate as ZG                  # noqa: E402
from cohesion_repair import metrics as crm  # noqa: E402

SEED = 20261203
OUT = ROOT / "results" / "final_spec.json"
O3_ABS = 824
Z = ZG.Z


def feats(t: str) -> dict:
    m = crm(t)
    return {"o3": m["O3long"], "s1": m["S1"], "sp": m["sent_p90"], "delta": RS.delta(t, 3)}


def anchor_stat() -> dict:
    fs = [feats(x["human"]) for x in HP.specs()[:200]]
    return ZG.summarise(fs)


def judge(t: str, stat: dict) -> dict:
    f = feats(t)
    z = ZG.zscore(f, stat)
    return {"abs_ok": f["o3"] <= O3_ABS, "z_ok": ZG.score(z) <= Z,
            "pass": f["o3"] <= O3_ABS and ZG.score(z) <= Z,
            "o3": f["o3"], "zmax": round(ZG.score(z), 2)}


def r116(stat: dict, books: dict[str, list[str]]) -> dict:
    print("== R116 双闸门（O3long≤%d 且 z综合≤%.3f）" % (O3_ABS, Z))
    humans = [t for ts in books.values() for t in ts]
    machines = [m["text"] for m in M.machine_texts(M.scene_of_id())][:60]
    res = {}
    for name, texts in (("人写120段", humans), ("机器60篇", machines)):
        rows = [judge(t, stat) for t in texts]
        pct = round(100.0 * sum(1 for r in rows if r["pass"]) / len(rows), 1)
        res[name] = pct
        print("   %-8s 全过 %5.1f%%（绝对线过 %.0f%%，z过 %.0f%%）"
              % (name, pct, 100.0 * sum(1 for r in rows if r["abs_ok"]) / len(rows),
                 100.0 * sum(1 for r in rows if r["z_ok"]) / len(rows)))
    print("   → 人机差 %.0f 点" % (res["人写120段"] - res["机器60篇"]))
    return res


def r117(stat: dict) -> dict:
    print("\n== R117 c18b：三种口径并列")
    drafts = HP.c18().get("pool_c18b", [])[:12]
    out = {}
    for name, texts in (("基线", drafts), ("配方后", [RM.apply_recipe(t) for t in drafts])):
        v1 = round(100.0 * sum(1 for t in texts if RS.check(t)["all"]) / len(texts), 1)
        rows = [judge(t, stat) for t in texts]
        z_only = round(100.0 * sum(1 for r in rows if r["z_ok"]) / len(texts), 1)
        both = round(100.0 * sum(1 for r in rows if r["pass"]) / len(texts), 1)
        out[name] = {"v1": v1, "z": z_only, "dual": both}
        print("   %-6s v1 阈值 %.0f%%｜仅 z %.0f%%｜双闸门 %.0f%%" % (name, v1, z_only, both))
    return out


def r118(stat: dict) -> dict:
    print("\n== R118 长度稳健性：双闸门在 300/500/700/900 字窗口")
    text = MC.book_paths()[0].read_text(encoding="utf-8", errors="replace")
    res = {}
    for L in (300, 500, 700, 900):
        ws = MS.windows(text, L)
        rows = [judge(t, stat) for t in ws]
        pct = round(100.0 * sum(1 for r in rows if r["pass"]) / len(rows), 1)
        res[str(L)] = pct
        print("   %4d 字：人写全过 %5.1f%%" % (L, pct))
    print("   → 极差 %.1f 点" % (max(res.values()) - min(res.values())))
    return res


def r119(r116res, r117res, r118res) -> dict:
    print("\n== R119 定稿规范")
    print("   通过 = O3long ≤ %d 且 max(z_O3long, z_S1, |z_句长|, z_Δ) ≤ %.3f" % (O3_ABS, Z))
    print("   人写 %s%%｜机器 %s%%｜c18b 基线 %s%% → 配方 %s%%"
          % (r116res["人写120段"], r116res["机器60篇"],
             r117res["基线"]["dual"], r117res["配方后"]["dual"]))
    print("   长度极差 %.1f 点" % (max(r118res.values()) - min(r118res.values())))
    return {"rule": {"o3_abs": O3_ABS, "z_max": Z},
            "human": r116res["人写120段"], "machine": r116res["机器60篇"],
            "c18b_before": r117res["基线"]["dual"], "c18b_after": r117res["配方后"]["dual"]}


def r120(r119res) -> dict:
    print("\n== R120 交付")
    print("   prompts/acceptance_spec.md（可执行验收规范）")
    print("   plans/134 + results/final_spec.json")
    return {"done": True}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--round", default="all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    stat = anchor_stat()
    print("z 基准来自 200 段人写锚｜z 阈值 %.3f｜O3long 绝对线 %d\n" % (Z, O3_ABS))
    cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    r116res = r116(stat, books)
    r117res = r117(stat)
    r118res = r118(stat)
    r119res = r119(r116res, r117res, r118res)
    r120res = r120(r119res)
    cur.update({"r116": r116res, "r117": r117res, "r118": r118res, "r119": r119res, "r120": r120res,
                "meta": {"seed": SEED, "o3_abs": O3_ABS, "z": Z}})
    if a.json:
        OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ results/final_spec.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
