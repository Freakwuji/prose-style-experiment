# -*- coding: utf-8 -*-
"""T7：去同质化重造——同一场景的 20 份，各带不同的「子前提」卡。

问题（`plans/93` §2）：同场景 40 份里 39 份都在写「列车员」、36 份都在写「纸箱搁在膝头」；
3-gram 中位 0.033（真人锚段 0.003）。场景骨架不变，但细节被反复生成 ⇒ 一眼认出。

做法：每份追加一张**子前提卡**（主角身份／核心道具／在场关系／视角／开场动作／天气），
同一格 20 份六项组合互不相同；装置提示词（N13/N14）原样不动，保证与旧池可比。

子前提只在**写作时**注入，不进页面（页面只显示正文）。

用法：
    python -X utf8 code/gen_pool_t7.py --per 20 --workers 6
    python -X utf8 code/gen_pool_t7.py --scenarios 5 --per 20 --workers 6      # 先小样
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import CJK          # noqa: E402
from gen_r102 import MODEL, TEMP, call   # noqa: E402

PROMPTS = ROOT / "results" / "prompts_pool"
OUT = ROOT / "results" / "pool_v3"

ROLES = ["值夜班的技工", "刚调来的学徒", "送饭来的家属", "实习的大学生", "返聘的老师傅",
         "接班迟到的青工", "管台账的女干事", "临时顶班的司机", "检修队的老班长", "新来的安全员",
         "打扫卫生的临时工", "隔壁岗位的老同事", "来暗访的上级", "退伍转业的门卫", "刚下夜班的护士",
         "跑运输的表哥", "抄表的收费员", "守配电室的老头", "带着孩子的年轻母亲", "口吃的电话员"]
PROPS = ["搪瓷缸子", "铝饭盒", "登记簿", "手电筒", "旧收音机", "胶鞋", "钥匙串", "卷尺",
         "雨衣", "暖水瓶", "铅笔头", "两节电池", "铁丝", "麻绳", "卷烟纸", "火柴",
         "棉袄", "塑料桶", "螺丝刀", "半张旧报纸"]
RELS = ["师徒", "夫妻", "父女", "同事", "陌生人", "上下级", "兄妹", "邻居",
        "旧情人", "债主与欠债人", "病友", "同乡", "对手", "搭班的两个人", "叔侄",
        "前夫与前妻", "工友", "医患", "房东与租客", "两个互不相识的值班人"]
VIEWS = ["第三人称跟男主", "第三人称跟女主", "第一人称「我」", "第三人称双人交替", "旁观者视角（不进人物内心）",
         "第三人称跟孩子", "第三人称跟老人", "全知但不评价", "冷视角只写动作不写心理", "第三人称跟外来者"]
ACTS = ["从推门进来开始", "从一句没头没尾的问话开始", "从手上的一处小伤开始", "从数东西开始", "从找一样丢了的东西开始",
        "从听错一个声音开始", "从等一个人开始", "从换灯泡开始", "从写一行字开始", "从关掉一样东西开始"]
WX = ["下小雨", "大雪刚停", "闷热无风", "起雾", "刮大风", "连阴雨", "干冷", "潮得厉害", "雷声远", "天快亮时最黑"]


def card(k: int) -> dict:
    return {"role": ROLES[k % 20], "prop": PROPS[(k * 7 + 3) % 20],
            "rel": RELS[(k * 3 + 1) % 20], "view": VIEWS[(k // 2 + k) % 10],
            "act": ACTS[(k * 3 + 2) % 10], "wx": WX[(k * 7 + 5) % 10]}


def block(c: dict) -> str:
    return ("\n\n【本格必须换掉的细节】这一份要写成下面这套设定，别沿用最常见的那个版本：\n"
            "- 主视角人物的身份：%s\n- 他/她手上反复出现的核心物件：%s\n"
            "- 与另一个在场者的关系：%s\n- 叙述视角：%s\n- 开场从「%s」切入\n- 天气/环境：%s\n"
            "这些细节要自然长在场景里，不要把这张表照抄进正文；同一件东西不要写成标签。\n"
            % (c["role"], c["prop"], c["rel"], c["view"], c["act"], c["wx"]))


def one(sc: str, dev: str, k: int) -> dict:
    vi = (k - 1) // 5 + 1
    vf = PROMPTS / ("s%sn%s_v%d.txt" % (sc, dev, vi))
    base = (vf if vf.exists() else PROMPTS / ("s%sn%s.txt" % (sc, dev))).read_text(encoding="utf-8")
    c = card(k - 1)
    txt, secs = call(base + block(c), seed=31000 + int(sc) * 1000 + int(dev) * 10 + k)
    txt = txt.strip() + "\n"
    name = "s%sn%s_%02d.md" % (sc, dev, k)
    (OUT / name).write_text(txt, encoding="utf-8")
    meta = {"file": name, "scenario": sc, "device": "N" + dev, "card": c,
            "n_cjk": len(CJK.findall(txt)), "seconds": round(secs, 1),
            "model": MODEL, "temperature": TEMP,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
    (OUT / (name + ".meta.json")).write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", default="1,2,3,4,5")
    ap.add_argument("--devices", default="13,14")
    ap.add_argument("--per", type=int, default=20)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--prompts", default="results/prompts_pool_v3")
    ap.add_argument("--out", default="results/pool_v3")
    a = ap.parse_args()

    global PROMPTS, OUT
    PROMPTS = ROOT / a.prompts
    OUT = ROOT / a.out
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(sc, dev, k) for sc in a.scenarios.split(",") if sc.strip()
            for dev in a.devices.split(",") if dev.strip()
            for k in range(1, a.per + 1)]
    jobs = [j for j in jobs if not (OUT / ("s%sn%s_%02d.md" % j)).exists()]
    print("重造 %d 份（子前提卡去同质化）→ %s" % (len(jobs), OUT.relative_to(ROOT)))

    t0, done = time.time(), 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, *j): j for j in jobs}
        for f in as_completed(futs):
            j = futs[f]
            try:
                m = f.result()
                done += 1
                print("[%3d/%3d] %-14s %4d 汉字 %5.1fs  %s/%s"
                      % (done, len(jobs), m["file"], m["n_cjk"], m["seconds"],
                         m["card"]["role"], m["card"]["prop"]), flush=True)
            except Exception as e:                     # noqa: BLE001
                print("[ERR] %s %s: %s" % (j, type(e).__name__, e), flush=True)
    print("\n完成：%d 份，%.1f 分钟" % (done, (time.time() - t0) / 60.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
