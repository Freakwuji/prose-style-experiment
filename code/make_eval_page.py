# -*- coding: utf-8 -*-
"""按需生成「人评页」：给一组待比对的两段文字，生成一个自包含网页。

用法：
  1) spec（JSON）：{"tag":"h1c","title":"...","question":"...",
      "pairs":[{"id":"p1",
                "a":{"arm":"E","file":"results/samples_r7/s1e.md"},
                "b":{"arm":"N2","file":"results/samples_r23/s1n2.md"}}]}
  2) python code/make_eval_page.py spec.json
  3) tcb hosting deploy cloudbase\\site\\eval /eval
  4) 把 https://<域名>/eval/<tag>/ 发给评者

页面能力：
  · 文本可正常选中复制（不做任何复制限制）
  · **逐字词标记**：选中任意字词 → 点「标记所选」，存字符级偏移；
    点已高亮的片段或 ✕ 即删除该条；标记随结果码回传
  · 每题可选一句整体备注
  · 每人随机 uid 决定题序与甲乙侧（确定性、可复现）；key 单独存放，页面不暴露臂名
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "cloudbase" / "site"
KEYS = ROOT / "results" / "eval_keys"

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
.wrap{max-width:760px;margin:0 auto;padding:18px 16px 90px}
h1{font-size:19px;margin:8px 0 14px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 15px;margin:12px 0}
.q{font-size:16px;font-weight:600;margin:0 0 10px}
.box{white-space:pre-wrap;word-break:break-word;max-height:52vh;overflow:auto;padding:10px 12px;
border:1px solid var(--line);border-radius:10px;background:#fcfcfd;
-webkit-user-select:text;user-select:text}
.mk{background:#ffe98a;box-shadow:inset 0 -2px 0 #e0b400;cursor:pointer;border-radius:2px}
.lbl{font-size:13px;color:var(--muted);margin:14px 0 6px;letter-spacing:.04em;
display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.mini{font-size:12px;padding:4px 9px;border:1px solid var(--line);background:#fff;border-radius:999px;cursor:pointer}
.chip{display:inline-block;font-size:12px;background:#fff6cf;border:1px solid #efe0a3;border-radius:999px;
padding:2px 8px;margin:2px 4px 2px 0}
.chip .cp{cursor:pointer}
.chip .cp:hover{text-decoration:underline}
.chip b{color:#b42318;cursor:pointer;margin-left:4px}
.mlist{margin-top:6px;min-height:18px}
.btns{display:flex;gap:10px;margin:16px 0 0}
.btn{flex:1;appearance:none;border:1px solid var(--line);background:#fff;border-radius:10px;
padding:14px 10px;font-size:16px;font-weight:600;cursor:pointer}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn:disabled{opacity:.45}
.bar{height:4px;background:#eee;border-radius:2px;overflow:hidden;margin:10px 0 18px}
.bar>i{display:block;height:100%;background:var(--accent);width:0;transition:width .25s}
.muted{color:var(--muted);font-size:14px}
.hint{background:#fffbe6;border:1px solid #f2e2a0;border-radius:8px;padding:8px 10px;
font-size:13px;color:#6b5a00;margin:10px 0}
textarea{width:100%;height:60px;border:1px solid var(--line);border-radius:8px;padding:8px;
font:14px/1.5 inherit;margin-top:10px}
.ok{color:#0a7d33;font-weight:600}
</style></head><body><div class="wrap" id="app"></div>
<script>
const D = __DATA__;
const LS = 'wf_eval_' + D.tag;
const ITEMS = D.pairs;
const app = document.getElementById('app');
function save(o){try{localStorage.setItem(LS,JSON.stringify(o))}catch(e){}}
function load(){try{return JSON.parse(localStorage.getItem(LS)||'null')}catch(e){return null}}
function hash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0}
let st = load();
if(!st){ st={uid:'e'+Date.now().toString(36)+Math.random().toString(36).slice(2,8),
             idx:0,ans:[], marks:{}, curPid:'', t0:Date.now(),done:false}; save(st); }
if(!st.marks) st.marks={};
const ord = ITEMS.map((_,i)=>i).sort((x,y)=>hash(st.uid+'o'+x)-hash(st.uid+'o'+y));
const flip = {}; ITEMS.forEach((it,i)=>{ flip[it.id] = hash(st.uid+'s'+i)%2; });
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
let tick = Date.now();

// ---------- 逐字词标记 ----------
function build(text, marks){
  const ms=(marks||[]).slice().sort((a,b)=>a.s-b.s);
  let out='', i=0, n=0;
  for(const m of ms){
    if(m.s>i) out+=esc(text.slice(i,m.s));
    out+='<span class="mk" data-mid="'+n+'">'+esc(text.slice(m.s,m.e))+'</span>';
    n++; i=Math.max(i,m.e);
  }
  out+=esc(text.slice(i));
  return out;
}
function offsetOf(box,node,off){
  const w=document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
  let t=0,n;
  while((n=w.nextNode())){ if(n===node) return t+off; t+=n.nodeValue.length; }
  return -1;
}
function selOffsets(box){
  const sel=window.getSelection();
  if(!sel||sel.rangeCount===0||sel.isCollapsed) return null;
  const r=sel.getRangeAt(0);
  if(!box.contains(r.startContainer)||!box.contains(r.endContainer)) return null;
  const s=offsetOf(box,r.startContainer,r.startOffset);
  const e=offsetOf(box,r.endContainer,r.endOffset);
  if(s<0||e<0||e<=s) return null;
  return [s,e];
}
function paint(){
  ['甲','乙'].forEach(side=>{
    const box=app.querySelector('.box[data-side="'+side+'"]');
    if(!box) return;
    const key=st.curPid+'|'+side;
    box.innerHTML=build(box.dataset.raw, st.marks[key]||[]);
    const list=app.querySelector('.mlist[data-side="'+side+'"]');
    const ms=st.marks[key]||[];
    list.innerHTML = ms.length
      ? '<button class="mini" data-copy="'+side+'">复制全部 '+ms.length+' 条</button> ' +
        ms.map((m,i)=>'<span class="chip"><span class="cp" data-cp="'+i+'" data-side="'+side+
          '" title="点这里复制这一条">'+esc(m.text.slice(0,16))+(m.text.length>16?'…':'')+
          '</span><b data-del="'+i+'" data-side="'+side+'">✕</b></span>').join('')
      : '<span class="muted">尚未标记</span>';
    box.onclick=e=>{
      const mk=e.target.closest('.mk'); if(!mk) return;
      (st.marks[key]||[]).splice(+mk.dataset.mid,1); save(st); paint();
    };
  });
  app.querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>{
    const key=st.curPid+'|'+b.dataset.side;
    (st.marks[key]||[]).splice(+b.dataset.del,1); save(st); paint();
  });
  // 每条标记单独复制（点 chip 上的文字即可）
  app.querySelectorAll('[data-cp]').forEach(sp=>sp.onclick=async(e=>{
    e.stopPropagation();
    const side=sp.dataset.side, key=st.curPid+'|'+side;
    const raw=app.querySelector('.box[data-side="'+side+'"]').dataset.raw;
    const mk=(st.marks[key]||[])[+sp.dataset.cp];
    if(!mk) return;
    await copyText(raw.slice(mk.s,mk.e));
    sp.dataset.old=sp.dataset.old||sp.textContent;
    sp.textContent='已复制 ✓';
    setTimeout(()=>{ if(sp.dataset.old) sp.textContent=sp.dataset.old; },1100);
  }));
  app.querySelectorAll('[data-copy]').forEach(b=>b.onclick=async()=>{
    const side=b.dataset.copy, key=st.curPid+'|'+side;
    const raw=app.querySelector('.box[data-side="'+side+'"]').dataset.raw;
    const txt=fmtMarks(st.curPid, side, st.marks[key]||[], raw, true);
    await copyText(txt); b.textContent='已复制 ✓';
    setTimeout(()=>{b.textContent='复制这 '+(st.marks[key]||[]).length+' 条标记';},1200);
  });
}
// 带上下文摘录：前 8 字 +「标记」+ 后 8 字
function ctx(raw, m, pad){
  pad = pad || 8;
  const a=Math.max(0, m.s-pad), b=Math.min(raw.length, m.e+pad);
  return (a>0?'…':'') + raw.slice(a,m.s) + '【' + raw.slice(m.s,m.e) + '】' + raw.slice(m.e,b) + (b<raw.length?'…':'');
}
function fmtMarks(pid, side, marks, raw, withHead){
  if(!marks || !marks.length) return '';
  const head = withHead ? (pid+' · '+side+'：\n') : '';
  return head + marks.map((m,i)=>'  '+(i+1)+'. '+ctx(raw,m)).join('\n');
}
async function copyText(t){
  try{ await navigator.clipboard.writeText(t); }
  catch(e){ const ta=document.createElement('textarea'); ta.value=t; document.body.appendChild(ta);
            ta.select(); document.execCommand('copy'); ta.remove(); }
}
function markSel(side){
  const box=app.querySelector('.box[data-side="'+side+'"]');
  const r=selOffsets(box);
  if(!r){ alert('请先选中一段文字，再点「标记所选」'); return; }
  const key=st.curPid+'|'+side;
  (st.marks[key]=st.marks[key]||[]).push({s:r[0],e:r[1],text:box.dataset.raw.slice(r[0],r[1])});
  save(st); window.getSelection().removeAllRanges(); paint();
}
// ---------- 流程 ----------
function intro(){
  app.innerHTML=`<h1>__TITLE__</h1><div class="card">
  <p>共 <b>${ITEMS.length}</b> 组，每组两段文字。请两段都读完再选。</p>
  <p>问题：<b>${esc(D.question)}</b></p>
  <div class="hint">觉得<b>哪个字词或句子</b>别扭：先选中它（电脑拖动，手机长按拖动），再点下方的「标记所选」。
  标记会变黄，点一下可取消。文本可以正常复制。</div>
  <p class="muted">不收集个人信息；保存你的选择、标记、用时和备注。</p></div>
  <div class="btns"><button class="btn primary" id="go">开始</button></div>`;
  document.getElementById('go').onclick=()=>{st.idx=0;save(st);item();};
}
function item(){
  if(st.idx>=ITEMS.length) return done();
  const it=ITEMS[ord[st.idx]], f=flip[it.id];
  const left=f?it.b:it.a, right=f?it.a:it.b;
  st.curPid=it.id; save(st);
  app.innerHTML=`<div class="muted">第 ${st.idx+1} / ${ITEMS.length} 组</div>
  <div class="bar"><i style="width:${Math.round(st.idx/ITEMS.length*100)}%"></i></div>
  <div class="q">${esc(D.question)}</div>
  <div class="lbl">甲 <button class="mini" data-mark="甲">标记所选</button></div>
  <div class="box" data-side="甲" data-raw=""></div>
  <div class="mlist" data-side="甲"></div>
  <div class="lbl">乙 <button class="mini" data-mark="乙">标记所选</button></div>
  <div class="box" data-side="乙" data-raw=""></div>
  <div class="mlist" data-side="乙"></div>
  <textarea id="note" placeholder="整体哪里不对？选填，一句就够"></textarea>
  <div class="btns"><button class="btn primary" data-p="甲">选 甲</button>
  <button class="btn" data-p="乙">选 乙</button></div>`;
  app.querySelector('.box[data-side="甲"]').dataset.raw=left.text;
  app.querySelector('.box[data-side="乙"]').dataset.raw=right.text;
  app.querySelectorAll('[data-mark]').forEach(b=>b.onclick=()=>markSel(b.dataset.mark));
  paint();
  tick=Date.now();
  app.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>{
    const note=(document.getElementById('note')||{}).value||'';
    st.ans.push({pid:it.id,pick:b.dataset.p,order:f,ms:Date.now()-tick,note:note.slice(0,160),
      marks:{甲:(st.marks[it.id+'|甲']||[]).map(m=>({s:m.s,e:m.e,text:m.text.slice(0,40)})),
             乙:(st.marks[it.id+'|乙']||[]).map(m=>({s:m.s,e:m.e,text:m.text.slice(0,40)}))}});
    st.idx++;save(st);
    app.querySelectorAll('[data-p]').forEach(x=>x.disabled=true);
    setTimeout(item,180);
  });
  window.scrollTo(0,0);
}
function done(){
  const payload={tag:D.tag,uid:st.uid,answers:st.ans,totalMs:Date.now()-st.t0,ua:navigator.userAgent.slice(0,160)};
  const code=btoa(unescape(encodeURIComponent(JSON.stringify(payload))));
  st.done=true;save(st);
  // 汇总所有标记的可读清单（带上下文），方便直接粘给别人看
  let all='';
  ITEMS.forEach((it,i)=>{
    ['甲','乙'].forEach(side=>{
      const ms=st.marks[it.id+'|'+side]||[];
      if(!ms.length) return;
      const rawTxt = (flip[it.id]? (side==='甲'?it.b:it.a) : (side==='甲'?it.a:it.b)).text;
      all += '第'+(i+1)+'组 '+side+'：\n' + ms.map((m,k)=>'  '+(k+1)+'. '+ctx(rawTxt,m)).join('\n') + '\n\n';
    });
  });
  app.innerHTML=`<h1>已完成</h1><div class="card">
  <p>请点下面按钮复制这段代码，发回给邀请你的人。</p>
  <div class="btns"><button class="btn primary" id="cp">复制结果码</button></div>
  <textarea id="ta" readonly>${esc(code)}</textarea>
  ${all?'<div class="btns"><button class="btn" id="cpm">复制标记清单（可读）</button></div>':''}
  <p class="muted">按钮没反应就长按上面方框，全选复制。</p></div>`;
  const ta=document.getElementById('ta');
  document.getElementById('cp').onclick=async()=>{ta.select();
    try{await navigator.clipboard.writeText(code)}catch(e){document.execCommand('copy')}
    document.getElementById('cp').textContent='已复制 ✓';};
  const cpm=document.getElementById('cpm');
  if(cpm) cpm.onclick=async()=>{ await copyText(all); cpm.textContent='已复制 ✓'; };
}
if(st.done) app.innerHTML='<h1 class="ok">你已经完成了</h1><div class="card"><p>谢谢，可以关闭页面。</p></div>';
else if(st.idx>0) item(); else intro();
</script></body></html>"""


