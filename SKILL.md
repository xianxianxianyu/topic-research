---
name: topic-research
titleZh: 深度主题调研
shortDesc: 证据落盘、引用可回查的深度主题调研
author: xianxianxianyu
description: "Research a topic across the web, papers, and code, keep the evidence on disk, and write a cited Markdown report file (quick or deep). Accepted materials must match the topic AND be frontier, practical (deployable, used), or high-performance (benchmarked). Use for 调研 / 深度调研 / 写综述 / 收集资料 / 找论文和实现 / survey a topic / find the best approaches, tools, or papers on X. Ships stdlib-only CLIs: retrieval over Parallel, Exa, DeepSeek, OpenAlex, alphaXiv, Semantic Scholar, arXiv, Hugging Face, GitHub, grep.app, and Hacker News, plus a run directory with an evidence log, citation check, and report rendering."
---

# Topic research

Turn a research request into a Markdown report file. The report is the deliverable; the chat reply is only its path, the 3–6 conclusions that matter most, and the main limits and gaps. Never paste the report body into the chat: that is where most of what was collected gets lost.

Information is lost at three hand-offs, and the workflow is built around them: evidence that no longer fits the context, sub-agents summarizing to the main agent, and one-shot writing from compressed notes. So evidence goes to disk with quotes and locators as soon as it is read, the outline is a map from questions to evidence, writers read files rather than the conversation, and citations are checked against the stored quotes.

Two scripts in `scripts/` ([`scripts/research.py`](./scripts/research.py) and [`scripts/report.py`](./scripts/report.py)), plain `python3` 3.9+, no installs, one JSON object per call. They run under Antigravity, Claude Code, omp, or a shell.

```bash
R="python3 <this skill's directory>/scripts/research.py"   # retrieval: web, fetch, papers, pdf, repos, repo, usage, hn, ledger
P="python3 <this skill's directory>/scripts/report.py"     # run directory: init, source, evidence, check-outline, check, render
$R doctor                                                  # which providers have keys / work right now
```

Don't use your runtime's built-in web search as evidence: omp's `web_search` cuts snippets at 240 characters, and others return model summaries. Use `research.py web` excerpts, or `fetch` the page.

## Run directory

`$P init "<topic>" --request "<the user's words>" --tier quick|deep` creates `<base>/<YYYY-MM-DD>-<slug>/` (add `--searches N --reads M` when the user set a budget). The base is `--base`, else `$TOPIC_RESEARCH_DIR`, else `~/Documents/research`, else `./research`. Every stage reads and writes files here; nothing a later stage needs may live only in the conversation.

| File | Written by | Content |
|---|---|---|
| `brief.md` | you, step 1 | request verbatim, tier, scope, budget, the questions Q1…Qn the report must answer |
| `raw/` | `research.py --save` | full search results and reads; also put `--from` batch files here |
| `sources.jsonl` | `$P source` | one line per source (deduped by URL identity: id S1…, title, kind, date, family, raw path relative to the run directory). Register a work's main page; other pages of the same work get the same `--family` |
| `evidence.jsonl` | `$P evidence` | one line per quote: id E1…, source, the source's own words, locator, claim, conditions, question, stance |
| `notes/` | you or workers | longer per-paper or per-slice notes; `notes/plan/` stores Stage 1 view drafts, Judge baseline, and Critic report |
| `analysis.md` | you, step 7 | per question: answer, evidence ids, conflicts and why, conditions, unknowns; your inferences marked |
| `outline.md` | Stage 1 → step 8 | dynamic blueprint: born from multi-perspective exploration (4-block spec + leads), then bound to `[E#]` evidence ids, arguments, gaps, and length range in step 8 |
| `draft.md` | writers, step 9 | the report text with `[E12]` citations |
| `audit.md` | reviewer, step 10 | semantic citation review, counter-evidence, gaps, dead ends, spend |
| `report.md` | `$P render` | the deliverable: numbered references and a generated reference list |

`$P source` and `$P evidence` append under a lock, so parallel workers share one log and ids stay unique. Both take `--from FILE` (JSON Lines) to add many records in one call, and `--quote -` reads a long quote from stdin. `render` numbers sources in order of first citation: all evidence ids from one source share its number, and the reference list shows the locators used.

## Tiers and budgets

