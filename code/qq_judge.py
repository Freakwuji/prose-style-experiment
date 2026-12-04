# -*- coding: utf-8 -*-
"""R343 阶段A 判官（v2 · 双向打分协议）—— 取代 v1 的强制二选一。

【v1 为什么废掉】v1 用「只输出 甲/乙/分不出」。诊断（qq_probe / probe2 / probe3）实测：
  - AA 同文两侧 5/5 答「分不出」（会判）；
  - FLIP 换位 3/3 恒选「甲」，且 effort=none / 默认 / high 三种配置**全部**恒选首位；
  - 反问题探针（「哪段更像 AI 生成的」）4 对里 2 对自相矛盾（同一段既更像人又更像机器）。
  ⇒ 强制二选一有硬性首段偏好，**单向结果不可用**。

【v2 协议】同对文本仍一起呈现（保留场景/长度配对控制），但不再二选一，
改为「给甲、乙各打 0–10 分」；每个 item 跑 **两个呈现顺序**（a 在甲 / a 在乙）。
位置噪声在双向平均中相消，剩余部分是内容信号。
诊断（qq_probe4）确认打分法在 qq_rep / qq_mid 上恢复内容敏感性（same_arm 2/3），
在 qq_nq（距离 0.26）上仍为 0/3 —— 与「细差异低于分辨率」的预注册预期一致。

设计矩阵：3 persona × 3 form × 6 item × 2 顺序 = 108 次调用
（v1 的 4 重复取消：T=0 下同提示词输出确定，重复不带来新信息；换位才是有效重复）。

判据仍是 `plans/207` §五 原样：主判据 win(q,mid) > 50% 且 t(5) > 2.57，
次判据 win(q,nq)、单调性、MDE +0.157 —— **只换测量工具，不动判据**。

路由：activity only。官方 key 禁用（不读 DEEPSEEK_API_KEY）。
断点续跑：(form,item,persona,order) 已答的跳过。连续失败 5 次退出码 2。

用法：
    python -X utf8 code/qq_judge.py --pilot        # 2 次调用验格式
    python -X utf8 code/qq_judge.py --limit 40
    python -X utf8 code/qq_judge.py                # 跑满 108
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ITEMS = ROOT / "results" / "qq_items.json"
OUT = ROOT / "results" / "qq_votes_score.json"
CRED = Path.home() / ".dsh" / ".credentials.yaml"

BASE = os.environ.get("DSH_QQ_BASE", "https://maas.whu.edu.cn/v1").rstrip("/")
API = BASE + "/chat/completions"
MODEL = "deepseek-flash"
MAX_TOKENS = 512         # 打分法要让模型写完推理再给两段分数
PACE = 1.5
FAIL_STREAK_STOP = 5

PERSONAS = {
    "pe1": ("责任编辑",
            "你是中文文学期刊的责任编辑，每天读大量来稿，对『机器感』非常敏感。"
            "你只凭文字本身的质地判断，不依据题材、设定或人名。"),
    "pe2": ("普通读者",
            "你是普通的中文科幻读者，不研究文体理论。你凭读起来顺不顺畅、"
            "自不自然来判断，说不出道理也没关系。"),
    "pe3": ("文体学者",
            "你是文体学研究者，关注句法长短、标点节奏、虚词与词组复现习惯，"
            "能看出统计层面上的人机差异。"),
}

QUESTION = ("问题：这两段里，哪一段更像是真人作家写的？\n"
            "只输出『甲』或『乙』或『分不出』三者之一，不要解释：")   # v1 口径，probe 脚本仍在用

INSTR = ("问题：请分别给甲、乙两段各打一个 0–10 分，表示「有多像真人作家写的」"
         "（10 = 最像真人写的，0 = 最像机器生成的）。\n"
         "只按这个格式输出：甲=X 乙=Y")


# ------------------------------------------------------------------ 工具
def cred(name: str) -> str:
    if CRED.exists():
        for line in CRED.read_text(encoding="utf-8-sig").splitlines():
            k, _, v = line.strip().partition(":")
            if k.strip() == name and v.strip():
                return v.strip()
    return ""


_ABSTAIN = ("分不出", "无法判断", "看不出", "难以判断", "不好判断", "无法区分", "难以区分",
            "都像", "都不像", "无差别")


def parse(raw: str) -> str:
    """v1 口径解析（甲/乙/分不出）。probe 脚本仍 import 它。"""
    t = (raw or "").strip()
    if not t:
        return "?"
    for w in _ABSTAIN:
        if w in t:
            return "分不出"
    if "甲" in t:
        return "甲"
    if "乙" in t:
        return "乙"
    m = re.search(r"[ABab]", t)
    if m:
        return {"a": "甲", "b": "乙"}[m.group(0).lower()]
    return "?"


def parse_scores(raw: str) -> tuple[float, float]:
    """解析「甲=X 乙=Y」→ (甲分, 乙分)；失败给 nan。"""
    a = re.search(r"甲\s*[=＝:：]\s*(\d+(?:\.\d+)?)", raw or "")
    b = re.search(r"乙\s*[=＝:：]\s*(\d+(?:\.\d+)?)", raw or "")
    if a and b:
        return float(a.group(1)), float(b.group(1))
    nums = re.findall(r"(\d+(?:\.\d+)?)", raw or "")
    if len(nums) >= 2:
        return float(nums[0]), float(nums[1])
    return float("nan"), float("nan")


def build_user(item: dict, order: int) -> tuple[str, str, str]:
    """返回 (提示词, 左侧 arm, 右侧 arm)。order=0 时 a 在甲，order=1 时 a 在乙。"""
    if order == 0:
        left, right = item["text_a"], item["text_b"]
        la, ra = item["a"], item["b"]
    else:
        left, right = item["text_b"], item["text_a"]
        la, ra = item["b"], item["a"]
    user = f"【甲】\n{left.strip()}\n\n【乙】\n{right.strip()}\n\n{INSTR}"
    return user, la, ra


def call(key: str, system: str, user: str, retries: int = 6) -> tuple[str, str, dict, str]:
    body = json.dumps({"model": MODEL, "temperature": 0, "max_tokens": MAX_TOKENS,
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        wait = 4.0 * (k + 1)
        try:
            req = urllib.request.Request(
                API, data=body,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode("utf-8"))
            if "error" in d:
                last = "api_error: " + json.dumps(d["error"], ensure_ascii=False)[:200]
            else:
                msg = d["choices"][0]["message"]
                content = (msg.get("content") or "").strip()
                reasoning = (msg.get("reasoning_content") or "").strip()
                usage = d.get("usage") or {}
                if content:
                    return content, reasoning, usage, ""
                last = "empty_content"
        except Exception as e:                        # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            wait = 4.0 * (k + 1)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    txt = e.read().decode("utf-8", "replace")
                    last += " " + txt[:200]
                    m = re.search(r"resets at:\s*(\S+)", txt)
                    if m:
                        last += f" (resets at {m.group(1)})"
                    if e.code == 429:
                        wait = max(wait, 65.0)
                    if e.code in (401, 403):
                        return "", "", {}, "auth: " + last
                except Exception:                      # noqa: BLE001
                    pass
        if k < retries - 1:
            print(f"      … 重试 {k+1}/{retries-1}（{wait:.0f}s）：{last[:120]}")
            time.sleep(wait)
    return "", "", {}, last


# ------------------------------------------------------------------ 主流程
def load_doc() -> dict:
    if OUT.exists():
        try:
            d = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(d.get("votes"), list):
                return d
        except Exception:                              # noqa: BLE001
            pass
    return {"meta": {"tag": "qq_stageA_v2_score", "model": MODEL, "temperature": 0,
                     "max_tokens": MAX_TOKENS, "base": BASE, "route": "activity",
                     "protocol": "双向打分（甲/乙各 0–10），每 item 跑两个呈现顺序",
                     "personas": {k: v[0] for k, v in PERSONAS.items()},
                     "instr": INSTR,
                     "note": "LLM 判官，非人类判者；同一模型多次运行互不独立。"
                             "结论只作阶段A提示，不作最终结论。"},
            "stats": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0,
                      "reasoning_tokens": 0},
            "votes": []}


def save(doc: dict) -> None:
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=0), encoding="utf-8")


def plan() -> list[dict]:
    doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    out = []
    for form in doc["forms"]:
        for pk in PERSONAS:
            for order in (0, 1):
                out.append({"form": form, "persona": pk, "order": order,
                            "judge": f"{form}|{pk}|o{order}"})
    return out


def main() -> int:
    argv = sys.argv[1:]
    pilot = "--pilot" in argv
    limit = None
    if "--limit" in argv:
        i = argv.index("--limit")
        limit = int(argv[i + 1]) if i + 1 < len(argv) else None

    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 凭据文件里没有 WHU_ACTIVITY_API_KEY —— 拒绝运行（官方 key 禁用）")
        return 3

    items_doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    doc = load_doc()
    done = {(v["form"], v["item"], v["persona"], v["order"]) for v in doc["votes"]}

    todo: list[tuple[dict, dict]] = []
    for j in plan():
        for it in items_doc["forms"][j["form"]]["items"]:
            if (j["form"], it["id"], j["persona"], j["order"]) not in done:
                todo.append((j, it))
    if pilot:
        todo = [t for t in todo if t[0]["persona"] == "pe1" and t[0]["form"] == "qq_mid"][:2]
    if limit:
        todo = todo[:limit]

    total_all = 3 * 3 * 6 * 2
    print(f"== R343 阶段A v2（双向打分）==  已完成 {len(doc['votes'])}/{total_all}"
          f"  本次 {len(todo)} 次调用")
    print(f"   路由 activity（禁官方）｜{BASE}｜{MODEL}｜T=0")
    doc.setdefault("meta", {})["last_run"] = datetime.now().isoformat(timespec="seconds")

    fails, tc0 = 0, time.time()
    for n, (j, it) in enumerate(todo, 1):
        user, la, ra = build_user(it, j["order"])
        t0 = time.time()
        content, reasoning, usage, err = call(key, PERSONAS[j["persona"]][1], user)
        dt = time.time() - t0
        sl, sr = parse_scores(content)
        ok = sl == sl and sr == sr                     # 非 nan
        # 折算到「arm a 得分 / arm b 得分」
        if j["order"] == 0:
            sa, sb = sl, sr
        else:
            sa, sb = sr, sl

        rec = {"form": j["form"], "item": it["id"], "persona": j["persona"],
               "order": j["order"], "judge": j["judge"],
               "score_a": (None if sa != sa else sa),
               "score_b": (None if sb != sb else sb),
               "score_left": (None if sl != sl else sl),
               "score_right": (None if sr != sr else sr),
               "raw": (content or "")[:40], "reasoning": (reasoning or "")[:220],
               "ok": ok, "err": (err or "")[:200], "sec": round(dt, 2),
               "ts": datetime.now().isoformat(timespec="seconds")}
        doc["votes"].append(rec)
        st = doc["stats"]
        st["calls"] = st.get("calls", 0) + 1
        st["prompt_tokens"] = st.get("prompt_tokens", 0) + int(usage.get("prompt_tokens") or 0)
        st["completion_tokens"] = st.get("completion_tokens", 0) + int(usage.get("completion_tokens") or 0)
        rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        st["reasoning_tokens"] = st.get("reasoning_tokens", 0) + int(rt or 0)
        save(doc)

        print(f"  [{n}/{len(todo)}] {j['judge']:>22} {it['id']:>4} → "
              f"a={sa if sa == sa else '?':>4} b={sb if sb == sb else '?':>4}"
              f" ({dt:4.1f}s, tok={usage.get('prompt_tokens', '?')})"
              + ("" if ok else "  ✗"))

        if not ok:
            fails += 1
            if err.startswith("auth:"):
                return 3
            if fails >= FAIL_STREAK_STOP:
                print(f"!! 连续 {fails} 次失败（多半额度耗尽），已保存断点，退出码 2。")
                save(doc)
                return 2
        else:
            fails = 0
        time.sleep(PACE)

    print(f"\n本次 {len(todo)} 次，用时 {(time.time()-tc0)/60:.1f} 分钟；"
          f"累计 {len(doc['votes'])}/{total_all}")
    print(f"累计 input {doc['stats'].get('prompt_tokens',0):,} ｜ "
          f"output {doc['stats'].get('completion_tokens',0):,} ｜ "
          f"reasoning {doc['stats'].get('reasoning_tokens',0):,}")
    print(f"→ {OUT}")
    return 0 if len(doc["votes"]) >= total_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