def main() -> int:
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    tag = spec["tag"]
    pairs, key = [], {}
    for p in spec["pairs"]:
        # utf-8-sig：样本文件里有的带 BOM，直接 utf-8 读会在正文开头留一个
        # 隐形 U+FEFF，页面看起来像首行缩进，且偏移量整体错一位。
        pairs.append({
            "id": p["id"],
            "a": {"text": (ROOT / p["a"]["file"]).read_text(encoding="utf-8-sig", errors="replace").strip()},
            "b": {"text": (ROOT / p["b"]["file"]).read_text(encoding="utf-8-sig", errors="replace").strip()},
        })
        key[p["id"]] = {"a": p["a"]["arm"], "b": p["b"]["arm"]}
    data = {"tag": tag, "question": spec.get("question", "这两段里，哪一段更像是真人作家写的？"),
            "pairs": pairs}
    out = SITE / "eval" / tag
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False))
            .replace("__TITLE__", spec.get("title", "文字评读")), encoding="utf-8")
    KEYS.mkdir(parents=True, exist_ok=True)
    (KEYS / f"{tag}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    chars = sum(len(x["a"]["text"]) + len(x["b"]["text"]) for x in pairs)
    print(f"已生成 {out/'index.html'}（{len(pairs)} 组，约 {chars} 字）")
    print(f"链接：https://uniform-porpoise-d3eeynv71aaeb6f-1547367092.tcloudbaseapp.com/eval/{tag}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
