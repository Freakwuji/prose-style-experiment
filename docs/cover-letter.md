# Cover letter（B 线·判官侧）

> 用法：投稿时改四处——收件人/刊名（第 1 段）、栏目 `[TARGET_VENUE_AND_TRACK]`、仓库地址与 tag（§Data and code availability）、预印本 DOI `[PREPRINT_DOI]`。
> **词数硬约束 ≤600 词**（`code/qq_paper_struct_check.py` S10 会数）。中文版附在文末，供内部核对用。

---

Dear Editors,

We submit for your consideration the manuscript **"Banning Metaphor (and Its Bundled Rewrites) Makes Machine Text
Easier to Spot: On a Single Flash-Class Judge, Stock-Phrase Vehicles Yield the Largest Within-Window Effect."**

**What the paper asks.** Whether a text's *figurative* surface — how many metaphors it carries, and whether they are
stock phrases or specific ones — changes an LLM judge's ability to tell machine-written from human prose. This is
a question about **the judge's readings**, not a property of the text.

**What it finds, in one paragraph.** In a forced-choice (2AFC) design on Chinese science-fiction shorts
(8 batches, 19,200 judgments in total; the headline comparison pools three batches, 7,200 judgments), a
prompt-level intervention that bans metaphor — together with the rewrites it
drags along — raises detection accuracy by **+0.0911** (cluster 95% CI +0.0633 to +0.1200; two-way +0.0563 to
+0.1308). Length-matched removal of metaphor alone gives only +0.0350 (+0.0025 to +0.0667). The largest effect in
any single stimulus window is not *whether* metaphors are present but *which*: replacing vehicles with a few stock
templates lifts accuracy from 0.6367 to **0.7683**, Δ **+0.1317** (+0.1033 to +0.1608 and +0.0883 to +0.1767).
This direction matches Quinn (2026) at the stock-vehicle layer; we do not claim construct equivalence.

**Why it is not an incremental addition.** (i) The design is **pre-registered for 14 of the 20 criteria we report** (the other 6 are post-hoc and
labelled as such), and **13 of the 20 failed**, all 13 printed in the main text with their thresholds. (ii) We publish a **judge-health diagnostic**
(`code/qq_judge_health.py`) that shows the widely used "two presentation orders agree" statistic is an *identity*
in this design and therefore cannot be evidence; on that basis our second judge is reported as **undecidable rather
than null**. (iii) We ship the **per-judgment raw records** (19,200 + 1,080 calls) so that every Δ and both
intervals can be recomputed from choices rather than trusted from a table. The contribution is that combination —
falsifiable manipulation, published failure ledger, identity-level correction — not any single number.

**Why it matters.** LLM judges now score style, authorship and translation quality. If banning metaphor moves
such readings by nine points in a forced choice, then any style-sensitive evaluation that ignores figurative
language is measuring something confounded, and needs a manipulation check of this kind.

**Fit.** We see this as a methods-and-measurement paper for readers who use LLM judges to evaluate style or
authorship, and for readers who work on machine-text detection. [TARGET_VENUE_AND_TRACK]

**Data and code availability.** All code, per-judgment records, tables and appendices are in the repository
(`[REPO_URL]`, tag `[TAG]`); the appendix contains a **full 120-item table** of every manipulation, not a curated
sample. Human reference excerpts are not redistributed (copyright); we ship derived stylometric features and
SHA-256 fingerprints so that any reader holding the same editions can reconstruct the exact inputs.

**What we do not claim.** A single judge (`deepseek-flash`); no cross-judge robustness; no equal-strength control
arm, hence the C axis's independent contribution is **not identified**; the strongest arm is a **compound**
manipulation (vehicle genericization plus an inseparable drop in semantic fit) and is reported as such in the abstract
and the conclusion. We would rather have the reader discount us correctly than
over-credit us.

An earlier version will be posted as a preprint (Zenodo, `[PREPRINT_DOI]`) under the code tag; the
manuscript is not under consideration elsewhere.

Thank you for considering the manuscript.

Sincerely,
[AUTHOR_NAME] on behalf of the authors

---

## 中文对照（内部核对用，不随投稿发出）

同上七段（问题／发现／为何非增量／为何重要／定位／数据可得性／不主张）：① 问的是**判官的读数**会否随比喻变化，不是文本属性本身；② 一段话讲完三个效应量与两个 CI；
③ 不是增量：20 条判据过 2 条（真预注册只过 1 条）且**全部失败项写在正文**、判官体检证明「两顺序一致」是恒等式、
逐次判定原始记录全公开；④ 定位为方法/测量类论文；⑤ 数据与代码可得性（附录含 **120 篇全表**，人类参照只发派生量＋指纹）；
⑥ 明确不主张：单判官、无跨判官稳健、无等强度对照臂、最强臂是**复合操纵**。

> ⚠️ 投稿前必改：`[AUTHOR_NAME]`、`[TARGET_VENUE_AND_TRACK]`、`[REPO_URL]`、`[TAG]`、`[PREPRINT_DOI]`（以 `preprint/PLACEHOLDERS.md` 的 6 条为准；`[AFFILIATION]` 只在著录项里用）。**任何一处留占位符都不许发。**
