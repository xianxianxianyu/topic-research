# topic-research

An Agent Skill for research reports where every claim traces back to a stored quote. It searches the web, papers, and code; saves each read to disk with the source's own words and a locator; writes a cited Markdown report; and checks every citation against the stored evidence before rendering.

深度调研 / 写综述 / 找论文和实现：报告写进文件，证据落盘，引用可回查。

Use it for requests like "survey X", "find the best approaches, tools, or papers on X", "调研 X", "深度调研 X". A work is accepted only if it matches the topic **and** is frontier (recent and novel), practical (deployable, used), or high-performance (benchmarked); see `references/rubric.md`.

## How it works

The workflow guards against three places where research loses information: evidence that no longer fits the context window, sub-agents summarizing to the main agent, and one-shot writing from compressed notes.

1. `init` creates a run directory and a `brief.md` that holds the questions the report must answer.
2. Multi-perspective light exploration (`scripts/explore_plan_workflow.py` on Antigravity `run_workflow`, or isolated passes elsewhere) builds a dynamic 4-block `outline.md` merged by a search-enabled Judge, validated by `report.py check-outline` (with optional `deep`-tier Critic `HP#` gap review and lossless rollback).
3. Retrieval results go to `raw/`. Every source and every quote is logged to `sources.jsonl` / `evidence.jsonl` (append-only, lock-protected, safe for parallel workers).
4. The agent writes `analysis.md`, binds `[E#]` evidence into `outline.md`, and writes `draft.md` with `[E12]`-style citations.
5. `check` flags unknown evidence ids, malformed citations, numbers without a citation, and questions missing from the outline. A separate review pass records citation verdicts in `audit.md`.
6. `render` produces `report.md` with numbered references and the locators actually used.

`SKILL.md` is the full agent-facing procedure. `references/` holds the acceptance rubric, the report template, and the writer and reviewer briefs.

## Requirements

- `python3` 3.9+, standard library only (no `pip install`).
- Any agent runtime that loads `SKILL.md` skills: Claude Code, omp, Antigravity. The scripts also run from a plain shell.

## Install

Clone the repo once, then link it into your runtime's skills directory:

```bash
git clone https://github.com/xianxianxianyu/topic-research.git ~/src/topic-research
ln -s ~/src/topic-research ~/.claude/skills/topic-research          # Claude Code
ln -s ~/src/topic-research ~/.omp/agent/skills/topic-research       # omp
ln -s ~/src/topic-research ~/.gemini/config/skills/topic-research   # Antigravity
```

## API keys (all optional)

`research.py` reads keys from the environment first, then from `~/.config/secrets/keys.env` (dotenv format; run `chmod 600` on it). That way every runtime on the machine shares one keys file. Key names and console URLs are listed in `.env.example`. Without a key, a provider either falls back to a keyless path or is skipped with a hint.

| Key | Used for |
|---|---|
| `PARALLEL_API_KEY` | web search and page extraction (default web provider) |
| `EXA_API_KEY` | web search with paper/GitHub/docs categories |
| `DEEPSEEK_API_KEY` | Chinese-language web search |
| `JINA_API_KEY` | page-fetch fallback |
| `OPENALEX_API_KEY` | paper search, citation counts |
| `ALPHAXIV_API_KEY` | arXiv semantic search, page-cited PDF reading |
| `S2_API_KEY` | Semantic Scholar (skipped without a key) |
| `GITHUB_TOKEN` | repo search and metadata (falls back to `gh auth token`) |

Check what works right now:

```bash
python3 scripts/research.py doctor
```

## Shell usage

The agent normally drives these commands. To try them by hand:

```bash
R="python3 scripts/research.py"
P="python3 scripts/report.py"

$P init "speculative decoding on CPU" --request "survey speculative decoding for CPU inference" --tier quick
D=~/Documents/research/<date>-<slug>      # printed by init; base dir: --base, else $TOPIC_RESEARCH_DIR, else ~/Documents/research

$R web "speculative decoding CPU" "draft model llama.cpp benchmark" \
   --objective "measured CPU speedups from speculative decoding" -n 8 --save $D/raw/web1.json --brief
$R papers "speculative decoding, draft model" --source all --save $D/raw/papers.json --brief
$R pdf 2211.17192 "What speedup is reported and under what hardware?" --save $D/raw/pdf-2211.17192.json

$P source $D --url https://arxiv.org/abs/2211.17192 --title "..." --kind paper --raw $D/raw/pdf-2211.17192.json
$P evidence $D --source S1 --quote "..." --locator "p.7, Table 2" --claim "..." --question Q1

$P check $D        # must report no errors before rendering
$P render $D       # writes $D/report.md
$R ledger --since <start time printed by init>   # call counts and estimated spend
```

Retrieval subcommands: `web`, `fetch`, `papers`, `pdf`, `paper`, `repos`, `repo`, `usage`, `hn`, `doctor`, `ledger`. Run directory subcommands: `init`, `source`, `evidence`, `check-outline`, `check`, `render`. Every command accepts `--help`.

## Tiers

| | quick | deep (default) |
|---|---|---|
| Searches / reads | ≤ 20 / ≤ 10 | ≤ 40 / ≤ 25 |
| Writing | one pass from `analysis.md` | section by section |
| Review | `check` + key numbers and recommendations | `check` + full citation review + counter-evidence pass |

## License

MIT, see `LICENSE`.
