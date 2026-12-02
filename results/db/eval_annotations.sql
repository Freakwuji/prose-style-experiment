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
  sent_idx    int,                    -- 句序号（从 0 起，页面断句规则决定）
  sent_text   text,                   -- 原句（页面截断 300 字）
  comment     text,                   -- 想法；仅划线时为 null
  kind        text default 'comment', -- comment / mark
  created_at  timestamptz default now()
);

alter table public.eval_annotations enable row level security;

-- 只允许匿名用户写入；读由后台凭据（CLI / 控制台）做。
create policy anon_insert on public.eval_annotations
  for insert to anon with check (true);

grant usage on schema public to anon;
grant insert on public.eval_annotations to anon;
grant usage, select on sequence public.eval_annotations_id_seq to anon;

-- 取数（开发机 / 分析脚本用）：
--   select tag, count(*) from public.eval_annotations group by 1 order by 1;
--   select uid, item, side, sent_idx, sent_text, comment
--     from public.eval_annotations where tag = 'h3c' order by created_at;
