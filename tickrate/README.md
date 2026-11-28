# tickrate

## 题面（可直接粘贴）

固定步长与插值（累加器）。约束：固定步长累加器不丢时间（总推进与输入时间差 ≤1e-9）；渲染插值因子 alpha ∈ [0,1) 且与余数一致（≤1e-9）；步数上限触发时保留余数（可测）；长时间运行无累加漂移（10 万步后误差 ≤1e-6）；10 万次 tick 不超过 400 ms；非法步长可区分报错。 工作目录为仓库内的 tickrate/。 验收：cd tickrate && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd tickrate && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
