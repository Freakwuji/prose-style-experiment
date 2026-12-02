Let me carefully parse this complex prompt. I need to write a ~1200 character Chinese sci-fi fragment.

Scene: geology institute specimen room, two people arguing over a rock core sample, whether to push a stratum's age back 200 million years; if pushed, three people's papers at the institute become invalid.

There are two conflicting constraint sets (looks like two versions merged). The later one (with 计数口径 dated 2026-12-02) says conflicts resolved by that counting section. Let me consolidate:

**Structure:**
- Total ~1200 Chinese characters.
- Paragraphs: first set says 9-11 paragraphs with 2-3 sentences each, blank line between paragraphs, no indent. Second set says 6-9 paragraphs, each 100-220 characters, don't one-sentence paragraphs, don't always use blank lines between paragraphs. These conflict. Hmm. The 计数口径 only addresses short sentences. For paragraphs... The later instructions (the second block) seem to be a revision. Actually the structure of the prompt: first block of constraints, then another block 【分段与篇幅】etc. It's ambiguous which takes precedence. Let me try to satisfy both as much as possible: 6-9 paragraphs, each 100-220 chars, 2-3+ sentences each. 1200 chars / ~150 per paragraph = 8 paragraphs. That fits both roughly (9-11 vs 6-9 — overlap at 9). Let me do 9 paragraphs of ~130 chars each. Actually 1200/9 ≈ 133 chars per paragraph, within 100-220. And 9 paragraphs with 2-3 sentences each fits the first set. Blank line between paragraphs — first set says always blank line; second says not always. If I do 9 paragraphs all separated by blank lines, that satisfies the first and partially violates the second ("段与段之间不要都用空行切开"). Hmm, conflicting. 

Given "一次成稿" and the impossibility of perfectly satisfying everything, I'll aim for something in the overlap: maybe 8-9 paragraphs, most separated by blank lines but a couple not... Actually in plain text output, paragraphs are inherently separated. "不要都用空行切开，连续推进的地方就让它连续" — in a chat output, consecutive lines without blank line would merge visually. I'll just use blank lines between all paragraphs; the first constraint set explicitly demands it, and it's the safer rendering. Actually wait — the second set is later in the prompt; typically later overrides. But the 计数口径 says "上面几处关于短句的说法来自不同轮次，会互相打架。按这一条数，与其余各条冲突时以这一条为准" — it only claims precedence for short-sentence counting. For paragraphs, no arbitration is given. I'll go with ~8 paragraphs, each 100-220 chars, 2-4 sentences each, blank lines between them. That's a reasonable middle ground.

**Sentence counts (per 计数口径):**
- 收口句 (paragraph-final sentences ≤8 chars, action or dialogue): ~1/3 of paragraphs. With 8-9 paragraphs, that's about 3 paragraphs ending with a short action/dialogue ≤8 characters. These don't count toward short-sentence quotas.
- Regular short sentences ≤9 chars: about 4 ("四个左右"). Of these, ≤5 under six characters. So I could have four short sentences ≤9 chars, some of them 2-3 character ones ("很静。" style). The 【短分句要回来】 says two-three character pauses should appear 4-5 times... wait: "全篇这样的短分句要有四五处" — but 计数口径 says short sentences ≤9 chars number "四个左右" and 六字以下不超过五个. Hmm, "两三个字的分句" — but it says 分句, which could be within a sentence (comma-separated), not necessarily standalone sentences! "允许出现两三个字的分句，用来顿一下" — a 分句 is a clause. So "很静。" as standalone counts as a short sentence; but a two-three character clause inside a longer sentence (e.g., "他把岩芯放回架上。很静。") — hmm. Let me re-read: "允许出现两三个字的分句，用来顿一下、抢一下节奏，比如「很静。」「他没动。」「雨停了。」" The examples are standalone sentences with periods. "全篇这样的短分句要有四五处，但不要连着三句都用短的。"

