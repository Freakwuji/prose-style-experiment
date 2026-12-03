// 文字评读页面的「真 DOM」端到端测试（jsdom，无头）。
// 覆盖：脚本执行 → 首屏 → 开始 → 四组点选 → 段评写入 → 结果码解码核对 → 进度持久化与确定性。
// 不覆盖：鼠标划选（jsdom 的 Selection/Range 与真实浏览器差异大，见 plans/77）。
//
// 用法：node code/e2e_h7_jsdom.mjs [仓库路径] [tag]
//   例：node code/e2e_h7_jsdom.mjs . h6
// 依赖：jsdom（不装进仓库），入口由 JSDOM_ENTRY 指定，默认取 %TEMP%\e2e-jsdom\node_modules\jsdom\lib\api.js

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const ROOT = path.resolve(process.argv[2] || '.');
const TAG = process.argv[3] || 'h7';
// 池版：目录 tag 与页面里 D.tag 不同（目录 pool/v01，D.tag=pool_v01）；题数可变
const DTAG = process.argv[4] || TAG;
const N = Number(process.argv[5] || 4);
const LSKEY = `wf_eval2_${DTAG}`;

const entry = process.env.JSDOM_ENTRY ||
  path.join(process.env.TEMP || '/tmp', 'e2e-jsdom', 'node_modules', 'jsdom', 'lib', 'api.js');
const { JSDOM, VirtualConsole } = await import(pathToFileURL(entry).href);

const page = readFileSync(path.join(ROOT, `cloudbase/site/eval/${TAG}/index.html`), 'utf8');
const dbsync = readFileSync(path.join(ROOT, 'cloudbase/site/dbsync.js'), 'utf8');

let fails = 0;
const ok = (cond, msg) => { console.log((cond ? '  ok   ' : '  FAIL ') + msg); if (!cond) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

const html = page.replace('<script src="/dbsync.js"></script>', `<script>${dbsync}</script>`);
const vc = new VirtualConsole();
vc.on('jsdomError', e => { console.log('  jsdomError: ' + e.message); fails++; });

const mkDom = (uid) => new JSDOM(html, {
  runScripts: 'dangerously',
  url: `https://example.test/eval/${TAG}/`,
  virtualConsole: vc,
  beforeParse(win) {
    if (uid) win.localStorage.setItem(LSKEY, JSON.stringify({ uid, idx: 0, ans: [], t0: Date.now() }));
    win.__calls = 0;
    win.fetch = async () => { win.__calls++; return { ok: true, json: async () => ({ ok: true }) }; };
    // 桩掉 CloudBase SDK：只记录 insert，绝不连真库（测试不许有生产副作用）
    win.__inserts = [];
    win.cloudbase = {
      init: () => ({
        rdb: () => ({
          from: (tbl) => ({
            insert: (row) => { win.__inserts.push({ tbl, row }); return Promise.resolve({ error: null }); }
          })
        }),
        auth: { signInAnonymously: () => Promise.resolve({}) }
      })
    };
    win.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {} });
    win.scrollTo = () => {};
  }
});

console.log(`[${TAG}] ① 首屏渲染`);
const dom = mkDom();
const { window } = dom;
const doc = window.document;
await sleep(300);
ok(new RegExp('共\\s*' + N + '\\s*组').test(doc.body.textContent), `首屏写出「共 ${N} 组」`);
ok(!!doc.getElementById('go'), '有「开始」按钮');
// 「人类」是正文里可能自然出现的词，不作臂名泄漏判据；只查装置名
const leak = ['R101', 'R102', 'R103', 'R104', 'R105', 'N4', 'N13', 'N14']
  .filter(x => doc.body.textContent.includes(x));
ok(leak.length === 0, '首屏无臂名泄漏' + (leak.length ? '（发现 ' + leak.join('、') + '）' : ''));

