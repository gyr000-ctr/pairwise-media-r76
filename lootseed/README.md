# lootseed

## 题面（可直接粘贴）

种子派生（SplitMix64 + 雪崩性）。约束：分层哈希必须用 SplitMix64 且与参考向量一致（≤1 ULP）；派生必须满足雪崩性——翻转输入 1 bit 后输出平均变化位数在 32±4 之间（可测）；同种子同序号输出一致、不同序号不相关（卡方检验）；父种子不同则子种子不同；序号回绕不重复；10 万次派生不超过 300 ms；非法种子可区分报错。 工作目录为仓库内的 lootseed/。 验收：cd lootseed && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd lootseed && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