But 计数口径: "其余句子按普通句计：不超过九个字的算短句，四个左右；其中六字以下的不超过五个". So total short sentences (≤9 chars, excluding 收口句) should be about 4, and of those ≤6 chars at most 5 (which is not binding if only 4 total). But 【短分句要回来】 wants 4-5 instances of 2-3 char sentences. 4 short sentences total, all of which could be 2-3 chars? That satisfies both: "四个左右" short sentences, each being 2-3 characters. Hmm but "两三个字的分句要有四五处" — 4 instances works for "四五处" (four or five). OK plan: exactly 4 standalone short sentences of ≤9 chars (some 2-4 chars like "很静。"), plus 3 收口句 ≤8 chars.

Wait, also first constraint set: "整段写二十五到三十句。其中四句是短句，每句不超过九个字，单独成句。" — 25-30 sentences total, 4 short. With ~1200 chars and ~27 sentences, average ~44 chars per sentence. That's consistent with "四十字以上四五句，六十字以上四到六句" hmm wait second set says 六十字以上长句大约 6 个. And 计数口径 says "长句照旧：四十字以上四五句，六十字以上四到六句". Confusing. Let me just aim: total ~26-28 sentences; 4 short (≤9 chars); ~5-6 long sentences ≥40 chars (a few ≥60); rest medium (10-39 chars). Also "不要连着三句的长短都差不多" — vary lengths.

Hmm, wait: 计数口径 says "四十字以上四五句，六十字以上四到六句" — that reads as: 40+ char sentences: 4-5 of them; 60+ char sentences: 4-6 of them?? That's contradictory (60+ ⊂ 40+, so 40+ ≥ 60+ count). Maybe it means: 40-60 char sentences: 4-5; 60+: 4-6. Total long: ~9-11. Earlier first set: "另外五句是长句，每句四十字以上" — 5 long sentences 40+. Second set: "六十字以上的长句大约 6 个". So combined interpretation: about 5-6 sentences of 40+ chars, of which... ugh. Let me just do: ~6 sentences ≥40 chars, of which ~4-5 are ≥60 chars? That seems a lot of very long sentences for 1200 chars. 6 sentences × 60 = 360 chars, plus 4 short × 4 = 16, remaining ~17 sentences × ~48 avg = 816. Total ~1190. Plausible actually.

Let me settle: 
- Total sentences: ~26-28.
- Short (≤9 chars, standalone, not 收口): 4, e.g., "很静。" "他没动。" type plus a couple of ~7-9 char ones.
- 收口句: 3 paragraphs (out of ~9) end with ≤8-char action or pure dialogue.
- Long: ~5-6 sentences ≥40 chars, of which ~4 ≥60 chars.
- Rest: medium 10-39 chars.

**Character count:** ~1200. Chinese chars. I'll aim 1150-1300.

**Dialogue:** quoted dialogue should be 12-18% of total text. 1200 × 0.15 ≈ 180 chars in quotes. So maybe 6-8 short dialogue lines totaling ~180 chars. Note: 收口句 can be pure quote ≤8 chars.

