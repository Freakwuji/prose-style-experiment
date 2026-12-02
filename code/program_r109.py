# -*- coding: utf-8 -*-
"""R109：内容固定 brief 的三臂对比。

设计：所有臂实现同一份事实清单（人物、事件顺序、数字、道具、视角固定），
      只允许改变"怎么写"（句法、密度、节奏、用词）。

三臂：
  base  = brief only
  une   = brief + UNEVEN 定性规则（不许整齐/结尾不总结）
  quota = brief + 配额式轴规则（25–30 句 / 4 短 5 长 / 9–11 段 / 8–10 处双「的」）

每臂 6 篇，temperature=1；另做零成本的事实覆盖率核对。
判定：L 问句，三组配对，各 6 对 × 双向 × 2 次重复 = 24 次 ⇒ 共 72 次。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r60 as G  # noqa: E402
from program_r66 import gen_model  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
OUT = ROOT / "results" / "samples_r109"
MAN = OUT / "manifest.json"

BRIEF = """写一段中文科幻小说，约 1200 字，一次成稿。

【事实清单，必须逐条实现，不得改动】
- 人物：老周（队长，52 岁，地质学家）；小林（女，28 岁，通信员，全篇用她的第三人称限制视角）；阿列克谢（俄籍，40 岁，驾驶员）
- 地点：木卫二冰壳下 3.2 公里的一处空腔
- 事件顺序：① 探测器回传异常回声 ② 三人乘钻探舱下潜 ③ 空腔壁上有规则的六边形刻痕，边长 0.8 米 ④ 通信中断 11 分钟 ⑤ 老周摘下手套触摸刻痕，测得温度 −162℃ ⑥ 小林发现刻痕在缓慢移动，每秒 2 毫米
- 道具：钻探舱「海燕号」；备用氧气瓶两只；激光测距仪；一只 1963 年的苏联旧式压力表
- 时态：过去时；不得出现总结性结尾（结尾停在动作或对话上）"""

ARMS = {
    "base": BRIEF,
    "une": BRIEF + "\n\n" + G.UNEVEN,
    "quota": BRIEF + "\n\n【句式配额】\n"
    + (ROOT / "results" / "prompts_r27" / "new_s1n4.txt").read_text(encoding="utf-8").split("【")[-1][:400],
}

FACTS = ["老周", "小林", "阿列克谢", "木卫二", "3.2", "六边形", "0.8", "11 分钟",
         "162", "2 毫米", "海燕号", "氧气瓶", "激光测距仪", "1963"]


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    for arm, prompt in ARMS.items():
        for i in range(1, n_per + 1):
            f = OUT / f"{arm}_{i}.md"
            if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
                continue
            txt = ""
            for attempt in range(3):
                try:
                    txt = gen_model(prompt, "deepseek-flash")
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"  {arm}_{i} 异常 {type(e).__name__}")
                    time.sleep(15)
            if txt and len(txt) >= 400:
                f.write_text(txt, encoding="utf-8")
                man[f"{arm}_{i}"] = {
                    "model": "deepseek-flash",
                    "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16],
                    "chars": len(txt),
                    "date": time.strftime("%Y-%m-%d %H:%M"),
                }
                MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  {arm}_{i} {len(txt)} 字")
            else:
                print(f"  {arm}_{i} 失败")


def coverage():
    print("\n=== 事实覆盖率（零成本核对）===")
    for arm in ARMS:
        files = sorted(OUT.glob(f"{arm}_*.md"))
        hits = []
        for f in files:
            t = re.sub(r"\s+", "", f.read_text(encoding="utf-8"))
            hits.append(sum(1 for k in FACTS if k.replace(" ", "") in t))
        if hits:
            print(f"  {arm:<6} n={len(hits)} 平均命中 {sum(hits)/len(hits):.1f}/{len(FACTS)}  最低 {min(hits)}")


def judge(doc, reps=2):
    arms = {a: sorted(OUT.glob(f"{a}_*.md")) for a in ARMS}
    n = min(len(v) for v in arms.values())
    comps = [("base_une", "base", "une"), ("base_quota", "base", "quota"), ("une_quota", "une", "quota")]
    for tag, x, y in comps:
        xs = [p.read_text(encoding="utf-8") for p in arms[x]][:n]
        ys = [p.read_text(encoding="utf-8") for p in arms[y]][:n]
        left_wins = tot = 0
        for i in range(n):
            for order in ("AB", "BA"):
                a, b = (xs[i], ys[i]) if order == "AB" else (ys[i], xs[i])
                for rep in range(reps):
                    k = f"{tag}|{i}|{order}|{rep}"
                    v = P.get(doc, "R109", k)
                    if v is None:
                        v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{a}\n\n【B】\n{b}"))
                        P.put(doc, "R109", k, {"pick": v})
                        P.time.sleep(0.8)
                    pick = v["pick"] if isinstance(v, dict) else v
                    if pick in ("A", "B"):
                        tot += 1
                        left_wins += (pick == "A") if order == "AB" else (pick == "B")
        print(f"  {x} vs {y}: {left_wins}/{tot} = {left_wins/max(tot,1):.1%}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    if cmd == "gen":
        gen_all()
        coverage()
    elif cmd == "cov":
        coverage()
    else:
        judge(P.load())
