# -*- coding: utf-8 -*-
"""R43–R47：拆开 r44 的获胜成分（"更像人类" vs "更像刘慈欣"）。

R43 r44 vs t   × {H 人类, L 刘慈欣} × 双向 → 64 次
R44 r44 vs c   × {H, L} × 双向            → 64 次
R45 real vs r44× {H, L} × 双向            → 64 次
R46 real vs t  × {H, L} × 双向            → 64 次
R47 r44 vs t   × L × 双向，第二判者 qwen  → 32 次

所有结果写 results/program_r53.json（断点续跑），控制台只打每轮小结。
"""
from __future__ import annotations

import hashlib

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from scipy.stats import binomtest  # noqa: E402
from pair_r27b import API  # noqa: E402

STORE = ROOT / "results" / "program_r53.json"
S27 = ROOT / "results" / "samples_r27"
S44 = ROOT / "results" / "samples_r44"
EX27 = ROOT / "results" / "excerpts_r27b"
CRED = Path.home() / ".dsh" / ".credentials.yaml"


def _cred(name: str) -> str:
    """从 DSH 凭据文件读 key（只读，不打印、不落盘）。"""
    if CRED.exists():
        for line in CRED.read_text(encoding="utf-8").splitlines():
            k, _, v = line.strip().partition(":")
            if k.strip() == name and v.strip():
                return v.strip()
    return ""


# 路线表：(base, key, 默认判者模型)
ROUTES = {
    "official": ("https://api.deepseek.com/v1", _cred("DEEPSEEK_API_KEY"), "deepseek-flash"),
    "bailian": ("https://dashscope.aliyuncs.com/compatible-mode/v1",
                _cred("DSH_VISION_BAILIAN_API_KEY"), "qwen3.8-flash"),
    "activity": ("https://maas.whu.edu.cn/v1", _cred("WHU_ACTIVITY_API_KEY"), "deepseek-flash"),
}
ROUTE = __import__("os").environ.get("DSH_JUDGE_ROUTE", "official")
BASE, KEY, DEFAULT_MODEL = ROUTES.get(ROUTE, ROUTES["official"])
API = BASE.rstrip("/") + "/chat/completions"
# 旧代码里写死的模型名在新路线下可能需要映射
MODEL_MAP = {"deepseek-flash": DEFAULT_MODEL}

FRAMES = {
    "H": "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。",
    "L": "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。",
}


