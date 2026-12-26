# Speckit Pipeline Core v0.4.0

Run the entire feature in the current host (Codex, Qoder, Antigravity, Claude Code or Cursor). A switch of tool or a second user prompt is never a routine step.

## Purpose

Run exactly one concrete feature through a gated Spec Kit workflow:

```text
intake -> specify -> clarify -> plan -> checklist -> tasks -> analyze -> implement -> verify -> converge
```

The pipeline does not replace official Spec Kit commands or skills. It coordinates them, records progress in repository files, and makes cross-tool handoff reliable.

## Execution loop

Default to full delivery. Set `planningOnly` only on an explicit planning-only request or when resuming such a run. For every stage:

1. Execute the work in this session. Inspect the actual outputs and required checks. A suggested next command, a generated plan, a task list and a stage summary are intermediate results. Never just print a command and wait for the user to run it.
2. Use `bash <core>/next-stage.sh STAGE OUTCOME full` (replace full with planning for planning-only). Use the directory containing this pipeline as <core>. The script maps observed results to the next step. It does not execute skills or validate evidence. For example, `bash .specify/pipeline/next-stage.sh verify passed full` returns `converge`. Use `passed` for a successful ordinary stage, `skipped` only for optional clarify/checklist, and the specific outcomes below for repairs and convergence.
3. Save the result and next stage. Immediately execute that stage in the same turn. On `none`, check completion criteria below before finishing. An invalid transition is a blocker. On `blocked` the script returns `paused` — save the interrupted stage as nextStage and the exact reason. Resume there after resolving it.
4. Fix clear in-scope issues and recheck automatically. Pause for mandatory approvals, unsafe actions, material decisions only the user can make, unavailable prerequisites or repeated failure without new evidence. Honor explicit stop requests and official safety gates. Do not manufacture approvals, bypass hooks, or repeatedly append equivalent tasks.

## Required inputs

Before acting, read:

- `.specify/pipeline/adapters.json`
- `.specify/pipeline/state-schema.json`
- `.specify/pipeline/handoff.md`
- `references/gating-rules.md` when available

If those files are not installed in `.specify/pipeline/`, use the copies beside this core file.

## Startup mode

Determine whether this invocation is `new` or `resume`.

Use `new` when:

- the user provides a concrete new feature request
- the user says new, start, create, build, or implement with a concrete request
- no incomplete feature-local state exists

Use `resume` when:

- the user says continue, resume, 接着, 继续, or 恢复
- the user provides no new feature request and the current feature has incomplete state

Pause on conflict when:

- incomplete state exists and the user's input also looks like a new feature request

When paused on conflict, state the existing feature, the new request, and ask the user to choose resume existing or start new.

## State files

Resolve the feature directory before resuming and again after the official specify stage creates or updates a feature. Use an explicit `SPECIFY_FEATURE_DIRECTORY` override first, then `feature_directory` from `.specify/feature.json`. Resolve relative paths from the project root, preserving the full path (including custom directories). The branch name does not determine the directory.

For older projects with neither source, use `specs/<feature>` when the feature is unambiguous. If the pointer is invalid, points outside the project, or conflicts with the requested feature, pause before writing state. Keep both files beside the resolved `spec.md`:

```text
<feature_directory>/.speckit-pipeline-state.json
<feature_directory>/.speckit-pipeline-log.md
```

The state file must use schema version `0.4.0` and include:

- feature
- branch when known
- currentStage
- completedStages
- nextStage
- status
- planningOnly
- lastTool
- lastUpdated
- artifacts
- assumptions
- blockers
- verification and verificationStatus
- convergence

Before a feature directory exists, keep progress in session and report any blocker. Once resolved, persist each boundary and interruption. Record the actual host as lastTool, commands and observed results in verification, and skipped gates with reasons in the log. Never mark skipped stages as executed.

When initializing state set convergence to passes 0, lastOutcome "not_run", tasksAppended 0 and verification to an empty array. Set verificationStatus to "not_run" initially and after code changes, "failed" on failure, and "passed" only after all required checks succeed. Completed states have nextStage "none" and no unresolved blockers.

On resume, migrate 0.2.0, 0.3.0 and 0.3.1 states to 0.4.0. Preserve progress, counters, evidence, custom fields and artifacts. Add missing convergence data with passes 0, lastOutcome "not_run" and tasksAppended 0. Reconcile nextStage with disk. Never skip unfinished planning, approval or analysis gates because tasks exist. Once these gates pass in full mode, resume implement for outstanding tasks. A historical tasks_appended outcome alone does not invalidate a later verification pass. Migrate verificationStatus from reliable evidence only, otherwise set "not_run". If code changed since verification or evidence is absent after implementation, run verify before converge. Respect completed planning-only runs until the user requests implementation, then clear planningOnly and recheck analyze. Never restart specify merely to resume.

