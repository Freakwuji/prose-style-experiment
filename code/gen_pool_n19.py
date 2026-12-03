# -*- coding: utf-8 -*-
"""N19：先写事件链骨架，再按骨架填句（两阶段生成）。

## 为什么要换范式

`plans/107/108/109` 的五轮尝试说明：**在提示词里加约束，只能让模型在「不衔接 ↔ 复读式衔接」
之间滑动**，咬合密度（O3c）始终停在 22–34，而人锚是 52.6。原因是单阶段生成时，模型是
一个句子一个句子往前蹚，手里没有「这条链上有哪些东西、下一句该回到哪个东西」的账本。

所以 N19 拆两步：
  A 骨架：先把情节拆成 6–8 个 beat，每个 beat 记「谁做什么 + 引入了/复用了哪件实物」；
  B 填句：把骨架和场景一起给模型，让它按 beat 一格格填，每格 2–3 句。

骨架是显式的账本 —— 复现（换说法）在结构上被强制，而不是靠一句「请复现」的口头要求。

## 五轮的可调旋钮（不写死，命令行选）

骨架规格 `--skel`
  plain    只列 beat（谁做什么）
  chain    每个 beat 必须写「复用了上一个 beat 的哪件实物」（默认）
  state    在 chain 之上再写「这一 beat 后，那件东西变成什么样」

填句规格 `--fill`
  base     形式约束 + 换说法复现 + 承接词每五六句一句
  tight    额外要求：每 beat 的第一句必须接住上一 beat 的最后一句
  nohead   额外要求：复现的那个词不许落在下句开头三字
  quota45  承接词配额改「每四五句一句」（默认每五六句）

用法：
    python -X utf8 code/gen_pool_n19.py --tag r1 --skel chain --fill base --n 6 --scenes 1,2
    python -X utf8 code/gen_pool_n19.py --score            # 所有轮次一张表
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import program_r53 as P           # noqa: E402  复用路线与凭据（只读）
from gen_r102 import MODEL, TEMP  # noqa: E402

PROMPTS = ROOT / "results" / "prompts_pool"
BASE = ROOT / "results" / "pool_n19"
CJK = lambda t: sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")  # noqa: E731


def _call(prompt: str, seed: int, min_len: int = 60, retries: int = 4) -> tuple[str, float]:
    """本文件专用：比 gen_r102.call 放宽「过短判失败」（骨架只有几百字）。"""
    body = {"model": MODEL, "temperature": TEMP, "max_tokens": 3500,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                P.API, data=data,
                headers={"Authorization": "Bearer " + P.KEY,
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read().decode("utf-8"))
            txt = (d["choices"][0]["message"]["content"] or "").strip()
            if len(txt) < min_len:
                raise RuntimeError("过短（%d 字）" % len(txt))
            return txt, time.time() - t0
        except Exception as e:                    # noqa: BLE001
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1.5 * (k + 1))
    raise SystemExit("!! 调用失败：%s" % last)


def brief(scene: int) -> str:
    t = (PROMPTS / ("s%dn13.txt" % scene)).read_text(encoding="utf-8")
    paras = [p.strip() for p in t.split("\n") if p.strip()]
    head = [paras[0]]
    for p in paras[1:]:
        if p.startswith("场景"):
            head.append(p)
            break
    return "\n\n".join(head)


SKEL = {
    "plain": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍）。每个 beat 一行，只写「谁做什么、结果怎样」，
不要写成正文，不要描写，不要对话。
输出格式：一行一个 beat，行首编号 1. 2. 3. …

场景：%s""",
    "chain": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行必须同时写清两件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了**上一个 beat** 里的哪一件实物（写出那件实物的名字）。
第 1 个 beat 写它第一次出现的那件实物。只写这七行，不要写正文、不要描写、不要对话。
输出格式：1. 谁做什么 → 复用：某某东西

场景：%s""",
    "state": """把下面这段小说要写的情节，拆成 7 个 beat（事件拍），每个 beat 一行。
每一行写清三件事：
  (a) 谁做了什么、结果怎样；
  (b) 这个 beat 复用了上一个 beat 的哪一件实物（写名字）；
  (c) 这个 beat 之后，那件实物变成了什么样（状态/位置/归属的变化）。
