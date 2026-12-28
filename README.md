# speckit-pipeline

English | [中文](#中文说明)

`speckit-pipeline` takes one feature from a request to verified code in a single coding tool. Codex, Qoder and Antigravity can each run the full workflow independently. Claude Code and Cursor use the same pipeline.

It does not replace official Spec Kit commands or skills. It coordinates them and records progress in repository files.

## Skill discovery

Project installs include the shared Codex and Antigravity entry with the display name **Spec Kit Pipeline**. Qoder uses its own entry. Source templates end in `.md.template` so scanners only see installed skills.

For a global Codex installation, first upgrade any existing project wrappers, then run `python3 bin/install-global.py /path/to/project1 /path/to/project2` from a separate checkout. This backs up the previous package outside the skills directory and uses Codex app-server to hide only the matching project paths in your personal Codex settings. Codex reads the project core from the global entry. Antigravity still reads the physical project entry. Omit project paths when installing only globally. If you remove the global installation, re-enable those project paths in Codex. Project installs alone never edit your user settings.

## What It Does

- Runs one feature through `specify`, `clarify`, `plan`, `checklist`, `tasks`, `analyze`, `implement`, `verify`, and `converge`
- Supports Codex, Qoder, Antigravity, Claude Code and Cursor wrappers
- Distinguishes a new feature request from resuming an interrupted feature
- Stores handoff state in `<feature_directory>/.speckit-pipeline-state.json`
- Treats artifact consistency and verification as real gates
- Avoids `specify integration switch` so multiple tools can share one project safely

## When to Use It

Use `speckit-pipeline` when:

- the repository already uses Spec Kit
- the user wants one concrete feature developed from request to implementation
- the user wants planning plus implementation, or planning-only with a clean stop before implementation
- the work may need to resume later in another AI coding tool

Do not use it for:

- backlog prioritization across multiple features
- roadmap planning
- release management
- multi-PR orchestration
- repo-wide tech-debt programs

## Prerequisites

The target project should already be initialized for Spec Kit and should contain the official Spec Kit stage artifacts for the tool you want to use.

The pipeline coordinates these stages:

- `specify`
- `clarify`
- `plan`
- `checklist`
- `tasks`
- `analyze`
- `implement`
- `converge`

It does not run `specify init`, `specify integration switch`, or mutate `.specify/integration.json`.

## Install

**B7.13 trial bundle only.** Pair speckit-pipeline 0.6.1-rc.3 (e1debae) with Auto-Pilot B7.11 (db8cb72). Use the local archive in a disposable project. Run `bin/speckit-pipeline doctor --project "$PROJECT"` from this checkout before starting or resuming. GitHub examples below apply to stable releases only.

Keep existing runs on their original pair. No state migration is included. Standalone verification can omit reports. New Auto-Pilot acceptance requires a fresh `--report PATH` per command, plus `--target EVENT` for re-verification. The pair requires Python 3.11+ with sqlite3. Before switching, stop writes and back up both tools, the working tree, index, Git common directory, feature state and reports. Resolve pending changes first. Restore matching tools and state together in isolation before resuming.

This candidate uses Bash and Python 3.9+ and supports macOS/Linux.

Choose one host. Use Spec Kit integration `codex` for Codex, `qodercli` for Qoder or `agy` for Antigravity. Use `--tool agy` (alias `antigravity`) for Antigravity. Codex and Antigravity share one .agents entry. Keep one official set of skills in that directory. Avoid forcing a second official integration into it. The pipeline reads the files directly when command syntax differs and maps command references in memory.

Choose the matching command from this checkout.

```bash
./bin/speckit-pipeline install --tool codex --project /path/to/project
./bin/speckit-pipeline install --tool qoder --project /path/to/project
./bin/speckit-pipeline install --tool agy --project /path/to/project
./bin/speckit-pipeline install --tool all --project /path/to/project
```

From GitHub:

```bash
curl -fsSL https://raw.githubusercontent.com/TechZi/speckit-pipeline/main/install.sh | bash -s -- --tool all --project /path/to/project
```

To install from a specific branch or tag, set `SPECKIT_PIPELINE_REF`:

```bash
curl -fsSL https://raw.githubusercontent.com/TechZi/speckit-pipeline/main/install.sh | SPECKIT_PIPELINE_REF=v0.5.2 bash -s -- --tool codex --project /path/to/project
```

`--project` defaults to the current directory.

## Tool Invocation

After installation, invoke the wrapper supported by your current AI coding tool:

```text
Codex:  $speckit-pipeline <request>
Antigravity: /speckit-pipeline <request>
Qoder:  /speckit-pipeline <request>
Claude: /speckit-pipeline <request>
Cursor: /speckit-pipeline <request>
```

Example prompts:

```text
$speckit-pipeline implement this feature end-to-end: <feature request>
$speckit-pipeline plan this feature but stop before implementation: <feature request>
$speckit-pipeline continue the current feature
/speckit-pipeline resume
```

## New vs Resume

The pipeline starts a new feature when the user provides a concrete new feature request or explicitly says to start/create/build/implement a new feature.

The pipeline resumes when the user asks to continue/resume/接着/继续/恢复 or when no new feature request is present and an incomplete feature state exists.

If an incomplete feature exists and the user input also looks like a new request, the pipeline pauses and asks whether to resume the existing feature or start a new one.

## Pipeline Flow

```mermaid
flowchart TD
    A[Intake] --> B[Specify]
    B --> C{Blocking ambiguity?}
    C -- Yes --> C1[Pause for user clarification]
    C -- No --> D[Clarify if needed]
    D --> E[Plan]
    E --> F[Checklist if required]
    F --> G[Tasks]
    G --> H[Analyze]
    H --> I{Critical inconsistency?}
    I -- Yes --> I1[Repair artifacts or pause]
    I -- No --> J{Planning only?}
    J -- Yes --> J1[Stop after planning artifacts]
    J -- No --> K[Implement]
    K --> L{Verification passes?}
    L -- No --> L1{Safe repair?}
    L1 -- Yes --> K
    L1 -- No --> L2[Pause with blocker]
    L -- Yes --> M[Converge]
    M --> N{Remaining tasks appended?}
    N -- Yes --> K
    N -- No --> O[Completed]
```

## Stage Behavior

The pipeline is intentionally narrow: one feature, one stage order, one set of gates.

- `intake`: interpret the user's request as one concrete feature
- `specify`: run the official Spec Kit specification stage and record the feature directory
- `clarify`: resolve material ambiguity before planning; skip only when assumptions are safe
- `plan`: generate the technical plan against the real repository constraints
- `checklist`: validate specification quality after planning and before task generation when required
- `tasks`: create dependency-aware implementation tasks
- `analyze`: check cross-artifact consistency before implementation
- `implement`: finish the agreed tasks after passing analysis
- `verify`: run required checks, repair safely and recheck before convergence
- `converge`: compare implementation with the feature artifacts; return to implement when remaining tasks are appended

The pipeline pauses instead of continuing when prerequisites are missing, ambiguity blocks planning, artifacts conflict, the feature needs to be split, or verification fails and cannot be repaired confidently.

## Delivery evidence

The host runs the official skills in one session and calls `python3 -B .specify/pipeline/run.py` from the repository root. The runner persists stage results, executes the requested checks, and validates the saved state before accepting a clean convergence review. See [the execution loop](core/pipeline.md) for the exact commands. The installer and runner do not launch AI clients.

- `start` and `resume` record effective artifact layers when supported, with a file fallback. Resolve missing prerequisites before continuing. Resume preserves earlier evidence and custom state fields.
- `verify` accepts command arguments directly, with `:::` between checks. Keep credentials out of arguments and review notes. Exit codes, commands, source fingerprints and timestamps are saved locally. No command is replayed from saved state.
- Source coverage includes Git tracked and non-ignored untracked files, file modes and symlink targets. Without Git metadata, the runner scans the project excluding dependency, cache and build directories listed in run.py. The state and log files are excluded. Keep generated outputs ignored. Verification does not attest ignored inputs, external services or test quality. Review those separately.
- Convergence requires checked tasks with explicit IDs such as `- [x] T001 ...`, current passing evidence and a recorded review. A new task invalidates the previous check. Repeated identical findings pause for diagnosis. The host remains responsible for checking the acceptance criteria and interpreting contract changes.

### Live host acceptance test

Create a disposable Git project per host with Spec Kit 1.5.1, using the matching integration and this checkout's installer. Invoke the installed pipeline once inside each host. Use this same request in each project.

> Add a Python 3 standard library module name_check.py with valid_name(value). Return True for strings of 1 to 50 Unicode code points inclusive, and False otherwise. Count spaces unchanged. Include unittest cases for lengths 0, 1, 50, 51, Unicode and None. Run python3 -B -m unittest discover. Deliver through clean convergence.

Review the generated code and tests, then run `python3 -B test/accept-host.py HOST PROJECT` from the pipeline repository. HOST is codex, qoder or agy. The checker runs that project's tests and exercises 381 additional inputs. It checks recorded host identity, task completion and a current verification snapshot. A successful CLI process exit alone is insufficient. Use the host's normal approval controls, with permission to write the fixture and run the project scripts and tests. Never point this test at an untrusted project.

## State and Handoff

Use `SPECIFY_FEATURE_DIRECTORY` when set. Otherwise read `feature_directory` from `.specify/feature.json` relative to the project root. Older projects can use `specs/<feature>` when the feature is clear. The candidate uses state schema `0.6.0`. Keep active projects on their original runner, including 0.5.x and previous 0.6.0 candidates. Files are kept beside `spec.md`.

```text
<feature_directory>/.speckit-pipeline-state.json
<feature_directory>/.speckit-pipeline-log.md
```

The state file records the current stage, completed stages, next stage, active tool, assumptions, blockers, artifacts, verification results, and convergence passes. This lets Codex, Qoder, Antigravity, Claude Code and Cursor resume from repository files instead of chat history. Existing v0.2.0 state is migrated in place without discarding progress.

## Design Principles

- One feature only
- Stage order is mandatory
- Blocking gates are real
- Official Spec Kit artifacts remain the source of truth
- Verification and a clean convergence result are required before claiming implementation complete
- Every handoff should name the current stage, artifacts, assumptions, blockers, and next step

## CLI

```bash
bin/speckit-pipeline install --tool <codex|agy|antigravity|claude|qoder|cursor|all> [--project DIR] [--force]
bin/speckit-pipeline doctor [--project DIR]
bin/speckit-pipeline upgrade [--project DIR] [--force]
bin/speckit-pipeline uninstall --tool <codex|agy|antigravity|claude|qoder|cursor> [--project DIR]
```

Command behavior:

- `install` copies shared core files and the selected wrapper
- `doctor` verifies `.specify`, shared pipeline files, installed wrappers, and official stage artifacts
- `upgrade` refreshes shared core files and already installed wrappers
- `uninstall` removes only the selected wrapper

Safety rules:

- Existing modified files are not overwritten by default
- Conflicts are written to `<file>.new`
- `--force` overwrites wrappers and shared core files
- Feature state and log files are never deleted
- The installer never runs `specify integration switch`
- The installer never mutates `.specify/integration.json`

## Installed Layout

```text
.specify/pipeline/
  pipeline.md
  adapters.json
  state-schema.json
  handoff.md
  next-stage.sh
  project.py
  run.py
  gating-rules.md
  owners/  # codex and/or agy
  config.json

.agents/skills/speckit-pipeline/SKILL.md
.claude/skills/speckit-pipeline/SKILL.md
.qoder/skills/speckit-pipeline/SKILL.md
.cursor/skills/speckit-pipeline/SKILL.md
```

Single-tool users can install only the wrapper they need. Multi-tool users can install `--tool all` and switch between tools using the same feature-local state.

## Doctor

Run:

```bash
bin/speckit-pipeline doctor --project /path/to/project
```

Use `doctor` when you want to confirm that a target project is ready to run the pipeline before starting or resuming a feature. It is also the quickest check after installing a new wrapper, switching tools, upgrading Spec Kit in the target project, or debugging a missing-prerequisite pause.

`doctor` is read-only. It checks `.specify`, shared pipeline files, installed pipeline wrappers, and the official Spec Kit stage artifacts for every installed wrapper. It checks `specify`, `clarify`, `plan`, `checklist`, `tasks`, `analyze`, `implement`, and `converge`.

The command prints `ok:` lines for files it finds and `missing:` lines for prerequisites that are absent. A missing stage artifact usually means the underlying official Spec Kit integration for that tool has not been installed in the project yet. Spec Kit 1.5.1 uses `qodercli` for Qoder and `cursor-agent` for Cursor. Use `--tool qoder` and `--tool cursor` with this installer. Qoder prefers `.qoder/skills/speckit-{stage}/SKILL.md` (`/speckit-{stage}`) and falls back per stage to `.qoder/commands/speckit.{stage}.md` (`/speckit.{stage}`).

Doctor inspects installed versions, manifest findings, stage names and pending upgrades. Install and upgrade return 2 for unresolved .new files. Review these before continuing. Filesystem failures return nonzero.

## Upgrade

Run:

```bash
bin/speckit-pipeline upgrade --project /path/to/project
```

Use `upgrade` after pulling a newer `speckit-pipeline` release and when you want an existing target project to receive the latest shared pipeline core and wrapper templates. It is intended for already installed projects, not for adding a new tool integration.

`upgrade` refreshes `.specify/pipeline/*` and any already installed tool wrappers. It does not install new wrappers unless they already exist in the project, and it does not install official Spec Kit stage artifacts for a tool. Use `install --tool <tool>` when adding a new pipeline wrapper, and use the official Spec Kit initializer when adding a new underlying tool integration.

By default, `upgrade` preserves local edits: if a destination file differs, it writes the new version to `<file>.new` instead of overwriting the existing file. Use `--force` only when you want to replace local pipeline core files and wrapper templates with the version from this repository. Feature state and log files are never deleted.

## Uninstall

Run:

```bash
bin/speckit-pipeline uninstall --tool qoder --project /path/to/project
```

`uninstall` retains the shared entry until both registered owners are removed. It keeps shared pipeline files, feature state files, and feature log files.

## Repository Layout

- `SKILL.md`: Codex environment-level wrapper
- `core/`: shared pipeline instructions and schemas
- `templates/`: tool-specific wrappers
- `bin/speckit-pipeline`: shell installer/doctor CLI
- `install.sh`: GitHub bootstrap installer
- `references/gating-rules.md`: gate definitions and completion criteria
- `test/run-tests.sh`: shell integration tests
- `python3 -B test/delivery.py` exercises independent Codex, Qoder and Antigravity projects with deterministic fixture content, real Python checks, stale evidence, resumed work and convergence.
- `python3 test/state-schema.py` checks completion and resume states with the Python `jsonschema` package.
- `bash test/spec-kit-integration.sh` checks all five integrations in temporary projects using the installed Specify CLI (tested with 1.5.1) and Python 3. The tests use scripted outcomes and sample tasks. They do not launch AI sessions.

## License

This project is licensed under the Apache License 2.0. See `LICENSE`.

## 中文说明

在 Codex、Qoder 或 Antigravity 中输入一次需求，即可在当前工具内推进规划、编码、验证和收敛。验证失败时先尝试修复，发现遗漏任务时继续实现并重新验证。仅规划需明确提出，强制审批或无法安全解决的问题会暂停。Claude Code 和 Cursor 也使用同一套流程。

它不替代官方 Spec Kit commands 或 skills，而是协调它们，并把进度写入仓库文件。

### 安装

Codex 与 Antigravity 共享项目入口，显示名称统一为 **Spec Kit Pipeline**。Qoder 使用独立入口。模板以 `.md.template` 结尾，避免被识别为可调用的 Skill。

同时使用全局和项目安装时，先升级项目入口，再从独立源码目录运行 `python3 bin/install-global.py /项目路径1 /项目路径2`。安装器将旧全局包备份到技能目录之外，并通过 Codex app-server 在个人设置中仅隐藏指定项目的重复入口。全局入口优先读取当前项目的执行规则。Antigravity 仍读取项目文件。仅安装项目时不会修改个人设置。移除全局包后，请在 Codex 中重新启用这些项目路径。

**B7.13 隔离试用批次，未正式发布。** speckit-pipeline 0.6.1-rc.3（e1debae）配套 Auto-Pilot B7.11（db8cb72）。使用本地归档和临时项目，开始或恢复前从本目录运行 `bin/speckit-pipeline doctor --project "$PROJECT"`。下方 GitHub 示例仅适用于稳定版。

旧运行保留原组合，本批次不迁移状态。独立验证可省略报告。Auto-Pilot 新接收要求每条命令使用新的 `--report PATH`，复验另带 `--target EVENT`。配套使用需要含 sqlite3 的 Python 3.11+。切换前停写、核对未决操作，备份两套工具、工作区、索引、Git 公共目录、功能状态和测试报告。回退时在隔离副本恢复相互匹配的工具与状态，复核后再继续。

本候选使用 Bash 和 Python 3.9+，支持 macOS/Linux。

```bash
./bin/speckit-pipeline install --tool all --project /path/to/project
```

单工具使用时按需选择。Codex、Qoder 和 Antigravity 的 Spec Kit 官方集成名分别为 `codex`、`qodercli` 和 `agy`。Antigravity 也可用 `--tool antigravity` 安装。Codex 与 Antigravity 共享 `.agents/skills/`，保留一套官方文件即可。命令语法不匹配时，按当前工具解释文件内容，无需强制安装第二套官方集成。

```bash
./bin/speckit-pipeline install --tool codex --project /path/to/project
./bin/speckit-pipeline install --tool qoder --project /path/to/project
./bin/speckit-pipeline install --tool agy --project /path/to/project
```

从 GitHub 安装：

```bash
curl -fsSL https://raw.githubusercontent.com/TechZi/speckit-pipeline/main/install.sh | bash -s -- --tool all --project /path/to/project
```

### 调用方式

```text
Codex:  $speckit-pipeline <需求>
Antigravity: /speckit-pipeline <需求>
Qoder:  /speckit-pipeline <需求>
Claude: /speckit-pipeline <需求>
Cursor: /speckit-pipeline <需求>
```

示例：

```text
$speckit-pipeline 从头到尾实现这个功能：<需求>
$speckit-pipeline 只规划这个功能，先不要实现：<需求>
$speckit-pipeline 继续当前 feature
/speckit-pipeline resume
```

### 新需求与恢复

如果输入是一个新的明确需求，pipeline 会创建并推进新 feature。

如果用户说“继续 / 恢复 / resume”，或者当前 feature 有未完成 state 且用户没有提供新需求，pipeline 会从上次阶段继续。

如果既存在未完成 feature，用户输入又像新需求，pipeline 必须暂停并询问是继续旧 feature 还是启动新 feature。

### 适用场景

适合：

- 仓库已经接入 Spec Kit
- 你要推进一个具体功能，从需求到实现
- 你希望减少手工切换多个 Spec Kit 阶段的负担
- 你可能需要在 Codex、Qoder、Antigravity、Claude Code、Cursor 之间切换并继续工作

不适合：

- 多功能排期和优先级管理
- 路线图规划
- 发布编排
- 多 PR 协调
- 仓库级长期技术债治理

### 流程

```mermaid
flowchart TD
    A[需求 intake] --> B[specify]
    B --> C{是否存在阻塞性歧义?}
    C -- 是 --> C1[暂停并向用户澄清]
    C -- 否 --> D[按需 clarify]
    D --> E[plan]
    E --> F[必要时执行 checklist]
    F --> G[tasks]
    G --> H[analyze]
    H --> I{是否存在关键制品冲突?}
    I -- 是 --> I1[修复制品或暂停]
    I -- 否 --> J{是否只做规划?}
    J -- 是 --> J1[在规划产物完成后停止]
    J -- 否 --> K[implement]
    K --> L{验证是否通过?}
    L -- 否 --> L1{能否安全修复?}
    L1 -- 是 --> K
    L1 -- 否 --> L2[说明阻塞原因并暂停]
    L -- 是 --> M[converge]
    M --> N{是否追加剩余任务?}
    N -- 是 --> K
    N -- 否 --> O[完成]
```

### 阶段逻辑

- `intake`：把用户输入收敛成一个具体 feature
- `specify`：执行官方 Spec Kit 规格阶段，记录 feature 目录
- `clarify`：只在关键歧义会影响计划或实现时运行
- `plan`：基于真实仓库约束生成技术计划
- `checklist`：按需在计划后、任务拆分前验证规格质量
- `tasks`：生成可执行、带依赖关系的任务列表
- `analyze`：实现前检查跨制品一致性
- `implement`：分析通过后完成任务
- `verify`：运行必需检查，修复失败后重新验证
- `converge`：对照 feature 制品检查实现完整性；若追加任务则返回 implement，直到收敛

`verify` 由 Pipeline 内部执行，记录仓库要求的检查命令和结果，无需单独安装同名 Skill。

### 交付校验

当前工具从项目根目录调用 `python3 -B .specify/pipeline/run.py`，自动记录进度、执行检查并核对完成条件。具体命令见 [执行流程](core/pipeline.md)。运行环境为 macOS 或 Linux，需要 Bash、Python 3.9+ 标准库和项目原有的验证工具。

- 每轮记录实际命令、退出码、执行时间、宿主和源码摘要。参数和备注会写入本地文件，请勿传入凭据。
- Git 项目检查受版本控制和未忽略的新文件。无 Git 项目跳过依赖、构建和缓存目录。状态与日志不计入摘要。被忽略的输入、外部服务和测试覆盖质量仍需单独确认。
- 任务列表需使用带编号的勾选项。修改代码后旧结果失效，追加任务后重新实现与验证，重复发现同一遗漏时暂停。工具负责对照业务目标、字段约束与测试记录进行最终审查。

### 状态与交接

优先使用 `SPECIFY_FEATURE_DIRECTORY`，未设置时以项目根目录为基准读取 `.specify/feature.json` 中的 `feature_directory`。旧项目缺少该字段且功能明确时，沿用 `specs/<feature>`。本候选的状态格式仍为 `0.6.0`。已有项目继续使用原配套版本，包括 0.5.x 和此前的 0.6.0 候选。以下文件与 `spec.md` 同目录。

```text
<feature_directory>/.speckit-pipeline-state.json
<feature_directory>/.speckit-pipeline-log.md
```

这些文件记录当前阶段、已完成阶段、下一阶段、当前工具、假设、阻塞、产物和验证结果。跨工具恢复时，pipeline 依赖仓库文件，而不是聊天历史。

### 设计原则

- 一次只处理一个功能
- 阶段顺序不能跳
- 阻塞门禁必须真实生效
- 官方 Spec Kit 产物是事实来源
- 没有验证结果不能宣称实现完成
- 每次交接都要说明当前阶段、产物、假设、阻塞和下一步

### 安全规则

- 默认不覆盖用户改过的文件
- 冲突写入 `<file>.new`
- `--force` 才覆盖 wrapper/core
- 不删除 feature state/log
- 不执行 `specify integration switch`
- 不修改 `.specify/integration.json`

### 诊断、升级与卸载

```bash
bin/speckit-pipeline doctor --project /path/to/project
bin/speckit-pipeline upgrade --project /path/to/project
bin/speckit-pipeline uninstall --tool qoder --project /path/to/project
```

`doctor` 用于在开始或恢复一个 feature 前确认目标项目是否已经具备运行 pipeline 的前置条件。安装新 wrapper、切换工具、升级目标项目里的 Spec Kit，或者排查 “missing prerequisite” 这类暂停时，都应该先运行它。

安装和升级遇到未合并的 .new 文件返回 2，写入失败返回非零。请先核对并合并差异。

`doctor` 是只读检查。它会检查 `.specify`、共享 pipeline 文件、已安装 pipeline wrapper，以及每个已安装 wrapper 对应的官方 Spec Kit 阶段产物，覆盖 `specify`、`clarify`、`plan`、`checklist`、`tasks`、`analyze`、`implement`、`converge`。输出里的 `ok:` 表示文件存在，`missing:` 表示缺少前置条件。缺少阶段产物通常说明该工具的官方 Spec Kit integration 还没有装进目标项目。Spec Kit 1.5.1 中，Qoder 和 Cursor 的集成名分别为 `qodercli` 和 `cursor-agent`，本安装器仍使用 `--tool qoder` 和 `--tool cursor`。Qoder 优先使用 `.qoder/skills/speckit-{stage}/SKILL.md`（`/speckit-{stage}`），对应阶段缺失时回退到 `.qoder/commands/speckit.{stage}.md`（`/speckit.{stage}`）。

`upgrade` 用于在拉取新版 `speckit-pipeline` 后，把已经安装过 pipeline 的目标项目刷新到最新共享 core 和 wrapper 模板。它适合升级既有安装，不用于新增工具 integration。

`upgrade` 会刷新 `.specify/pipeline/*` 和已经存在的 wrapper。它不会为未安装的工具新增 wrapper，也不会安装某个工具的官方 Spec Kit 阶段产物。默认情况下，如果目标文件有本地修改，新的版本会写到 `<file>.new`，不会直接覆盖；只有带 `--force` 时才会覆盖共享 core 和 wrapper。feature state/log 不会被删除。

`uninstall` 会保留仍有其他工具使用的共享入口，不删除共享 pipeline 文件，也不删除 feature state/log。
