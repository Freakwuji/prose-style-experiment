"""盲评**试点版（8 项 / ~5 分钟）**：给 `plans/330` 的 24 项版做一个"先尝一口"的入口。

从 `results/qq_blind_pack2.json` 按固定 seed 抽 4 人类 + 2 近人类组 + 2 远人类组。
标签只存在本脚本的 JSON 里，表里不出现。

用法：
  python -X utf8 code/qq_blind_pilot.py build            # 生成表 plans/363
  python -X utf8 code/qq_blind_pilot.py score <答案文件>  # 计分（格式：编号 人/机 [信心]）
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "results" / "qq_blind_pack2.json"
PILOT = ROOT / "results" / "qq_blind_pilot_pack.json"
FORM = ROOT / "plans" / "363-阶段B盲评试点8项-2026-12-06.md"
SCORE = ROOT / "results" / "qq_blind_pilot_score.json"
SEED = 363
N_HUMAN, N_CLOSE, N_FAR = 4, 2, 2


def build() -> int:
    items = json.loads(PACK.read_text(encoding="utf-8"))["items"]
    rng = random.Random(SEED)
    hum = [i for i in items if i["cls"] == "human"]
    close = [i for i in items if i["group"] == "close"]
    far = [i for i in items if i["group"] == "far"]
    pick = (rng.sample(hum, N_HUMAN) + rng.sample(close, N_CLOSE) + rng.sample(far, N_FAR))
    rng.shuffle(pick)
    rows = []
    for k, it in enumerate(pick, 1):
        rows.append({"id": k, "cls": it["cls"], "group": it["group"],
                     "src": it["src"], "text": it["text"]})
    PILOT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    out = ["# 阶段 B 盲评 **试点版（8 项，约 5 分钟）**", "",
           "> 24 项全量版在 `plans/330`；这是**先尝一口**的入口：8 段，每段 200 字。",
           "> 逐条判断：这一段更像**人写的**还是**机器生成的**？填「人」或「机」。",
           "> **如实凭感觉**才有信息量；拿不准也请硬选一个（不要留空）。", "",
           "> 答案存成文本，每条一行：`编号 人/机`，例如：", "> ```", "> 1 人", "> 2 机", "> ```",
           "> 然后运行 `python -X utf8 code/qq_blind_pilot.py score <你的文件>`。", "",
           "> **预注册的判读口径（探索性，非确认性）**：判对 ≥6/8 ⇒ 提示「人可辨」；",
           "> ≤2/8 ⇒ 提示「人不可辨」；3–5/8 ⇒ 无信息。**8 项的区间极宽，只能当试探。**", "",
           "---", ""]
    for r in rows:
        out += ["### %d" % r["id"], "", r["text"], ""]
    FORM.write_text("\n".join(out), encoding="utf-8")
    print("已写 %s（8 项）与 %s" % (FORM.name, PILOT.name))
    print("答案里对应的真相（勿给评者看）：%s"
          % " ".join("%d:%s" % (r["id"], "机" if r["cls"] == "machine" else "人") for r in rows))
    return 0


def score(path: str) -> int:
    rows = json.loads(PILOT.read_text(encoding="utf-8"))
    truth = {r["id"]: ("机" if r["cls"] == "machine" else "人") for r in rows}
    grp = {r["id"]: r["group"] for r in rows}
    ans = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip().replace("，", " ").replace("\t", " ")
        if not s or s[0] not in "0123456789":
            continue
        parts = s.split()
        if len(parts) < 2:
            continue
        try:
            i = int(parts[0])
        except ValueError:
            continue
        v = "机" if parts[1].startswith("机") else ("人" if parts[1].startswith("人") else "")
        if v:
            ans[i] = v
    if not ans:
        print("没解析到答案")
        return 1
    cor = sum(1 for i, v in ans.items() if truth.get(i) == v)
    n = len(ans)
    print("=== 盲评试点结果（%d/%d 条已答）===" % (n, len(truth)))
    for i in sorted(truth):
        if i in ans:
            print("  #%d 你=%-1s 真相=%-1s %s（%s）"
                  % (i, ans[i], truth[i], "✅" if ans[i] == truth[i] else "❌", grp[i]))
    print("\n判对 %d/%d" % (cor, n))
    if n >= 6:
        print("口径：%s" % ("提示「人可辨」" if cor >= 6 else
                          ("提示「人不可辨」" if cor <= 2 else "无信息")))
        print("（8 项区间极宽，探索性；确认性结论必须用 plans/330 的 24 项版）")
    SCORE.write_text(json.dumps({"answers": ans, "correct": cor, "n": n,
                                 "truth": {str(k): v for k, v in truth.items()},
                                 "group": {str(k): v for k, v in grp.items()}},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % SCORE.name)
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "score":
        raise SystemExit(score(sys.argv[2]))
    raise SystemExit(build())