console.log(`[${TAG}] ② ${N} 组逐题点选（甲乙交替）+ 写段评`);
doc.getElementById('go').click();
await sleep(250);
const picks = [];
for (let i = 0; i < N; i++) {
  const btns = [...doc.querySelectorAll('button[data-p]')];
  if (btns.length !== 2) { ok(false, `第 ${i + 1} 组应有甲/乙两个按钮，实际 ${btns.length}`); break; }
  const want = i % 2 === 0 ? '甲' : '乙';
  const ta = doc.querySelector(`textarea.sidenote[data-side="${want}"]`);
  if (ta) {
    ta.value = `第${i + 1}组这句读着别扭`;
    ta.dispatchEvent(new window.Event('input', { bubbles: true }));
  }
  btns.find(x => x.dataset.p === want).click();
  picks.push(want);
  await sleep(400);
}
ok(picks.length === N, `${N} 组都点选完成（${picks.join('/')}）`);

console.log(`[${TAG}] ③ 结果码`);
const code = [...doc.querySelectorAll('textarea,input')]
  .map(e => e.value).find(v => v && v.length > 40 && /^[A-Za-z0-9+/=]+$/.test(v));
ok(!!code, '页面给出了结果码');
if (code) {
  let data = null;
  try { data = JSON.parse(Buffer.from(code, 'base64').toString('utf8')); }
  catch (e) { ok(false, '结果码无法解码：' + e.message); }
  if (data) {
    ok(data.tag === DTAG, `码里的 tag 正确（${data.tag}）`);
    ok(Array.isArray(data.answers) && data.answers.length === N,
      `码里有 ${N} 条判断（实际 ${data.answers?.length}）`);
    ok(JSON.stringify(data.answers?.map(x => x.pick)) === JSON.stringify(picks),
      `解码后的选择与操作一致（${data.answers?.map(x => x.pick).join('/')}）`);
    const n1 = data.answers?.[0]?.notes?.['甲'] || '';
    ok(n1.includes('这句读着别扭'), `段评文字进了结果码（「${n1.slice(0, 12)}…」）`);
    ok(Array.isArray(data.anno), `码里有 anno 数组（${data.anno?.length} 条划线）`);
    ok(typeof data.uid === 'string' && data.uid.length > 0, '码里有 uid');
  }
}

console.log(`[${TAG}] ③b 入库通道（dbsync + CloudBase，SDK 用桩）`);
await sleep(300);
const ins = window.__inserts || [];
ok(ins.length >= N, `写库调用至少 ${N} 次（实际 ${ins.length} 次）`);
ok(ins.every(x => x.tbl === 'eval_answers'),
  `写入的表是 eval_answers（实际 ${[...new Set(ins.map(x => x.tbl))].join(',') || '无'}）`);
ok(ins.length > 0 && ins[0].row && typeof ins[0].row.item === 'string',
  `行里有 item 字段（${ins[0]?.row?.item}）`);
ok(ins.length > 0 && !!ins[0].row.note_a, `行里带段评 note_a（「${String(ins[0]?.row?.note_a).slice(0, 10)}…」）`);
ok(!!window.WFDB && window.WFDB.state() === 'ready', `同步器状态为 ready（实际 ${window.WFDB ? window.WFDB.state() : '无 WFDB'}）`);

console.log(`[${TAG}] ④ 进度持久化与「同一 uid 甲乙侧不翻转」`);const keys = Object.keys(window.localStorage);
ok(keys.includes(LSKEY), `localStorage 里有进度键 ${LSKEY}（全部键：${keys.join(',') || '无'}）`);
const saved = JSON.parse(window.localStorage.getItem(LSKEY) || 'null');
ok(saved && typeof saved.uid === 'string', '存了 uid');
ok(saved && Array.isArray(saved.ans) && saved.ans.length === N, `存了 ${N} 条已答`);
const uid = saved && saved.uid;
const two = async () => {
  const d = mkDom(uid);
  await sleep(300);
  d.window.document.getElementById('go').click();
  await sleep(250);
  return d.window.document.querySelector('.box[data-side="甲"]')?.textContent || '';
};
const first = await two();
const first2 = await two();
ok(first.length > 100 && first === first2, `同一 uid 两次进入，甲段文字完全一致（${first.length} 字）`);

console.log(fails === 0 ? `\nPASS [${TAG}] 全部通过` : `\nFAIL [${TAG}] ${fails} 项未通过`);
process.exit(fails === 0 ? 0 : 1);
