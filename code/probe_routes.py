# -*- coding: utf-8 -*-
"""探针：用 DSH 自带凭据（~/.dsh/.credentials.yaml）测试官方/武大端点是否可用。

只读凭据文件，不打印 key。依次探测候选路线：
  A. 官方 DeepSeek  OpenAI 兼容  https://api.deepseek.com/v1
  B. 武大平台                    https://di.whu.edu.cn/api/v3
  C. SCNet                       https://api.scnet.cn/api/llm/v1
  D. 阿里百炼                     https://dashscope.aliyuncs.com/compatible-mode/v1
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

CRED = Path.home() / ".dsh" / ".credentials.yaml"


def keys() -> dict[str, str]:
    out = {}
    for line in CRED.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, _, v = s.partition(":")
        k, v = k.strip(), v.strip()
        if k.isupper() and v and not v.startswith("#"):
            out[k] = v
    return out


ROUTES = [
    ("A 官方DeepSeek", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", ["deepseek-flash", "deepseek-chat"]),
    ("B 武大平台", "https://di.whu.edu.cn/api/v3", "WHU_API_KEY",
     ["deepseek-v4-flash", "deepseek-v4.1-flash-1017"]),
    ("C SCNet", "https://api.scnet.cn/api/llm/v1", "SCNETAPI_API_KEY", ["DeepSeek-V4.1-Flash"]),
    ("D 百炼", "https://dashscope.aliyuncs.com/compatible-mode/v1", "DSH_VISION_BAILIAN_API_KEY",
     ["qwen3.8-flash"]),
]


def models(base: str, key: str) -> list[str] | None:
    req = urllib.request.Request(base.rstrip("/") + "/models",
                                 headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            d = json.loads(r.read().decode())
        return [m.get("id") for m in d.get("data", [])]
    except urllib.error.HTTPError as e:
        print(f"    /models HTTP {e.code}: {e.read().decode()[:120]}")
    except Exception as e:  # noqa: BLE001
        print(f"    /models ERR {type(e).__name__}: {e}")
    return None


def chat(base: str, key: str, model: str) -> str | None:
    payload = {"model": model, "temperature": 0, "max_tokens": 16,
               "messages": [{"role": "user", "content": "只回答：OK"}]}
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions",
                                 data=json.dumps(payload).encode(),
                                 headers={"Authorization": f"Bearer {key}",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            d = json.loads(r.read().decode())
        return (d["choices"][0]["message"]["content"] or "").strip()[:40]
    except urllib.error.HTTPError as e:
        print(f"    chat[{model}] HTTP {e.code}: {e.read().decode()[:200]}")
    except Exception as e:  # noqa: BLE001
        print(f"    chat[{model}] ERR {type(e).__name__}: {e}")
    return None


def main():
    k = keys()
    print("凭据可用项：", ", ".join(sorted(k)))
    for name, base, ek, cands in ROUTES:
        print(f"\n{name}  {base}  ({ek})")
        key = k.get(ek)
        if not key:
            print("  缺 key，跳过")
            continue
        ms = models(base, key)
        if ms is not None:
            print(f"  模型 {len(ms)} 个：{ms[:8]}")
        for m in cands:
            r = chat(base, key, m)
            if r is not None:
                print(f"  ✓ {m} 回包={r!r}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