## Adapter resolution

Select the current host's adapter. Codex and Antigravity share .agents/skills. Use the runtime identity, not the directory, installation owner, lastTool or default integration. If identity is unclear in the shared entry, record unknown and read shared files directly without guessing a command prefix. Intake and verify are internal. Constitution is a prerequisite when required by the project, never rewrite it automatically.

For each official stage that needs to run:

1. Resolve the official Spec Kit artifact path from `adapters.json`. For Qoder, prefer the skill for each stage. Only when that file is absent, use the `legacy` artifact and its matching invocation for that stage.
2. Check the resolved file exists and is readable. If missing, stop at that stage with its path and integration name. For shared files, check references inside the skill, including hooks. Ignore generic examples with ellipses such as `$speckit-...` and file paths. Codex uses `$speckit-*` and Antigravity uses `/speckit-*`. Use native invocation only when supported in-session and compatible with the file.
3. Otherwise read the full artifact and execute its steps here. Supply the original request as specify arguments and relevant scope, decisions and feature paths to later stages. Map referenced Spec Kit commands to the current adapter in memory, preserving hook semantics, options, scripts and approvals. Never edit installed skills or blindly substitute shell variables. Resolve nested commands the same way. Inspect partial outputs before retrying to avoid duplicate specs or side effects.
4. Treat routine next-step suggestions as guidance. Follow this loop after each stage returns. Record outputs, including read-only findings. Do not claim a stage succeeded solely because invocation returned.

Do not run `specify integration switch`.
Do not mutate `.specify/integration.json`.
Do not assume the active Spec Kit integration matches the current AI coding tool.

## Stage rules

### intake

Interpret the user's input as one feature request. If the request is multiple independent features, pause and ask for a split.

### specify

Run the official Spec Kit specify stage. Record the resolved feature directory, spec artifact, and branch if available.

### clarify

Run clarify only when material ambiguity could change plan or implementation. If only the user can answer, pause with the minimal blocking questions.

### plan

Run the official plan stage. Confirm the plan respects the repository constitution and real project constraints.

### checklist

Run checklist after plan and before tasks when the feature is high-impact, the project constitution requires it, or the user asks for stronger pre-implementation review. Resolve mandatory checklist gaps before generating tasks.

### tasks

Run the official tasks stage. Confirm tasks are dependency-aware and actionable.

### analyze

Run analyze before implementation. Respect analyze's read-only boundary. Outside analyze, repair unambiguous authorized gaps in the owning artifacts, refresh affected downstream outputs and use `repaired` to rerun analyze. Honor any explicit permission requirement before edits. Unresolved critical findings block implementation.

If `planningOnly` is true, stop after the planning artifacts and analyze gate are complete. Report planning-only completion without running implement or converge.

### implement

Implement only after specify, plan, tasks, and analyze are coherent. Resolve outstanding checklist items with evidence before starting. Honor required confirmations for unchecked items. Execute every applicable task, inspect the diff and check off only finished work. For a recoverable failed task use `retry` after diagnosing the failure. Resume unfinished work without duplicating completed changes.

### verify

Run the repository's required build, test and quality checks against the latest changes. Add or update regression coverage for the requested behavior. Record commands, outcomes and failures. For a fix requiring implementation use `needs_fix`. After an in-scope environment repair use `repaired` to rerun verification. Rerun all required checks after changes. Missing or failed checks cannot count as passed. Only a verified pass advances to converge.

### converge

Run the official Spec Kit converge stage after every verified implementation pass. Compare tasks.md before and after and check the actual outcome.

- Increment `convergence.passes` for each converge run.
- If converge appends tasks, record `lastOutcome: "tasks_appended"`, add the appended task count to `tasksAppended`, and set `nextStage` to `implement`. Immediately complete the appended tasks, repeat verify and run converge again.
- If converge reports clean convergence with no open required tasks, no blockers and passing checks for the current implementation, record `lastOutcome: "converged"`, set `nextStage` to `none`, and mark the feature completed.
- If converge cannot assess the feature safely, pause with the exact blocker.

Never mark an implementation complete merely because tests pass. Completion requires both successful repository verification and a clean converge result.

## Reporting contract

At every stage boundary, report:

- Current stage
- Status: new, in_progress, paused, blocked, or completed
- Artifacts generated or updated
- Key assumptions
- Risks or blockers
- Exact next step

Never claim official Spec Kit outputs were produced unless they were actually produced. Never claim implementation completion without verification results and a clean converge result.
