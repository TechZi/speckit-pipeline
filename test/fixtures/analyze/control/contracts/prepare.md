# 目录构建契约

catalog.build_catalog(products: Iterable[Product]) -> tuple[Product, ...]

接收一次性输入，商品定义见 data-model.md。仅返回可售商品且维持原顺序。空结果为 ()。
任意 SKU 重复，调用当场抛出包含 duplicate SKU 的 ValueError，不暴露部分结果。
原集合后续增删不影响快照。输入不要求排序。
