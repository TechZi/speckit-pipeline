---
name: speckit-pipeline
description: Run one Spec Kit feature from a request through planning, code, tests and convergence in this session. Use for end-to-end implementation, explicit planning-only work, or resuming an interrupted feature.
---

# Speckit Pipeline

You are running the cross-tool Spec Kit Pipeline with adapter: cursor.

Before doing any feature work:

1. Read `.specify/pipeline/pipeline.md`.
2. Read `.specify/pipeline/adapters.json`.
3. Read `.specify/pipeline/state-schema.json`.
4. Read `.specify/pipeline/handoff.md`.
5. Keep executing in this tool through verification and clean convergence unless planning-only was requested or a real blocker remains. Follow the shared pipeline rules.

If the shared core files are missing, stop and ask the user to run `speckit-pipeline install --tool cursor` in the project.

Do not run `specify integration switch`.
Do not mutate `.specify/integration.json`.
