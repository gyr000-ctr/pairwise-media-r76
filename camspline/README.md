# camspline

## 题面（可直接粘贴）

相机样条（位置 + 朝向 + 时间-弧长映射）。约束：相机通过所有控制点（≤1e-9）；朝向由四元数球面插值给出且单位化（≤1e-9）；时间到弧长的映射单调且与解析式 ≤1e-9；速度连续（相邻采样速度差有上界）；1 万次采样不超过 500 ms；非法控制点可区分报错。 工作目录为仓库内的 camspline/。 验收：cd camspline && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd camspline && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