def ask(prompt: str, model: str | None = None, cap: int = 256, effort: str | None = "none") -> str:
    model = MODEL_MAP.get(model or DEFAULT_MODEL, model or DEFAULT_MODEL)
    payload = {"model": model, "temperature": 0, "max_tokens": cap,
               "messages": [{"role": "user", "content": prompt}]}
    if effort:
        payload["reasoning_effort"] = effort
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = ""
    for att in range(7):
        try:
            req = urllib.request.Request(API, data=body,
                                         headers={"Authorization": f"Bearer {KEY}",
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
        except Exception as e:                                 # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            time.sleep(65.0 if "429" in str(e) else 4.0 * (att + 1))
    if last:
        print(f"    [ask-fail] {model} @ {API} :: {last[:180]}")
    return ""


def load() -> dict:
    if STORE.exists():
        d = json.loads(STORE.read_text(encoding="utf-8"))
        if d.get("tag") == "r53":
            return d
    return {"tag": "r53", "data": {}}


def put(doc, rnd, k, v):
    # 失败读数不落盘：判者返回空/无法解析时 pick 为 None，
    # 若照常缓存会让后续运行误以为"已判定"，静默丢掉真实数据。
    if isinstance(v, dict):
        if "pick" in v and v.get("pick") not in ("A", "B"):
            print(f"    [skip-cache] {rnd}/{k} pick={v.get('pick')!r}（失败读数不入库）")
            return
        if "score" in v and v.get("score") is None:
            print(f"    [skip-cache] {rnd}/{k} score=None（失败读数不入库）")
            return
    doc["data"].setdefault(rnd, {})[k] = v
    STORE.write_text(json.dumps(doc, ensure_ascii=False, indent=0), encoding="utf-8")


def get(doc, rnd, k):
    return doc["data"].get(rnd, {}).get(k)


def windows(text: str, n: int, win: int = 480) -> list[str]:
    t = re.sub(r"\s+", "", text)
    idx = list(G.CJK.finditer(t))
    if len(idx) < win:
        return []
    n = max(1, min(n, len(idx) - win + 1))
    step = max(1, (len(idx) - win) // max(n - 1, 1))
    out = []
    for i in range(n):
        st = min(i * step, len(idx) - win)
        out.append(t[idx[st].start(): idx[st + win - 1].end()])
    return out


def letter(ans: str):
    for ch in ans:
        if ch.upper() in ("A", "B"):
            return ch.upper()
    return None


def r44_files() -> list[Path]:
    return [p for p in sorted(S44.glob("s*r44.md")) if p.stem != "s4r44"]


def build_pairs(left: list[Path], right: list[Path], n_per: int = 2, limit: int = 16):
    left = [p for p in left if p.exists()]
    right = [p for p in right if p.exists()]
    if not left or not right:
        return []
    pairs = []
    for i, lf in enumerate(left):
        rf = right[i % len(right)]
        wl = windows(lf.read_text(encoding="utf-8"), n_per)
        wr = windows(rf.read_text(encoding="utf-8"), n_per)
        for j in range(min(len(wl), len(wr))):
            pairs.append((f"{lf.stem}-{rf.stem}-w{j}", wl[j], wr[j]))
    return pairs[:limit]


def _txt(x):
    """防御：样本必须是正文 str，绝不能是 Path（否则提示词里只会出现文件名）。"""
    if isinstance(x, Path):
        return x.read_text(encoding="utf-8")
    if not isinstance(x, str):
        raise TypeError(f"样本必须是 str 或 Path，收到 {type(x)!r}")
    if len(x) < 50:
        raise ValueError(f"样本过短（{len(x)} 字），疑似传入了路径或空文本：{x[:60]!r}")
    return x


def run(doc, rnd: str, pairs, frames: dict, model: str, left_label: str, pace: float = 1.2):
    pairs = [(k, _txt(a), _txt(b)) for k, a, b in pairs]
    for key, left, right in pairs:
        for f in frames:
            for order in ("AB", "BA"):
                k = f"{key}|{f}|{order}"
                if get(doc, rnd, k) is not None:
                    continue
                a, b = (left, right) if order == "AB" else (right, left)
                prompt = f"{frames[f]}\n\n【A】\n{a}\n\n【B】\n{b}"
                put(doc, rnd, k, {"pick": letter(ask(prompt, model)),
                                  "left_is_A": order == "AB",
                                  "sha": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12],
                                  "plen": len(prompt)})
                time.sleep(pace)
    print(f"\n=== {rnd}（判者 {model}，左臂={left_label}）===")
    for f in frames:
        aw = an = bw = bn = 0
        for k, v in doc["data"].get(rnd, {}).items():
            if not isinstance(v, dict) or f"|{f}|" not in k or v.get("pick") not in ("A", "B"):
                continue
            won = (v["pick"] == "A") if v["left_is_A"] else (v["pick"] == "B")
            if v["left_is_A"]:
                an += 1; aw += won
            else:
                bn += 1; bw += won
        n = an + bn
        if not n:
            print(f"  {f}: 无数据")
            continue
        est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
        kk = int(round(est * n))
        p_left = binomtest(kk, n, .5, alternative="greater").pvalue
        p_right = binomtest(n - kk, n, .5, alternative="greater").pvalue
        print(f"  {f}: A位 {aw}/{an}  B位 {bw}/{bn}  左臂胜 {est:.1%}  n={n}  p(左)={p_left:.4f}  p(右)={p_right:.4f}")


def tfiles():
    return [S27 / f"s{i}t.md" for i in range(1, 10) if (S27 / f"s{i}t.md").exists()]


def cfiles():
    return [S27 / f"s{i}c.md" for i in range(1, 10) if (S27 / f"s{i}c.md").exists()]


def r43(doc):
    run(doc, "R43", build_pairs(r44_files(), tfiles()),
        FRAMES, "deepseek-flash", "r44")


def r44(doc):
    run(doc, "R44", build_pairs(r44_files(), cfiles()),
        FRAMES, "deepseek-flash", "r44")


def real_files() -> list[Path]:
    return [EX27 / f"r27b_q{i:02d}_0.md" for i in range(1, 13) if (EX27 / f"r27b_q{i:02d}_0.md").exists()]


def r45(doc):
    run(doc, "R45", build_pairs(real_files(), r44_files(), n_per=1, limit=12),
        FRAMES, "deepseek-flash", "real")


def r46(doc):
    run(doc, "R46", build_pairs(real_files(), tfiles(), n_per=1, limit=12),
        FRAMES, "deepseek-flash", "real")


def r47(doc):
    run(doc, "R47", build_pairs(r44_files(), tfiles(), n_per=2, limit=8),
        {"L": FRAMES["L"]}, "qwen-flash", "r44", pace=1.5)


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R43", "R44", "R45", "R46", "R47"]
    doc = load()
    for r in rounds:
        fn = {"R43": r43, "R44": r44, "R45": r45, "R46": r46, "R47": r47}.get(r)
        if fn:
            fn(doc)


def check_gates(doc, rnd: str) -> list[str]:
    """分侧门限：只有两侧方向相反且差距大才判"位置主导"；两侧同向属一致信号。"""
    warns = []
    recs = {k: v for k, v in doc["data"].get(rnd, {}).items()
            if isinstance(v, dict) and v.get("pick") in ("A", "B")}
    for f in sorted({k.split("|")[1] for k in recs if k.count("|") >= 2}):
        aw = an = bw = bn = 0
        for k, v in recs.items():
            if f"|{f}|" not in k:
                continue
            la = v.get("left_is_A", True)
            won = (v["pick"] == "A") if la else (v["pick"] == "B")
            if la:
                an += 1; aw += won
            else:
                bn += 1; bw += won
        if not an or not bn:
            warns.append(f"{rnd}/{f}: 单侧数据（A {an}, B {bn}），不可判")
            continue
        ra, rb = aw / an, bw / bn
        n = an + bn
        rate = (ra + rb) / 2
        disagree = (ra - 0.5) * (rb - 0.5) < 0 and abs(ra - rb) >= 0.5
        if disagree:
            warns.append(f"{rnd}/{f}: 位置主导（A {ra:.0%} vs B {rb:.0%}）→ 不可判")
        if n < 24 and rate in (0.0, 1.0):
            warns.append(f"{rnd}/{f}: 极端一致 {rate:.0%}（n={n}）→ 先查输入是否完整")
    return warns
