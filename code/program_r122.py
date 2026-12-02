# -*- coding: utf-8 -*-
"""R122：温度扫描 —— 唯一没动过的非提示词旋钮。

同一份内容固定 brief，deepseek-flash，温度 {0.6, 1.0}，各 6 篇，L 问句对比。
若低温更"像刘"（生成文本更收敛、句长更长、少对话），则低温是一个可用杠杆。
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
import program_r109 as R  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
OUT = ROOT / "results" / "samples_r122"
MAN = OUT / "manifest.json"


def gen_temp(prompt: str, temperature: float) -> str:
    payload = {"model": "deepseek-flash", "temperature": temperature, "max_tokens": 6000,
               "reasoning_effort": "none",
               "messages": [{"role": "user", "content": prompt}]}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    for att in range(6):
        try:
            req = urllib.request.Request(P.API, data=body,
                                         headers={"Authorization": f"Bearer {P.KEY}",
                                                  "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
            txt = d["choices"][0]["message"]["content"] or ""
            if len(txt) >= 400:
                return txt
        except Exception as e:  # noqa: BLE001
            print(f"    att{att} {type(e).__name__}")
        time.sleep(20)
    return ""


def gen_all(n_per=6):
    OUT.mkdir(parents=True, exist_ok=True)
    man = json.loads(MAN.read_text(encoding="utf-8")) if MAN.exists() else {}
    for temp, tag in ((0.6, "t06"), (1.0, "t10")):
        for i in range(1, n_per + 1):
            f = OUT / f"{tag}_{i}.md"
            if f.exists() and len(f.read_text(encoding="utf-8")) >= 400:
                continue
            txt = gen_temp(R.BRIEF, temp)
            if txt:
                f.write_text(txt, encoding="utf-8")
                man[f"{tag}_{i}"] = {"model": "deepseek-flash", "temperature": temp,
                                     "chars": len(txt), "date": time.strftime("%Y-%m-%d %H:%M"),
                                     "brief_sha": hashlib.sha256(R.BRIEF.encode()).hexdigest()[:12]}
                MAN.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"  {tag}_{i} {len(txt)} 字")
            else:
                print(f"  {tag}_{i} 失败")


def judge(doc, reps=2):
    a = [p.read_text(encoding="utf-8") for p in sorted(OUT.glob("t06_*.md"))]
    b = [p.read_text(encoding="utf-8") for p in sorted(OUT.glob("t10_*.md"))]
    n = min(len(a), len(b))
    if not n:
        print("  样本不足")
        return
    lw = tot = 0
    for i in range(n):
        for order in ("AB", "BA"):
            x, y = (a[i], b[i]) if order == "AB" else (b[i], a[i])
            for rep in range(reps):
                k = f"temp|{i}|{order}|{rep}"
                v = P.get(doc, "R122", k)
                if v is None:
                    v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{x}\n\n【B】\n{y}"))
                    P.put(doc, "R122", k, {"pick": v})
                    P.time.sleep(0.8)
                pick = v["pick"] if isinstance(v, dict) else v
                if pick in ("A", "B"):
                    tot += 1
                    lw += (pick == "A") if order == "AB" else (pick == "B")
    print(f"  T=0.6 vs T=1.0: {lw}/{tot} = {lw/max(tot,1):.1%}（左臂=T0.6）")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    if cmd == "gen":
        gen_all()
    else:
        judge(P.load())
