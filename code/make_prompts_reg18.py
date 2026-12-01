import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(r"D:\My World\Study\项目\文风")
OUT = ROOT / "results" / "prompts_reg18"
POS = ("分句和分句交界的地方，下一个分句用代词或连词起头——他、它、这、那、其，"
       "或者但、而、于是、所以、不过。十个分句里有七八个这样起头。")
BAN = "上一个分句末尾落在的那个名词，不要拿它当下一个分句的开头。"
BYPASS = ("上一个分句末尾的那个字或词，不许出现在下一个分句的开头两个字里。"
          "先垫一个「而」「但」「于是」再把它接上去，也算犯，一样不许。")
COMMON = ("【句式】不要写「不是……，是……」这种先否定再纠正的句式，一次都不要。")
NUM = "数字只在其中一处地方出现，那里给两三个确切的读数或尺寸，其余部分完全不给量值。"
# 按语域分开调：b 场景（工程/灾难）嵌定语偏少，c 场景（独白）偏多
ARMS = {
    "DB": {"scene": "一个工程奇观，或一场灾难的物理过程。",
           "clause": "整段平均每一句里放三到四个分句。",
           "attr": ("【定语】全段至少有十二处，是把两层以上的修饰嵌着挂在一个名词前面"
                    "（像「他很多年前见过的那种旧式的名字」）；嵌到三层、四层也可以，"
                    "不要嫌长，主语一直往后推没关系。")},
    "DC": {"scene": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
           "clause": "整段平均每一句里放三到四个分句，但不要超过五个。",
           "attr": ("【定语】两层以上嵌着挂在一个名词前面的写法，全段最多六处。"
                    "剩下的话直接说，把话说短，不要处处都挂定语。")},
}
HEAD = ("写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n"
        "【本段对量化的安排】\n{num}\n\n{common}\n\n"
        "【分句交界处怎么开头】\n{pos}\n{ban}\n{bypass}\n\n{attr}\n{clause}\n\n"
        "以上说的是数字、定语和分句怎么放，照这个感觉写就行。\n\n"
        "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。")
OUT.mkdir(exist_ok=True)
meta = {}
for arm, cfg in ARMS.items():
    sc = arm[1].lower()
    for rep in range(1, 7):
        stem = f"{arm.lower()}_{sc}{rep}"
        (OUT / f"{stem}.txt").write_text(
            HEAD.format(scene=cfg["scene"], num=NUM, common=COMMON, pos=POS,
                        ban=BAN, bypass=BYPASS, attr=cfg["attr"], clause=cfg["clause"]),
            encoding="utf-8")
        meta[stem] = {"arm": arm, "scene": sc, "rep": rep}
(OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"生成 {len(meta)} 条 -> {OUT}")
print(f"  构成 {dict(Counter(m['arm'] for m in meta.values()))}（DB=b场景6份, DC=c场景6份）")