第 1 个 beat 写它第一次出现的那件实物。只写这七行，不要写正文。
输出格式：1. 谁做什么 → 复用：某物 → 之后：某物变成……

场景：%s""",
}

FILL_HEAD = """下面是一段中文科幻小说片段的写作任务，以及已经定好的七个 beat。请照着这七个 beat 写成正文。

把每个 beat 写成 2 到 3 句，七个 beat 按顺序推进，不要跳过、不要合并、不要加新的 beat。

【衔接要求（最重要）】
- 每个 beat 里要出现上一行「复用」那件实物的**另一个说法**：上一行写「机柜」，这里写「那台铁柜」「柜门」；
  上一行写「拧紧」，这里写「拧到头」。**接着写，不重复写**：同一个词不要原样连写两遍。
- 每五六句里有一句用承接词开头就够：于是、所以、但是、然后、后来、因此、不过。
- 人、物在连续几句里是同一个对象时，用「他／她／它／这／那」接着写；但第一次提到它要先写出名字。
%s
【形式要求】
- 全文约 1200 汉字，一次成稿。
- 25 到 30 句；六字以内的短句不超过 5 句，四十字以上的长句 5 到 6 句，其余中长句。
- 分 9 到 11 个自然段，每段 100 到 220 字，每段至少三句；段之间空一行，段首不缩进。
- 引号里的对话约占 12%% 到 18%%。
- 每段最后一句不超过八字，且必须是一个动作或一句对话。
- 要写环境，就让人物先有个动作，环境从那动作里带出来，一句就够。

场景：%s

=== 七个 beat ===
@@BEATS@@

