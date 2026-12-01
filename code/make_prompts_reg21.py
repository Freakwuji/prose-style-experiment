import json
from collections import Counter
from pathlib import Path
ROOT=Path(r"D:\My World\Study\项目\文风"); OUT=ROOT/"results"/"prompts_reg21"
SCENES={"b":"一个工程奇观，或一场灾难的物理过程。",
        "c":"一个人站在极大尺度上的独白，作为一部长篇小说的结尾。"}
POS_A=("分句和分句交界的地方，下一个分句用代词或连词起头——他、它、这、那、其，"
       "或者但、而、于是、所以、不过。十个分句里有七八个这样起头。")
POS_B=("分句和分句交界的地方，下一个分句用代词或连词起头——他、它、这、那、其，"
       "或者但、而、于是、所以、不过。十个分句里有七八个这样起头。"
       "但「而」全段最多用两处；要起头就连词分散着用，但、于是、所以、不过各来一两次。")
POS_C=("分句和分句交界的地方，下一个分句用代词或连词起头，十个分句里有七八个这样起头。"
       "起头主要用「他」「这」「那」「但」这四个；「它」「其」合计最多三处；"
       "「而」全段最多两处，连词分散着用。")
BAN=("上一个分句末尾落在的那个名词，不要拿它当下一个分句的开头。"
     "上一个分句末尾的那个字或词，不许出现在下一个分句的开头两个字里；"
     "先垫一个「而」「但」「于是」再把它接上去，也算犯，一样不许。")
COMMON=("【定语】全段八到十处，是一个名词前面连着出现两个「的」，两个「的」之间"
        "夹三到八个字，中间不断开、不加标点。比方说「他从舱里带出来的那本旧册子」。\n\n"
        "整段平均每一句里放三到四个分句。\n\n"
        "【句式】不要写「不是……，是……」这种先否定再纠正的句式。")
NUM="数字只在其中一处地方出现，那里给两三个确切的读数或尺寸，其余部分完全不给量值。"
ARMS={"GA":POS_A,"GB":POS_B,"GC":POS_C}
HEAD=("写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n"
      "【本段对量化的安排】\n{num}\n\n【分句交界处怎么开头】\n{pos}\n{ban}\n\n{common}\n\n"
      "以上说的是数字、定语和分句怎么放，照这个感觉写就行。\n\n"
      "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。")
OUT.mkdir(exist_ok=True); meta={}
for arm,pos in ARMS.items():
    for sc,scene in SCENES.items():
        for rep in (1,2):
            stem=f"{arm.lower()}_{sc}{rep}"
            (OUT/f"{stem}.txt").write_text(HEAD.format(scene=scene,num=NUM,pos=pos,ban=BAN,common=COMMON),encoding="utf-8")
            meta[stem]={"arm":arm,"scene":sc,"rep":rep}
(OUT/"_meta.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
print(f"生成 {len(meta)} 条 -> {OUT}")
print(f"  构成 {dict(Counter(m['arm'] for m in meta.values()))}（每臂 4 份，两场景各半）")
