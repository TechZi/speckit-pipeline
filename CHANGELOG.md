# Changelog

All notable changes to this project will be documented in this file.

The format is based on Keep a Changelog, and repository releases follow Semantic Versioning.

## Unreleased · v0.6.1 R1 candidate

- Provide read-only inspect, cover contract files and design dependencies, and restrict direct convergence changes to appended tasks.
- Allow explicit re-verification of a changed target without rewriting the task list. Keep existing 0.5.x runs on their matching runner.
- Run independently or pair with Auto-Pilot v0.6.1. Each joint verification command needs a fresh report. No migration or release is included.

## [0.5.2] - 2026-12-28

- Allow Codex to invoke Spec Kit Pipeline implicitly.
- Require hosts to display the complete Analyze report before checking post-analysis hooks or recording an outcome, including blocked runs.
- Reject blank or bare `OK` analysis notes regardless of case or surrounding whitespace. Return to Analyze on resume when the note is missing or invalid.
- Add delivery regression tests for analysis reuse, invalid notes and changed task constraints across Codex, Qoder and Antigravity. The state schema remains at 0.5.0.

## [0.5.1] - 2026-12-26

- Package host wrappers as non-discoverable templates and install matching Spec Kit Pipeline metadata for the shared Codex and Antigravity entry.
- Add a global Codex installer with backups, legacy template checks and path-specific deduplication for named projects. Keep Qoder independent.
- Keep the 0.5.0 state schema and check pending UI metadata in doctor.

## [0.5.0] - 2026-12-26

- Record artifact layers, host and local inputs when starting or resuming a feature.
- Persist stage results atomically and run verification commands directly. Invalidate stale evidence after edits, block open tasks, and pause repeated convergence findings.
- Require persisted verification and review evidence for full delivery. Keep planning-only completion separate. Recheck older runs on resume.
- Add isolated delivery regression projects for Codex, Qoder and Antigravity. Runtime requires Python 3.9+ on macOS or Linux.

## [0.4.1] - 2026-12-26

- Report unresolved install and upgrade conflicts with exit code 2. Propagate failed writes.
- Check project versions, stage frontmatter, pending files, feature paths and official manifest findings.

## [0.4.0] - 2026-12-26

### Added

- Antigravity (`agy`, alias `antigravity`) shares a host-aware entry with Codex. Track each installation independently and preserve the entry until the last owner uninstalls.
- Run a full feature in one host by default. Route verification failures to repair, and repeat implementation and verification for tasks appended by converge.
- Test planning, blocking, repair and convergence transitions plus real Spec Kit project layouts for five integrations.

### Changed

- State schema 0.4.0 tracks verify and Antigravity. Preserve existing state when resuming 0.2.x and 0.3.x features.

## [0.3.1] - 2026-12-26

### Fixed

- Prefer Spec Kit 1.5.1 Qoder skills in stage execution and doctor, with per-stage fallback to legacy commands.
- Follow `feature_directory` in `.specify/feature.json` for feature state, logs and handoff. The state schema remains at 0.3.0.

## [0.3.0] - 2026-08-11

### Added

- Official Spec Kit `converge` stage support for Codex, Claude Code, Qoder, and Cursor
- Implementation/convergence loop that returns to `implement` when convergence appends tasks
- Convergence counters and outcomes in the feature-local state schema
- Safe in-place migration guidance for v0.2.0 feature state
- Doctor and integration-test coverage for the required converge artifact

### Changed

- Reordered `checklist` to run after `plan` and before `tasks`, matching the Spec Kit 0.16.1 full workflow
- Require both repository verification and a clean convergence result before implementation completion
- Updated skill trigger metadata, wrappers, documentation, and CLI version to v0.3.0

## [0.2.0] - 2026-04-30

### Added

- Cross-tool wrappers for Codex, Claude Code, Qoder, and Cursor
- Shared pipeline core under `core/`
- Shell installer CLI at `bin/speckit-pipeline`
- `install`, `doctor`, `upgrade`, and `uninstall` commands
- Feature-local state model for cross-tool handoff
- Shell integration tests for installer safety behavior

### Changed

- `SKILL.md` is now a thin Codex wrapper that delegates to the shared pipeline core
- README now documents single-tool and multi-tool installation flows
- README now keeps the full project logic, pipeline flow, stage behavior, and usage examples alongside installation docs
- GitHub Actions validation now checks shared core files, templates, JSON metadata, CLI help, and shell tests

### Fixed

- `doctor` now checks `clarify` and `checklist` stage artifacts in addition to the required implementation stages
- Piped GitHub installs no longer execute an unrelated `bin/speckit-pipeline` from the caller's current directory

## [0.1.0] - 2026-04-11

### Added

- Initial public repository packaging for the `speckit-pipeline` Codex skill
- Bilingual `README.md`
- `CONTRIBUTING.md`
- Lightweight GitHub Actions validation workflow
- `.gitignore` entry for macOS Finder artifacts

### Existing Core Assets

- `SKILL.md` for the single-feature Spec Kit orchestration workflow
- `agents/openai.yaml` for Codex UI metadata
- `references/gating-rules.md` for blocking and completion rules
