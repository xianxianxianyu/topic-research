"""Antigravity `run_workflow` script for Stage 1 of topic-research:
Multi-perspective light exploration -> Search-enabled Judge merge ->
Deterministic validation & local repair -> Optional Critic HP# gap pass with lossless rollback.

Invoke via Antigravity's `run_workflow` tool:
    run_workflow(
        ScriptPath="/path/to/topic-research/scripts/explore_plan_workflow.py",
        Description="Stage 1: multi-perspective explore and dynamic outline",
        Args={
            "run_dir": "/abs/path/to/run_dir",
            # optional overrides:
            # "tier": "deep",              # auto-read from brief.md if omitted
            # "skill_dir": "/abs/path/to/topic-research",
            # "enable_critic": True,       # default True for deep, False for quick
            # "max_repair_rounds": 2,
            # "explorer_model": "inherit", # inherit | pro | flash | flash_lite
            # "judge_model": "inherit",
            # "views": [{"id": "...", "name": "...", "angle": "...", "channels": "..."}],
        },
    )
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess


# ---------------------------------------------------------------- helpers

def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _detect_tier(brief_text: str) -> str:
    m = re.search(r"^\s*-\s*Tier\s*[:：]\s*(quick|deep)\b", brief_text, re.I | re.M)
    return m.group(1).lower() if m else "deep"


def _slug_id(value: str, fallback: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", (value or "").strip().lower()).strip("-_")
    return s[:24] or fallback


def _run_check_outline(
    report_script: str,
    run_dir: str,
    outline_path: str,
    *,
    critique_path: str | None = None,
    baseline_path: str | None = None,
    min_subsections: int | None = None,
) -> dict:
    cmd = ["python3", report_script, "check-outline", run_dir, "--outline", outline_path]
    if critique_path:
        cmd.extend(["--critique", critique_path])
    if baseline_path:
        cmd.extend(["--baseline", baseline_path])
    if min_subsections is not None:
        cmd.extend(["--min-subsections", str(min_subsections)])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    raw = (proc.stdout or "").strip()
    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        data = {"errors": [f"check-outline returned non-JSON (exit {proc.returncode}): {raw[:300]} {proc.stderr[:200]}"]}
    if proc.returncode == 2 and "error" in data and not data.get("errors"):
        data["errors"] = [data["error"]]
    data.setdefault("errors", [])
    data.setdefault("warnings", [])
    data["returncode"] = proc.returncode
    return data


def _extract_hp_ids(text: str) -> list:
    return sorted({f"HP{m}" for m in re.findall(r"\bHP(\d+)\b", text, re.I)}, key=lambda x: int(x[2:]))


DEFAULT_VIEWS = [
    {
        "id": "mechanism",
        "name": "前沿机制与核心路线",
        "angle": "聚焦核心原理、主流技术路线、关键论文与权威一手定义，完成方法与代表工作普查。",
        "channels": "papers, web (官方文档/技术报告)",
        "seed_queries": [],
    },
    {
        "id": "engineering",
        "name": "工程实现与基准成本",
        "angle": "聚焦开源代码库、系统架构、可部署约束、延迟/成本与真实评测基准。",
        "channels": "repos, web (工程博客/基准页), papers",
        "seed_queries": [],
    },
    {
        "id": "counter",
        "name": "反证、失效边界与争议",
        "angle": "聚焦负面复现、已知失效模式、从业者批判、过时结论与竞争替代路线。",
        "channels": "hn, web (批判与复盘), papers (消融与局限)",
        "seed_queries": [],
    },
]

VIEWS_SCHEMA = {
    "type": "object",
    "properties": {
        "views": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                    "angle": {"type": "string"},
                    "channels": {"type": "string"},
                    "seed_queries": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "name", "angle", "channels"],
            },
        }
    },
    "required": ["views"],
}

EXPLORER_SCHEMA = {
    "type": "object",
    "properties": {
        "view_id": {"type": "string"},
        "path": {"type": "string"},
        "entities": {"type": "array", "items": {"type": "string"}},
        "key_leads": {"type": "array", "items": {"type": "string"}},
        "blind_spots": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["view_id", "path", "entities"],
}

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "outline_path": {"type": "string"},
        "sections": {"type": "integer"},
        "subsections": {"type": "integer"},
        "resolved_conflicts": {"type": "array", "items": {"type": "string"}},
        "verification_searches": {"type": "integer"},
    },
    "required": ["outline_path", "sections", "subsections"],
}

REPAIR_SCHEMA = {
    "type": "object",
    "properties": {
        "outline_path": {"type": "string"},
        "fixed": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["outline_path", "fixed"],
}

CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "critique_path": {"type": "string"},
        "has_gaps": {"type": "boolean"},
        "hp_ids": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": ["critique_path", "has_gaps", "hp_ids"],
}


# ---------------------------------------------------------------- configuration

_run_dir_arg = args.get("run_dir")
if not _run_dir_arg:
    raise ValueError("Args must provide `run_dir` pointing to an initialized topic-research run directory.")

run_dir = os.path.abspath(os.path.expanduser(_run_dir_arg))
brief_path = os.path.join(run_dir, "brief.md")
if not os.path.isfile(brief_path):
    raise FileNotFoundError(f"brief.md not found in run_dir: {run_dir}")

_script_file = globals().get("__file__")
_default_skill = (
    os.path.dirname(os.path.dirname(os.path.abspath(_script_file)))
    if _script_file
    else os.path.expanduser("~/.gemini/config/skills/topic-research")
)
skill_dir = os.path.abspath(os.path.expanduser(args.get("skill_dir") or _default_skill))
research_script = os.path.join(skill_dir, "scripts", "research.py")
report_script = os.path.join(skill_dir, "scripts", "report.py")
outline_spec_path = os.path.join(skill_dir, "references", "outline-spec.md")

brief_text = _read_text(brief_path)
tier = (args.get("tier") or _detect_tier(brief_text)).lower()
if tier not in ("quick", "deep"):
    tier = "deep"

view_count = 2 if tier == "quick" else 3
min_subsections = 3 if tier == "quick" else 6
enable_critic = bool(args.get("enable_critic", tier == "deep"))
max_repair_rounds = max(1, int(args.get("max_repair_rounds", 2)))
explorer_model = args.get("explorer_model") or "inherit"
judge_model = args.get("judge_model") or "inherit"

plan_dir = os.path.join(run_dir, "notes", "plan")
raw_dir = os.path.join(run_dir, "raw")
os.makedirs(plan_dir, exist_ok=True)
os.makedirs(raw_dir, exist_ok=True)

outline_path = os.path.join(run_dir, "outline.md")
baseline_path = os.path.join(plan_dir, "judge-baseline.md")
critic_path = os.path.join(plan_dir, "critic.md")

log(f"Stage 1 start | tier={tier} | views={view_count} | critic={enable_critic} | run_dir={run_dir}")


# ---------------------------------------------------------------- Phase 1: Orthogonal Perspectives

phase("1. 生成正交探索视角")

custom_views = args.get("views")
if isinstance(custom_views, list) and custom_views:
    views = []
    for idx, v in enumerate(custom_views, 1):
        views.append({
            "id": _slug_id(v.get("id", ""), f"view{idx}"),
            "name": v.get("name") or f"Perspective {idx}",
            "angle": v.get("angle") or "",
            "channels": v.get("channels") or "web, papers, repos",
            "seed_queries": v.get("seed_queries") or [],
        })
    log(f"Using {len(views)} caller-supplied perspectives: {[v['id'] for v in views]}")
else:
    designer_prompt = f"""Design {view_count} orthogonal, non-overlapping exploration perspectives for Stage 1 planning of a `{tier}` research run.