现在开始写正文，只输出正文。"""

FILL_EXTRA = {
    "base": "",
    "tight": "- **每个 beat 的第一句，必须接住上一个 beat 最后一句**：用指代、或用上一 beat 末句里那件实物的换说法。\n",
    "nohead": "- 复现的那个词不许落在下一句开头的三个字里（写在句中或句尾都可以）。\n",
    "quota45": "- 承接词的密度按「每四五句一句」把握（比上面那条略密一点）。\n",
    # R4：O3c 量的是「相邻两句是不是在说同一件事」。把每个 beat 压短、让第二句只做补充说明，
    # 相邻句就更容易落在同一个话题上（这是 O3c 的直接成因，而非它的近似指标）。
    "dense": "- **下面这条覆盖前面「每个 beat 写 2 到 3 句」**：每个 beat 只写 1 到 2 句。\n"
             "- 一个 beat 里如果写两句，第二句必须是对第一句那件事的补充说明（同一个东西的另一面、\n"
             "  它导致的下一个现象），不要引入新的人、新的地点、新的动作。\n",
}


def prompt_pair(scene: int, skel: str, fill: str) -> tuple[str, str]:
    return SKEL[skel] % brief(scene), (FILL_HEAD % (FILL_EXTRA[fill], brief(scene)))


def one(tag: str, scene: int, k: int, skel: str, fill: str, skel_cache: Path | None) -> dict:
    out = BASE / tag
    out.mkdir(parents=True, exist_ok=True)
    name = "s%dc%02d" % (scene, k)
    sp, fp = prompt_pair(scene, skel, fill)
    seed = 830000 + scene * 1000 + k
    sk_file = out / (name + ".skel.txt")
    if sk_file.exists():
        skeleton = sk_file.read_text(encoding="utf-8-sig")
        sa = 0.0
    else:
        skeleton, sa = _call(sp, seed)
        sk_file.write_text(skeleton + "\n", encoding="utf-8")
    txt, sb = _call(fp.replace("@@BEATS@@", skeleton), seed + 7)
    (out / (name + ".md")).write_text(txt + "\n", encoding="utf-8")
    meta = {"file": name + ".md", "tag": tag, "skel": skel, "fill": fill,
            "model": MODEL, "temperature": TEMP, "n_cjk": CJK(txt),
            "seconds": round(sa + sb, 1),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
    (out / (name + ".md.meta.json")).write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    return meta


def gen(tag: str, skel: str, fill: str, scenes: list[int], n: int, workers: int) -> int:
    jobs = [("%s/s%dc%02d.md" % (tag, sc, k), sc, k)
            for sc in scenes for k in range(1, n + 1)
            if not (BASE / tag / ("s%dc%02d.md" % (sc, k))).exists()]
    print("[%s] skel=%s fill=%s 待生成 %d 份，并发 %d" % (tag, skel, fill, len(jobs), workers))
    t0, done = time.time(), 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, tag, sc, k, skel, fill, None): nm for nm, sc, k in jobs}
        for f in as_completed(futs):
            try:
                m = f.result()
            except Exception as e:                        # noqa: BLE001
                print("[ERR] %-16s %s: %s" % (futs[f], type(e).__name__, e), flush=True)
                continue
            done += 1
            print("  [%2d/%2d] %-18s %4d 汉字 %5.1fs" % (done, len(jobs), m["file"], m["n_cjk"],
                                                        m["seconds"]), flush=True)
    print("[%s] 完成 %d 份（%.1f 分钟）" % (tag, done, (time.time() - t0) / 60.0))
    return 0


# ---------------------------------------------------------------- 打分
KEYS = [("O3c", "O3c 实字咬合 ↑主诊断"), ("O3", "O3 零重叠 ↓"), ("S1", "S1 承接词 ↑"),
        ("C3", "C3 顶针 ↓"), ("C2", "C2 短句罗列 ↓"), ("C6", "C6 形容词裸用 ↓")]


def measure(text: str) -> dict:
    import cohesion as K
    import cue_detect as C
    import defect_axes as D
    r = dict(K.rates(text))
    r["O3c"] = K.char_overlap(text)["O3c"]
    cu = C.score(text) or {}
    for code in ("C2", "C3", "C6"):
        r[code] = float((cu.get(code) or {}).get("rate", 0) or 0)
    for k, v in D.rates(text).items():
        r["ax_" + k] = v
    return r


def table(scenes: list[int]) -> int:
    import statistics as st
    from build_pool_specs import human_anchors

    groups: list[tuple[str, list[str]]] = []
    hum = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    groups.append(("人锚(target)", hum))
    n13 = [f.read_text(encoding="utf-8-sig") for sc in scenes
           for f in sorted((ROOT / "results" / "pool_200").glob("s%dn13_*.md" % sc))]
    groups.append(("N13基线", n13))
    for d in sorted(p for p in BASE.glob("r*") if p.is_dir()):
        files = sorted(d.glob("s*c*.md"))
        if files:
            meta = json.loads((files[0].parent / (files[0].name + ".meta.json")).read_text(encoding="utf-8"))
            groups.append(("%s(%s/%s)" % (d.name, meta.get("skel"), meta.get("fill")),
                           [f.read_text(encoding="utf-8-sig") for f in files]))

    rows = {name: [measure(t) for t in texts] for name, texts in groups}
    head = "  %-22s %4s" + " %10s" * len(KEYS)
    print(head % (("组", "n") + tuple(k for k, _ in KEYS)))
    for name, rs in rows.items():
        cells = [st.median([r[k] for r in rs]) for k, _ in KEYS]
        print(("  %-22s %4d" + " %10.1f" * len(KEYS)) % ((name, len(rs)) + tuple(cells)))
    print("  " + "  ".join("%s=%s" % (k, lab.split(" ")[0]) for k, lab in KEYS))
    out = {name: {k: round(st.median([r[k] for r in rs]), 1) for k, _ in KEYS} | {"n": len(rs)}
           for name, rs in rows.items()}
    (ROOT / "results" / "n19_rounds.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")
    print("→ results/n19_rounds.json")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="r1")
    ap.add_argument("--skel", default="chain", choices=tuple(SKEL))
    ap.add_argument("--fill", default="base", choices=tuple(FILL_EXTRA))
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--scenes", default="1,2")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    if a.score:
        return table(scenes)
    return gen(a.tag, a.skel, a.fill, scenes, a.n, a.workers)


if __name__ == "__main__":
    raise SystemExit(main())
