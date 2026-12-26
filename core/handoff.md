# Speckit Pipeline Handoff

Resume in the current host. Switching between Codex, Qoder, Antigravity, Claude Code and Cursor is optional.
The pipeline is designed to resume from repository files, not from chat history.

## Before handing off

1. Finish the current stage if possible.
2. Use the runner in pipeline.md to persist `<feature_directory>/.speckit-pipeline-state.json`.
3. Check the resulting event in `<feature_directory>/.speckit-pipeline-log.md`.
4. If implementation has started, record the latest verification and convergence outcome.
5. Report the exact next stage and any blockers.

## When receiving a handoff

1. Resolve `feature_directory` from `.specify/feature.json` using the State files rules in `pipeline.md`. Use the same directory for handoff and resume.
2. Read `<feature_directory>/.speckit-pipeline-state.json`.
3. Read the generated Spec Kit artifacts listed in state.
4. Check `git status` before editing.
5. Run the resume command in pipeline.md and continue from the reconciled `nextStage`, unless the user explicitly asks to start a new feature.

After required gates pass, resume at `implement` for any remaining tasks, including those appended by convergence. If implementation finished without current verification evidence, resume at `verify`. If implementation verification passed but convergence has not run, resume at `converge`. Treat a feature as complete only when verification passed and convergence reports `converged`.

## If state is missing

Inspect `spec.md`, `plan.md`, and `tasks.md` in the current feature directory. If you infer the next stage, label the result as inferred. If the inference is unsafe, pause and ask the user whether to resume an existing feature or start a new one.