Read the research brief below:
---
{brief_text}
---

Rules:
- Produce exactly {view_count} perspectives so parallel explorers do NOT converge on the same search trajectory.
- Use complementary lenses adapted to this exact domain (default triad: 1. Core mechanisms/frontier papers, 2. Engineering implementation/benchmarks/cost, 3. Counter-evidence/failure modes/competing paradigms; for `quick` merge into 2 crisp orthogonal lenses).
- Keep each `id` short ASCII lowercase (e.g. `mechanism`, `engineering`, `counter`).
- Give 2-3 concrete `seed_queries` per perspective using canonical domain terms (EN + ZH if relevant).
- Do NOT run searches in this step; just return the structured perspectives via `finish`.
"""
    try:
        designed = await agent(
            designer_prompt,
            schema=VIEWS_SCHEMA,
            role="Perspective Designer",
            type_name="self",
            model=judge_model,
        )
        raw_views = designed.get("views") or []
        if len(raw_views) >= 2:
            views = []
            seen_ids = set()
            for idx, v in enumerate(raw_views[:view_count], 1):
                vid = _slug_id(v.get("id", ""), f"view{idx}")
                if vid in seen_ids:
                    vid = f"{vid}-{idx}"
                seen_ids.add(vid)
                views.append({
                    "id": vid,
                    "name": v.get("name") or f"Perspective {idx}",
                    "angle": v.get("angle") or "",
                    "channels": v.get("channels") or "web, papers, repos",
                    "seed_queries": v.get("seed_queries") or [],
                })
            log(f"Designed {len(views)} perspectives: {[v['name'] for v in views]}")
        else:
            views = DEFAULT_VIEWS[:view_count]
            log("Designer returned <2 views; falling back to default orthogonal triad.")
    except Exception as exc:
        views = DEFAULT_VIEWS[:view_count]
        log(f"Perspective Designer failed ({exc}); falling back to default orthogonal views.")


# ---------------------------------------------------------------- Phase 2: Parallel Isolated Exploration

phase("2. 多视角并行轻探索")


async def explore_one(view: dict) -> dict:
    vid = view["id"]
    out_file = os.path.join(plan_dir, f"view-{vid}.md")
    seeds = "\n".join(f"  - {q}" for q in (view.get("seed_queries") or [])) or "  - (derive from brief.md)"
    prompt = f"""You are an **independent Planning Explorer** (`{vid}`: {view['name']}) running in an isolated context.
