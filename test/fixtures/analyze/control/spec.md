# Feature Specification: AC01 合成商品目录准备

**Feature Branch**: main

**Created**: 2026-12-28

**Status**: Draft

**Input**: 仅可售 SKU 可查询，重复 SKU 被拒绝。以合成目录的正常和异常输入测试。

## User Scenarios & Testing

### User Story 1 - 运营人员准备可查询的商品目录 (Priority: P1)

运营人员提供一批合成商品，获取可售清单，并在商品编号有冲突时及时发现问题。

**Why this priority**: 商品编号冲突会让后续查询无法唯一识别商品。

**Independent Test**: 核对一批含停售商品的目录，再让两个不同尺码共用同一 SKU 并检查整批拒绝。

**Acceptance Scenarios**:

1. **Given** 可售乙、停售甲、可售丙，**When** 准备目录，**Then** 仅乙、丙按原次序可查。
2. **Given** 某个 SKU 出现两次，**When** 准备目录，**Then** 明确提示编号重复，不能取得部分清单。
3. **Given** 无商品或所有商品停售，**When** 准备目录，**Then** 得到空清单。

### Edge Cases

相同尺码可有多个商品。重复编号即使跨尺码、两项相隔或涉及停售商品也必须拒绝。

## Requirements

### Functional Requirements

- **FR-001**: 对编号互异的批次，完整保留可售商品及原有顺序，移除全部停售商品。
- **FR-002**: 对任意重复 SKU，在目录可用前拒绝整批并说明重复原因。

### Key Entities

- **商品** 有唯一编号 SKU、尺码、可售状态和内部成本。
- **目录** 是从一批商品得到的可查询清单。

## Success Criteria

### Measurable Outcomes

- **SC-001**: 混合、全停售、空批次和全可售四类样例均无需人工剔除或补回商品。
- **SC-002**: 重复编号两条商品的四种可售状态组合全部在准备阶段被拒绝。

## Assumptions

仅用字段齐全、类型正确的合成商品。SKU 按原文精确比较。仅准备目录，尺码查询和对外响应由后续功能负责。
