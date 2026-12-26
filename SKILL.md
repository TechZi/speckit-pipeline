---
name: speckit-pipeline
description: Run one Spec Kit feature from a request through planning, code, tests and convergence in this session. Use for end-to-end implementation, explicit planning-only work, or resuming an interrupted feature.
---

# Spec Kit Pipeline

Run in Codex with adapter `codex`. When `.specify/pipeline/` exists, always use that project’s core and runner. Read the project `.agents/skills/speckit-pipeline/SKILL.md` as instructions for its execution checkpoints if present. Do not invoke the skill recursively or start a second run.

Before doing any feature work:

1. Read `core/pipeline.md` when this skill is installed as an environment-level skill, or `.specify/pipeline/pipeline.md` when installed into a project.
2. Read `core/adapters.json` or `.specify/pipeline/adapters.json`.
3. Read `core/state-schema.json` or `.specify/pipeline/state-schema.json`.
4. Read `core/handoff.md` or `.specify/pipeline/handoff.md`.
5. Use the mandatory run.py loop in pipeline.md for state, verification and completion. Keep executing in this tool through verification and clean convergence unless planning-only was requested or a real blocker remains. Follow the shared pipeline rules.

If the shared core files are missing in a target project, ask the user to run `speckit-pipeline install --tool codex` from the `speckit-pipeline` repository.

Do not run `specify integration switch`.
Do not mutate `.specify/integration.json`.
