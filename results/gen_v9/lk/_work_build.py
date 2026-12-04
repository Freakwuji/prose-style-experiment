# -*- coding: utf-8 -*-
"""Generate lk/sc2.md: punctuation-only edit of a34a/sc2.md.

  ④ 8 emphasis marks: 8 sentence-final '。' replaced by '！'/'？'
  ③ 14 commas deleted (comma only; no comma added, no '。' deleted)
  everything else (CJK chars, quotes, paragraph breaks) untouched.
"""
import sys

sys.path.insert(0, r'D:\My World\Study\项目\文风\code')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import apply_plan as A

SRC = r'D:\My World\Study\项目\文风\results\gen_v9\a34a\sc2.md'
DST = r'D:\My World\Study\项目\文风\results\gen_v9\lk\sc2.md'

# (unique snippet ending in '。', new final mark)  -- snippet must be unique
EMPH = [
    ('开春没问题。', '！'),
    ('前掌后掌十块。', '！'),
    ('老周摆摆手说不抽。', '！'),
    ('别断了一颗歪的。', '！'),
    ('边上没有豁口。', '！'),
    ('听不出来，都一样。', '！'),
    ('膝盖正好顶住立柱。', '！'),
    ('年轻人问多少钱。', '？'),
]

# (unique snippet, 1-based index of the '，' inside it to delete)
COMMA = [
    ('三十，胶底，边上钉一圈钉子！', 2),
    ('从胶桶里抽出刷子，在结了一圈硬壳', 1),
    ('横档上取下来，说：“放着', 1),
    ('她走了以后，年轻人蹲在板凳旁边看', 1),
    ('往后挪了半尺，说：“快不了', 1),
    ('在铁架腿上抹了两下，顺手把锤子挪到横档里头', 1),
    ('还来了个老太太，问钉掌多少钱', 1),
    ('从钉子罐里拨出来，挑了一根最细的钉子', 1),
    ('扶住立柱，说：“别动它，压歪了', 1),
    ('板凳往前挪了挪，用钉锤沿着底边敲一圈', 1),
    ('把锤子递给他，让他自己顺着底子摸', 1),
    ('在铁架横档上转了半圈，用刷子把胶水抹匀', 1),
    ('提示响了一声，他把屏幕转过去让老周看', 1),
    ('袋口系了个死结，放在板凳上让他拎走', 1),
]

t0 = open(SRC, encoding='utf-8-sig').read()
t = t0

for snip, mark in EMPH:
    n = t.count(snip)
    assert n == 1, 'emph snippet %r occurs %d times' % (snip, n)
    assert snip.endswith('。'), snip
    t = t.replace(snip, snip[:-1] + mark)

for snip in COMMA:
    n = t.count(snip)
    assert n == 1, 'comma snippet %r occurs %d times' % (snip, n)
    assert snip.count('，') == 1, (snip, snip.count('，'))
    t = t.replace(snip, snip.replace('，', ''))

# ---------- verify ----------
CJK = lambda s: ''.join(__import__('re').findall(r'[\u4e00-\u9fff]', s))

def info(s):
    paras = [p for p in s.split('\n') if p.strip()]
    sents = [x for p in paras for x in A.split_keep(p)]
    return dict(
        han=len(CJK(s)), sents_split=len(sents), sents_term=len(__import__('re').findall('[。！？]', s)),
        comma=s.count('，'), period=s.count('。'), e=s.count('！'), q=s.count('？'),
        ell=s.count('…'), dash=s.count('—'), qo=s.count('“'), qc=s.count('”'),
        paras=len(paras), max_comma=max(x.count('，') for x in sents),
        punct=sum(1 for c in s if c in set('，。？！；：、\u201c\u201d\u300c\u300d\u2026\u2014')),
        emph=sum(s.count(c) for c in '！？…—'),
    )

a, b = info(t0), info(t)
print('base', a)
print('new ', b)
print('CJK identical:', CJK(t0) == CJK(t))
print('sentences split_keep %d -> %d' % (a['sents_split'], b['sents_split']))
print('sentential punctuation %d -> %d' % (a['sents_term'], b['sents_term']))
print('commas deleted =', a['comma'] - b['comma'])
print('periods', a['period'], '->', b['period'], ' (only 8 became emphasis:',
      a['period'] - b['period'], ')')
print('emphasis chars', a['emph'], '->', b['emph'], '(+%d)' % (b['emph'] - a['emph']))
print('quotes', (a['qo'], a['qc']), '->', (b['qo'], b['qc']))
print('punct density %.4f -> %.4f' % (a['punct'] / a['han'], b['punct'] / b['han']))
print('max comma per sentence', a['max_comma'], '->', b['max_comma'])
print('emphasis per 1000 = %.2f' % (b['emph'] / b['han'] * 1000))

open(DST, 'w', encoding='utf-8', newline='').write(t)
print('written', DST)
