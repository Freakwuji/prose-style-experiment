-- 人评页「划线点评」落库结构（2026-12-03 起生效）
--
-- 环境：uniform-porpoise-d3eeynv71aaeb6f（CloudBase 个人版 / PostgreSQL 17 / ap-shanghai）
-- 权限模型：浏览器侧只走**匿名登录**（auth.config.anonymous_login = 1），
--           对 anon 只开 INSERT，不开 SELECT/UPDATE/DELETE —— 评者写进去，读不出来。
--
-- 应用方式（CLI 已登录时）：
--   tcb db execute --sql "<下面每条语句各跑一次>"
-- 注意：tcb db execute 一次只吃一条语句。

create table if not exists public.eval_annotations (
  id          bigserial primary key,
  tag         text not null,          -- 页面 tag：h3c / h5a / pilot …（人评轮次）
  uid         text not null,          -- 评者匿名 uid（页面生成，不含个人信息）
  item        text,                   -- 题号：p1 / q1
  side        text,                   -- 甲 / 乙 / 0..3（四选一的位次）
  start_off   int,                    -- 选中片段的起始字符偏移（从 0 起）
  end_off     int,                    -- 结束偏移（半开区间）
  sent_idx    int,                    -- 旧字段（v2 整句版句序号）；v3 起写 null
  sent_text   text,                   -- 选中的原文（页面截断 300 字）
  comment     text,                   -- 想法；仅划线时为 null
  kind        text default 'comment', -- comment / mark
  created_at  timestamptz default now()
);

-- v3（选中字句版）补列；老环境按需执行
-- alter table public.eval_annotations add column if not exists start_off int;
-- alter table public.eval_annotations add column if not exists end_off int;

alter table public.eval_annotations enable row level security;

-- 只允许匿名用户写入；读由后台凭据（CLI / 控制台）做。
create policy anon_insert on public.eval_annotations
  for insert to anon with check (true);

grant usage on schema public to anon;
grant insert on public.eval_annotations to anon;
grant usage, select on sequence public.eval_annotations_id_seq to anon;

-- 取数（开发机 / 分析脚本用）：
--   select tag, count(*) from public.eval_annotations group by 1 order by 1;
--   select uid, item, side, start_off, end_off, sent_text, comment
--     from public.eval_annotations where tag = 'h3c' order by created_at;

-- ===== 判断（2026-12-03 追加，与点评分开一张表）=====

create table if not exists public.eval_answers (
  id          bigserial primary key,
  tag         text not null,
  uid         text not null,
  item        text,                   -- 题号：p1 / q1
  pick        text,                   -- 甲 / 乙 / 规范序号
  ord         int,                    -- 展示顺序（甲乙是否翻面）
  ms          int,                    -- 答题用时（毫秒）
  note        text,                   -- 旧字段：整题一句备注（v2 前）
  note_a      text,                   -- 甲段段评
  note_b      text,                   -- 乙段段评
  created_at  timestamptz default now()
);

-- v3.1 起每段一个段评框；老环境补列：
-- alter table public.eval_answers add column if not exists note_a text;
-- alter table public.eval_answers add column if not exists note_b text;

alter table public.eval_answers enable row level security;
create policy anon_insert_ans on public.eval_answers for insert to anon with check (true);
grant usage on schema public to anon;
grant insert on public.eval_answers to anon;
grant usage, select on sequence public.eval_answers_id_seq to anon;

-- 取数：
--   select tag, uid, item, pick, ord, ms from public.eval_answers order by created_at;
-- ===== 去重护栏（2026-12-03）=====
-- 旧版客户端升级后会补发，重复行靠唯一索引挡住；dbsync 把 duplicate 当成功处理。
create unique index if not exists ux_eval_annotations
  on public.eval_annotations (tag, uid, item, start_off, end_off, coalesce(comment, ''));

create unique index if not exists ux_eval_answers
  on public.eval_answers (tag, uid, item);
