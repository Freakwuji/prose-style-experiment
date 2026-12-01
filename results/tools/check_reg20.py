# -*- coding: utf-8 -*-
"""Checker for reg20 prompts: 定语双的 / 分句交界重复字 / 数字 / 分句密度"""
import re, sys, io, json
from pathlib import Path

OPENERS = set('他它这那其但而于是所以不过')

def load(p):
    return Path(p).read_text(encoding='utf-8')

def analyze(text):
    t = re.sub(r'\s+', '', text)
    t = t.replace('“','').replace('”','').replace('「','').replace('」','')
    total_chars = len(t)
    cn = len(re.findall(r'[\u4e00-\u9fff]', t))

    # 定语: 的 + 3~8 chars(no 的/标点) + 的
    dingyu = list(re.finditer(r'的([^的，。；：！？、\s]{3,8})的', t))
    dy_ctx = [m.group(0) for m in dingyu]

    # 句子 / 分句
    sents = [s for s in re.split(r'[。！？]', t) if s.strip()]
    clauses_all = []
    sent_clause_counts = []
    for s in sents:
        cs = [c for c in re.split(r'[，；：]', s) if c.strip()]
        sent_clause_counts.append(len(cs))
        clauses_all.extend(cs)

    boundaries = []
    for i in range(len(clauses_all) - 1):
        a, b = clauses_all[i], clauses_all[i+1]
        # skip cross-sentence boundaries? they are real boundaries too in prompt (分句交界), but
        # prompt says 分句 and 分句; keep both but mark
        boundaries.append((a, b))

    viol = []
    for a, b in boundaries:
        last = a[-1]
        head2 = b[:2]
        if last in head2:
            viol.append((a[-14:], b[:14]))

    opener_cnt = sum(1 for a, b in boundaries if b[0] in OPENERS)

    # numbers
    digits = re.findall(r'[0-9０-９]+', t)
    cn_nums = re.findall(r'[零一二三四五六七八九十百千万亿两]', t)
    cn_num_ctx = []
    for m in re.finditer(r'[零一二三四五六七八九十百千万亿两]', t):
        cn_num_ctx.append(t[max(0, m.start()-6):m.start()+8])

    # 不是
    bushi = [m.start() for m in re.finditer(r'不是', t)]

    avg_clause = sum(sent_clause_counts)/len(sent_clause_counts) if sent_clause_counts else 0

    return dict(chars=total_chars, cn=cn, sents=len(sents), clauses=len(clauses_all),
                avg_clause=round(avg_clause,2), dingyu=len(dingyu), dy=dy_ctx,
                viol=viol, opener_ratio=round(opener_cnt/max(1,len(boundaries)),2),
                digits=digits, cn_nums=len(cn_nums), bushi=len(bushi),
                no_open=[c for a, c in boundaries if c[0] not in OPENERS],
                sc=sent_clause_counts, cn_num_ctx=cn_num_ctx)

for p in sys.argv[1:]:
    r = analyze(load(p))
    print('='*70)
    print(p, 'chars=%d hanzi=%d sents=%d clauses=%d avg=%.2f' % (r['chars'], r['cn'], r['sents'], r['clauses'], r['avg_clause']))
    print('dingyu(双的)=%d  opener_ratio=%.2f  digits=%s cn_num_chars=%d  bushi=%d' % (r['dingyu'], r['opener_ratio'], r['digits'], r['cn_nums'], r['bushi']))
    print('dy list:')
    for c in r['dy']:
        print('   ', c)
    print('violations (%d):' % len(r['viol']))
    for a, b in r['viol']:
        print('   ...', a, '||', b)
    print('clauses w/o opener (%d):' % len(r['no_open']))
    for c in r['no_open']:
        print('   -', c[:16])
    print('sent clause counts:', r['sc'])
    print('cn numeral ctx:', ' | '.join(r['cn_num_ctx']))
