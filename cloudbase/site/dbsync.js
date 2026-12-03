/* 作答 + 点评同步：CloudBase JS SDK v3 → 匿名登录 → 直接写 PostgreSQL。
 *
 * 两张表：
 *   · public.eval_annotations —— 划线点评（tag/uid/item/side/start_off/end_off/sent_text/comment/kind）
 *   · public.eval_answers     —— 判断结果（tag/uid/item/pick/ord/ms/note/note_a/note_b）
 *     note_a/note_b 是逐题段评（甲/乙各一格，300 字）；`note` 是旧版单栏版评，留作兼容。
 *
 * 三条规矩（2026-12-03 修复「4 条点评只进 1 条」之后定的）：
 *   1. **先入发件箱，再发网络**：先写 localStorage 的 outbox，成功后删除；
 *      刷新、关页、断网都不丢，下次打开继续发（done 集合保证幂等，不重复入库）。
 *   2. **串行发**：一次只 POST 一条，成功再发下一条（并发会被网关吞）。
 *   3. **失败静默**：页面照常用结果码；网络/登录/权限坏了只是「库里少一份」。
 *
 * 结果码仍是权威备份：即使这里全挂，评者复制回来的那一串也能还原判断与点评。
 */
(function () {
  'use strict';
  var SDK = '/sdk/cloudbase3.js';
  var ENV = 'uniform-porpoise-d3eeynv71aaeb6f';
  var REGION = 'ap-shanghai';
  var LS = 'wf_anno_sync_v1';
  var T_ANNO = 'eval_annotations', T_ANS = 'eval_answers';

  var meta = { tag: '', uid: '' };
  var app = null, db = null, ready = false, starting = false, failed = false, busy = false;
  var out = [], done = {}, doneOrder = [];
  var stats = { sent: 0, fail: 0, pending: 0 };

  function load() {
    try {
      var s = JSON.parse(localStorage.getItem(LS) || 'null');
      if (s && s.out) out = s.out;
      if (s && s.done) done = s.done;
      if (s && s.doneOrder) doneOrder = s.doneOrder;
    } catch (e) { out = []; done = {}; doneOrder = []; }
  }
  function save() {
    while (doneOrder.length > 2000) { var k = doneOrder.shift(); delete done[k]; }
    if (out.length > 400) out = out.slice(-400);
    stats.pending = out.length;
    try { localStorage.setItem(LS, JSON.stringify({ out: out, done: done, doneOrder: doneOrder })); } catch (e) {}
  }
  function hash(s) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return (h >>> 0).toString(36);
  }

  function ensure() {
    if (ready || starting || failed) return;
    starting = true;
    if (window.cloudbase) return init();
    var s = document.createElement('script');
    s.src = SDK; s.async = true;
    s.onload = init;
    s.onerror = function () { starting = false; failed = true; };
    document.head.appendChild(s);
  }
  function init() {
    try {
      app = window.cloudbase.init({ env: ENV, region: REGION });
      db = app.rdb();
      Promise.resolve(app.auth.signInAnonymously()).then(function (r) {
        if (r && r.error) throw r.error;
        ready = true; starting = false; flush();
      }).catch(function () { starting = false; failed = true; });
    } catch (e) { starting = false; failed = true; }
  }

  function flush() {
    if (!ready || busy) return;
    if (!out.length) { save(); return; }
    busy = true;
    var it = out[0];
    var p;
    try { p = db.from(it.tbl).insert(it.row); }
    catch (e) { p = Promise.reject(e); }
    Promise.resolve(p).then(function (r) {
      var err = r && r.error;
      if (err) {
        var s = '';
        try { s = JSON.stringify(err); } catch (e) { s = String(err); }
        // 唯一索引挡下的重复（v1 升级后补发时会出现）当成成功，别让它堵住队列
        if (!/duplicate|23505|unique/i.test(s)) throw err;
      }
      out.shift();
      if (!done[it.id]) { done[it.id] = 1; doneOrder.push(it.id); }
      stats.sent++;
      save();
    }).catch(function () {
      stats.fail++;
      it.tries = (it.tries || 0) + 1;
      if (it.tries >= 3) out.shift();
      save();
    }).then(function () {
      busy = false;
      setTimeout(flush, 120);
    });
  }

  function enqueue(tbl, id, row) {
    if (done[id]) return false;
    for (var i = 0; i < out.length; i++) if (out[i].id === id) return false;
    out.push({ id: id, tbl: tbl, row: row, tries: 0 });
    return true;
  }

  // ---- 点评 ----
  function push(entries) {
    if (!entries || !entries.length) return;
    var added = 0, tag = meta.tag || '?', uid = meta.uid || 'anon';
    entries.forEach(function (e) {
      var k = String(e.k || '').split('|');
      var cs = (e.c && e.c.length) ? e.c : [''];
      cs.forEach(function (c) {
        var id = 'c|' + tag + '|' + uid + '|' + e.k + '|' + e.s + '|' + e.e + '|' + hash(String(c || ''));
        if (enqueue(T_ANNO, id, {
          tag: tag, uid: uid, item: k[0] || '', side: k[1] || '',
          start_off: e.s | 0, end_off: e.e | 0,
          sent_text: String(e.t || '').slice(0, 300),
          comment: c === '' ? null : String(c).slice(0, 300),
          kind: c === '' ? 'mark' : 'comment'
        })) added++;
      });
    });
    if (!added) return;
    save(); ensure(); if (ready) flush();
  }

  // ---- 判断 ----
  function pushAnswers(rows) {
    if (!rows || !rows.length) return;
    var added = 0, tag = meta.tag || '?', uid = meta.uid || 'anon';
    rows.forEach(function (a) {
      var id = 'a|' + tag + '|' + uid + '|' + (a.item || '') + '|' + (a.pick || '') + '|' + (a.ord === 0 ? 0 : (a.ord || 0));
      if (enqueue(T_ANS, id, {
        tag: tag, uid: uid, item: String(a.item || ''), pick: String(a.pick || ''),
        ord: (a.ord === 0 || a.ord) ? (a.ord | 0) : null,
        ms: (a.ms === 0 || a.ms) ? Math.round(a.ms) : null,
        note: String(a.note || '').slice(0, 200),
        note_a: String(a.note_a || '').slice(0, 300),
        note_b: String(a.note_b || '').slice(0, 300),
        why: String(a.why || '').slice(0, 40)
      })) added++;
    });
    if (!added) return;
    save(); ensure(); if (ready) flush();
  }

  load();
  window.WFDB = {
    bind: function (o) {
      meta.tag = (o && o.tag) || '';
      meta.uid = (o && o.uid) || '';
      ensure();
    },
    push: push,
    pushAnswers: pushAnswers,
    stats: stats,
    state: function () { return ready ? 'ready' : (failed ? 'unavailable' : (starting ? 'loading' : 'idle')); },
    pending: function () { return out.length; }
  };
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') flush();
  });
  window.addEventListener('pagehide', function () { flush(); });
})();
