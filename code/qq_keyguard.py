"""活动 key 纪律守卫（`plans/249`）。

用途：在任何脚本/批次开跑前，确认「只用活动 key」这条纪律没有被环境变量或
别人的脚本悄悄破坏，并扫出代码里可能读取官方 key 的位置。

用法：
    python code/qq_keyguard.py            # 检查，违规即退出码 1
    python code/qq_keyguard.py --verbose  # 附详细扫描结果

检查项：
  1. 凭据文件存在 `WHU_ACTIVITY_API_KEY`（唯一的允许来源）；
  2. `DSH_JUDGE_ROUTE` 为 `activity`（或未设，由代码默认取 activity）；
  3. `DSH_QQ_BASE` 指向 `maas.whu.edu.cn`（不得指向 api.deepseek.com）；
  4. `DSH_OFFICIAL_PEAK` 覆盖全天（峰时判定恒真 ⇒ 官方 key 恒被拦）；
  5. `DSH_ALLOW_OFFICIAL_AT_PEAK` 未设为 `1`（否则上面的拦截会被绕过）；
  6. **代码里不得从环境变量读 key**：扫描 `code/*.py` 中
     `os.environ` / `getenv` 取 `*_API_KEY` 的写法；
  7. 扫描硬编码的官方端点与其他供应商端点。

注意：本脚本**不打印任何 key 值**，只报告名称与判定。
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "code"
CRED = Path(os.path.expanduser("~")) / ".dsh" / ".credentials.yaml"

ACTIVITY_KEY = "WHU_ACTIVITY_API_KEY"
REQUIRED_BASE = "maas.whu.edu.cn"
FORBIDDEN_KEYS = ("DEEPSEEK_API_KEY", "WHU_API_KEY", "SCNETAPI_API_KEY",
                  "DSH_VISION_BAILIAN_API_KEY")
OFFICIAL_HOSTS = ("api.deepseek.com", "dashscope.aliyuncs.com", "api.scnet.cn",
                  "di.whu.edu.cn")
# 这些文件是「多路由登记表」，本来就会列出所有供应商，扫描时跳过（只读、历史文件）
ALLOWLIST_FILES = {"program_r53.py", "probe_routes.py", "program_r145.py",
                   "program_r147.py", "gen_r102.py", "qq_keyguard.py"}

ENV_KEY_READ = re.compile(r"""(?:os\.environ(?:\.get)?\s*[\[(]|getenv\s*\(\s*)['"]([A-Z0-9_]*KEY[A-Z0-9_]*)['"]""")


def cred_names() -> set[str]:
    if not CRED.exists():
        return set()
    names = set()
    for line in CRED.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:", line)
        if m:
            names.add(m.group(1))
    return names


def main(argv: list[str]) -> int:
    verbose = "--verbose" in argv
    problems: list[str] = []
    notes: list[str] = []

    # 1. 凭据
    names = cred_names()
    if ACTIVITY_KEY in names:
        notes.append("凭据文件含 %s ✅" % ACTIVITY_KEY)
    else:
        problems.append("凭据文件缺少 %s（拒绝开跑）" % ACTIVITY_KEY)
    leaked = [k for k in FORBIDDEN_KEYS if k in names]
    if leaked:
        notes.append("凭据文件另有 %s（允许存在，但本线脚本一律不得读取）" % ", ".join(leaked))

    # 2-5. 环境变量
    route = (os.environ.get("DSH_JUDGE_ROUTE") or "activity").strip().lower()
    notes.append("DSH_JUDGE_ROUTE=%s" % route)
    if route != "activity":
        problems.append("DSH_JUDGE_ROUTE=%r，应为 activity" % route)

    base = (os.environ.get("DSH_QQ_BASE") or "https://maas.whu.edu.cn/v1").strip()
    notes.append("DSH_QQ_BASE=%s" % base)
    if REQUIRED_BASE not in base:
        problems.append("DSH_QQ_BASE 未指向 %s：%r" % (REQUIRED_BASE, base))

    peak = (os.environ.get("DSH_OFFICIAL_PEAK") or "").strip()
    notes.append("DSH_OFFICIAL_PEAK=%r" % peak)
    spans_full_day = bool(peak) and (
        peak.replace(" ", "") in {"0-24", "0-23", "0:00-24:00"} or peak.startswith("0-24")
    )
    # ⚠ 2026-12-06 修正（旧版这里只记警告，是**错的**）：
    # `program_r53.chat()` 第 178-180 行 -- 活动路由**抛任何异常**时，只要
    # `_official_ok()` 为真（有官方 key 且非峰时），就 `_set_route(_OFFICIAL)` 并重试一次。
    # 也就是说 **route=activity 并不能阻止官方分支**，它会在"活动 key 链接不良"的那一刻被触发，
    # 而这正是本线最可能遇到的场景（429/超时/网关抖动）。
    # ⇒ 唯一可靠的拦截是让 `_official_ok()` 恒假：`DSH_OFFICIAL_PEAK` 覆盖全天。
    if not spans_full_day:
        problems.append(
            "DSH_OFFICIAL_PEAK 未覆盖全天：活动路由一旦抛异常，program_r53.chat() 会自动切到"
            "凭据文件里的官方 key 重试（L178-180）。请先设 $env:DSH_OFFICIAL_PEAK=\"0-24\"。")

    allow = os.environ.get("DSH_ALLOW_OFFICIAL_AT_PEAK")
    if allow == "1":
        problems.append("DSH_ALLOW_OFFICIAL_AT_PEAK=1 —— 会绕过官方 key 拦截，必须清除")

    # 6-7. 代码扫描
    env_key_hits, host_hits = [], []
    for p in sorted(CODE.glob("*.py")):
        if p.name in ALLOWLIST_FILES:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for m in ENV_KEY_READ.finditer(line):
                env_key_hits.append("%s:%d 从环境变量读 %s" % (p.name, i, m.group(1)))
            for h in OFFICIAL_HOSTS:
                if h in line and "def " not in line and not line.lstrip().startswith("#"):
                    host_hits.append("%s:%d 出现非活动端点 %s" % (p.name, i, h))

    if env_key_hits:
        problems.append("检测到从环境变量读取 key（违反纪律 1）：\n      " + "\n      ".join(env_key_hits[:10]))
    if host_hits:
        notes.append("有 %d 处非活动端点字符串（多为注释/历史代码，人工确认）：" % len(host_hits))

    print("活动 key 纪律守卫\n" + "=" * 46)
    for n in notes:
        print("  · " + n)
    if verbose and host_hits:
        print("\n  非活动端点出现位置：")
        for h in host_hits[:20]:
            print("    - " + h)

    print()
    if problems:
        print("❌ 违规 %d 项，**禁止开跑**：" % len(problems))
        for p in problems:
            print("  - " + p)
        return 1
    print("✅ 通过：只用活动 key，官方 key 恒被拦截。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
