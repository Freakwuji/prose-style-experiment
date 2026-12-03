-- 2026-12-03：池页「理由标签」采集（用户 19:4x 拍板执行）
--
-- 背景：池票已出现饱和（v19 的 20 票全部选人类，中位用时 1.5–3.2 秒），
-- 选择题只剩 1 bit、没有方差；需要一步极低成本的理由归因，把「为什么一眼假」
-- 变成可计数的标签。用户明确要求「选完顺手勾一个」。
--
-- 一列即可：why 记一个标签（'排比堆叠' / '无主语' / '省虚词（着/了）' / '比喻怪' /
-- '逻辑断' / '说不清'），空串=没勾或跳过。与 note_a/note_b（逐段自由文字）互补：
-- 前者可计数、后者可解释。

alter table public.eval_answers add column if not exists why text;

-- 验证：
--   select column_name, data_type from information_schema.columns
--   where table_name='eval_answers' order by ordinal_position;
--
-- 统计口径（只作描述，不参与判决）：
--   select why, count(*) from eval_answers
--   where tag like 'pool_v%' and coalesce(why,'') <> '' group by why order by 2 desc;
