# -*- coding: utf-8 -*-
"""按需生成「两段二选一」人评页（含划线点评）。

用法：
  1) spec（JSON）：{"tag":"h3c","title":"...","question":"...",
      "pairs":[{"id":"p1",
                "a":{"arm":"E","file":"results/samples_r7/s1e.md"},
                "b":{"arm":"N2","file":"results/samples_r23/s1n2.md"}}]}
  2) python code/make_eval_page.py spec.json
  3) tcb hosting deploy cloudbase\\site\\eval /eval
  4) 把 https://<域名>/eval/<tag>/ 发给评者

页面能力（v2，参考微信读书）：
  · **选中字句即划线**（黄色高亮），有想法的片段带数字角标；
  · 选中字句后浮出「划线并点评」→ 底部面板：原句 + 已有想法 + 写想法 / 仅划线 / 取消划线；
  · 右下角「我的划线」抽屉：按组汇总、点条目跳回原句、一键复制全部点评；
  · 每题另有一句整体印象（选填，兼容旧结果码字段 note）；
  · 每人随机 uid 决定题序与甲乙侧（确定性、可复现）；key 单独存放，页面不暴露臂名；
  · 点评随结果码回传（payload.anno），不需要数据库也不会丢。

为什么不用数据库：本环境的文档型数据库未开通，云函数运行时也没有凭据；
PostgreSQL 虽可用，但浏览器端写库还差「匿名登录 + RLS + SDK v3」一层，
所以页面先把点评落在本地并随结果码回传（见 cloudbase/README-DB.md）。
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
from cue_taxonomy import CUES          # noqa: E402


def cues_html() -> str:
    """把 cue_taxonomy 的清单渲染成可勾选按钮（code 存库，label 给人看）。"""
    out = []
    for code, label, note, eg in CUES:
        tip = note + ("｜例：" + eg if eg else "")
        out.append('<button data-w="%s" title="%s">%s</button>'
                   % (code, tip.replace('"', "&quot;"), label))
    return "".join(out)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HTML = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>__TITLE__</title><style>
:root{--fg:#1b1b1f;--muted:#6b6b73;--line:#e3e3e8;--bg:#fafafa;--accent:#0f62fe}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--fg);
font:16px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;-webkit-text-size-adjust:100%}
.wrap{max-width:760px;margin:0 auto;padding:18px 16px 96px}
h1{font-size:19px;margin:8px 0 14px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 15px;margin:12px 0}
.q{font-size:16px;font-weight:600;margin:0 0 10px}
.box{white-space:pre-wrap;word-break:break-word;max-height:52vh;overflow:auto;padding:10px 12px;
border:1px solid var(--line);border-radius:10px;background:#fcfcfd;
-webkit-user-select:text;user-select:text;line-height:1.95}
.lbl{font-size:13px;color:var(--muted);margin:14px 0 6px;letter-spacing:.04em}
.btns{display:flex;gap:10px;margin:16px 0 0}
.btn{flex:1;appearance:none;border:1px solid var(--line);background:#fff;border-radius:10px;
padding:14px 10px;font-size:16px;font-weight:600;cursor:pointer}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn:disabled{opacity:.45}
.why{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0 0;padding:10px 12px;
background:#f4f7ff;border:1px solid #d8e2f8;border-radius:10px}
.why[hidden]{display:none}
.why .whylab{flex:0 0 100%;font-size:13px;color:#3b4a66}
.why button{appearance:none;border:1px solid #c9d6f0;background:#fff;border-radius:999px;
padding:7px 12px;font-size:14px;cursor:pointer;color:#1b1b1f}
.why button:disabled{opacity:.45}
.why button:active{background:#e8efff}
.why button.on{background:#e8efff;border-color:#6f92d6;font-weight:600}
.why .whynav{flex:0 0 100%;display:flex;gap:8px;margin-top:4px}
.why .whynav button{flex:1}
.bar{height:4px;background:#eee;border-radius:2px;overflow:hidden;margin:10px 0 18px}
.bar>i{display:block;height:100%;background:var(--accent);width:0;transition:width .25s}
.muted{color:var(--muted);font-size:14px}
.hint{background:#fffbe6;border:1px solid #f2e2a0;border-radius:8px;padding:8px 10px;
font-size:13px;color:#6b5a00;margin:10px 0}
textarea{width:100%;height:60px;border:1px solid var(--line);border-radius:8px;padding:8px;
font:14px/1.5 inherit;margin-top:10px}
textarea.sidenote{height:54px;margin:6px 0 4px;background:#fff;font-size:13.5px}
textarea.sidenote::placeholder{color:#a0a0a8}
.ok{color:#0a7d33;font-weight:600}
__ANNO_CSS__
</style></head><body><div class="wrap" id="app"></div>
<script src="/dbsync.js"></script>
<script>__ANNO_JS__</script>
<script>
const D = __DATA__;
const LS = 'wf_eval2_' + D.tag;
const ITEMS = D.pairs;
const app = document.getElementById('app');
function save(o){try{localStorage.setItem(LS,JSON.stringify(o))}catch(e){}}
function load(){try{return JSON.parse(localStorage.getItem(LS)||'null')}catch(e){return null}}
function hash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0)}
function fresh(){
  return {uid:'e'+Date.now().toString(36)+Math.random().toString(36).slice(2,8),
          idx:0,ans:[],anno:{},t0:Date.now(),done:false};
}
// ?again=1 强制开新会话（同一个浏览器重测用）
const AGAIN = /[?&]again=1/.test(location.search);
let st = AGAIN ? fresh() : load();
if(!st){ st=fresh(); }
save(st);
if(!st.anno) st.anno={};
// 确定性题序与甲乙侧（同一 uid 重进结果一致）
const ord = ITEMS.map((_,i)=>i).sort((x,y)=>hash(st.uid+'o'+x)-hash(st.uid+'o'+y));
const flip = {}; ITEMS.forEach((it,i)=>{ flip[it.id] = hash(st.uid+'s'+i)%2; });
let tick = Date.now();
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));

ANNO.init({st: st, tag: D.tag, save: function(){ save(st); }});
// 点评顺手存一份到云库（失败静默，结果码仍是权威通道）
if (window.WFDB) WFDB.bind({tag: D.tag, uid: st.uid});
ANNO.setSync(function(rows){ if (window.WFDB) WFDB.push(rows); });
// 补发：上次没发成功的点评在 dbsync 的 outbox 里，这里把本地已有的也交过去（幂等）
if (window.WFDB) WFDB.push(ANNO.dump());

function intro(){
  app.innerHTML = `<h1>__TITLE__</h1><div class="card">
  <p>共 <b>${ITEMS.length}</b> 组，每组两段文字。请两段都读完再选。</p>
  <p>问题：<b>${esc(D.question)}</b></p>
  <div class="hint"><b>可以划线点评：</b>用鼠标拖动（手机长按拖动）选中任意一段字，浮出的「划线并点评」一点就能写「想法」——
  像微信读书那样，哪句别扭、哪句不像人写的，直接标在那几个字上。<br>
  右下角「我的划线」里能回看、修改、一次复制全部点评。</div>
  <p class="muted">不收集任何个人信息；只保存你的选择、划线点评、用时。点评会随结果码一起回传。</p></div>
  <div class="btns"><button class="btn primary" id="go">开始</button></div>`;
  document.getElementById('go').onclick=()=>{st.idx=0;save(st);item();};
}
function item(){
  if(st.idx>=ITEMS.length) return done();
  const it = ITEMS[ord[st.idx]];
  const f = flip[it.id];
  const left = f? it.b : it.a, right = f? it.a : it.b;
  app.innerHTML = `<div class="muted">第 ${st.idx+1} / ${ITEMS.length} 组</div>
  <div class="bar"><i style="width:${Math.round(st.idx/ITEMS.length*100)}%"></i></div>
  <div class="q">${esc(D.question)}</div>
  <div class="hint">选中一段字 → 点浮出的「划线并点评」。</div>
  <div class="lbl">甲</div><div class="box" data-side="甲"></div>
  <textarea class="sidenote" data-side="甲" placeholder="甲段：整体印象或哪里不像人写的（选填）"></textarea>
  <div class="lbl">乙</div><div class="box" data-side="乙"></div>
  <textarea class="sidenote" data-side="乙" placeholder="乙段：整体印象或哪里不像人写的（选填）"></textarea>
  <div class="btns"><button class="btn primary" data-p="甲">选 甲</button>
  <button class="btn" data-p="乙">选 乙</button></div>
  <div class="why" data-why hidden><span class="whylab">另一段哪里不像人？（可多选；不勾也行）</span>__CUES__<div class="whynav"><button class="btn" data-both>两段都不像</button><button class="btn" data-skip>跳过</button><button class="btn primary" data-next>下一组</button></div></div>`;
  ANNO.mount(app.querySelector('.box[data-side="甲"]'), it.id+'|甲', '第'+(st.idx+1)+'组 · 甲', left.text);
  ANNO.mount(app.querySelector('.box[data-side="乙"]'), it.id+'|乙', '第'+(st.idx+1)+'组 · 乙', right.text);
  // 每段一个段评框：输入即存草稿（换题/刷新都不丢）
  st.notes = st.notes || {};
  app.querySelectorAll('.sidenote').forEach(ta=>{
    const key = it.id+'|'+ta.dataset.side;
    ta.value = (st.notes[key]||'');
    ta.addEventListener('input', ()=>{ st.notes[key]=ta.value.slice(0,300); save(st); });
  });
  tick = Date.now();
  app.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>{
    const pick = b.dataset.p;
    const noteOf = side => ((st.notes||{})[it.id+'|'+side]||'').trim();
    const ms = Date.now()-tick;              // 判断用时：只算「读到点选」，不含勾标签
    const whyEl = app.querySelector('[data-why]');
    let done = false;
    const finish = (why) => {
      if (done) return; done = true;
      const raw = Array.isArray(why) ? why.join(',') : String(why || '');
      const w = raw.indexOf('跳过') === 0 ? '' : raw.slice(0, 40);
      const ans = {pid:it.id, pick:pick, order:f, ms:ms, why:w,
                   notes:{甲:noteOf('甲').slice(0,300), 乙:noteOf('乙').slice(0,300)}};
      st.ans.push(ans);
      if (window.WFDB) WFDB.pushAnswers([{item:it.id, pick:pick, ord:f, ms:ms, why:w,
                                          note_a:ans.notes['甲'], note_b:ans.notes['乙']}]);
      st.idx++;save(st);
      app.querySelectorAll('[data-p],[data-w],[data-next],[data-skip]').forEach(x=>x.disabled=true);
      setTimeout(item,160);
    };
    app.querySelectorAll('[data-p]').forEach(x=>x.disabled=true);
    if (!whyEl) { finish(''); return; }
    whyEl.hidden = false;                    // 选完再露标签，不干扰判断
    // 多选：点一下开关，点「下一组」提交；20 秒不动作自动往下走（绝不给评者卡住的机会）
    const picked = new Set();
    let timer = null;
    const arm = () => { clearTimeout(timer); timer = setTimeout(()=>finish([...picked].join(',')), 20000); };
    whyEl.querySelectorAll('[data-w]').forEach(c=>c.onclick=()=>{
      const k = c.dataset.w;
      if (picked.has(k)) { picked.delete(k); c.classList.remove('on'); }
      else { picked.add(k); c.classList.add('on'); }
      arm();
    });
    const nx = whyEl.querySelector('[data-next]');
    if (nx) nx.onclick = ()=>finish([...picked].join(','));
    const bt = whyEl.querySelector('[data-both]');
    if (bt) bt.onclick = ()=>{                 // 「两段都不像」：与原因正交，单独一格
      const k = 'BOTH';
      if (picked.has(k)) { picked.delete(k); bt.classList.remove('on'); }
      else { picked.add(k); bt.classList.add('on'); }
      arm();
    };
    const sk = whyEl.querySelector('[data-skip]');
    if (sk) sk.onclick = ()=>finish('');
    arm();
    window.addEventListener('pagehide', ()=>{ if(!done) finish([...picked].join(',')); }, {once:true});  // 关页也留票
  });
  window.scrollTo(0,0);
}
function payloadOf(){
  return {tag:D.tag,uid:st.uid,answers:st.ans,anno:ANNO.dump(),
          totalMs:Date.now()-st.t0,ua:navigator.userAgent.slice(0,160)};
}
function codeOf(){
  return btoa(unescape(encodeURIComponent(JSON.stringify(payloadOf()))));
}
async function copyText(t){
  try{ await navigator.clipboard.writeText(t); }
  catch(e){
    const a=document.createElement('textarea'); a.value=t; a.style.position='fixed'; a.style.opacity='0';
    document.body.appendChild(a); a.select(); try{document.execCommand('copy')}catch(e2){} a.remove();
  }
}
// 「查看我的结果码」：老用户回来也能拿到，不必重做
function showCode(){
  const box=document.getElementById('codebox');
  const code=codeOf(), rep=ANNO.report(), n=ANNO.dump().length;
  box.innerHTML=`<textarea id="ta" readonly>${esc(code)}</textarea>
    <div class="btns"><button class="btn primary" id="cp">复制结果码</button></div>
    ${rep?'<div class="btns"><button class="btn" id="cpr">复制点评清单（'+n+' 处）</button></div>':''}`;
  const ta=document.getElementById('ta');
  document.getElementById('cp').onclick=async()=>{ ta.select(); await copyText(code);
    document.getElementById('cp').textContent='已复制 ✓'; };
  const cpr=document.getElementById('cpr');
  if(cpr) cpr.onclick=async()=>{ await copyText(rep); cpr.textContent='已复制 ✓'; };
}
function redo(){
  st=fresh(); save(st);
  location.replace(location.pathname);   // 去掉 ?again=1，重新开始
}
function done(){
  const anno = ANNO.dump();
  if (window.WFDB) {   // 交卷时把判断与点评一起补发一次，堵住中途关页漏掉的
    WFDB.push(anno);
    WFDB.pushAnswers(st.ans.map(a => ({item:a.pid, pick:a.pick, ord:a.order, ms:a.ms,
      note:a.note, note_a:((a.notes||{})['甲']||''), note_b:((a.notes||{})['乙']||'')})));
  }
  const code=codeOf();
  st.done=true;save(st);
  const rep = ANNO.report();
  app.innerHTML=`<h1>已完成</h1><div class="card">
  <p>请点下面按钮复制结果码，发回给邀请你的人。</p>
  <div class="btns"><button class="btn primary" id="cp">复制结果码</button></div>
  <textarea id="ta" readonly>${esc(code)}</textarea>
  ${rep?'<div class="btns"><button class="btn" id="cpr">复制点评清单（'+anno.length+' 处）</button></div>':''}
  <p class="muted">按钮没反应就长按上面方框，全选复制。</p></div>`;
  const ta=document.getElementById('ta');
  document.getElementById('cp').onclick=async()=>{ta.select();
    try{await navigator.clipboard.writeText(code)}catch(e){document.execCommand('copy')}
    document.getElementById('cp').textContent='已复制 ✓';};
  const cpr=document.getElementById('cpr');
  if(cpr) cpr.onclick=async()=>{
    try{await navigator.clipboard.writeText(rep)}catch(e){
      const t=document.createElement('textarea'); t.value=rep; document.body.appendChild(t);
      t.select(); try{document.execCommand('copy')}catch(e2){} t.remove();
    }
    cpr.textContent='已复制 ✓';
  };
}
if(st.done){
  app.innerHTML='<h1 class="ok">你已经完成了</h1><div class="card">'+
    '<p>谢谢，可以关闭页面。</p>'+
    '<div class="btns"><button class="btn" id="show">查看我的结果码</button></div>'+
    '<div class="btns"><button class="btn" id="again">重新测评</button></div>'+
    '<p class="muted">重测会生成新的匿名编号，之前那次仍留在记录里。</p>'+
    '<div id="codebox"></div></div>';
  document.getElementById('show').onclick=showCode;
  document.getElementById('again').onclick=redo;
}
else if(st.idx>0 && st.idx<ITEMS.length) item(); else intro();
</script>
</body></html>"""