| | quick | deep (default) |
|---|---|---|
| Use when | one clear question, a materials list, or the user wants it fast | a survey, a design decision, or several sub-questions |
| Searches / reads | ≤ 20 / ≤ 10 | ≤ 40 / ≤ 25 |
| Writing | one writer pass from `analysis.md` | section by section (step 9) |
| Review | `check` + review of key numbers and recommendations | `check` + full semantic review + counter-evidence pass |

Searches count each `web` query string plus each `papers` / `repos` / `hn` call; reads count each `fetch` URL plus each `repo` and `pdf` call; `paper` and `usage` enrichment ≤ 10 each. A "read" means the parts that matter were read from the source itself (a full page, the relevant PDF pages, a README); say in the method section what was read in full and what only in excerpts. Raise a budget only when a must-answer question still has no evidence. `init` prints the run's start time: `$R ledger --since <started>` gives this run's counts and estimated spend (list prices; with keys about $0.05 per topic for search, plus model tokens; other work on the machine after that time is included). Keep room for one gap round.

**Keep JSON out of your context.** Always pass `--save <run>/raw/<step>.json --brief`: the full result goes to disk, and stdout carries 300-char snippets. Open the saved file (or `jq` it) only for items you shortlist.

## Workflow

1. **Scope.** `$P init`, then fill `brief.md`: the problem or task, the technical object, hard constraints (environment such as Mac or a CPU VPS, date window, license, language, scale or latency target), exclusions, and the questions Q1…Qn the report must answer. Ask the user only if an ambiguity would change what gets accepted; otherwise state your reading in the brief and proceed.

2. **Explore & dynamic outline (multi-perspective).** Explore before committing to a fixed outline so deep retrieval does not miss mainstream routes or counter-evidence:
   - **Antigravity runtime (recommended)**: run `run_workflow` with `ScriptPath="<this skill's directory>/scripts/explore_plan_workflow.py"` and `Args={"run_dir": "$D", "tier": "quick|deep"}`. It runs 2 (`quick`) or 3 (`deep`) isolated orthogonal explorers (`前沿机制与论文` / `工程实现与基准成本` / `反证与失效边界`, adapted to the topic) with light `research.py` searches and single-view fault tolerance → a search-enabled **Judge** merges candidates into `outline.md` (following [`references/outline-spec.md`](./references/outline-spec.md)) → deterministic `$P check-outline $D` with local repair/fallback → (`deep` default) 1-round independent **Critic** `HP1/HP2` gap check with automatic rollback to `notes/plan/judge-baseline.md` if revision loses baseline entities/URLs or drops an `HP#`.
   - **Other runtimes (Claude Code / omp / shell)**: run 2–3 isolated sub-agents (or sequential perspective passes) with 2–4 light `research.py` queries each into `notes/plan/view-*.md`, merge via a search-enabled Judge pass into `outline.md`, and verify with `$P check-outline $D` (plus optional `--critique notes/plan/critic.md --baseline notes/plan/judge-baseline.md`).
   - **Leads are not evidence**: URLs in Stage 1 `来源线索 / Source Leads` are fetch targets for Step 3–5, never final citations; keep `[E#]` out of `outline.md` until evidence is recorded.

3. **Round 1: retrieve.** Derive 3–6 complementary sub-queries per question from `outline.md`'s `研究问题`, `必需实体 / 案例`, and `来源线索` (canonical terms + synonyms, EN/ZH, flagship method/model names, benchmarks, and deployment/counter-evidence angles), plus one `--objective` sentence for Parallel ranking and excerpts. `-n` counts per query string, so one `web` call carries all sub-queries (keyed Parallel serves them in one ranked request with a capped total; when a warning says so, split the strings over several calls):
   ```bash
   $R web "<q1>" "<q2>" "<q3>" --objective "<objective>" --after <window start> -n 8 --save $D/raw/web1.json --brief
   $R papers "<term>, <term>, <term>" --objective "<what a qualifying paper shows>" --source all --after <window start> -n 20 --save $D/raw/papers.json --brief
   $R repos "<core query>" --pushed-after <recent date> -n 10 --save $D/raw/repos.json --brief
   $R hn "<core query>" --after <window start> --save $D/raw/hn.json --brief   # optional: practitioner signal, counter-examples
   ```
   These can run concurrently (arXiv and Semantic Scholar rate limits are shared through a lock file). For hard or rare questions add `--mode advanced` (needs a Parallel key). Use `--category paper|github` for paper- or code-heavy topics, `--provider deepseek` for Chinese-language sources. `papers` takes comma-separated terms: alphaXiv uses up to 4 as exact keywords plus `--objective` as the semantic question; `--difficulty 1-10` (default 3) buys alphaXiv more follow-up rounds, so raise it only in the gap round.

