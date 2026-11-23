---
name: topic-research
description: "Given a topic, collect materials that match it AND are frontier, practical (deployable, used), or high-performance (benchmarked), with source evidence and a cost cap. Use for 调研 / 收集资料 / 找论文和实现 / survey a topic / find the best approaches, tools, or papers on X. Ships a stdlib-only retrieval CLI over Parallel, Exa, DeepSeek, OpenAlex, alphaXiv, Semantic Scholar, arXiv, Hugging Face, GitHub, grep.app, and Hacker News."
---

# Topic research

Find a small set of materials that match the topic and carry evidence. Don't aim for a long list. Every accepted item must pass the relevance gate AND at least one axis (frontier / practical / high-performance) under `references/rubric.md`. Write the result with `references/report-template.md`.

The retrieval CLI is `scripts/research.py` in this skill's directory. It runs on plain `python3` (3.9+, no installs) under omp, Claude Code, Antigravity, or a shell, and prints one JSON object per call. Don't use your runtime's built-in web search as evidence: omp's `web_search` cuts snippets at 240 characters, and others return model summaries. Use `research.py web` excerpts, or `fetch` the page.

```bash
R="python3 <this skill's directory>/scripts/research.py"   # e.g. ~/.claude/skills/topic-research/...
$R doctor                      # which providers have keys / work right now, and where the keys file is
```

## Defaults

| Budget per topic | Default | Raise only when |
|---|---|---|
| Searches: each `web` query string, plus each `papers` / `repos` / `hn` call | ≤ 30 | a sub-question still has no accepted item |
| Reads: each `fetch` URL, plus each `repo` and `pdf` call | ≤ 15 | the shortlist is larger than expected and all of it is relevant |
| Enrichment: `paper` and `usage` calls (free sources) | ≤ 10 each | |
| Accepted items | 8–15 | the user asks for exhaustive coverage |
| Frontier window | 365 days | the topic or user names another window |

`$R ledger --since <today>` counts searches, reads, and enrichment for every call, keyless ones included, and sums the estimated spend. With keys, expect about $0.05 per topic for search, plus model tokens. Without keys, the keyless Parallel and Exa paths work at lower limits; flags they can't honor come back as `warnings`.

**Keep JSON out of your context.** A `web -n 10` call can print around 40k characters. Always pass `--save <dir>/<step>.json --brief`: the full result goes to disk with snippets intact, and stdout carries 300-char snippets. Open the saved file (or `jq` it) only for the items you shortlist.

## Workflow

1. **Scope card.** Restate the topic as: problem or task, technical object, hard constraints (environment such as Mac or a CPU VPS, date window, license, language, scale or latency target), and exclusions. Ask the user only if an ambiguity would change what gets accepted. Otherwise state your reading and proceed.

2. **Query plan.** Write 3–6 complementary sub-queries:
   - the canonical term plus synonyms (English, and Chinese when the field publishes in Chinese);
   - method or model names you already know;
   - benchmark or dataset names;
   - deployment angles ("production", "serving", "benchmark", "vs").

   Write one `--objective` sentence describing what a qualifying source contains; Parallel uses it for ranking and excerpts.

3. **Round 1: retrieve.** `-n` counts per query string, so one `web` call can carry all the sub-queries:
   ```bash
   D=$(mktemp -d)   # working dir for this topic
   $R web "<q1>" "<q2>" "<q3>" --objective "<objective>" --after <window start> -n 8 --save $D/web1.json --brief
   $R papers "<term>, <term>, <term>" --objective "<what a qualifying paper shows>" --source all --after <window start> -n 20 --save $D/papers.json --brief
   $R repos "<core query>" --pushed-after <recent date> -n 10 --save $D/repos.json --brief
   $R hn "<core query>" --after <window start> --save $D/hn.json --brief   # optional: practitioner signal, counter-examples
   ```
   - These can run concurrently. The arXiv and Semantic Scholar rate limits are shared across processes through a lock file.
   - For hard or rare questions, add `--mode advanced` (needs a Parallel key; keyless calls ignore it and say so in `warnings`).
   - Use `--category paper|github` for paper-heavy or code-heavy topics.
   - Use `--provider deepseek` for Chinese-language sources (needs `DEEPSEEK_API_KEY`).
   - `papers` takes comma-separated terms: alphaXiv uses up to 4 of them as exact keywords plus `--objective` as the semantic question, while the other sources search the whole string. `--difficulty 1-10` (default 3) buys alphaXiv more follow-up rounds; raise it only in the gap round, since it uses more of the account's assistant quota.

4. **Candidate pool.** Merge everything into works:
   - Dedupe by canonical id (DOI > arXiv > repo > canonical URL).
   - Link paper ↔ repo ↔ model; they are one work.
   - Drop R ≤ 1 using titles and abstracts. Keep 20–40 candidates.

