p=r"D:\My World\Study\项目\文风\results\samples_r10\_draft_jc3.md"
t=open(p,encoding="utf-8").read()
subs=[
("协议那行东西回的是[是]，一个字，恒亮，他试着往回想，问不动，也关不掉。",
 "那行东西回的是[是]，一个字，恒亮，他试着往回顶，顶不动，也关不掉。"),
]
for a,b in subs:
    assert a in t, a[:10]
    t=t.replace(a,b,1)
open(p,"w",encoding="utf-8").write(t)
print("ok")
