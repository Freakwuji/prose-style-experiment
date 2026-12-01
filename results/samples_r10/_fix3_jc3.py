p=r"D:\My World\Study\项目\文风\results\samples_r10\_draft_jc3.md"
t=open(p,encoding="utf-8").read()
subs=[
("撬棍脱手，砸在自己脚背上。","撬棍脱手，砸在脚背上。"),
("白杠站在三步外，账板还捧在胸口，今天的数已经停了。",
 "白杠站在三步外，账板还捧在胸口，上头今天要收的数已经停在那儿了。"),
("沈机肘尖往后一送，那人的脸撞上台角，闷了一声就软下去。",
 "沈机肘尖往后一送，那人的脸撞上台角，闷了一声就软下去，手还搭在台沿上。"),
]
for a,b in subs:
    assert a in t, a[:10]
    t=t.replace(a,b,1)
open(p,"w",encoding="utf-8").write(t)
print("ok")