4. **Candidate pool.** Merge into works: dedupe by canonical id (DOI > arXiv > repo > canonical URL); a paper, its repo, model, blog post, and benchmark entry are one work. Drop R ≤ 1 using titles and abstracts ([`references/rubric.md`](./references/rubric.md)). Keep 10–20 candidates (quick) or 20–40 (deep); fewer is fine when the field is small.

5. **Read, and record evidence as you read.** Read the top candidates in full:
   - papers: `$R pdf <arXiv id> "<question>" "<question>" … --save $D/raw/pdf-<id>.json` (alphaXiv) returns only the relevant pages, page-numbered; put every question about one paper into one call. Without `ALPHAXIV_API_KEY`, `fetch` the arXiv abs/HTML or PDF URL with `--objective` and raise `--max-chars` when tables sit late in the paper.
   - repos: `$R repo OWNER/NAME --save …` includes the README (raise `--max-chars` for long result tables).
   - blogs and docs: `fetch` with `--objective`. The "mostly navigation" warning is a heuristic: if the text you need is in the result, ignore it; if not, try the page's raw or source form (raw.githubusercontent.com, the arXiv HTML) instead of re-fetching the same URL.

   In saved files the text sits in `items[].snippet` for `fetch` (up to `--max-chars`) and `pdf` (one item per page), and in `items[0].extra.readme` for `repo`. A repo with `license` missing in its metadata may still state one in its LICENSE file or README; check those before failing a license constraint, and write "not stated" only when none does.

   Right after each read: `$P source $D --url … --title … --kind … --date … --raw $D/raw/<file>.json`, then one `$P evidence` per quote that decides relevance, an axis, or an answer: the source's own words, a locator (page, section, table, README heading), the conditions numbers depend on (dataset, version, hardware, judge, baseline), the question id, and `--stance contradicts` for counter-evidence. `--date` is first publication (arXiv v1) or first release; omit it when unknown and write "date unknown" in the report. A search excerpt counts only when the quote itself carries the claim; benchmark conditions, licenses, and deployment requirements need the full source. Longer reading notes go to `notes/<source id>.md`.

