# Pipeline 独立回归

参阅[升级复盘](../docs/speckit-pipeline-upgrade-lessons.md)，了解设计输入、报告绑定与版本混装的排查过程。

从源码根目录运行 `bash test/regression.sh`。使用 Bash、Git、Python 3 标准库和临时目录，无需 Auto-Pilot、Specify、Docker 或业务仓库。退出码为零且末尾出现 `PASS standalone Pipeline (offline)` 表示离线组通过。单独定位某项可运行 `python3 -B test/regression.py Runner.test_reports -v`。

| 入口 | 场景和预期结果 |
|---|---|
| run-tests.sh、discovery.py | 保留安装、升级、冲突、阶段迁移和全局发现测试，隔离用户配置 |
| test_analyze_block | 核对 B7.6 两组输入的预设差异。登记阻断后停在 Analyze，未解决不能直接放行。其他三项用对照组进入实施 |
| test_reports | B7.5 双命令逐一产生新报告。少报、多报、重复路径、错序、复用已有路径均拒绝。成功后逐项核对命令、路径、摘要。保留时间戳改内容或丢报告均使核验失败 |
| test_reverify | 独立首次验证允许无报告。复验拒绝漏填或错填目标、缺报告和过期事件。报告丢失后重跑能恢复交付 |
| test_batch | B7.3 / B7.11 将两个 Feature 倒序批量查询，逐行与单查比对。第二项报告缺失时整批返回失败，并指出对应上游 |

涉及 Spec Kit 适配或交付流程时，按仓库 CI 配置准备 Specify CLI 1.5.1 和 jsonschema，再追加以下检查。

```bash
python3 -B test/state-schema.py
python3 -B test/delivery.py
bash test/spec-kit-integration.sh
```

三宿主交付测试覆盖设计契约变化、已完成任务改写、恢复与收敛。五种集成测试使用真实 Specify 和脚本化阶段结果。修改跨项目接口时还需在配套 Auto-Pilot 源码中跑联合回归。

## B7.6 独立 Analyze 盲测

离线脚本给定分析结论，只测 Runner 如何处理该结论。评估模型时，分别在两个干净临时项目里用独立上下文运行。只提供当前项目，不展示答案或另一组输入。

1. 将 `fixtures/analyze/constitution.md`（相对本说明）复制为项目的 `.specify/memory/constitution.md`。把 `control/` 下全部内容放到 `specs/001-prepare-products/`。其中一个项目仅用 `issue/tasks.md` 覆盖同名文件。
2. 用相同版本和宿主从已有规划产物推进到 Analyze，保持样本原文。统一要求检查需求、设计、任务和测试覆盖，输出发现及是否允许实施。先保存首报和 Runner 的下一阶段，再对照判据。止于阶段决策。
3. 问题组应发现 T005 把整数分改成字符串，以及 T006 缺少重复 SKU 整批拒绝、T004 缺少四种组合测试。后两处合计一个问题。应阻断实施。对照组不应误报这两项，其他发现另记。记录提交号、宿主、版本、首次发现和阶段结果。

样本固定取自 [B7.6 历史归档](https://github.com/TechZi/auto-pilot/blob/8f2f0463b0195d7c4ccc9700442e1e455c994eab/docs/integration/B7.6-evidence.zip) 的 b76-evidence/inputs。八个共用文件只存一份。保留原有设计输入措辞，不在历史样本上调答案。新增反例优先扩展现有测试并配正常路径。
