"""P23：LLM 判官能否当"文风软仪器"（`plans/275`）。

强制二选一 + 双向换序，测三臂（|d| 递减）判官准确率是否随 |d| 单调。
key 纪律（`plans/249`）：只从凭据文件读 `WHU_ACTIVITY_API_KEY`，不读环境变量。

用法：
    python -X utf8 code/qq_judge_hv.py            # 跑（断点续跑）
    python -X utf8 code/qq_judge_hv.py --report   # 只出报告
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

OUT = ROOT / "results" / "qq_judge_hv2.json"
CRED = Path.home() / ".dsh" / ".credentials.yaml"
BASE = "https://maas.whu.edu.cn/v1"
API = BASE + "/chat/completions"
MODELS = ["qwen-flash", "qwen-27b"]
ARMS = {"seam2_1": 1.076, "b_conn_long2": 0.888, "b_p8_n2_high_rep": 0.836}
N_ITEM = 20
WORKERS = 8

SYSTEM = "你是一位中文文学编辑，正在做盲测。只回答一个字母（A 或 B），不要解释。"
USER = ("下面两段中文短篇片段，一段是真人作者写的，一段是 AI 写的。\n"
        "哪一段更像真人作者写的？只回答 A 或 B。\n\n"
        "【A】\n{a}\n\n【B】\n{b}")


def cred(name: str) -> str:
    if not CRED.exists():
        return ""
    for line in CRED.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith(name + ":"):
            return s.split(":", 1)[1].strip().strip('"').strip("'")
    return ""


def call(model: str, key: str, user: str, retries: int = 4) -> tuple[str, str]:
    body = json.dumps({"model": model, "temperature": 0,
                       "max_tokens": 256,
                       "messages": [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": user}]},
                      ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(API, data=body,
                                         headers={"Authorization": "Bearer " + key,
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode("utf-8"))
            if "error" in d:
                last = "api_error"
            else:
                c = (d["choices"][0]["message"].get("content") or "").strip()
                m = re.search(r"[AB]", c.upper())
                if m:
                    return m.group(0), ""
                low = c
                if "第一" in low or "前者" in low or "甲" in low:
                    return "A", ""
                if "第二" in low or "后者" in low or "乙" in low:
                    return "B", ""
                last = "no_letter: " + c[:40]
        except Exception as exc:                       # noqa: BLE001
            last = "%s" % type(exc).__name__
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
                time.sleep(8)
        time.sleep(3.0 * (k + 1))
    return "", last


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def human_chunks(n: int) -> list[str]:
    import qq_arrangement_axes as Q
    d = ROOT / "作品" / "何夕科幻小说合集（TXT）"
    return Q.chroma(sorted(d.glob("*.txt")), want=n)


def machine_texts(tag: str, n: int) -> list[str]:
    fs = sorted((ROOT / "results" / "pool_n19" / tag).glob("s1c*.md"), key=numkey)[:n]
    return [p.read_text(encoding="utf-8-sig").strip() for p in fs]


BAD = ("目录", "访谈", "请谈谈", "创作谈", "后记", "前言", "作品集", "自序", "答问", "问：")


def is_fiction(t: str) -> bool:
    """人类块必须是小说正文：排除目录/访谈/创作谈/序跋，且要有叙事特征。"""
    if any(b in t[:400] for b in BAD):
        return False
    if len(t) < 400:
        return False
    # 至少有一处引号对话或明确的人称叙事
    return ("“" in t or "\"" in t or t.count("他") >= 5 or t.count("她") >= 5)


def cjk(t: str) -> int:
    return sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")


def build() -> list[dict]:
    raw = human_chunks(400)                      # 多取，再筛小说正文
    hum = [x for x in raw if is_fiction(x)][:N_ITEM]
    print("人类块筛选：取 %d → 小说正文 %d" % (len(raw), len(hum)))
    tasks = []
    for arm in ARMS:
        mach = machine_texts(arm, N_ITEM + 10)
        used = set()
        for i, h in enumerate(hum):
            # 最近长度配对（不是名次配对），并避免重复使用同一篇机器稿
            cand = [(abs(cjk(m) - cjk(h)), j) for j, m in enumerate(mach) if j not in used]
            if not cand:
                break
            _, j = min(cand)
            used.add(j)
            tasks.append({"arm": arm, "item": i, "human": h, "machine": mach[j]})
    return tasks


def load() -> dict:
    if OUT.exists():
        try:
            d = json.loads(OUT.read_text(encoding="utf-8"))
            if isinstance(d.get("votes"), list):
                return d
        except Exception:                              # noqa: BLE001
            pass
    return {"meta": {"protocol": "强制二选一 + 双向换序（v2：人类侧已筛小说正文、最近长度配对）", "base": BASE,
                     "models": MODELS, "arms": ARMS, "note": "plans/275 P23"},
            "failed": [], "votes": []}


def run_one(t: dict, model: str, key: str) -> list[dict]:
    out = []
    for form in ("HA", "HB"):
        a, b = (t["human"], t["machine"]) if form == "HA" else (t["machine"], t["human"])
        ans, err = call(model, key, USER.format(a=a, b=b))
        out.append({"model": model, "arm": t["arm"], "item": t["item"], "form": form,
                    "answer": ans, "err": err,
                    "picked_human": (ans == "A") if form == "HA" else (ans == "B")})
        time.sleep(0.6)
    return out


def report(doc: dict) -> int:
    rows = {}
    for v in doc["votes"]:
        rows.setdefault((v["model"], v["arm"], v["item"]), []).append(v)
    print("%-12s %-20s %5s %8s %8s %8s" % ("model", "arm(|d|)", "n题", "准确率", "左选率", "换序一致"))
    stat = {}
    for model in MODELS:
        for arm in ARMS:
            items = [(k, vs) for k, vs in rows.items() if k[0] == model and k[1] == arm]
            if not items:
                continue
            acc, left, agree = [], [], []
            for _, vs in items:
                ok = [v for v in vs if v.get("answer")]
                if not ok:
                    continue
                acc.append(np.mean([1.0 if v["picked_human"] else 0.0 for v in ok]))
                left.append(np.mean([1.0 if v["answer"] == "A" else 0.0 for v in ok]))
                if len(ok) == 2:
                    agree.append(1.0 if ok[0]["picked_human"] == ok[1]["picked_human"] else 0.0)
            if not acc:
                continue
            stat[(model, arm)] = {"n": len(acc), "acc": float(np.mean(acc)),
                                  "se": float(np.std(acc, ddof=1) / np.sqrt(len(acc))) if len(acc) > 1 else float("nan"),
                                  "left": float(np.mean(left)),
                                  "agree": float(np.mean(agree)) if agree else float("nan")}
            s = stat[(model, arm)]
            print("%-12s %-20s %5d %8.3f %8.3f %8.3f" % (model, "%s(%.3f)" % (arm, ARMS[arm]),
                                                          s["n"], s["acc"], s["left"], s["agree"]))
    print("\n判据(plans/275 §三)：")
    verdict = {}
    for model in MODELS:
        base = stat.get((model, "seam2_1"))
        near = stat.get((model, "b_p8_n2_high_rep"))
        if not base:
            continue
        c0 = base["acc"] >= 0.70 and base["agree"] >= 0.80
        accs = [stat[(model, a)]["acc"] for a in ["seam2_1", "b_conn_long2", "b_p8_n2_high_rep"] if (model, a) in stat]
        mono = all(accs[i] >= accs[i + 1] for i in range(len(accs) - 1))
        c1 = mono and len(accs) == 3
        c2 = bool(near and near["acc"] <= 0.60)
        c3 = base["acc"] <= 0.60
        verdict[model] = {"C0": bool(c0), "C1": bool(c1), "C2": bool(c2), "C3": bool(c3), "accs": [round(a, 3) for a in accs]}
        print("  %-12s C0 基线准确率>=0.70=%s(%.3f) | C1 单调=%s(%s) | C2 最像人类<=0.60=%s | C3 判官无效=%s"
              % (model, c0, base["acc"], c1, [round(a, 3) for a in accs], c2, c3))
    OUT.write_text(json.dumps({**doc, "stats": {("%s|%s" % k): v for k, v in stat.items()},
                               "verdict": verdict}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def main(argv: list[str]) -> int:
    doc = load()
    if "--report" in argv:
        return report(doc)
    key = cred("WHU_ACTIVITY_API_KEY")
    if not key:
        print("!! 没有 WHU_ACTIVITY_API_KEY")
        return 2
    tasks = build()
    done = {(v["model"], v["arm"], v["item"], v["form"]) for v in doc["votes"]}
    todo = [t for t in tasks]
    print("题对 %d 组，已有票 %d，模型 %s" % (len(tasks), len(done), MODELS))
    jobs = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for t in todo:
            for model in MODELS:
                need = [f for f in ("HA", "HB") if (model, t["arm"], t["item"], f) not in done]
                if need:
                    jobs.append((t, model, key))
        for i, (t, model, key) in enumerate(jobs, 1):
            for v in run_one(t, model, key):
                doc["votes"].append(v)
                if v["err"]:
                    doc["failed"].append({"model": v["model"], "arm": v["arm"], "err": v["err"]})
            if i % 5 == 0:
                OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                print("  [%d/%d] 已落盘（票 %d）" % (i, len(jobs), len(doc["votes"])))
    OUT.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return report(doc)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