6. **Score and fill gaps.** Enrich only the axis a candidate is trying to pass (frontier: `paper ID`; practical: `repo`, `usage "<import pattern>"`, production write-ups; performance: the official benchmark or the paper's table via `pdf`). Score with [`references/rubric.md`](./references/rubric.md): R, passing axes, a confidence for each; `tentative` goes to "to verify". Then one **gap round**, inside the budget, for every must-answer question or axis with no accepted evidence, and for counter-evidence on the main recommendation (failures, negative reproductions, outdated behavior). Use targeted queries (`--mode advanced`, `--include-domain`, `--category`, exact method names from related work). Then stop and report the gap rather than padding.

7. **Analysis.** Write `analysis.md` from `evidence.jsonl` and `notes/`, not from memory: for each question, the answer, the evidence ids it rests on, conflicts and what explains them (different conditions vs a real contradiction; sources in one `family` count once), the conditions under which it holds, and what remains unknown. Mark your own inferences `[推断]` / `[inference]`.

8. **Finalize outline (evidence map).** Evolve `outline.md` from its Stage 1 blueprint into an evidence-bound writing map: keep section ownership clean, attach each section's one-sentence argument, verified `[E#]` evidence ids, open gaps, and target length range, and shape it with [`references/report-template.md`](./references/report-template.md). If a gap would change a conclusion and budget remains, go back to step 6 once; new evidence may reorder the outline. Don't revise the outline more than twice.

9. **Write `draft.md`.** Put `[E12]` (or `[E3, E7]`) right after each claim it supports; numbers keep their conditions and dates; unknowns stay visible as unknowns. Do not write a reference list: `render` builds it.
   - quick: one pass from `brief.md`, `analysis.md`, `outline.md`, and the evidence the outline cites.
   - deep: one section at a time, each in a fresh context (a sub-agent when your runtime has them, otherwise re-read the files before each section), following [`references/writer.md`](./references/writer.md): the writer reads the brief, the outline, the section's evidence and its raw source passages, and the summary of the previous section, and appends its section. Independent sections can be written in parallel into `notes/section-NN.md` and joined in outline order. Write the summary and conclusions last.

10. **Check and review.** `$P check $D` must report no errors: unknown evidence ids, malformed citations, numbers with no citation, questions missing from the outline. Then the semantic review in [`references/reviewer.md`](./references/reviewer.md), by a separate sub-agent when available: every key number and every recommendation goes back to its quote or raw passage and is judged supports / partial / contradicts / unsupported / source unavailable; the rest is sampled with the denominator stated; deep tier adds the counter-evidence pass. Record it in `audit.md`. Fix by adding evidence, narrowing the claim, or marking it unknown — never by attaching a loosely related citation.

11. **Render and deliver.** `$P render $D` writes `report.md` (citations become `[1]`, `[2]` with a reference list: title, URL, kind, date, and the locators used). Put the counts and estimated spend from `$R ledger --since <started>` (the time in `brief.md`) in the report's method section. If the environment's instructions (AGENTS.md, a project rule) say where reports are published, do that. Reply in the chat with the report path, the conclusions that matter most, and the main limits and gaps.

## Parallel workers & model tiering (deep tier, when sub-agents exist)

Split by question or by independent slice, not by source type. Give each worker the run directory, its question ids, its share of the budget, and these rules: save reads under `raw/`, register sources and evidence with `$P … --by <worker>`, write longer notes to `notes/<worker>.md`, and return only the note path plus a five-line summary of what it found and what is still missing. Workers never write `analysis.md`, `outline.md`, `draft.md`, or `report.md`; the main agent owns those. Parallelism buys independent reading, not voting: several workers repeating one source are still one source.

**Antigravity runtime mapping** (optional; ignore on other runtimes):
- **Stage 1 multi-perspective exploration & planning**: invoke `run_workflow(ScriptPath="<skill_dir>/scripts/explore_plan_workflow.py", Args={"run_dir": "$D", "tier": "quick|deep"})` — uses isolated `parallel()` `self` agents (not `research`, which has no network access) plus pure-Python `$P check-outline` validation and fail-closed rollback.
- **Single-document screening & evidence extraction**: use `invoke_subagent(..., Model="flash")` (or `run_workflow` for wide fan-out) to filter noise and append quotes via `$P source` / `$P evidence` without polluting the main context.
- **Cross-source synthesis, section writing & independent review**: keep on the primary model (`Model="inherit"` for `references/writer.md` and `references/reviewer.md` subagents) so conflict resolution and `[E#]` citation binding stay rigorous.

## Providers & API keys

Default web provider is `parallel` (keyless MCP fallback); use `exa` for paper/GitHub/docs categories, `deepseek` for Chinese sources, and `jina` for fetch fallback. For full provider routing, paper/code source quirks, and optional key setup (`~/.config/secrets/keys.env` + [`.env.example`](./.env.example)), read [`references/providers-and-keys.md`](./references/providers-and-keys.md) or run `$R doctor`.

**Key safety rule:** Never print key values, `cat` the keys file, ask the user to paste a key into the chat, or paste keys into reports. If a key appears in the conversation, tell the user to rotate it at the provider.

## Anti-patterns

- Writing the report from memory of the conversation instead of from `evidence.jsonl`, `analysis.md`, and the raw passages.
- Pasting the report, or a long summary of it, into the chat instead of the file path.
- One citation covering a whole paragraph, list, or table; a related URL attached to a claim it does not state.
- Dropping uncertain items from the report. Unknowns are written as unknown, with what was tried.
- Ranking by popularity. Stars, citations, upvotes, and HN points order candidates; they never qualify one.
- Treating vendor comparison pages, listicles, or "awesome" lists as evidence. Follow them to originals.
- Counting the paper, the blog, and the repo of one work as several sources or items.
- Claiming deployment or performance you did not see measured. Write "not run".
- Word count, source count, or number of agents as a quality target. Length follows the questions.
- A generic "reflect and improve the whole report" pass. Revisions need new evidence or a named failure.
- Using retired sources (Open LLM Leaderboard, paperswithcode.com, Bing Search API).
- Spending the whole budget on round 1. Keep room for one gap round.
