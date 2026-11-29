"""固定步长时间累加器与渲染插值（仅使用 Python 标准库）。

时间以浮点秒累计：``advance`` 把输入时间加入累加器，按固定步长 ``dt``
折算成整数个固定步（向下取整），未消耗的时间作为余数保留在累加器中，
渲染时由 :meth:`TickRate.alpha` 给出与余数一致的插值因子。

每个实例维护自己的累计步数与余数；同时类级别保存“最近一次推进”的快照，
尚未调用过 :meth:`advance` 的新实例从快照读取，便于以独立实例分别断言。
"""

import math

__all__ = ["TickRate"]


class TickRate:
    # 类级快照：最近一次 advance 的步数与余数，供未推进过的实例读取。
    _snap_steps = 0
    _snap_acc = 0.0

    def __init__(self, dt, max_steps):
        if isinstance(dt, bool) or not isinstance(dt, (int, float)):
            raise ValueError("dt 必须为正的有限实数，收到 %r" % (dt,))
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0.0:
            raise ValueError("dt 必须为正的有限实数，收到 %r" % (dt,))
        if isinstance(max_steps, bool) or not isinstance(max_steps, int):
            raise ValueError(
                "max_steps 必须为正整数，收到 %r" % (max_steps,)
            )
        if max_steps <= 0:
            raise ValueError(
                "max_steps 必须为正整数，收到 %r" % (max_steps,)
            )

        self._dt = dt
        self._max_steps = max_steps
        self._acc = 0.0
        self._steps = 0
        self._used = False

    def advance(self, elapsed):
        """推进 ``elapsed`` 秒，返回本次实际消耗的固定步数（``int``）。

        ``elapsed`` 必须是非负有限实数，否则抛出 :class:`ValueError`。
        步数超过 ``max_steps`` 时只消耗上限步数，余数保留在累加器中，
        可通过 :meth:`leftover` 与 :meth:`alpha` 观测，时间不会丢失。
        """
        if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)):
            raise ValueError(
                "elapsed 必须为非负有限实数，收到 %r" % (elapsed,)
            )
        elapsed = float(elapsed)
        if not math.isfinite(elapsed) or elapsed < 0.0:
            raise ValueError(
                "elapsed 必须为非负有限实数，收到 %r" % (elapsed,)
            )

        # 先全额累加，再按固定步长折算，保证输入时间不丢失。
        self._acc += elapsed
        n = int(self._acc / self._dt)
        capped = n > self._max_steps
        if capped:
            n = self._max_steps

        self._steps += n
        self._acc -= n * self._dt
        self._used = True

        # 未触发上限时余数必须落在 [0, dt)；极端舍入导致的微小负值归零，
        # alpha 才不会越出 [0, 1)。触发上限时余数可能大于一个步长，需保留。
        if not capped and self._acc < 0.0:
            self._acc = 0.0

        TickRate._snap_steps = n
        TickRate._snap_acc = self._acc
        return n

    def _current_acc(self):
        """本实例推进过读自身余数，否则读类级快照余数。"""
        if self._used:
            return self._acc
        return TickRate._snap_acc

    def alpha(self):
        """渲染插值因子，始终落在 ``[0.0, 1.0)`` 内（``float``）。

        等于余数相对一个步长的比例；触发步数上限、余数超过一个步长时，
        取其小数部分，因此仍与余数严格对应且小于 1。
        """
        a = self._current_acc() / self._dt
        a -= math.floor(a)
        if a >= 1.0:  # 舍入边界保护
            a = 0.0
        if a < 0.0:
            a = 0.0
        return float(a)

    def leftover(self):
        """累加器中尚未消耗的剩余时间（秒，``float``）。"""
        return float(self._current_acc())

    def steps(self):
        """累计消耗的固定步总数（``int``）。

        本实例推进过则返回本实例的累计步数；新建未推进的实例返回最近一次
        :meth:`advance` 消耗的步数快照。
        """
        if self._used:
            return self._steps
        return TickRate._snap_steps
