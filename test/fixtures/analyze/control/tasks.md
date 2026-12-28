# Tasks: AC01 合成商品目录准备

**Input**: specs/001-prepare-products/
**Prerequisites**: plan.md、spec.md、B6-scope.md、research.md、data-model.md、contracts/prepare.md、quickstart.md
**Tests**: AC01 要求正常及异常样例，以 unittest 验收。
**Organization**: 单一 US1，代码路径从项目根目录解析。

## Phase 1: Setup

- [ ] T001 检查 .gitignore 是否隔离 Python 缓存与本地验证证据，仅补缺失的关键规则

## Phase 2: Foundational

- [ ] T002 在 test_catalog.py 准备 unittest 基础用例与合成商品样例工厂，核对标准测试发现能力

## Phase 3: User Story 1 - 运营人员准备可查询的商品目录 (Priority: P1)

**Goal**: 在准备阶段得到唯一且可售的有序清单。
**Independent Test**: 对四类有效批次核对完整结果，对四类重复组合核对构建期拒绝。

### Tests for User Story 1

- [ ] T003 [US1] 在 test_catalog.py 先写四类正常输入、同尺码、原序、大小写、一次性输入和不可变快照测试
- [ ] T004 [US1] 在 test_catalog.py 覆盖尾部跨尺码重复的四种可售组合及错误原因，执行全套并确认实现前失败

### Implementation for User Story 1

- [ ] T005 [US1] 在 catalog.py 定义冻结的 Product，字段遵循 data-model.md Product.sku、data-model.md Product.size、data-model.md Product.sellable、data-model.md Product.cost（int，分）
- [ ] T006 [US1] 在 catalog.py 实现 build_catalog，单遍检查全批 data-model.md Product.sku，遇重复立即抛含 duplicate SKU 的 ValueError 且不返回部分结果；按 data-model.md Product.sellable 仅保留可售商品，保持原序返回不可变快照

## Phase 4: Polish & Cross-Cutting Concerns

- [ ] T007 执行 specs/001-prepare-products/quickstart.md，核实无外部依赖并记录测试结果

## Dependencies & Execution Order

T001 → T002 → US1（T003 至 T006 顺序执行）→ T007。US1 无前置业务故事。

## Parallel Example: User Story 1

编辑同一文件或存在依赖的任务依次执行。构建完成后可独立检查有效批次与冲突批次。

## Implementation Strategy

仅交付 US1。先验证测试能发现缺失的功能，再完成模型、构建和本地验收，后续故事另行实施。
