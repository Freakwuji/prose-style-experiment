# -*- coding: utf-8 -*-
"""建池·第四步：把 20 个变体渲染成静态页，外加一个按 uid 定变体的入口页（机制 A）。

为什么是「入口页 + 20 个静态变体」而不是前端现抽：
- 静态托管没有服务端，前端现抽就要把整个池（200 组、400 段）塞进一个页面，
  打开即全量下载、且任何人都能翻到别人的题；
- 变体方案下每个访问者只下载自己那 10 组（约 40KB），答案键仍在仓库里、不进前端。

变体 = `hash(uid) % 20`，同一浏览器刷新/重进仍是同一套题（可续答）；
`?again=1` 换 uid ⇒ 换一套题，用于同一人重测。

用法：python -X utf8 code/make_pool_page.py
输出：cloudbase/site/eval/pool/index.html、cloudbase/site/eval/pool/v01..v20/index.html
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from anno_ui import ANNO_CSS, ANNO_JS        # noqa: E402
from make_eval_page import HTML, cues_html  # noqa: E402

SITE = ROOT / "cloudbase" / "site"
SPECS = ROOT / "results" / "eval_specs"
KEYS = ROOT / "results" / "eval_keys"
LANDING = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>文字评读</title>
<style>
html,body{margin:0;height:100%;background:#fafafa;color:#1b1b1f;
font:16px/1.7 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
.w{max-width:560px;margin:0 auto;padding:56px 20px;text-align:center}
h1{font-size:20px;margin:0 0 10px}.m{color:#6b6b73;font-size:14px}
.btn{appearance:none;font:inherit;font-size:15px;padding:10px 18px;border-radius:10px;
border:1px solid #c9d6f0;background:#fff;cursor:pointer}
.btn:active{background:#e8efff}
</style></head><body><div class="w"><h1>文字评读</h1>
<p class="m" id="s">正在为你分配题目…</p>
<div id="pick" hidden>
  <p class="m">这次想做多少组？（挑一个就行，题目内容与难度一样）</p>
  <p><button class="btn" data-n="6">少 · 6 组（约 8 分钟）</button></p>
  <p><button class="btn" data-n="10">中 · 10 组（约 13 分钟）</button></p>
  <p><button class="btn" data-n="14">多 · 14 组（约 18 分钟）</button></p>
</div>
<p class="m">共 __NV__ 套题，每套最多 __NP__ 组。做完一套可以点「再来一套」，会换新的一套题；
同一设备重进还是当前这一套（没做完可以接着做）。</p>
<p class="m">不收集个人信息；只保存你的选择、划线点评与用时。</p>
</div><script>
const NV = __NV__, NP = __NP__;
function hash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0)}
const K='wf_pool_uid', RK='wf_pool_round', NK='wf_pool_n';
const q=new URLSearchParams(location.search);
let uid=localStorage.getItem(K);
if(!uid||q.get('new')==='1'){uid='p'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
  try{localStorage.setItem(K,uid)}catch(e){}}
let round=parseInt(localStorage.getItem(RK)||'0',10)||0;
if(q.get('again')==='1'){round+=1;try{localStorage.setItem(RK,String(round))}catch(e){}}
if(q.get('reset')==='1'){round=0;try{localStorage.setItem(RK,'0')}catch(e){}}
const chosen=parseInt(localStorage.getItem(NK)||'0',10)||0;
function go(){
  if(round>=NV){
    document.getElementById('s').innerHTML='你已经把 '+NV+' 套题都做完了，谢谢你。<br>'+
      '<a href="?new=1&reset=1">以新身份再来一轮</a>（换一个设备身份，用于重测）· '+
      '<a href="?choose=1">改做题量</a>';
    return;
  }
  const v=(hash(uid)+round)%NV+1;
  const nn=String(v).padStart(2,'0');
  document.getElementById('s').textContent='第 '+(round+1)+' / '+NV+' 套题（本次 '+chosen+' 组），正在进入…';
  location.replace('v'+nn+'/?again='+round);
}
if(q.get('choose')==='1' || !chosen){
  document.getElementById('s').textContent='答题前先挑个题量。';
  const box=document.getElementById('pick'); box.hidden=false;
  box.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>{
    try{localStorage.setItem(NK, b.dataset.n)}catch(e){}
    location.replace('?again=0');       // 选完进当前这一套
  });
}else{ go(); }
</script></body></html>"""


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", default="results/eval_specs", help="spec 目录")
    ap.add_argument("--glob", default="pool_v*.json", help="spec 文件名通配")
    ap.add_argument("--out", default="cloudbase/site/eval/pool", help="页面输出目录")
    a = ap.parse_args()

    specs_dir = ROOT / a.specs
    tags = sorted(p.stem for p in specs_dir.glob(a.glob))
    if not tags:
        raise SystemExit("!! 没有 %s，先跑 build_pool_specs.py" % a.glob)
    root = ROOT / a.out
    root.mkdir(parents=True, exist_ok=True)
    n_items = 0
    for tag in tags:
        spec = json.loads((specs_dir / (tag + ".json")).read_text(encoding="utf-8-sig"))
        pairs = []
        for p in spec["pairs"]:
            pairs.append({"id": p["id"],
                          "a": {"text": str(p["a"]["text"]).strip()},
                          "b": {"text": str(p["b"]["text"]).strip()}})
        data = {"tag": tag, "question": spec["question"], "pairs": pairs}
        html = (HTML.replace("__ANNO_CSS__", ANNO_CSS)
                    .replace("__ANNO_JS__", ANNO_JS)
                    .replace("__CUES__", cues_html())
                    .replace("__DATA__", json.dumps(data, ensure_ascii=False))
                    .replace("__TITLE__", spec["title"]))
        # 池页专属：完成页挂「再来一套」，让同一评者能连续做多套（人少时的补数据办法）
        html = html.replace("</body>", '<script src="again.js"></script></body>')
        out = root / ("v" + tag[-2:])
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(html, encoding="utf-8")
        n_items += len(pairs)

    (root / "index.html").write_text(
        LANDING.replace("__NV__", str(len(tags))).replace("__NP__", str(len(pairs))),
        encoding="utf-8")
    print("已生成 %d 个变体（%d 组）+ 入口页 → %s"
          % (len(tags), n_items, root.relative_to(ROOT)))
    print("链接：https://uniform-porpoise-d3eeynv71aaeb6f-1547367092.tcloudbaseapp.com/eval/pool/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
