# -*- coding: utf-8 -*-
"""h5c：2A 的**目标作者对照包** —— 同样 12 组四段，改问「哪一段是何夕写的」。

## 为什么需要
`docs/M-B-判者对照-2026-12-02.md` §2 用 9/12、10/12 判「判者有作者识别力」。
但 2A 的目标是**刘慈欣**，而他是四选一里唯一有大众知名度的作者：判者可能不是「读文风」，
而是「认出名段/认出名场面」。那样 2A 测到的是**记忆**，不是**文风识别力**，
后面所有「像不像他」的推理都会踩在一个错的前提上。

判法：把同一批题包换一个目标作者（何夕），**题目、选项、摘录全部不动**，只改问句。
- 若「何夕版」也显著高于 25% → 判者具备一般性的作者识别力，2A 的结论站得住；
- 若「何夕版」跌到 25% 附近 → 2A 的通过主要来自**对刘慈欣的记忆**，必须降级为
  「判者能认出刘慈欣」，而不是「判者能分文风」。

这是**零新增语料、零新增摘录**的对照：只是把 h5a 的 key 换个目标。

用法：`python code/make_h5c_control.py` → spec + key + 页面（与 h5a 同一套摘录文件）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "results" / "eval_specs"
KEYS = ROOT / "results" / "eval_keys"
SRC, TGT = "h5a", "h5c"
NEW_TARGET = "何夕"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass
    spec = json.loads((SPECS / f"{SRC}.json").read_text(encoding="utf-8"))
    keys = json.loads((KEYS / f"{SRC}.json").read_text(encoding="utf-8"))["keys"]

    items, key = [], {}
    for i, it in enumerate(spec["items"]):
        qid = it["id"]
        arms = keys[qid]
        if arms.count(NEW_TARGET) != 1:
            print(f"!! {qid} 里 {NEW_TARGET} 出现 {arms.count(NEW_TARGET)} 次，不是 4 选 1 结构")
            return 2
        # 规范序错位（与 h5a 不同），免得两份包在 key 层面位置一致
        rot = (i + 1) % len(arms)
        items.append({"id": qid, "options": it["options"][rot:] + it["options"][:rot]})
        key[qid] = arms[rot:] + arms[:rot]

    out = {"tag": TGT, "title": "③ 2A 对照：换目标作者（何夕）", "n_options": 4,
           "question": f"这四段里，哪一段是{NEW_TARGET}写的？",
           "caveats": ["与 h5a 同一批 12 组摘录、同一批干扰作者，只把目标作者换成何夕",
                       "用途：判断 h5a 的命中率来自「文风识别」还是「认出刘慈欣的名段」"],
           "items": items}
    (SPECS / f"{TGT}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    (KEYS / f"{TGT}.json").write_text(json.dumps(
        {"tag": TGT, "question": out["question"], "keys": key},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {SPECS / f'{TGT}.json'}（12 题，目标={NEW_TARGET}；摘录文件复用 h5a，未复制正文）")
    print("下一步：python code/make_eval_page4.py "
          f"results/eval_specs/{TGT}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
