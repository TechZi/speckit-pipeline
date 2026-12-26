---
name: speckit-pipeline
description: Run one Spec Kit feature from a request through planning, code, tests and convergence in this session. Use for end-to-end implementation, explicit planning-only work, or resuming an interrupted feature.
---

# Speckit Pipeline

Run the full request here in Qoder. Use the qoder adapter. Read .specify/pipeline/pipeline.md, adapters.json, state-schema.json and handoff.md before working. Apply all project requirements and approval gates.

## Required terminal checkpoints

Use the Bash tool from the project root. Execute the exact standalone commands below as you go. Do not probe with --help, combine commands with cd or pipes, or infer a command is denied from another command. On denial of a required checkpoint stop immediately and report the denied command. Do not work around the denial. Never put runner checkpoints into tasks.md.

1. For existing state, run `python3 -B .specify/pipeline/run.py resume qoder` and follow nextStage. For a new feature, execute the official specify instructions to produce spec.md and .specify/feature.json.
2. **Before reading the plan skill**, run `python3 -B .specify/pipeline/run.py start qoder` (append --planning only for explicit planning-only work). Confirm nextStage is clarify.
3. Execute only the returned stage. Record its actual outcome immediately with `python3 -B .specify/pipeline/run.py advance STAGE OUTCOME "evidence"`. For example, after planning run `python3 -B .specify/pipeline/run.py advance plan passed`. Use skipped with a reason only for optional clarify or checklist. Use passed with requirement and task references for analyze.
4. Repeat step 3 through implement. At verify run `python3 -B .specify/pipeline/run.py verify` followed by the repository test command on the same line. Never substitute a standalone test for this checkpoint. Fix failed checks and repeat.
5. Execute the official convergence review. Use advance converge tasks_appended with findings and loop, or advance converge converged with acceptance evidence. Report success only after the runner returns completed and none.

For each official stage prefer .qoder/skills/speckit-STAGE/SKILL.md and fall back per stage to .qoder/commands/speckit.STAGE.md. Follow routine next steps without waiting for a second prompt.

If the shared core files are missing, stop and ask the user to run `speckit-pipeline install --tool qoder` in the project.

Do not run `specify integration switch`.
Do not mutate `.specify/integration.json`.