Do NOT assume any other explorer will cover your gaps — build a complete candidate dynamic outline grounded in real light retrieval from your assigned perspective.

## Assigned Perspective
- Name: {view['name']}
- Focus angle: {view['angle']}
- Priority channels: {view['channels']}
- Suggested seed queries:
{seeds}

## Inputs & Paths
- Brief: `{brief_path}` (read it first)
- Outline contract: `{outline_spec_path}` (follow the exact 4-block Markdown contract)
- Retrieval CLI: `python3 "{research_script}"`
- Save every search JSON to `{raw_dir}/explore-{vid}-<n>.json` with `--brief` (never dump raw JSON into context)
- Write your candidate blueprint Markdown to: `{out_file}`

## Light Exploration Budget & Rules
1. Run **2–4** complementary searches via `research.py` (`web`, `papers`, `repos`, `hn` matching your channels). Optional: at most **2** quick `fetch`/`repo` inspections if needed to confirm flagship entities or taxonomy.
2. Perform an **entity / method / project census** for your angle so Stage 2 deep retrieval does not miss central works.
3. **Do NOT register `sources.jsonl` or `evidence.jsonl` yet**, and **NEVER place `[E#]` citations** in your outline. Stage 1 URLs under `来源线索 / Source Leads` are fetch targets, not verified evidence.
4. Your Markdown at `{out_file}` MUST:
   - Start with `# <Topic>`
   - Cover every `Q#` listed in `brief.md`
   - Use consecutive `## S1｜...` and `### S1.1｜...` headings (`>= {min_subsections}` total subsections)
   - Include all 4 literal non-empty `####` blocks under every `###`: `内容范围`, `研究问题`, `必需实体 / 案例`, `来源线索` (or their English equivalents in `outline-spec.md`).
5. Return `{{"view_id": "{vid}", "path": "{out_file}", "entities": [...], "key_leads": [...], "blind_spots": [...]}}` via `finish`.
"""
    try:
        res = await agent(
            prompt,
            schema=EXPLORER_SCHEMA,
            role=f"Explorer: {view['name']}",
            type_name="self",
            model=explorer_model,
        )
        if not os.path.isfile(out_file) or not _read_text(out_file).strip():
            return {"ok": False, "view_id": vid, "name": view["name"], "error": f"expected file not written: {out_file}"}
        return {
            "ok": True,
            "view_id": vid,
            "name": view["name"],
            "path": out_file,
            "entities": res.get("entities") or [],
            "key_leads": res.get("key_leads") or [],
            "blind_spots": res.get("blind_spots") or [],
        }
    except Exception as exc:
        log(f"Explorer `{vid}` failed (graceful degradation): {exc}")
        return {"ok": False, "view_id": vid, "name": view["name"], "error": str(exc)}


view_results = await parallel(views, explore_one)
usable_views = [r for r in view_results if r["ok"]]
failed_views = [r for r in view_results if not r["ok"]]

log(f"Explorers completed: {len(usable_views)}/{len(view_results)} usable (failed: {[r['view_id'] for r in failed_views]})")
if not usable_views:
    raise RuntimeError(f"All perspective explorers failed: {[r.get('error') for r in failed_views]}")


# ---------------------------------------------------------------- Phase 3: Search-Enabled Judge Merge

phase("3. 查证式裁判合并 (Judge Merge)")

JUDGE_SYSTEM = f"""You are the **Planning Judge** for topic-research Stage 1.
You merge independent multi-perspective candidate outlines into one authoritative, non-duplicative Markdown dynamic blueprint (`{outline_path}`) strictly following `{outline_spec_path}`.
Rules:
- Never emit JSON for `outline.md`; write pure Markdown.
- Never merely concatenate or vote across candidates. Reconcile taxonomy, assign clear section ownership (each concept/system owned by one primary subsection and cross-referenced elsewhere), and merge entity censuses.
- You have `python3 "{research_script}"` available: run targeted verification searches (up to 3, saved to `{raw_dir}/explore-judge-<n>.json --brief`) whenever candidates disagree, omit a mainstream method/system, or need a canonical URL.
- Leads are NOT evidence: never write `[E#]` citations in `outline.md`.
"""

judge = agent(JUDGE_SYSTEM, role="Planning Judge", type_name="self", model=judge_model)

rolled_back = False
critic_ran = False
critic_hp_ids = []
final_check = {}
used_fallback_candidate = None

try:
    candidate_lines = "\n".join(
        f"- `{v['view_id']}` ({v['name']}): `{v['path']}` | entities: {', '.join(v['entities'][:10])}"
        for v in usable_views
    )
    merge_prompt = f"""Read `{brief_path}`, `{outline_spec_path}`, and EVERY candidate outline below:
{candidate_lines}

