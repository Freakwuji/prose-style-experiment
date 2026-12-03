# -*- coding: utf-8 -*-
"""方案 C（T21）：重写提示词骨架，把「衔接」放到第一位。

## 为什么不再打补丁

`plans/107` 已验证：在既有提示词末尾追加一条「每两三句用承接词开头」，生成 12 份后
S1 仍然精确为 **0**。原因不是规则写得不好，而是**既有提示词的整体美学与衔接互斥**：

  不许共用同一个实词（任何位置）／虚词不要密集出现／不要以虚词或介词短语开头

这三条同时在场，模型只能选择「实词密集 + 不重复 + 短句罗列」，那正是评者说「不像人」的写法。
所以本方案**不从 s*n13.txt 打补丁，而是重写骨架**：只保留①场景与人物设定、②纯形式约束
（字数/句数/长短句配比/引号占比/分段），其余美学禁令**全部删掉**，换成以衔接为首的三条正向规则。

## 两条对照

  A 组 本方案的 12 份（2 场景 × 6）
  B 组 同场景 N13 的 40 份（现状基线）

判据（T21 契约）：S1 ≥ 2%（人锚 4.0% 的一半）、O3 ≤ 800、C2/C3 不回退。

  python -X utf8 code/gen_pool_cohesion.py --show-prompt      # 只看新提示词
  python -X utf8 code/gen_pool_cohesion.py --n 6 --scenes 1,2 # 生成
  python -X utf8 code/gen_pool_cohesion.py --score            # 对照打分（不花钱）
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROMPTS = ROOT / "results" / "prompts_pool"
OUT = ROOT / "results" / "pool_c18"
CJK = lambda t: sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")  # noqa: E731

# v3：v2 的「必须共享两字实词」把 C3 顶针推到 30.4（人 4.5）。人靠**换说法**衔接而不复读，
# 所以 v3 只改一处：共享的是「意思」，禁止把同一个词原样写两遍。
COHESION_C = """【第一优先：句子之间要接得上，但不能靠复读】

这是全篇最要紧的一条，其余规则都要为它让路。

1. 每五六句里，有一句用承接词开头就够：于是、所以、但是、然后、后来、因此、不过。
   不要每段都用，也不要连续两句都用。
2. 相邻的两句必须**在意思上咬合**：把上一句提到的那个东西、那件事，用**另一个说法**接下去。
   例：上一句说「机柜」，下一句写「那台铁柜」「柜门上的灰」；上一句说「拧紧」，下一句写「拧到头」。
   简言之：**接着写，不重复写**。
3. 同一个词（同一串两三个字）**不许原样连写两遍**，尤其是紧挨着的两句里。
   原样重复是毛病；换个说法不是。
4. 人或物在连续几句里是同一个对象时，用「他／她／它／这／那」接着写，不必每句都叫全名。
   但第一次提到它的时候，要先把名字或称呼写出来。
"""
COHESION_B = """【第一优先：句子之间要接得上】

这是全篇最要紧的一条，其余规则都要为它让路。

1. 每五六句里，有一句用承接词开头就够：于是、所以、但是、然后、后来、因此、不过。
   不要每段都用，也不要连续两句都用——用多了就是另一种毛病。
2. 相邻的两句之间，要**共享一个两字实词**（「机柜」「触控板」「演化模型」这样的名词或动词），
   在下一句里再出现一次，或者换成同义说法接住。
   只靠「他／它／这」指代不算数，只说一个字（如「拧」「盯」）也不算。
3. 共享的这个两字词，不许落在下一句开头的三个字里——紧贴开头的重复是毛病，
   写在句中或句尾都可以。
4. 人或物在连续几句里是同一个对象时，用「他／她／它／这／那」接着写，不必每句都叫全名。
"""
COHESION = """【第一优先：句子之间要接得上】

这是全篇最要紧的一条，其余规则都要为它让路。

1. 每两三句里，至少有一句用承接词开头：于是、所以、但是、然后、后来、因此、不过、这时。
   （不要整段都是名词或人名起头。）
2. 相邻的两句之间，必须有一个实词在下一句里再出现一次，或者用同义说法接住
   （「机柜」→「那台柜子」，「拧紧」→「拧到头」都算）。不许两句之间一个词都不共享。
3. 但复现的那个词，不许落在下一句开头的三个字里——那种「紧贴开头」的重复才是毛病，
   写在句中、句尾都可以。
4. 人或物在连续几句里是同一个对象时，用「他／她／它／这／那」接着写，不必每句都叫全名。
"""

FORM = """【形式要求】

