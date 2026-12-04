import re, sys

PUNC = set('，。？！；：、“”「」…—')

def stats(path):
    t = open(path, encoding='utf-8').read()
    han = len(re.findall(r'[\u4e00-\u9fff]', t))
    total = sum(1 for c in t if c in PUNC)
    # emphasis tokens: runs of ！/？ single, …… run, —— run
    emph_tokens = len(re.findall(r'[！？]|…+|—+', t))
    emph_chars = t.count('！') + t.count('？') + t.count('…') + t.count('—')
    nonemph = total - emph_chars
    sents = len(re.findall(r'[。！？]', t))
    paras = len([p for p in re.split(r'\n\s*\n', t.strip()) if p.strip()])
    return dict(han=han, total=total, density=round(total/han, 4),
                comma=t.count('，'), colon=t.count('：'), period=t.count('。'),
                q=t.count('？'), e=t.count('！'), quote=t.count('“')+t.count('”'),
                emph_tokens=emph_tokens, emph_chars=emph_chars,
                per_k_tokens=round(emph_tokens/han*1000, 2),
                per_k_chars=round(emph_chars/han*1000, 2),
                nonemph=nonemph, sents=sents, paras=paras)

res = {}
for p in sys.argv[1:]:
    s = stats(p)
    res[p] = s
    print(p, s)

if len(sys.argv) == 3:
    a, b = stats(sys.argv[1]), stats(sys.argv[2])
    print('non-emph reduction: %.2f%%' % ((a['nonemph']-b['nonemph'])/a['nonemph']*100))
    print('sentence change: %.2f%%' % ((b['sents']-a['sents'])/a['sents']*100))
    print('para change: %.2f%%' % ((b['paras']-a['paras'])/a['paras']*100))
