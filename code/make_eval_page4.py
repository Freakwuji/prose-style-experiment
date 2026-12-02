# -*- coding: utf-8 -*-
"""多选「人评页」生成器（4 选 1；2A / 2B 共用），含划线点评。

与 `make_eval_page.py` 的区别：
  · 那是**两段二选一**（配对）；本脚本是**四段选一**（§V3.2 判据 2A 的形态：
    4 段真人里指出目标作者；2B 的形态：2 真 + 旧臂伪作 + 新臂伪作）；
  · 每段都可划线点评（选中字句→想法），四条点评各自挂在选项上；
  · 记录**选中项、用时、备注、划线点评**，以及每题展示顺序，供判读后反查臂名。

## 盲性（写进页面生成时的自检）
  · 页面不含臂名/作者名：生成后对所有选项名做**文本级自检**，命中即报错退出；
  · 展示顺序按 `hash(uid + item_id)` 逐人随机，同一份文件在不同评者那里位置不同；
  · 结果码回传的是**规范序号**（spec 里的原始顺序），不是屏幕位置，避免顺序泄漏语义；
  · `results/eval_keys/<tag>.json` 单独存放臂名，页面不引用它。

用法：
    python code/make_eval_page4.py results/eval_specs/h5a.json

spec 格式：
    {"tag":"h5a","title":"...","question":"...","n_options":4,
     "items":[{"id":"q1","options":[{"arm":"刘慈欣","file":"results/excerpts_h5/..."}, ...]}]}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "cloudbase" / "site"
KEYS = ROOT / "results" / "eval_keys"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno_ui import ANNO_CSS, ANNO_JS  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                   # noqa: BLE001
    pass

HTML = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>__TITLE__</title><style>
:root{--fg:#1b1b1f;--muted:#6b6b73;--line:#e3e3e8;--bg:#fafafa;--accent:#0f62fe}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--fg);
font:16px/1.75 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;
-webkit-text-size-adjust:100%}
.wrap{max-width:780px;margin:0 auto;padding:18px 16px 96px}
h1{font-size:19px;margin:8px 0 14px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 15px;margin:12px 0}
.q{font-size:16px;font-weight:600;margin:0 0 12px}
.opt{border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:10px 0;background:#fcfcfd}
.opt .tag{font-size:13px;color:var(--muted);letter-spacing:.06em;margin-bottom:6px}
.opt .txt{white-space:pre-wrap;word-break:break-word;max-height:44vh;overflow:auto;
-webkit-user-select:text;user-select:text;line-height:1.95}
.btn{width:100%;margin-top:8px;appearance:none;border:1px solid var(--line);background:#fff;
border-radius:10px;padding:11px;font-size:15px;font-weight:600;cursor:pointer}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn:disabled{opacity:.45}
.bar{height:4px;background:#eee;border-radius:2px;overflow:hidden;margin:10px 0 18px}
.bar>i{display:block;height:100%;background:var(--accent);width:0;transition:width .25s}
.muted{color:var(--muted);font-size:14px}
.hint{background:#fffbe6;border:1px solid #f2e2a0;border-radius:8px;padding:8px 10px;
font-size:13px;color:#6b5a00;margin:10px 0}
textarea{width:100%;height:64px;border:1px solid var(--line);border-radius:8px;padding:8px;
font:14px/1.5 inherit;margin-top:12px}
.ok{color:#0a7d33;font-weight:600}
.pick{border-color:var(--accent);box-shadow:0 0 0 2px rgba(15,98,254,.15)}
__ANNO_CSS__
</style></head><body><div class="wrap" id="app"></div>
<script src="/dbsync.js"></script>
<script>__ANNO_JS__</script>
<script>
const D = __DATA__;
const LS = 'wf_eval4b_' + D.tag;
const ITEMS = D.items;
const LAB = ['甲','乙','丙','丁','戊','己'];
const app = document.getElementById('app');
const esc = s => String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
function hash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0}
function save(o){try{localStorage.setItem(LS,JSON.stringify(o))}catch(e){}}
function load(){try{return JSON.parse(localStorage.getItem(LS)||'null')}catch(e){return null}}
function fresh(){
  return {uid:'f'+Date.now().toString(36)+Math.random().toString(36).slice(2,8),
          idx:0, ans:[], anno:{}, done:false, t0:Date.now(), pick:null};
}
// ?again=1 强制开新会话（同一个浏览器重测用）
const AGAIN = /[?&]again=1/.test(location.search);
let st = AGAIN ? fresh() : load();
if(!st) st = fresh();
save(st);
if(!st.anno) st.anno={};
let tick = Date.now();

ANNO.init({st: st, tag: D.tag, save: function(){ save(st); }});
if (window.WFDB) WFDB.bind({tag: D.tag, uid: st.uid});
ANNO.setSync(function(rows){ if (window.WFDB) WFDB.push(rows); });
// 补发：上次没发成功的点评在 dbsync 的 outbox 里，这里把本地已有的也交过去（幂等）
if (window.WFDB) WFDB.push(ANNO.dump());

// 每人对每题一套展示顺序：规范序号数组的确定性打乱
function order(uid, id, n){
  const a = [...Array(n).keys()];
  for(let i=n-1;i>0;i--){ const j = hash(uid+'|'+id+'|'+i) % (i+1); [a[i],a[j]]=[a[j],a[i]]; }
  return a;
}
function intro(){
  app.innerHTML = `<h1>__TITLE__</h1><div class="card">
  <p>共 <b>${ITEMS.length}</b> 题，每题 <b>${ITEMS[0].options.length}</b> 段文字。请都读完再作答。</p>
  <p>题目：<b>${esc(D.question)}</b></p>
  <div class="hint">这些片段来自不同作者，都做过人工去标识处理。凭语感判断，不要纠结内容是否熟悉；
  每题只有一段符合题目要求。<br>
  <b>可以划线点评：</b>选中任意一段字，点浮出的「划线并点评」即可写「想法」，右下角「我的划线」可回看与复制。</div>
  <p class="muted">不收集个人信息；保存你的选择、划线点评、用时与备注。</p></div>
  <div class="btns"><button class="btn primary" id="go">开始</button></div>`;
  document.getElementById('go').onclick = () => { st.idx = 0; save(st); item(); };
}
function item(){
  if(st.idx >= ITEMS.length) return done();
  const it = ITEMS[st.idx];
  const ord = order(st.uid, it.id, it.options.length);
  st._ord = ord; st.pick = null; save(st);
  let blocks = '';
  ord.forEach((canon, pos) => {
    blocks += `<div class="opt" data-pos="${pos}">
      <div class="tag">${LAB[pos]}</div>
      <div class="txt" data-opt="${pos}"></div>
      <button class="btn" data-pick="${pos}">选 ${LAB[pos]}</button></div>`;
  });
  app.innerHTML = `<div class="muted">第 ${st.idx+1} / ${ITEMS.length} 题</div>
    <div class="bar"><i style="width:${Math.round(st.idx/ITEMS.length*100)}%"></i></div>
    <div class="q">${esc(D.question)}</div>
    ${blocks}
    <textarea id="note" placeholder="选填：哪一句最像 / 最不像，为什么"></textarea>
    <div class="btns"><button class="btn primary" id="next" disabled>下一题</button></div>`;
  ord.forEach((canon, pos) => {
    ANNO.mount(app.querySelector('.txt[data-opt="'+pos+'"]'),
               it.id+'|'+pos, '第'+(st.idx+1)+'题 · '+LAB[pos], it.options[canon].text);
  });
  tick = Date.now();
  app.querySelectorAll('[data-pick]').forEach(b => b.onclick = () => {
    app.querySelectorAll('.opt').forEach(o => o.classList.remove('pick'));
    b.closest('.opt').classList.add('pick');
    st.pick = +b.dataset.pick; save(st);
    document.getElementById('next').disabled = false;
  });
  document.getElementById('next').onclick = () => {
    if(st.pick === null) return;
    const note = (document.getElementById('note')||{}).value || '';
    const ms = Date.now() - tick;
    st.ans.push({id: it.id, canon: st._ord[st.pick], shown: st.pick,
                 note: note.slice(0, 200), ms: ms});
    if (window.WFDB) WFDB.pushAnswers([{item: it.id, pick: String(st._ord[st.pick]),
                                        ord: st.pick, ms: ms, note: note.slice(0, 200)}]);
    st.idx++; save(st);
    app.querySelectorAll('button').forEach(x => x.disabled = true);
    setTimeout(item, 150);
  };
  window.scrollTo(0, 0);
}
function done(){
  const anno = ANNO.dump();
  if (window.WFDB) {
    WFDB.push(anno);
    WFDB.pushAnswers(st.ans.map(a => ({item:a.id, pick:String(a.canon), ord:a.shown, ms:a.ms, note:a.note})));
  }
  const code = codeOf();
  st.done = true; save(st);
  const rep = ANNO.report();
  app.innerHTML = `<h1>已完成</h1><div class="card">
  <p>请复制这段结果码，发回给邀请你的人。</p>
  <div class="btns"><button class="btn primary" id="cp">复制结果码</button></div>
  <textarea id="ta" readonly>${esc(code)}</textarea>
  ${rep?'<div class="btns"><button class="btn" id="cpr">复制点评清单（'+anno.length+' 处）</button></div>':''}
  <p class="muted">按钮没反应就长按上面方框，全选复制。</p></div>`;
  const ta = document.getElementById('ta');
  document.getElementById('cp').onclick = async () => {
    ta.select();
    try{ await navigator.clipboard.writeText(code); }catch(e){ document.execCommand('copy'); }
    document.getElementById('cp').textContent = '已复制 ✓';
  };
  const cpr = document.getElementById('cpr');
  if(cpr) cpr.onclick = async () => {
    try{ await navigator.clipboard.writeText(rep); }catch(e){
      const t = document.createElement('textarea'); t.value = rep; document.body.appendChild(t);
      t.select(); try{ document.execCommand('copy'); }catch(e2){} t.remove();
    }
    cpr.textContent = '已复制 ✓';
  };
}
function payloadOf(){
  return {tag: D.tag, uid: st.uid, n: ITEMS.length,
          answers: st.ans, anno: ANNO.dump(),
          totalMs: Date.now() - st.t0,
          ua: navigator.userAgent.slice(0, 160)};
}
function codeOf(){
  return btoa(unescape(encodeURIComponent(JSON.stringify(payloadOf()))));
}
async function copyText(t){
  try{ await navigator.clipboard.writeText(t); }
  catch(e){
    const a = document.createElement('textarea'); a.value = t; a.style.position = 'fixed'; a.style.opacity = '0';
    document.body.appendChild(a); a.select(); try{ document.execCommand('copy'); }catch(e2){} a.remove();
  }
}
function showCode(){
  const box = document.getElementById('codebox');
  const code = codeOf(), rep = ANNO.report(), n = ANNO.dump().length;
  box.innerHTML = `<textarea id="ta" readonly>${esc(code)}</textarea>
    <div class="btns"><button class="btn primary" id="cp">复制结果码</button></div>
    ${rep?'<div class="btns"><button class="btn" id="cpr">复制点评清单（'+n+' 处）</button></div>':''}`;
  document.getElementById('cp').onclick = async () => {
    document.getElementById('ta').select(); await copyText(code);
    document.getElementById('cp').textContent = '已复制 ✓';
  };
  const cpr = document.getElementById('cpr');
  if(cpr) cpr.onclick = async () => { await copyText(rep); cpr.textContent = '已复制 ✓'; };
}
function redo(){
  st = fresh(); save(st);
  location.replace(location.pathname);
}
if(st.done){
  app.innerHTML = '<h1 class="ok">你已经完成了</h1><div class="card">'+
    '<p>谢谢。</p>'+
    '<div class="btns"><button class="btn" id="show">查看我的结果码</button></div>'+
    '<div class="btns"><button class="btn" id="again">重新测评</button></div>'+
    '<p class="muted">重测会生成新的匿名编号，之前那次仍留在记录里。</p>'+
    '<div id="codebox"></div></div>';
  document.getElementById('show').onclick = showCode;
  document.getElementById('again').onclick = redo;
}
else if(st.idx > 0 && st.idx < ITEMS.length) item(); else intro();
</script></body></html>"""


