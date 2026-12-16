# How many tokens desk.py saves

15 Dec 2026. The "before" numbers come from the real log of our earlier application sessions (802 Claude calls,
30 Nov to 15 Dec). The "after" numbers come from running desk.py today on the same sheet and 8 real postings.

## Short answer

- **Single steps cost 80-99% fewer tokens.** Deciding what to apply to, reading a posting and recording the result
  are now a few hundred tokens each, down from thousands.
- **A whole batch costs about 87% less, but only if each batch starts in a fresh Claude session.** The applying
  itself (filling forms in Chrome) still costs about the same, because the browser has to show me the form.
- **In the same long chat, the saving is only about 3%.** The cost there is the history, not the steps.
- **Manual mode costs 0 tokens.**

## Step by step (measured)

Tokens are converted from characters at 2.38 characters per token. I measured that ratio from 73 steps in our own log.

| Step | Before | With desk.py | Saving |
|---|---|---|---|
| Know what's left, pick 8 (old: read every to-apply row of the sheet, 60 rows) | 9,867 | 407 (`next -n 8`) | 96% |
| Read one posting (Chrome page text, average of 9 real reads) | 2,958 | 550 (`brief`) | 81% |
| Read one posting (full page text, same 8 postings) | 5,133 | 550 (`brief`) | 89% |
| Look up a form answer (old: the skill's answer list) | 1,492 | 7 (`answers ctc`) | ~100% |
| Record an application (old: a Python script to edit the sheet, average of 7) | 437 | 42 (`mark`) | 90% |
| One screenshot to check a form | 580 (full size, measured) | ~145 (half scale) | 75% |
| Skip a closed or fee-charging posting | a full Chrome visit, about 4,750 | 550 (`brief` only) | 88% |
| Skill instructions, once per session | 1,492 | 2,053 | **+38%** (it's longer now) |

## A whole batch of 6 applications

Base: the 8 Dec session (6 applications, 70 Claude calls). It's the cleanest applying session we have.

| | Tokens processed | Per application |
|---|---|---|
| Before: measured, 8 Dec | 60.6 million | 10.1 million |
| desk.py, same long chat | 60.4 million (estimate) | 10.1 million |
| desk.py, fresh session | 7.6 million (estimate) | 1.3 million |

The 30 Nov - 1 Dec session (30 applications plus the searching and resume work) came to 8.4 million per application.

### Why the long chat barely improves

Every Claude call re-reads the whole conversation. On 8 Dec the conversation was already about 824,000 tokens long
before the first application, so each of the 70 calls re-read about 865,000 tokens. The steps themselves only added
about 13,500 tokens per application:

- about 6,500 of my own reasoning and writing;
- about 4,750 of browser output: pages loading, clicks, waits, upload confirmations;
- about 2,300 of everything else.

desk.py makes that small part smaller. The 824,000-token history it can't touch.

### Why a fresh session saves 87%

Before, the history *was* the memory: the rules, your answers, what you'd applied to. Starting over meant losing all
of that. Now it all lives outside the chat:

- the sheet, read through desk.py;
- `answers.json`;
- the `internship-desk` skill.

So a new session starts at about 70,000 tokens instead of 824,000, and it knows everything.

## Assumptions in the "after" estimates

- The 6-application batch keeps the same number of Claude calls (70) and the same amount of my own writing as 8 Dec.
  Both are probably lower now, so the estimate leans cautious.
- Browser output is taken as 25% lower than 8 Dec. That's because of the new rules: no waits or page reads,
  screenshots at half size. Navigation and clicks still show the page, so most of it stays.
- Fresh-session start = the first call of our real session (67,927 tokens) plus the new skill.
- Most tokens processed are cache reads, which count for much less than fresh tokens. The share of fresh tokens
  drops by about the same amount: from 859,000 to about 148,000 for the batch.

## How to get the saving

1. Start each batch in a **new** Claude Code session and say "next batch". Don't continue a long old chat.
2. Let me skip postings straight from `desk.py brief` (closed, fee, PRO-only) without opening them.
3. When usage is low or gone, use the dashboard's **Apply** tab: same queue, same answers, no tokens.

After the next real batch, these estimates can be swapped for measured numbers from that session's log.
