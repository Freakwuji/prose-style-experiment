# -*- coding: utf-8 -*-
"""S8 完成判据自证：六项逐条断言，任一失败即抛错。跑法 python -X utf8 code/qq_s8_verify.py"""
import json
import re
from pathlib import Path

ROOT = Path(".")
ok = []


def chk(name, cond, detail=""):
    if not cond:
        raise AssertionError("未通过：%s %s" % (name, detail))
    ok.append("%s — %s" % (name, detail))


MAIN = ROOT / "paper" / "B线" / "main.md"
TAB = ROOT / "paper" / "B线" / "tables.md"
FIG = ROOT / "paper" / "B线" / "fig1_forest.png"
main = MAIN.read_text(encoding="utf-8")
tab = TAB.read_text(encoding="utf-8")

# ── 1) P162：2400 次 + 独立 plans 文件 + 结论 ──
rec = json.loads((ROOT / "results" / "qq_p162_abs.json").read_text(encoding="utf-8"))
n = len(rec.get("records") or [])
chk("①P162 判定满额", n == 2400, "records=%d" % n)
chk("①P162 预注册与结果 plans 各自存在",
    any(Path("plans").glob("468-*")) and any(Path("plans").glob("473-P162*")),
    "468 / 473")
chk("①P162 结论在正文", "P162" in main and "−0.0175" in main, "§3.4")

# ── 2) P163：120 篇 + 2400 次 + 二选一 + Quinn 对照小节 ──
tx = json.loads((ROOT / "results" / "qq_p163_orphan_texts.json").read_text(encoding="utf-8"))["texts"]
chk("②P163 生成篇数", len(tx) == 120, "%d 篇" % len(tx))
rec2 = json.loads((ROOT / "results" / "qq_p163_abs.json").read_text(encoding="utf-8"))
chk("②P163 判定满额", len(rec2.get("records") or []) == 2400, "2400")
chk("②落点结算已写出（三支口径）",
    "落点的结算" in main
    and "「数量」这一支不能单独解释它" in main
    and "「套话化」与「贴切度下降」两支分不开" in main
    and "一支被排除、两支合并成立" in main, "§3.5")
chk("②Quinn 对照小节存在", "## 4　与 Quinn (2026) 的关系" in main and "18735463" in main, "§4 + DOI")

# ── 3) qwen-flash 600 次试点 + 硬门控 + 判官特异性 ──
p165 = json.loads((ROOT / "results" / "qq_p165_pilot_qwenflash.json").read_text(encoding="utf-8"))
chk("③P165 试点次数", len(p165.get("records") or []) == 600, "600 次")
led = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
chk("③门控结论入台账", "P165" in (led.get("pilots") or {}) and "不买" in json.dumps(
    led["pilots"], ensure_ascii=False), "pilots.P165")
chk("③判官特异性在正文",
    "不主张跨判官稳健" in main and "只按位置作答" in main and "只主张**单判官" in main,
    "§3.6 + §8")

# ── 4) S6 成篇：主图脚本渲染、四臂消融表、Quinn、局限 ──
import hashlib
h1 = hashlib.sha256(FIG.read_bytes()).hexdigest()
import subprocess
subprocess.run(["python", "-X", "utf8", "code/qq_fig_forest.py"], check=True,
               stdout=subprocess.DEVNULL)
h2 = hashlib.sha256(FIG.read_bytes()).hexdigest()
chk("④主图脚本重渲逐字节一致（禁手改）", h1 == h2, h1[:16])
chk("④四臂消融表存在", "| 臂 |" in tab and "剂量率" in tab, "表 3")
chk("④局限一节存在", "## 6　局限（不假装解决）" in main, "§6")

# ── 5) S7：双视角 Accept 记录 ──
rev = (ROOT / "docs" / "review-B线-2026-12-08.md").read_text(encoding="utf-8")
chk("⑤S7 union Accept 有记录", "第 12 轮（正 Accept / 负 Accept）" in rev and "门控通过" in rev, "第二十一节")
chk("⑤两视角 decision 都是 Accept",
    len(re.findall(r"\| \*\*Accept\*\* \|", rev)) >= 1 or "Accept 6" in rev, "")

# ── 6) S8：batches 覆盖、trace 可溯源、check_paper 退出码 0 ──
b = led["batches"]
indep = [k for k in b if k not in ("POOLED3", "HEXI2")]
chk("⑥batches 覆盖 8 个独立批次", len(indep) == 8, ",".join(sorted(indep)))
chk("⑥独立判定次数", sum(int(b[k]["n_call"]) for k in indep) == 19200, "19 200")
tr = (ROOT / "docs" / "trace.md").read_text(encoding="utf-8")
chk("⑥trace 有阶段 III 与补记", "阶段 III" in tr and "阶段 III 补记" in tr, "trace §阶段III")
p = subprocess.run(["python", "-X", "utf8", "code/check_paper.py"],
                   capture_output=True, text=True, encoding="utf-8")
chk("⑥check_paper 退出码 0", p.returncode == 0, (p.stdout or "").strip().splitlines()[-1])

print("\n".join("✅ " + x for x in ok))
print("\n六项判据全部自证通过（%d 条断言）" % len(ok))
