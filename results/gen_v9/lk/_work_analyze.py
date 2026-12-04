import re, sys, difflib

def load(p):
    return open(p, encoding='utf-8').read()

def stats(t):
    han = len(re.findall(r'[\u4e00-\u9fff]', t))
    sents_bang = len(re.findall(r'[。！？]', t))
    sents_ell = len(re.findall(r'[…]+', t))
    d = dict(
        han=han,
        period=t.count('。'),
        comma=t.count('，'),
        e=t.count('！'),
        q=t.count('？'),
        ell=t.count('…'),
        dash=t.count('—'),
        quote_open=t.count('“'),
        quote_close=t.count('”'),
        sents_zh=sents_bang,
        ell_runs=sents_ell,
    )
    return d

if __name__ == '__main__':
    a = load(sys.argv[1])
    print('A', stats(a))
    if len(sys.argv) > 2:
        b = load(sys.argv[2])
        print('B', stats(b))
        ha = ''.join(re.findall(r'[\u4e00-\u9fff]', a))
        hb = ''.join(re.findall(r'[\u4e00-\u9fff]', b))
        print('han identical:', ha == hb, len(ha), len(hb))
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
            if tag != 'equal':
                print(tag, repr(a[max(0, i1-14):i2+10]), '->', repr(b[max(0, j1-14):j2+10]))
