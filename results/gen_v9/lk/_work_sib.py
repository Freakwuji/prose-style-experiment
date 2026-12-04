# -*- coding: utf-8 -*-
import re, os, sys
sys.path.insert(0, r'D:\My World\Study\项目\文风\code')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import apply_plan as A

R = r'D:\My World\Study\项目\文风\results\gen_v9'
PUNC = set('，。？！；：、\u201c\u201d\u300c\u300d\u2026\u2014')


def st(t):
    han = len(re.findall(r'[\u4e00-\u9fff]', t))
    sents = sum(len(A.split_keep(p)) for p in t.split('\n') if p.strip())
    emph = sum(t.count(c) for c in '！？\u2026\u2014')
    tot = sum(1 for c in t if c in PUNC)
    return dict(han=han, sents=sents, comma=t.count('，'), emph=emph,
                e=t.count('！'), q=t.count('？'), ell=t.count('\u2026'),
                dash=t.count('\u2014'), dens=round(tot / han, 4),
                qo=t.count('\u201c'), qc=t.count('\u201d'))


for f in ['sc1', 'sc3', 'sc4', 'sc5', 'sc6']:
    b = open(os.path.join(R, 'a34a', f + '.md'), encoding='utf-8-sig').read()
    n = open(os.path.join(R, 'lk', f + '.md'), encoding='utf-8-sig').read()
    sb, sn = st(b), st(n)
    print('%s base %s' % (f, sb))
    print('%s  lk %s' % (f, sn))
    print('   -> sents %d->%d, comma %d->%d, emph %d->%d (%.2f->%.2f/k)' % (
        sb['sents'], sn['sents'], sb['comma'], sn['comma'], sb['emph'], sn['emph'],
        sb['emph'] / sb['han'] * 1000, sn['emph'] / sn['han'] * 1000))