def main() -> int:
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    tag = spec["tag"]
    pairs, key = [], {}
    for p in spec["pairs"]:
        # 两种给文方式：file（跑盘上文件，默认）或 text（已裁剪好的正文，h7 用这种）
        def side(s: dict) -> str:
            if "text" in s:
                return str(s["text"]).strip()
            # utf-8-sig：样本文件里有的带 BOM，直接 utf-8 读会在正文开头留一个
            # 隐形 U+FEFF，页面看起来像首行缩进，且偏移量整体错一位。
            return (ROOT / s["file"]).read_text(encoding="utf-8-sig", errors="replace").strip()
        pairs.append({
            "id": p["id"],
            "a": {"text": side(p["a"])},
            "b": {"text": side(p["b"])},
        })
        key[p["id"]] = {"a": p["a"]["arm"], "b": p["b"]["arm"]}
    data = {"tag": tag, "question": spec.get("question", "这两段里，哪一段更像是真人作家写的？"),
            "pairs": pairs}
    out = SITE / "eval" / tag
    out.mkdir(parents=True, exist_ok=True)
    html = (HTML.replace("__ANNO_CSS__", ANNO_CSS)
                .replace("__ANNO_JS__", ANNO_JS)
                .replace("__CUES__", cues_html())
                .replace("__DATA__", json.dumps(data, ensure_ascii=False))
                .replace("__TITLE__", spec.get("title", "文字评读")))
    (out / "index.html").write_text(html, encoding="utf-8")
    KEYS.mkdir(parents=True, exist_ok=True)
    (KEYS / f"{tag}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    chars = sum(len(x["a"]["text"]) + len(x["b"]["text"]) for x in pairs)
    print(f"已生成 {out/'index.html'}（{len(pairs)} 组，约 {chars} 字）")
    print(f"链接：https://uniform-porpoise-d3eeynv71aaeb6f-1547367092.tcloudbaseapp.com/eval/{tag}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
