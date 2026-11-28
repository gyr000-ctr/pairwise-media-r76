# inputremap

## 题面（可直接粘贴）

输入重映射（组合键 + 冲突消解）。约束：同一输入可映射到多个动作且按优先级择一（其余被吞掉）；组合键需全部按下且按序（序敏感可配）；冲突图必须无环（成环报错并给出环）；解绑后动作不再触发（≤1e-12）；1 万次查询不超过 300 ms；非法键可区分报错。 工作目录为仓库内的 inputremap/。 验收：cd inputremap && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd inputremap && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
