// gen.workflow.mjs — S4 生成编排（24 份样本 = 4 臂 × 2 场景 × 3 重复）
// 用 workflow 工具时把本文件内容作为 script 传入，args = {items: [...]}（见 results/meta.json）。
// 约定：脚本本身不读盘（workflow 无 fs），落盘由每个子 agent 完成。

const items = (args && args.items) || [];
if (items.length === 0) throw new Error('args.items 为空：请把 results/meta.json 的 items 传进来');

phase('生成');
log(`共 ${items.length} 份样本，臂=${[...new Set(items.map(i => i.arm))].join('/')}`);

const results = await parallel(items.map((it) => async () => {
  const out = await agent(
    [
      '你是一次小说写作实验的执行者。严格按文件里的提示词生成，不要改动提示词，不要加任何额外要求。',
      `第一步：用 read 工具读取 ${it.prompt_file} 的全文，这就是你收到的全部任务。`,
      '第二步：完全按该提示词的指令写作。',
      `第三步：用 write 工具把生成的正文原样写入 ${it.sample_file}。文件里**只能有正文**：`,
      '不要写"以下是正文"、不要加标题、不要加 markdown 标记、不要加任何说明、不要写你的思考过程。',
      '第四步（可选自检）：确认文件非空且长度在 500–2000 字之间；若不足 500 字，重写一次再落盘。',
      `完成后只返回一行 JSON：{"id":"${it.id}","chars":<写入的汉字数>,"ok":true}`,
      '如果无法完成，返回 {"id":"' + it.id + '","ok":false,"error":"原因"}，并且不要写任何占位内容。',
    ].join('\n'),
    { label: it.id, phase: '生成' }
  );
  return out;
}));

const flat = results.filter(Boolean).map((r) => {
  if (typeof r === 'string') {
    try { return JSON.parse(r.trim().split('\n').pop()); } catch { return { raw: r.slice(0, 200), ok: false }; }
  }
  return r;
});

const okCount = flat.filter((r) => r && r.ok).length;
log(`完成 ${okCount}/${items.length}`);
return { requested: items.length, ok: okCount, results: flat };
