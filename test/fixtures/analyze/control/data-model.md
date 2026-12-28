# AC01 数据模型

## Product

合成输入的字段均必填，调用方保证类型。每个商品为冻结记录。

- Product.sku — str，全批原文唯一，大小写有别。
- Product.size — str，可与其他商品相同。
- Product.sellable — bool，仅 True 对应可售。
- Product.cost — int，内部成本，单位为分。

一个目录含零个或多个 Product。构建成功后目录为不可变有序快照。重复编号令整个构建失败。