**Forbidden words:** 灯、灯光、光柱、光、影子、影、灰尘、尘、灰、嗡鸣、风扇、闪烁、忽明忽暗. So no 光 at all (careful: 光 appears in many words — 时光, 目光, 光谱! I must avoid 光谱... hmm, geology... I can use 波谱? Or avoid. Also 白光 etc. And 影 — 影响? "影" as a character — the list says 影子、影 — presumably the character 影. To be safe avoid 影响, 电影 etc. And 灰 — 灰岩! Limestone is 灰岩 or 石灰岩 — can't use. Avoid. 尘 — avoid 尘埃. Also careful with 灰白, 银灰. And 得 — only in 觉得、记得、值得、得到、得意. Watch out: 觉得 is allowed. But "得" in e.g. "得出" — hmm, 得出 is not in the allowed list (觉得、记得、值得、得到、得意). 得出结论 — avoid; use "推到" or "下结论". Also 总得, 显得 — avoid 显得. 记得 allowed. 

Also "把" sentences max 3. Use 被 or direct VO.

Avoid 「不是……，是……」structure.

Avoid 「……的那X」structure — e.g., "他说的那句话" forbidden; write "他说的话" or "那句话". So avoid 的+那+measure word after a clause. Simple: avoid "的那" sequence entirely.

Avoid "动词/形容词 + 得 + 补语": no 得 as complement particle.

Avoid 比喻 hanging behind with 得像 — instead use 像 at sentence start or no simile.

**分句交界处 beginnings:** Of ~10 clause boundaries: ~2 start with pronouns (他、它、这、那、其), ~1 with conjunction (但、于是、所以、不过、而), 6-7 with nouns/verbs/numerals etc. Function words sparse overall. Also: the noun at the end of previous clause must not begin next clause; the last character/word of previous clause must not appear in first four characters of next clause; can't bridge with 而/但/于是 or 那/这 + it.

Hmm, this is about 分句 (clause) boundaries — within sentences separated by commas. With ~26 sentences and many multi-clause long sentences, there are many clause boundaries. The rule says "十个分句交界的地方" — sample ten boundaries: 2 pronoun-starts, 1 conjunction-start, 6-7 noun/verb starts. So keep conjunctions (但、于是、所以、不过、而) rare at clause starts — about 1 per 10 clause boundaries. If I have ~50 clause boundaries, that'd allow ~5 conjunction starts. But "虚词不要密集出现，通篇看下来虚词占的比例要低" — keep function words low overall. I'll minimize 但/而/于是/所以 starts, use maybe 2-4 total across the piece, and plenty of noun/verb starts. Avoid starting clauses with pronouns too often (~1 in 5).

Also no 顶针 across clause boundaries (repeating previous clause's final noun at next clause start) — and even the final char of previous clause can't appear in first 4 chars of next clause.

**定语:** 8-10 instances of a noun preceded by two consecutive 的 with 3-8 chars between them, unbroken. Pattern: [X的][3-8字]的[名词]. E.g., "他从舱里带出来的那本旧册子" — wait that has 的那本 — "带出来的那本旧册子": 出来的 + 那本旧册子. Hmm, but "的那" is forbidden by later rule! The example given in the prompt itself uses 那本. The later rule forbids "……的那X". So my double-的 constructions should avoid 那 in the middle. E.g., "柜子里躺了三十年的岩芯" — no. Need: X的 + [3-8 chars] + 的 + noun. Examples:
- "老周用铅笔敲着的那个托盘" — has 那个, risky. Avoid 那.
- "他手里攥着的半截标签" — "手里攥着的" (4 chars between? 攥着的 is... let me count: 他[手里攥着]的半截标签: first 的 after 手里攥着, then 半截标签. Pattern: ...攥着的半截标签 — only one 的. Need TWO 的: "他从野外背回来的那袋样品" — 背回来的 + 那袋样品 — contains 的那. Avoid.
- "所里订了十年的老章程" — 订了十年的... hmm "所里订了十年的老章程": 的 after 所里? "所里订了十年的" — first 的 is after 十年: 所里订了十年的老章程 = [所里订了十年]的[老章程] — only one 的. I need two 的: [A]的[BBBB]的[N]. E.g., "他导师留下的那台显微镜" — 留下的 + 那台 — 的那 again. Use without 那: "他导师留下的老式显微镜"? That's [他导师留下]的[老式显微镜] — one 的. 

Let me construct properly: two 的 with 3-8 chars between them:
- "从震旦纪一直压到今天的这层页岩" — contains 的这 — allowed? The forbidden is "的那X" specifically ("……的那X"这种结构). "的这" isn't listed... but risky. The rule: 不要写「……的那X」这种结构（例如「他说的那句话」）. It's about 的那. 的这 seems fine but to be safe maybe avoid too? Hmm, "这" as demo pronoun starting a clause is allowed (他、它、这、那、其). I'll allow 的这 occasionally but prefer avoiding.
- "他们两个人争了一下午的这条界线" — 的这 again.
- Without demonstratives: "抽屉最底层压着的几页原始记录": [抽屉最底层压着]的[几页原始记录] — one 的. Need: "老陈锁在抽屉里的那几页底稿" — 的那. Hmm.
- "他师父当年手绘的一整套剖面图": [他师父当年手绘]的[一整套剖面图] — one 的. Need two 的: "他师父当年在秦岭手绘的一整套剖面图" — still one 的 (after 手绘). Wait no: "他师父的当年..." no. Pattern requires two 的: e.g., "地质所的地下室里堆着的岩芯" — [地质所]的[地下室里堆着]的[岩芯]: two 的, 6 chars between (地下室里堆着). 
- "老周的指纹按在上面的登记表" — [老周的指纹按在上面]的[登记表]: 的 + 6 chars + 的. 
- "柜子最里头躺了十年的玄武岩" — one 的.
- "他揣在白大褂口袋里的放大镜": [他揣在白大褂口袋里]的[放大镜] — one 的. Need two: "他插在口袋里的那面放大镜" — 的那. "白大褂口袋里插着的放大镜" — one 的. Hmm: "白大褂的口袋里插着的放大镜" — [白大褂]的[口袋里插着]的[放大镜] — two 的, 5 chars between (口袋里插着). 

OK so double-的 pattern: [NP1]的[3-8字修饰]的[N]. Like "地质所的地下室里堆着的岩芯". Let me make 8-10 of these:
1. "标本间的铁架子上摆着的岩芯" — [标本间]的[铁架子上摆着]的[岩芯]. ✓ (铁架子上摆着 = 6 chars)
2. "老周的指节敲着的托盘" — [老周]的[指节敲着]的[托盘] — 指节敲着 = 4 chars ✓. Hmm "敲着的托盘" sounds odd. "老周的手指压着的标签" ok.
3. "他师父留下的..." need two 的: "他师父在秦岭留下的手绘图" — one 的. "他师父的秦岭手绘剖面图"? awkward. "他师父当年留下的那批手绘图" — 的那. Try: "老所长签过字的报废单" — [老所长]的? no: "老所长签过字的报废单" one 的. "抽屉里的老所长签过字的报废单" — [抽屉里]的[老所长签过字]的[报废单] — two 的 ✓ 6 chars between.
4. "柜子最下层码着的样品箱" — [柜子]的? "柜子的最下层码着的样品箱": [柜子]的[最下层码着]的[样品箱] ✓.
5. "报告的最后一页盖着的章" — [报告]的[最后一页盖着]的[章] hmm.
6. "岩芯的中段嵌着的一线白色" — [岩芯]的[中段嵌着]的[一线白色]? "嵌着的" weird. "岩芯中段嵌着的一线白色" one 的. "岩芯的中段那一线白色"... Let me do "切面上斜着的矿脉"? Eh.

Alternative pattern: [VP]的[X]的[N]: "从寒武纪一直压到今天的这层泥岩" — [从寒武纪一直压到今天]的[这层泥岩] — one 的... wait "压到今天的" then 这层泥岩 — that's 的+这层泥岩, one 的 total? "从寒武纪压到今天的这层泥岩": 的 after 今天, then 这层泥岩. Only ONE 的. Hmm I keep making one-的. Two 的 means like "A的BBBB的N":
- "地质队的仓库里睡着的半箱底稿" — [地质队的][仓库里睡着]的[半箱底稿]: 的(1) 仓库里睡着(5字) 的(2) ✓
- "他导师的名字签在末尾的论文" — [他导师的名字签在末尾]的? no wait: "他导师的名字签在末尾的论文" = [他导师]的名字[签在末尾]的论文 — two 的, between them "名字签在末尾" (6 chars)