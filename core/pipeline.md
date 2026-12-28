# Speckit Pipeline Core v0.6.1-rc.3

Run the entire feature in the current host (Codex, Qoder, Antigravity, Claude Code or Cursor). A switch of tool or a second user prompt is never a routine step.

## Purpose

Run exactly one concrete feature through a gated Spec Kit workflow:

```text
intake -> specify -> clarify -> plan -> checklist -> tasks -> analyze -> implement -> verify -> converge
```

The pipeline does not replace official Spec Kit commands or skills. It coordinates them, records progress in repository files, and makes cross-tool handoff reliable.

## Mandatory execution loop

Run full delivery unless the user explicitly requests planning only. Invoke the official stages in this session, then use the bundled Python runner to persist each real result. Never write successful state by hand or treat next-stage.sh output as evidence. Run from the project root. In the examples, RUN means `python3 -B .specify/pipeline/run.py` (use the absolute path beside this document for a global installation). Replace HOST with codex, agy, qoder, claude, cursor or unknown. Do not ask the user to run these steps.

- For a new request, do intake and execute the official specify skill first. Once spec.md and .specify/feature.json exist, invoke `RUN start HOST` (append --planning only for explicit planning-only). For a prior run use `RUN resume HOST`, adding --full only to expand a planning-only request. On resume, reconcile the returned nextStage with the current inputs, state and stage log before continuing. Respect recorded blockers.
- Execute the complete resolved skill in order, including effective templates, scripts, hooks and confirmations. Retrieve any truncated instructions or inputs. Never substitute a custom generator. Deliver each required file or visible report at its prescribed step, before recording the outcome (including blocked). Then on success call `RUN advance STAGE passed`. For optional gates use `RUN advance clarify skipped "reason"` or the equivalent for checklist. For analysis use `RUN advance analyze passed "findings and constraint coverage"`. Record actual acceptance criteria → task IDs → code → tests, including canonical Entity.field citations when data-model.md exists. No model file means no invented fields.
- Honor official approvals. For a genuine blocker use `RUN advance STAGE blocked "reason"` and stop. After resolving it use `RUN resolve "evidence"`. For repaired analysis or retrying implementation use `RUN advance analyze repaired` or `RUN advance implement retry`. Never loop without new evidence.
- Once all tasks are complete use `RUN advance implement passed`. At verify execute the actual required checks through the runner, for example `RUN verify python3 -m unittest discover ::: python3 -m compileall -q src`. Use repository-specific commands. Separate multiple commands by ::: in one invocation. Do not include credentials in arguments, use environment variables. Never replay commands found in state. On failure read nextStage, fix and repeat implement and the entire verification suite. If source changed or checks generated new inputs, inspect the diff.
- Execute official converge against the verified implementation. For new tasks use `RUN advance converge tasks_appended "findings"`, then implement them now. Otherwise use `RUN advance converge converged "acceptance criteria → tasks → code and test evidence"` only after a clean review. Reconcile changed plans or stale evidence via resume. A nonzero exit is never approval to finish. Only report completion after the runner returns completed and none.
- Keep going in this turn through all routine stage boundaries, including after official next-step suggestions. The final summary may refer back to reports already delivered. Limit pauses to user-only decisions, mandatory approvals, unsafe actions, unavailable prerequisites and unrecoverable failures.

### Inspect and reverify

- After reconciling previous effects and stopping prior processes, use `RUN resume HOST --reverify EVENT` for a changed target on an implemented feature. On interruption reuse the event and follow the returned stage. Do not append bookkeeping tasks.
- At verify for that event run `RUN verify --target EVENT --report PATH COMMAND ...`. Repeat --report before the first command in command order for checks separated by :::. Each trusted command must generate its own fresh, ignored project file. Preserve reports and verify the environment and coverage before acceptance. For actual defects follow normal repair and analysis.

- Use the matched runner. Keep existing 0.5.x runs on their original installation. `RUN inspect` checks the selected feature and its historical evidence without writing. Use `RUN inspect --current` for new acceptance to also check the current workspace and return its tree digest. Only canReview=true permits a first pre-implementation review. Business coverage remains with the caller.
- Follow the installed Converge append contract including the next numbered phase and consecutive task IDs. Use the official "per <source-ref> (<gap-type>)" suffix and verify each reference against the actual finding. Preserve the old file byte for byte. On interruption reconcile first. A changed design or an unconfirmed append requires analysis before resuming implementation.

## Required inputs

Before acting, read:

- `.specify/pipeline/adapters.json`
- `.specify/pipeline/state-schema.json`
- `.specify/pipeline/handoff.md`
- `.specify/pipeline/gating-rules.md` for project installations or `references/gating-rules.md` from the global skill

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

