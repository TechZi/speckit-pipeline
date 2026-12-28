# 本地验收

在项目根目录使用 Python 3.14，无需安装依赖。运行 `python3 -B -m unittest discover -v`。
按 contracts/prepare.md 和 data-model.md 核对四类有效输入、四种重复组合，以及单次迭代和源列表变更后的快照。所有测试应通过，无需启动服务。
