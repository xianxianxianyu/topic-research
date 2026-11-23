# Report template

Write in the user's language. Keep identifiers, titles, and quotes in their original form.

```markdown
# <Topic>: materials (<date>)

**Scope.** <one sentence: problem, constraints, date window, exclusions>
**Search.** <n> searches, <n> reads, <n> enrichment calls (from `research.py ledger`), <n> candidates, <n> accepted. Providers: <list>. Cost: $<ledger total_usd>.

## Recommendation
<What the user should do or adopt, combining the accepted items: e.g. "embedding X + reranker Y on library Z, fused by …". Name the deciding evidence and the main open risk. Mark it [INFERENCE] where it goes beyond what the sources measured.>

## Best picks (read these first)
1. **<title>** (<kind>, <date>): <why it matters for this topic, one sentence>. [F|P|H, confidence]

## Accepted materials

| # | Work | Kind | Date | Axes (score, confidence) | Why it qualifies | Key evidence | Links |
|---|---|---|---|---|---|---|---|
| 1 | <title> | paper+code | 2026-09-14 | F 85 confirmed · H 70 supported | <one line> | "<short quote>" (p.6 / README / Table 2) | paper · code · model |

## Per-item notes
### 1. <title>
- **What it is**: <2–3 sentences, from the source>
- **Frontier / Practical / Performance**: <the evidence that cleared each passing gate, with quote or number and its conditions>
- **Limits**: <hardware needs, license, untested claims, missing baselines>
- **Not verified**: <what you did not run or could not confirm>

## To verify (promising, gate not yet cleared)
- <title>: <the missing evidence and where to look>

## Rejected but notable
- <title>: <reason: off-topic R=2 / marketing-only benchmark / empty repo / duplicate of #3>

## Gaps
- <sub-question with no qualifying material, and what search was tried>
```

Rules:
- Every number names its conditions (dataset, hardware, baseline) and its source.
- Mark "not run" for anything you did not execute; do not imply you deployed it.
- Put the date for every item, and say whether it is first release or last update.
- Spend comes from `research.py ledger --since <today>`, not from estimates.
