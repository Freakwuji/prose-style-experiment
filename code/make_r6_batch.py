# -*- coding: utf-8 -*-
"""R6 同题盲测：机器样本**按人类段自己的场景**写，四选一里四段题材相同。

为什么还要再切一刀（v2 的残留混淆）：v2 判者 6/6 挑对，但三段机器样本全部出自
我的那三个固定场景（轨道站/阀门检修/单人值守），人类段是别的场景——
「题材不同」本身就是捷径，判者可能是靠它挑的，不是靠文风。
只有**同题**（同一人物、同一情境、同样长度）才能逼判者只能用文风判别。

两步用法：
  1) python code/make_r6_batch.py src      # 抽 4 段人类材料 → evals/blind/r6/src/sN.txt
  2) 由子代理读这 4 段，写 results/prompts_r6/_premises.json（中性场景描述，不含风格词）
  3) python code/make_r6_batch.py build    # 按 premises 生成 12 份提示词（A/B/D 三臂 × 4 题）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars                                  # noqa: E402
from narrative_dims import narr_dims                         # noqa: E402
from calibrate_stratum import load_hexie                     # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from run_batch import author_windows                         # noqa: E402

RES = ROOT / "results"
SRC_DIR = ROOT / "evals" / "blind" / "r6" / "src"
PROMPT_DIR = RES / "prompts_r6"
PREM = PROMPT_DIR / "_premises.json"
NQ = 4

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PUNCT = "。，！？…、；：「」『』“”‘’（）—"


def clean(t: str) -> str:
    keep = [c for c in t if 0x4E00 <= ord(c) <= 0x9FFF or c in PUNCT or c == "\n"]
    s = "".join(keep)
    while "\n\n" in s:
        s = s.replace("\n\n", "\n")
    return s.strip()


def has_latin(t: str) -> bool:
    prev = ""
    for ch in t:
        if "A" <= ch <= "Z" or "a" <= ch <= "z":
            if prev:
                return True
            prev = "1"
        else:
            prev = ""
    return False


def do_src() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    hx = [w for w in load_hexie()]
    lc = author_windows(pools.get("hold_out_nums", []), by)
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    picked, i = [], 0
    for tag, ws in (("刘慈欣", lc), ("何夕", hx), ("刘慈欣", lc), ("何夕", hx)):
        for w in ws:
            if has_latin(w) or any(k in w for k in ("记者", "访谈", "问：", "答：")):
                continue
            t = clean(w)
            if not (950 <= n_chars(t) <= 1400):
                continue
            if narr_dims(t)["dialogue_line_share"] < 8:
                continue
            if t[:40] in [p["text"][:40] for p in picked]:
                continue
            i += 1
            (SRC_DIR / f"s{i}.txt").write_text(t, encoding="utf-8")
            picked.append({"id": f"s{i}", "src": tag, "text": t})
            break
    print(f"抽出 {len(picked)} 段 → {SRC_DIR}")
    print("  下一步：让子代理读这 4 个文件，写 results/prompts_r6/_premises.json")
    print('  格式：{"s1":"场景描述 60-90 字，只写场景/人物/事件，不写文体要求", ...}')
    return 0 if len(picked) == NQ else 1


def do_build() -> int:
    from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1
    from make_r2_batch import VAR_V2
    from make_r1c_batch import DLG2

    prem = json.loads(PREM.read_text(encoding="utf-8"))
    meta = {}
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    for sid, scene in prem.items():
        if SCENE_R1 not in BASE_R1:
            raise SystemExit("!! BASE_R1 里找不到 SCENE_R1，换场景的方式失效")
        base = BASE_R1.replace(SCENE_R1, scene)
        for arm, block in (("A", ""), ("B", VAR_V2), ("D", VAR_V2 + DLG2)):
            stem = f"{sid}{arm.lower()}"
            (PROMPT_DIR / f"{stem}.txt").write_text(base + block, encoding="utf-8")
            meta[stem] = {"arm": arm, "scene": sid, "rep": 1}
    if any(SCENE_R1 in (PROMPT_DIR / f"{s}.txt").read_text(encoding="utf-8") for s in meta):
        raise SystemExit("!! 有一个提示词里还留着原场景")
    (PROMPT_DIR / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(f"{len(prem)} 题 × 3 臂 = {len(meta)} 份 → {PROMPT_DIR}")
    for sid in prem:
        print(f"  {sid}: {prem[sid][:40]}…")
    return 0


def main() -> int:
    step = sys.argv[1] if len(sys.argv) > 1 else "src"
    return do_src() if step == "src" else do_build()


if __name__ == "__main__":
    sys.exit(main())
