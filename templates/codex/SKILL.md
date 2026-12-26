---
name: speckit-pipeline
description: Run one Spec Kit feature from a request through planning, code, tests and convergence in this session. Use for end-to-end implementation, explicit planning-only work, or resuming an interrupted feature.
---

# Speckit Pipeline

Shared host: codex or agy. In Codex use `codex` ($speckit-pipeline). In Antigravity use `agy` (/speckit-pipeline). Determine the host from the current runtime, never the installed integration or previous session. If uncertain, follow the shared-file fallback in pipeline.md.

Before doing any feature work:

1. Read `.specify/pipeline/pipeline.md`.
2. Read `.specify/pipeline/adapters.json`.
3. Read `.specify/pipeline/state-schema.json`.
4. Read `.specify/pipeline/handoff.md`.
5. Use the mandatory run.py loop in pipeline.md for state, verification and completion. Keep executing in this tool through verification and clean convergence unless planning-only was requested or a real blocker remains. Follow the shared pipeline rules.

Execution checkpoints in this host:

- Immediately after creating spec.md and .specify/feature.json and BEFORE planning, run `python3 -B .specify/pipeline/run.py start codex` in Codex or `python3 -B .specify/pipeline/run.py start agy` in Antigravity. Use unknown for an unidentified shared host. Append --planning only when explicitly requested. On existing state use resume instead of start.
- Each stage must return through `python3 -B .specify/pipeline/run.py advance` with the stage, actual outcome and any required note. Follow nextStage. At verify use `python3 -B .specify/pipeline/run.py verify` followed directly by the actual check command. Never send verify passed to advance.
- If the terminal is unavailable or denies a command, report that specific blocker. Do not simulate the result or skip recording it. Full delivery requires the runner's completed response after an official convergence review.

If the shared core files are missing, stop and ask the user to run `speckit-pipeline install --tool <codex|agy>` for the current host.

Do not run `specify integration switch`.
Do not mutate `.specify/integration.json`.