5. **Read.** Read the top 10–15 in full:
   - papers: `pdf <arXiv id> "<question>" "<question>" …` (alphaXiv) returns only the pages relevant to your questions, with page numbers, so numbers and settings can be cited as "p.7". Put every question about one paper into a single call; extra questions cost almost nothing. Without `ALPHAXIV_API_KEY`, `fetch` the arXiv abs/HTML or PDF URL with `--objective` and raise `--max-chars` when the tables sit late in the paper.
   - repos: `repo OWNER/NAME` includes the README (raise `--max-chars` for long result tables).
   - blogs and docs: `fetch` with `--objective`. If `warnings` says the page is mostly navigation, try the raw or source URL rather than spending another read.

   Pull the quotes that decide relevance and each axis. A search excerpt counts as evidence only when the quote itself carries the claim. Benchmark conditions, licenses, and deployment requirements need the full source. Anything supported only by an excerpt stays `tentative`.

6. **Enrich only the axis a candidate is trying to pass.**
   - Frontier: `paper ID` (arXiv v1 and latest version dates, citations, HF upvotes). Date the work by arXiv v1 when there is one. A `published` of plain `YYYY` is year precision only, so don't award finer date points than that supports.
   - Practical: `repo` (release, license, `stars_30d`, archived) and `usage "<import or config pattern>"` (independent real-world callers). GitHub often reports no license for model repos; check the LICENSE file or the HF model card before failing the license constraint. Production write-ups come through `web` / `fetch`.
   - Performance: the task's official benchmark or leaderboard, or the paper's table via `pdf` (page-cited) or `fetch`. Confirm dataset, version, settings, and baseline.

7. **Score** with `references/rubric.md`. Each item gets R, the axes it passes, and a confidence for each (`confirmed` / `supported` / `tentative`). `tentative` goes to "To verify", not "Accepted".

8. **Gap round** (at most one, inside the budget). Do it for any sub-question or axis with no accepted item. Use targeted queries (`--mode advanced`, `--include-domain`, `--category`, or an exact method name taken from a paper's related work). Then stop, and report the gap rather than padding the list.

9. **Report** using `references/report-template.md`. Take the spend from `$R ledger --since <today>`.

## Provider choice (`research.py web --provider ...`)

| Provider | Use for | Notes |
|---|---|---|
| `parallel` (default) | general and technical web | Ranked first on every independent search-API benchmark seen (AA 83.4 advanced / 81.6 fast). `fast` costs $1 per 1k requests, `advanced` $5. Keyless MCP fallback. |
| `exa` | papers, GitHub, API docs (`--category`) | AA 80.3. Its index covers GitHub, docs, and papers. Keyless MCP fallback. |
| `deepseek` | Chinese sources; cheapest backstop | AA 69.1. Costs $0.75 per 1k. Queries are capped at 128 chars. |
| `jina` | `fetch` fallback only | The reader works keyless at a low rate. |

Paper sources:
- OpenAlex: broad recall, dedupe, citation counts, and the trend `citations_this_year` / `citations_last_year`.
- alphaXiv (with `ALPHAXIV_API_KEY`): keyword + embedding search with an agentic follow-up loop, strongest on recent arXiv work; returns 5–15 papers with first-publication date, institutions, and community votes/views (`alphaxiv_votes`, `alphaxiv_views`, attention only). Its `pdf` command reads papers page-cited (step 5). Search and `pdf` use the account's assistant quota, whose size alphaXiv does not publish; feeds are free.
- arXiv: first-release dates.
- Hugging Face Papers: AI frontier, with linked models and code.
- paperswithcode.co: paper → code → results; verify every number against the original.
- Semantic Scholar: joins only when `S2_API_KEY` is set, adding influential citations. Without a key its shared pool is almost always rate-limited, so it is skipped.

Citation counts differ a lot between sources: OpenAlex often counts an arXiv preprint far lower than Semantic Scholar does. Compare counts only from the same source.

Code: GitHub (artifact facts) and grep.app (who actually uses it).

## Keys

Key names: `PARALLEL_API_KEY`, `EXA_API_KEY`, `DEEPSEEK_API_KEY`, `JINA_API_KEY`, `OPENALEX_API_KEY`, `ALPHAXIV_API_KEY`, `S2_API_KEY`, `GITHUB_TOKEN`. `research.py` looks in the environment first, then in the per-user keys file `~/.config/secrets/keys.env` (dotenv, chmod 600; `$XDG_CONFIG_HOME` is honored). For `GITHUB_TOKEN` it falls back last to `gh auth token`. That means omp, Claude Code, and Antigravity on the same machine and user all use the same keys without per-runtime setup. Missing keys fall back to keyless paths or return a hint naming the variable. Never print key values, `cat` the keys file, or paste keys into reports.

Never ask the user to paste a key into the chat, and never write one there yourself. If a key does appear in the conversation, tell the user to rotate it at the provider. To set a key up, point the user at the keys file (names and console URLs are in `.env.example`). `research.py doctor` checks whether each key is present and works without printing it.

## Anti-patterns

- Ranking by popularity. Stars, citations, upvotes, and HN points order candidates; they never qualify one.
- Treating vendor comparison pages, listicles, or "awesome" lists as evidence. Follow them to originals.
- Counting the paper, the blog, and the repo of one work as three items.
- Claiming deployment or performance you did not see measured. Write "not run".
- Using retired sources (Open LLM Leaderboard, paperswithcode.com, Bing Search API).
- Spending the whole budget on round 1. Keep room for one gap round.
