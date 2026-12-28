# Implementation Plan: AC01 合成商品目录准备

**Branch**: main | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

## Summary

按 AC01 在目录构建时完成全批编号检查，提供只含可售商品的有序快照。本阶段仅以功能目录中的已批准范围快照 B6-scope.md 为设计输入。

Design-Input: B6-scope.md
Design-Input: quickstart.md

## Technical Context

**Language/Version**: Python 3.14.3

**Primary Dependencies**: Python 标准库

**Storage**: 进程内合成商品

**Testing**: python3 -B -m unittest discover -v

**Target Platform**: 本地 macOS，无网络监听

**Project Type**: 供后续查询调用的本地库

**Performance Goals**: 范围未规定性能指标

**Constraints**: NFR01 禁止外部依赖、数据库、部署和真实数据

**Scale/Scope**: 单批次目录，AC02 和 AC03 分开实施

## Constitution Check

研究前已检查章程，当前仅有占位模板。以上选择符合 AC01 和 NFR01。

设计完成后再次核对，校验过程仅用标准库和合成数据。实现遵循 research.md、data-model.md 及 contracts/prepare.md，并按 quickstart.md 验收。

## Project Structure

### Documentation (this feature)

specs/001-prepare-products/ 保存规格、范围副本、计划、研究、模型、契约、验证指南与后续任务。

### Source Code (repository root)

- catalog.py 定义冻结的 Product 和单遍构建函数 build_catalog。
- test_catalog.py 覆盖成功、拒绝、顺序与快照独立性。
- .gitignore 保持缓存与本地证据隔离。

**Structure Decision**: 根目录的独立模块支持直接导入和标准测试发现，不引入单独的打包步骤。
