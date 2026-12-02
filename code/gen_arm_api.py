# -*- coding: utf-8 -*-
"""R4-b：用 API 直接生成臂样本，并**强制带版本戳**（§V3.1(4)：缺模型 id / 温度 / seed 的结果不可跨会话比较）。

旧臂（r7 / r25）都没有版本戳，这是项目长期缺陷；本轮生成的两臂一律写 `stamp.json`。

用法：
    python code/gen_arm_api.py --prompt results/prompts_r27/old_s1n4.txt \
        --tag old_r27 --model qwen-flash --n 4 --key-file <key> [--temperature 0.85]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://maas.whu.edu.cn/v1/chat/completions"


def read_key(p: Path) -> str:
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s
    raise SystemExit(f"!! {p} 里没有可用的 key 行")


def gen(key: str, model: str, prompt: str, temperature: float,
        seed: int | None, pace: float = 2.0, retries: int = 6) -> str:
    body = {"model": model, "temperature": temperature,
            "reasoning_effort": "none", "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}]}
    if seed is not None:
        body["seed"] = seed
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = ""
    for k in range(retries):
        try:
            req = urllib.request.Request(
                API, data=data,
                headers={"Authorization": f"Bearer {key}",
                         "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            c = d["choices"][0]
            txt = (c["message"]["content"] or "").strip()
            if c.get("finish_reason") == "length" and not txt:
                raise RuntimeError("content 空且被截断（该模型可能在写 reasoning）")
            return txt
        except Exception as e:                       # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            wait = pace * (k + 1)
            if isinstance(e, urllib.error.HTTPError):
                try:
                    t = e.read().decode("utf-8", "replace")
                    last += " " + t[:160]
                    if e.code == 429:
                        wait = max(wait, 65.0)
                except Exception:                    # noqa: BLE001
                    pass
            if k == retries - 1:
                break
            print(f"    … 重试 {k+1}（{wait:.0f}s）：{last[:100]}")
            time.sleep(wait)
    raise RuntimeError(last)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--model", default="qwen-flash")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.85)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--key-file", required=True)
    ap.add_argument("--out-dir", default=str(ROOT / "results" / "samples_r27"))
    a = ap.parse_args()

    key = read_key(Path(a.key_file))
    pf = Path(a.prompt)
    prompt = pf.read_text(encoding="utf-8-sig")
    ph = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    print(f"prompt {pf.name}  sha256[:16]={ph}  模型={a.model}  T={a.temperature}  n={a.n}")

    stamps = []
    for i in range(1, a.n + 1):
        f = out / f"s{i}{a.tag}.md"
        if f.exists() and f.stat().st_size > 300:
            print(f"  跳过 {f.name}（已存在）")
            continue
        t0 = time.time()
        txt = gen(key, a.model, prompt, a.temperature, a.seed + i if a.seed else None)
        f.write_text(txt, encoding="utf-8")
        n_cjk = sum(1 for ch in txt if "\u4e00" <= ch <= "\u9fff")
        sec = round(time.time() - t0, 1)
        print(f"  {f.name}: {n_cjk} 汉字 / {sec}s")
        try:
            rel = pf.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            rel = str(pf)
        stamps.append({"file": f.name, "model": a.model, "temperature": a.temperature,
                       "seed": (a.seed + i) if a.seed else None,
                       "prompt": rel, "prompt_sha16": ph,
                       "n_cjk": n_cjk, "seconds": sec,
                       "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        time.sleep(2.0)

    sp = out / "stamp.json"
    old = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else []
    sp.write_text(json.dumps(old + stamps, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n版本戳 → {sp.relative_to(ROOT)}（累计 {len(old) + len(stamps)} 条）")
    print("⚠ 这两个生成器样本与旧臂（r7 / r25）不同源；旧臂无版本戳，故跨臂比较只作工程读数。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
