# speckit-pipeline 升级复盘：一条命令跑通后，还要看什么？

2026-12 · B1 至 B7.13。本文回顾当时用 Spec Kit 1.5.1 验证单 Feature 流程时的判断失误。历史版本号只用来定位问题。当前约定见 [AGENTS.md](../AGENTS.md)，测试入口见[独立回归说明](../test/regression.md)。

## 1. 第一个偏差发生在输出顺序

最初怀疑接入 Auto-Pilot 后，外层编排削弱了 Analyze。于是用同一份输入比较 A 官方 Analyze、B 独立 Pipeline、C 联合路径。三组都识别了预埋问题。真正的分歧在交付顺序上，B 已经出现先登记阻塞、后交完整分析报告的现象，C 也一样。问题在单独运行时就能出现，先查 Pipeline 的交付指令，能少改一层。

后来做了 18 轮正式对照。两种输入、三个入口、每种组合重复三次。问题组的九轮都发现了两类问题。B 和 C 的问题组均停在 Analyze，对照组均允许进入 implement。A 给出建议，没有 Runner 状态。官方入口的两次对照还提出了其他 HIGH 问题，不能把“对照”理解成绝对没有歧义。

复核时，18 份对照报告加上联合验收的 11 份报告，都能核对到文件。**文件存在、报告内容完整、用户在登记前看到报告，是三件不同的事。** 后两次补测能核对主会话输出顺序，不能倒推历史 29 份报告的客户端展示，更不能并成 20 轮盲测。

下一轮若修改提示词，用[独立盲测步骤](../test/regression.md)重建两组输入。封存首次公开答复和随后的登记记录，分别评分析内容、用户可见顺序和阶段处置。脚本把 blocked 传给 Runner，只能证明 Runner 执行了给定结论。

## 2. 计划提到了契约，契约变化却没有触发重分析

B4.1 的反例很容易漏看。计划明确写了必须实现某份契约，直接链接 schema.proto。人读起来不会有疑问，但该文件没进入设计摘要，Runner 仍允许进入审查。只提示 Agent “记得登记”无法堵住直接调用 Runner 的路径。

B4.2 把必要输入和背景引用分开。B4.3 又发现，声明前有四个空格或制表符时，旧逻辑可能跳过它。下次只改一项输入，按下表对照，比从头重跑整个项目更容易定位。

| 对照动作 | 观察点 |
|---|---|
| 只写普通本地内联链接，未声明用途 | 未被既有摘要覆盖时，Analyze 不应放行 |
| 在计划正文写 `Design-Input: schema.proto`，再改契约内容 | 原分析应失效，恢复后回到 Analyze |
| 保留相同声明，分别加缩进、放进围栏代码块 | 正文缩进仍有效，围栏示例不应变成依赖 |
| 引用确属背景的 old.md | 在分析备注单独写 `Background: old.md` 并保留实际分析依据，避免用背景分类绕过必要契约 |

B7.8 又出现了路径基准错误。第一单分析称无发现，登记时 Runner 却找不到设计输入。计划把仓库根目录的批准文件当作 Feature 目录里的文件。将同一版本的批准文件按原字节放进 Feature，修正 quickstart 的相对路径后重新分析，才通过。先看文件到底相对哪个目录，再决定是否改解析器。纯文字提到的外部约束仍需要审查者识别。

## 3. 收敛阶段最难的是允许追加，同时保护旧任务

曾有两种相反的风险。按连接词白名单猜语义会误拒合法描述，放宽成“有几个词、末尾有括号”又能让没有来源的任务进入返工。

[交付测试](../test/delivery.py) 在已有 T001 后追加 `T002 Reject None per FR-1 (partial)`。把编号换成 T099、去掉来源、把类别改成 whatever，或者趁机改写旧任务，都应失败。正常追加也要保留，防止通过一律拒绝来“修好”负例。来源是否真的支持这个改动，仍要回到 FR-1 核对。升级 Spec Kit 时先对照新版本 Converge 的追加格式，再判断旧断言是否过时。

## 4. 相同的版本号，为什么恢复结果不同

B5.2 和 B6.1 都标为 0.6.0，丢报告后的行为却不同。早期 doctor 甚至会接受只被替换了 run.py 的混装项目。后来配套检查增加了两处证据，doctor 对比项目中的 Runner 和候选源码，外层在取得 inspect 结果时核对版本。状态格式相同仍然不足以证明执行行为一致。

遇到“干净项目能跑，旧项目恢复失败”，先记录候选提交和项目内实际安装文件。从准备验证的 Pipeline 源码根目录运行：

```bash
bin/speckit-pipeline doctor --project "$PROJECT"
```

PROJECT 指向待检查项目。先保留原现场，在副本里对照正确组合和只换 Runner 的组合。不要一上来强制覆盖旧项目，否则最有用的混装证据也会消失。doctor 通过后仍要验证具体行为。

## 5. 验证报告丢了，先分清走的是哪条路径

B7.4 复现过同一条命令本轮执行零例、上轮执行一例，外层却接收上轮报告的情况。B7.5 把命令与新报告绑定在发生执行的地方。独立路径的兼容性和联合验收的证据要求需要分别测。

| 路径 | 可重放的判断 |
|---|---|
| 独立首次验证 | 保留不带报告的正常验证及收敛。它不提供联合接收所需的报告绑定 |
| 提供报告的验证 | 每条命令对应一个全新路径，按顺序生成。缺份、多份、反序、路径重复、文件预先存在均应拒绝 |
| 纯复验 | `resume --reverify` 指定的事件必须与 `verify --target` 一致。报告丢失后不能直接收敛，重新生成并核对。换到新事件后拒绝迟到的旧事件 |
| 多上游核验 | 先逐个 inspect，再倒序批查。第二个上游丢报告时，即使第一行已输出，整批也必须按失败处理 |

还有一次，macOS 上的 Python 将框架启动器路径写入 sys.orig_argv 的首项，与调用方的 sys.executable 不同，导致双命令样本报错。对照实际发起的参数和报告里的参数后，只修了样本记录命令的方式。下次遇到路径差异，先查报告生成程序，别直接把运行时比较放宽成只比文件名。

## 6. 下一次升级的最短验证路径

从源码根目录执行 `bash test/regression.sh`。只查证据归属可运行 `python3 -B test/regression.py Runner.test_reports -v`。涉及真实 Specify 适配时，追加[状态结构、三宿主交付和五种集成检查](../test/regression.md)。这些测试使用脚本化决策，模型分析质量仍需独立盲测。涉及外层接收契约时，再去配套 Auto-Pilot 验证它会拒绝错误申报。

历史原始记录保存在同一批次的归档中，离线执行无需下载。可按问题回查 [B1 首次偏差](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B1-baseline-2026-12-28.md)、[B4.3 输入与追加](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B4.3-2026-12-28.md)、[B7.2 混装](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B7.2-2026-12-28.md)、[B7.5 报告绑定](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B7.5-2026-12-28.md)、[B7.6 对照](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B7.6-2026-12-28.md)、[B7.8 路径与返工](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B7.8-2026-12-28.md)及 [B7.9 证据边界](https://github.com/TechZi/auto-pilot/blob/69c93539a4d67cef5a20cfabaa292175759c1e16/docs/integration/auto-pilot-B7.9-2026-12-28.md)。