Task:
1. Synthesize one clean, unified dynamic blueprint and write it to `{outline_path}`.
2. Ensure every `Q1..Qn` from `brief.md` is explicitly mapped to at least one subsection's `研究问题` block.
3. Ensure `>= {min_subsections}` total `### S<k>.<m>` subsections, consecutive `## S1..Sn` and `### S<k>.1..`, and all 4 non-empty `####` blocks (`内容范围`, `研究问题`, `必需实体 / 案例`, `来源线索`) under every subsection.
4. Adjudicate disagreements or suspicious omissions with up to 3 targeted `research.py` checks (`--save {raw_dir}/explore-judge-<n>.json --brief`).
5. Return summary JSON via `finish`.
"""
    judge_res = await judge(merge_prompt, schema=JUDGE_SCHEMA)
    log(f"Judge merged outline: {judge_res.get('sections')} sections, {judge_res.get('subsections')} subsections")

    # ------------------------------------------------------------ Phase 4: Deterministic Check & Local Repair

    phase("4. 确定性校验与局部修补")

    check_res = _run_check_outline(report_script, run_dir, outline_path, min_subsections=min_subsections)
    for repair_idx in range(1, max_repair_rounds + 1):
        if not check_res["errors"]:
            break
        log(f"Outline check found {len(check_res['errors'])} error(s); repair round {repair_idx}/{max_repair_rounds}")
        err_bullets = "\n".join(f"- {e}" for e in check_res["errors"])
        repair_prompt = f"""`report.py check-outline` reported the following deterministic errors on `{outline_path}`:
{err_bullets}

Make **minimal, targeted edits** to `{outline_path}` to fix ONLY these errors.
- Do NOT rewrite passing sections.
- Do NOT drop any existing required entities or source-lead URLs.
- Return the fixed items via `finish`.
"""
        await judge(repair_prompt, schema=REPAIR_SCHEMA)
        check_res = _run_check_outline(report_script, run_dir, outline_path, min_subsections=min_subsections)

    if not check_res["errors"] and os.path.isfile(outline_path):
        shutil.copyfile(outline_path, baseline_path)
        log(f"Judge outline passed check-outline (stats={check_res.get('stats')}); saved validated baseline.")
    else:
        log(f"Judge outline still has errors after repair: {check_res['errors']}; attempting fail-closed fallback.")
        best_cand, best_err_count = None, 10**9
        for v in usable_views:
            c_res = _run_check_outline(report_script, run_dir, v["path"], min_subsections=min_subsections)
            if len(c_res["errors"]) < best_err_count:
                best_cand, best_err_count, best_res = v, len(c_res["errors"]), c_res
        if best_cand and best_err_count < len(check_res["errors"]):
            shutil.copyfile(best_cand["path"], outline_path)
            shutil.copyfile(best_cand["path"], baseline_path)
            used_fallback_candidate = best_cand["view_id"]
            check_res = best_res
            log(f"Fallback activated: restored candidate `{used_fallback_candidate}` ({best_err_count} errors).")
        elif os.path.isfile(outline_path):
            shutil.copyfile(outline_path, baseline_path)

    final_check = check_res

    # ------------------------------------------------------------ Phase 5: Optional Critic HP# Gap Pass + Rollback

    if enable_critic and os.path.isfile(baseline_path) and not check_res["errors"]:
        phase("5. Critic 缺口核查与无损修订")
        critic_ran = True
        critic_prompt = f"""You are an independent **Outline Critic** auditing `{outline_path}` against `{brief_path}`.

