import fs from 'node:fs';
import path from 'node:path';

const BOOK = 'D:/My World/Fictions/无机神皇/novels/无机神皇';
const SAMPLE = 'D:/My World/Study/项目/文风/tools/data/llm-sample.txt';

const strip = (t) => t.replace(/^#.*$/gm, '').replace(/\r/g, '');
const chars = (t) => t.replace(/\s/g, '').length;

function blocks(t) {
  return strip(t).split(/\n+/).map(s => s.trim()).filter(Boolean);
}
function sentences(t) {
  return strip(t)
    .split(/\n+/)
    .flatMap(p => p.split(/(?<=[。！？…])/))
    .map(s => s.trim())
    .filter(s => s.replace(/[“”「」\[\]（）()、，。！？…—\s]/g, '').length > 0);
}
const cnt = (t, re) => (t.match(re) || []).length;

function metrics(name, text) {
  const t = strip(text);
  const C = chars(t), S = sentences(t), B = blocks(t);
  const lens = S.map(s => chars(s));
  const mean = lens.reduce((a, b) => a + b, 0) / lens.length;
  const bucket = (lo, hi) => lens.filter(x => x >= lo && x <= hi).length;
  const pct = (n, d) => (100 * n / d).toFixed(1);
  const shortBlocks = B.filter(b => chars(b) <= 12).length;
  return {
    name,
    chars: C,
    sentences: S.length,
    meanSentLen: +mean.toFixed(1),
    medianSentLen: lens.slice().sort((a, b) => a - b)[Math.floor(lens.length / 2)],
    le6: pct(bucket(1, 6), S.length),
    b7_12: pct(bucket(7, 12), S.length),
    b13_20: pct(bucket(13, 20), S.length),
    b21_35: pct(bucket(21, 35), S.length),
    b36_60: pct(bucket(36, 60), S.length),
    gt60: pct(bucket(61, 9999), S.length),
    blocks: B.length,
    meanBlockLen: +(C / B.length).toFixed(1),
    shortBlockPct: pct(shortBlocks, B.length),
    dash: +(1000 * cnt(t, /——/g) / C).toFixed(2),
    quotePairs: +(1000 * cnt(t, /“/g) / C).toFixed(2),
    notIs: cnt(t, /不是[^。！？\n]{1,25}(——|，|；|、)是/g),
    notIsPerK: +(1000 * cnt(t, /不是[^。！？\n]{1,25}(——|，|；|、)是/g) / C).toFixed(2),
    like: +(1000 * cnt(t, /像|仿佛|宛如|如同|好似/g) / C).toFixed(2),
    comma: +(1000 * cnt(t, /，/g) / C).toFixed(2),
    dunhao: +(1000 * cnt(t, /、/g) / C).toFixed(2),
    semi: +(1000 * cnt(t, /；/g) / C).toFixed(2),
    hePerK: +(1000 * cnt(t, /他/g) / C).toFixed(2),
  };
}

const bookText = fs.readdirSync(BOOK)
  .filter(f => f.endsWith('.md'))
  .sort()
  .map(f => fs.readFileSync(path.join(BOOK, f), 'utf8'))
  .join('\n\n');

const rows = [metrics('LLM样例', fs.readFileSync(SAMPLE, 'utf8')), metrics('本书正文8章', bookText)];
console.table(rows);

// 逐章，看正文内部是否也存在"短句化"的章节
const per = fs.readdirSync(BOOK).filter(f => f.endsWith('.md')).sort()
  .map(f => metrics(f.slice(0, 4), fs.readFileSync(path.join(BOOK, f), 'utf8')));
console.table(per.map(r => ({ ch: r.name, mean: r.meanSentLen, le12: (+r.le6 + +r.b7_12).toFixed(1), gt35: (+r.b36_60 + +r.gt60).toFixed(1), dash: r.dash, notIs: r.notIsPerK })));