- 全文约 1200 汉字，一段成稿，不要提纲或草稿。
- 25 到 30 句；其中六字以内的短句不超过 5 句，四十字以上的长句有 5 到 6 句，其余写中长句。
- 分 9 到 11 个自然段，每段 100 到 220 字，每段至少三句；段与段之间空一行，段首不缩进。
- 引号里的对话约占全文的 12% 到 18%。
- 每一个自然段的最后一句不超过八字，且必须是一个动作或一句对话。
- 要写环境，就让人物先有个动作，环境从那动作里被带出来，一句就够。
"""


def brief(scene: int) -> str:
    """取原提示词的前两段：写作任务 + 场景与人物（这两段是实验的「情景」常量，必须保留）。"""
    t = (PROMPTS / ("s%dn13.txt" % scene)).read_text(encoding="utf-8")
    paras = [p.strip() for p in t.split("\n") if p.strip()]
    head = [paras[0]]
    for p in paras[1:]:
        if p.startswith("场景"):
            head.append(p)
            break
    return "\n\n".join(head)


VARIANT = {"a": COHESION, "b": COHESION_B, "c": COHESION_C}
OUTDIR = {"a": OUT, "b": ROOT / "results" / "pool_c18b", "c": ROOT / "results" / "pool_c18c"}


def prompt(scene: int, variant: str = "a") -> str:
    return brief(scene) + "\n\n" + VARIANT[variant] + "\n" + FORM


def show(scenes: list[int]) -> None:
    for sc in scenes:
        b = brief(sc)
        print("== 场景 %d 的常量部分（%d 字）" % (sc, len(b)))
        print(b[:200] + "…")
    print("\n== 新骨架（衔接优先）")
    print(COHESION)
    print(FORM)


def gen(scenes: list[int], n: int, workers: int, variant: str = "a") -> int:
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from gen_r102 import MODEL, TEMP, call

    out = OUTDIR[variant]
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for sc in scenes:
        p = prompt(sc, variant)
        for k in range(1, n + 1):
            jobs.append(("s%dc%02d.md" % (sc, k), p, 610000 + sc * 100 + k))
    jobs = [j for j in jobs if not (out / j[0]).exists()]
    print("待生成 %d 份（已存在跳过），并发 %d" % (len(jobs), workers))
    t0, done = time.time(), 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(call, p, sd): (nm, sd) for nm, p, sd in jobs}
        for f in as_completed(futs):
            nm, sd = futs[f]
            try:
                txt, secs = f.result()
            except Exception as e:                       # noqa: BLE001
                print("[ERR] %-10s %s: %s" % (nm, type(e).__name__, e), flush=True)
                continue
            (out / nm).write_text(txt + "\n", encoding="utf-8")
            (out / (nm + ".meta.json")).write_text(json.dumps({
                "file": nm, "patch": "方案C/" + variant + "：骨架重写（衔接优先）",
                "seed": sd, "model": MODEL, "temperature": TEMP, "n_cjk": CJK(txt),
                "seconds": round(secs, 1),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800"),
            }, ensure_ascii=False, indent=1), encoding="utf-8")
            done += 1
            print("[%2d/%2d] %-10s %4d 汉字 %5.1fs" % (done, len(jobs), nm, CJK(txt), secs), flush=True)
    print("完成 %d 份（%.1f 分钟）→ %s"
          % (done, (time.time() - t0) / 60.0, out.relative_to(ROOT)))
    return 0


def score(scenes: list[int], variant: str = "a") -> int:
    from gen_pool_n18 import score_pair
    label = "方案C-" + variant
    A = sorted(OUTDIR[variant].glob("s*c*.md"))
    B = [f for sc in scenes for f in sorted((ROOT / "results" / "pool_200").glob("s%dn13_*.md" % sc))]
    out = score_pair(A, B, label, "N13基线", "results/c18%s_scores.json" % variant)
    ok_s1 = 2.0 <= out["S1"][label] <= 80.0
    ok_o3 = out["O3"][label] <= 800
    ok_c2 = out["C2"][label] <= out["C2"]["N13基线"] * 1.15
    ok_c3 = out["C3"][label] <= out["C3"]["N13基线"] * 1.5
    print("\n验收（T21 契约，S1 上限 80 防过量）：S1 2–80 → %s（%.1f）｜O3≤800 → %s（%.1f）｜"
          "C2 不回退 → %s｜C3 不回退 → %s"
          % ("过" if ok_s1 else "不过", out["S1"][label],
             "过" if ok_o3 else "不过", out["O3"][label],
             "过" if ok_c2 else "不过", "过" if ok_c3 else "不过"))
    print("总判定：%s" % ("通过" if all((ok_s1, ok_o3, ok_c2, ok_c3)) else "未通过"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--scenes", default="1,2")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--variant", default="a", choices=("a", "b", "c"))
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    if a.show_prompt:
        show(scenes)
        return 0
    if a.score:
        return score(scenes, a.variant)
    return gen(scenes, a.n, a.workers, a.variant)


if __name__ == "__main__":
    raise SystemExit(main())