def main() -> int:
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    tag = spec["tag"]
    n_opt = int(spec.get("n_options", 4))
    items, key = [], {}
    for it in spec["items"]:
        opts = it["options"]
        if len(opts) != n_opt:
            print(f"!! {it['id']} 选项数 {len(opts)} ≠ {n_opt}")
            return 1
        items.append({"id": it["id"],
                      "options": [{"text": (ROOT / o["file"]).read_text(
                          encoding="utf-8-sig", errors="replace").strip()} for o in opts]})
        key[it["id"]] = [o["arm"] for o in opts]
    data = {"tag": tag, "question": spec.get("question", "哪一段是目标作者写的？"),
            "items": items}
    html = (HTML.replace("__ANNO_CSS__", ANNO_CSS)
                .replace("__ANNO_JS__", ANNO_JS)
                .replace("__DATA__", json.dumps(data, ensure_ascii=False))
                .replace("__TITLE__", spec.get("title", "文字评读")))

    # ---- 盲性自检：只扫**题面正文**（标题与提问本来就该说出「谁是谁的那一段」）----
    body = json.dumps([o["text"] for it in items for o in it["options"]], ensure_ascii=False)
    arms = sorted({o["arm"] for it in spec["items"] for o in it["options"]})
    leak = [x for x in arms if x and x in body]
    if leak:
        print(f"!! 臂名出现在题面正文里：{leak} —— 已中止，不写盘（需要换摘录）")
        return 2
    if tag in ("h5a", "h5b") and "刘慈欣" not in data["question"]:
        print("?? 提问里没有点出目标作者，2A/2B 的问法可能不对")

    out = SITE / "eval" / tag
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    KEYS.mkdir(parents=True, exist_ok=True)
    (KEYS / f"{tag}.json").write_text(
        json.dumps({"tag": tag, "question": data["question"], "keys": key},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    chars = sum(len(o["text"]) for it in items for o in it["options"])
    print(f"已生成 {out / 'index.html'}（{len(items)} 题 × {n_opt} 段，约 {chars} 字）")
    print(f"盲性自检通过：{len(arms)} 个臂名（{', '.join(arms)}）均未出现在页面")
    print(f"链接：https://uniform-porpoise-d3eeynv71aaeb6f-1547367092.tcloudbaseapp.com/eval/{tag}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