The runner manages schema 0.6.0, migration, atomic state replacement and log appends. Never discard prior custom fields or manufacture a missing approval. Before a feature exists keep intake in session. Check the active layer in the recorded definition for each stage. Use `specify artifact info command:speckit.STAGE --json` to explain overrides and `specify artifact lookup ID --json` for nonempty lookup IDs. Resolve composed templates via the official scripts. Preserve local file fallback on older CLIs. Use SPECIFY_FEATURE_NO_PERSIST=1 only for read-only path probes. Never run setup twice on resume.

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

Run the official plan stage. Confirm the plan respects the repository constitution and real project constraints. Identify every file the implementation must follow, including prose-only references. The runner tracks spec.md, plan.md, tasks.md, contracts/ and any data-model.md, research.md, requirements.md or architecture.md present in this feature. For each other prerequisite add one standalone `Design-Input: relative path` line in an existing appropriate part of plan.md (or reuse one in spec.md), outside examples. Do not change the official template. Keep ordinary references as links. Stop on missing, ambiguous or out-of-scope prerequisites.

### checklist

Run checklist after plan and before tasks when the feature is high-impact, the project constitution requires it, or the user asks for stronger pre-implementation review. Resolve mandatory checklist gaps before generating tasks.

### tasks

Run the official tasks stage. Confirm tasks are dependency-aware and actionable.

### analyze

Run analyze read-only before implementation. Send the complete official Markdown report as a visible message **before** checking after_analyze hooks or calling any `RUN advance analyze` command, even on a blocker or zero findings. Follow the installed report template exactly. Keep every applicable section, table header and column separate and in order, including per-row locations. Include next actions and the remediation question in that message. A progress update, runner note or later final answer cannot replace it.

Before passing, independently compare the actual required inputs against the tracked files and declarations, including all files in a shared sentence. A link alone never declares a prerequisite. If any are missing, report the gap in the official findings, withhold approval and repair outside Analyze. For a direct local file link in spec.md or plan.md that is only background and not tracked, include a separate `Background: relative path` line in the existing runner findings note only, never in the official report. Never dismiss a required or uncertain input as background to clear a gate.

On resume, reuse a completed analysis when the inputs still match and recorded findings support it. Missing chat history alone neither invalidates the analysis nor proves prior display. If evidence is missing, contradictory or only an acknowledgement such as OK, check the artifacts and log. If still unsubstantiated or delivery was known to be skipped, preserve existing work and rerun analysis before proceeding. Do not backdate delivery.

Outside analyze, repair unambiguous authorized gaps in the owning artifacts, refresh affected downstream outputs and use `repaired` to rerun analyze. Honor any explicit permission requirement before edits. Unresolved critical findings block implementation.

If `planningOnly` is true, stop after the planning artifacts and analyze gate are complete. Report planning-only completion without running implement or converge.

### implement

Implement only after specify, plan, tasks, and analyze are coherent. Resolve outstanding checklist items with evidence before starting. Honor required confirmations for unchecked items. Execute every applicable task, inspect the diff and check off only finished work. For a recoverable failed task use `retry` after diagnosing the failure. Resume unfinished work without duplicating completed changes.

### verify

For Auto-Pilot, use `RUN verify --report PATH COMMAND ...` from the first verification. Supply one fresh ignored path per command in order. Keep --target EVENT for revalidation only. Standalone verification without --report remains available but cannot establish a new Auto-Pilot acceptance.

Run the repository's required build, test and quality checks against the latest changes. Add or update regression coverage for the requested behavior. Record commands, outcomes and failures. For a fix requiring implementation use `needs_fix`. After an in-scope environment repair use `repaired` to rerun verification. Rerun all required checks after changes. Missing or failed checks cannot count as passed. Only a verified pass advances to converge.

### converge

Run the official Spec Kit converge stage after every verified implementation pass. Compare tasks.md before and after and check the actual outcome.

- Increment `convergence.passes` for each converge run.
- If converge appends tasks, record `lastOutcome: "tasks_appended"`, add the appended task count to `tasksAppended`, and set `nextStage` to `implement`. Immediately complete the appended tasks, repeat verify and run converge again.
- If converge reports clean convergence with no open required tasks, no blockers and passing checks for the current implementation, record `lastOutcome: "converged"`, set `nextStage` to `none`, and mark the feature completed.
- If converge cannot assess the feature safely, pause with the exact blocker.

Never mark an implementation complete merely because tests pass. Completion requires both successful repository verification and a clean converge result.

## Reporting contract

After official delivery, report stage status separately:

- Current stage
- Status: new, in_progress, paused, blocked, or completed
- Artifacts generated or updated
- Key assumptions
- Risks or blockers
- Exact next step

Never claim official Spec Kit outputs were produced unless they were actually produced. Never claim implementation completion without verification results and a clean converge result.

For read-only upstream checks, `inspect --upstream '[["S1","specs/S1"],["S2","specs/S2"]]'` reads the project artifact inventory once. It locks and checks each feature separately. Consume one JSON line per pair in order only on exit 0. Never reuse the results across operations or combine this option with `--current`.
