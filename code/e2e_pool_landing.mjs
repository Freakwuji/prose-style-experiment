// 入口页（机制 A）行为测试：直接执行页面里的那段内联脚本（node vm + 桩），
// 验证「同一 uid 稳定落同一变体 / ?again=1 换一套 / 200 个 uid 覆盖满 20 套」。
import { readFileSync } from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const html = readFileSync(path.resolve('cloudbase/site/eval/pool/index.html'), 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.log('FAIL 找不到内联脚本'); process.exit(1); }
const code = m[1];

let fails = 0;
const ok = (c, msg) => { console.log((c ? '  ok   ' : '  FAIL ') + msg); if (!c) fails++; };

function run(uid, search = '') {
  const store = new Map();
  if (uid) store.set('wf_pool_uid', uid);
  const ctx = {
    location: { search, replace: (u) => { ctx.__nav = u; } },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
    },
    document: { getElementById: () => ({ textContent: '' }) },
    Math, Date, String, __nav: null,
  };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return { nav: ctx.__nav, uid: store.get('wf_pool_uid') };
}

const a = run('ptest-uid-1');
ok(/^v(0[1-9]|1[0-9]|20)\/$/.test(a.nav || ''), `落点格式正确（${a.nav}）`);
const b = run('ptest-uid-1');
ok(b.nav === a.nav, `同一 uid 落同一变体（${b.nav} == ${a.nav}）`);
const c = run('ptest-uid-1', '?again=1');
ok(!!c.nav && c.nav.indexOf('?again=1') > 0, `?again=1 透传（${c.nav}）`);
ok(c.uid !== 'ptest-uid-1', '?again=1 换了 uid');
const d = run(null);
ok(!!d.uid && !!d.nav, `无 uid 时自动分配（${d.uid} → ${d.nav}）`);

const seen = new Set();
for (let i = 0; i < 400; i++) seen.add(run('uid-' + i).nav);
ok(seen.size === 20, `400 个 uid 覆盖到 ${seen.size}/20 个变体`);

console.log(fails === 0 ? '\nPASS 入口页全部通过' : `\nFAIL ${fails} 项未通过`);
process.exit(fails === 0 ? 0 : 1);