Task:
1. Read `{brief_path}` and `{outline_path}` carefully.
2. Run **1–3** targeted adversarial searches with `python3 "{research_script}"` (`--save {raw_dir}/explore-critic-<n>.json --brief`) to check if the outline missed any mainstream flagship method/system/benchmark, critical failure mode, or counter-evidence angle.
3. Write a concise Markdown critique to `{critic_path}`.
   - Tag ONLY genuine high-priority gaps as `HP1`, `HP2`, ... (at most 5 `HP#` items).
   - For each `HP#`, state: target subsection (`S<k>.<m>`), missing entity/question, and concrete source URL or query evidence.
   - If the outline already has strong coverage and no genuine high-priority gaps, write `No high-priority gaps found.` (with zero `HP#` tags) and set `has_gaps: false`.
4. Return structured summary via `finish`.
"""
        try:
            crit_res = await agent(
                critic_prompt,
                schema=CRITIC_SCHEMA,
                role="Outline Critic",
                type_name="self",
                model=judge_model,
            )
            crit_text = _read_text(critic_path) if os.path.isfile(critic_path) else ""
            critic_hp_ids = _extract_hp_ids(crit_text)
            log(f"Critic finished: has_gaps={crit_res.get('has_gaps')} | HP leads={critic_hp_ids}")

            if critic_hp_ids:
                revise_prompt = f"""Read `{critic_path}` and update `{outline_path}` under the **binding HP# + lossless contract**:

1. For EVERY `HP#` in `{critic_path}` ({', '.join(critic_hp_ids)}):
   - Either **absorb** it into the target subsection's `必需实体 / 案例` and/or `来源线索`, keeping `(HP#)` inline next to the added item;
   - Or **explicitly reject** it under `## 已拒绝的高优线索` with an evidence- or scope-based reason mentioning `HP#`.
   - NEVER silently drop any `HP#`.
2. **Lossless rule**: Do NOT remove any existing required entity or source-lead URL already present in `{outline_path}`.
3. Keep all 4 required `####` blocks intact under every subsection and zero `[E#]` citations.
4. Return fixed/updated summary via `finish`.
"""
                await judge(revise_prompt, schema=REPAIR_SCHEMA)
                post_check = _run_check_outline(
                    report_script,
                    run_dir,
                    outline_path,
                    critique_path=critic_path,
                    baseline_path=baseline_path,
                    min_subsections=min_subsections,
                )
                if post_check["errors"]:
                    log(f"Post-Critic revision failed lossless/HP check ({len(post_check['errors'])} errors); attempting 1 repair.")
                    err_bullets = "\n".join(f"- {e}" for e in post_check["errors"])
                    fix_rev_prompt = f"""`report.py check-outline --critique --baseline` rejected your revision of `{outline_path}`:
{err_bullets}

Fix ONLY these issues in `{outline_path}` (restore any lost baseline URLs/entities and ensure every HP# is absorbed or explicitly rejected under `## 已拒绝的高优线索`). Return summary via `finish`.
"""
                    await judge(fix_rev_prompt, schema=REPAIR_SCHEMA)
                    post_check = _run_check_outline(
                        report_script,
                        run_dir,
                        outline_path,
                        critique_path=critic_path,
                        baseline_path=baseline_path,
                        min_subsections=min_subsections,
                    )
                if post_check["errors"]:
                    shutil.copyfile(baseline_path, outline_path)
                    rolled_back = True
                    log(f"Fail-closed rollback: restored validated Judge baseline due to errors: {post_check['errors']}")
                else:
                    final_check = post_check
                    log(f"Critic revision passed lossless + HP# check (stats={post_check.get('stats')}).")
        except Exception as exc:
            if os.path.isfile(baseline_path):
                shutil.copyfile(baseline_path, outline_path)
                rolled_back = True
            log(f"Critic/Reviser step failed ({exc}); kept validated Judge baseline intact.")
finally:
    del judge

summary = {
    "status": "ok" if not final_check.get("errors") else "degraded",
    "tier": tier,
    "outline_path": outline_path,
    "baseline_path": baseline_path if os.path.isfile(baseline_path) else None,
    "views_ok": [v["view_id"] for v in usable_views],
    "views_failed": [v["view_id"] for v in failed_views],
    "fallback_candidate": used_fallback_candidate,
    "critic_ran": critic_ran,
    "critic_hp_ids": critic_hp_ids,
    "rolled_back": rolled_back,
    "errors": final_check.get("errors", []),
    "warnings": final_check.get("warnings", []),
    "stats": final_check.get("stats", {}),
}
print(json.dumps(summary, ensure_ascii=False, indent=2))
