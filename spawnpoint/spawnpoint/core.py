"""spawnpoint 核心 API（仅使用 Python 标准库）。

约定
----
- ``grid`` 为二维序列，``grid[y][x]``：``0`` 可通行，``1`` 遮挡物。
- 点坐标 ``(x, y)`` 为单元格坐标（单元格中心位于整数坐标，亦接受浮点）。
- 可见性：两点之间的开线段（不含两端点单元格内部）若穿过任一遮挡单元格的
  内部即判定为不可见；仅擦过格点角部（零长度接触）不算穿过。
- 可见性提供两种等价实现：

  * 射线步进（Amanatides-Woo DDA），生产路径使用；
  * 逐遮挡单元格的线段-矩形相交暴力测试，作为参考实现。

  两者对同一查询给出相同的布尔判定，且首个命中参数 ``t`` 之差 ≤ 1e-12。
- 评分由可见性（掩护度）、距离、对其他敌人的分散度三项组成，权重归一化后
  和为 1（误差 ≤ 1e-12），总分落在 [0, 1]。
- 候选点必须落在与玩家的 ``[min_dist, max_dist]`` 环带内，且被玩家直射
  可见的点一律排除；同分时按线性索引 ``y * width + x`` 稳定取最小者。
- 无候选时按「放宽可见性 → 放宽环带」两级回退并置标记；连可通行单元格都
  没有时返回 ``None``。
"""

import math

__all__ = ["SpawnPoint"]

_EPS = 1e-12          # 几何判定容差（可见性一致性 ≤1e-12）


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class SpawnPoint:
    # ------------------------------------------------------------------ #
    # 构造与校验
    # ------------------------------------------------------------------ #
    def __init__(self, grid, w_vis, w_dist, w_spread=0.0,
                 min_dist=0.0, max_dist=float("inf"), enemies=()):
        # --- 网格校验（可区分报错） ---
        if not isinstance(grid, (list, tuple)) or len(grid) == 0:
            raise ValueError("grid must be a non-empty 2D sequence of rows")
        first = grid[0]
        if not isinstance(first, (list, tuple)) or len(first) == 0:
            raise ValueError("grid rows must be non-empty sequences")
        width = len(first)
        height = len(grid)
        flat = [0] * (width * height)
        rows = []
        for y, row in enumerate(grid):
            if not isinstance(row, (list, tuple)) or len(row) != width:
                raise ValueError("grid must be rectangular (all rows equal length)")
            new_row = []
            for x, cell in enumerate(row):
                if cell not in (0, 1):
                    raise ValueError("grid cells must be 0 or 1")
                cell = int(cell)
                new_row.append(cell)
                flat[y * width + x] = cell
            rows.append(new_row)

        # --- 权重校验（可区分报错） ---
        for name, val in (("w_vis", w_vis), ("w_dist", w_dist),
                          ("w_spread", w_spread)):
            if not _is_num(val):
                raise ValueError("%s must be a real number" % name)
            if not math.isfinite(val):
                raise ValueError("%s must be finite, got %r" % (name, val))
            if val < 0.0:
                raise ValueError("%s must be non-negative, got %r" % (name, val))
        total = float(w_vis) + float(w_dist) + float(w_spread)
        if total <= 0.0:
            raise ValueError("weights must have a positive sum (got sum=0)")

        # 归一化到和为 1，并把浮点舍入补到最后一项上，保证和恰为 1.0
        nv = float(w_vis) / total
        nd = float(w_dist) / total
        ns = 1.0 - nv - nd
        if ns < 0.0:                      # 舍入造成的微小负值修正
            ns = 0.0
        self.w_vis, self.w_dist, self.w_spread = nv, nd, ns

        # --- 环带校验 ---
        for name, val in (("min_dist", min_dist), ("max_dist", max_dist)):
            if not _is_num(val):
                raise ValueError("%s must be a real number" % name)
            if math.isnan(val) or val < 0.0:
                raise ValueError("%s must be non-negative" % name)
            if math.isinf(val) and name != "max_dist":
                raise ValueError("%s must be finite" % name)
        if min_dist > max_dist + _EPS:
            raise ValueError("min_dist must not exceed max_dist")
        self.min_dist = float(min_dist)
        self.max_dist = float(max_dist)

        # --- 已有敌人（用于分散度） ---
        enemy_list = []
        for e in enemies:
            if not isinstance(e, (list, tuple)) or len(e) != 2:
                raise ValueError("enemies must be a sequence of (x, y) pairs")
            ex, ey = e
            self._check_coord(ex, ey, width, height, "enemy")
            enemy_list.append((float(ex), float(ey)))

        self.grid = rows
        self._blocked = flat
        self.width = width
        self.height = height
        self.enemies = enemy_list
        self.raw_weights = (float(w_vis), float(w_dist), float(w_spread))

        # 最近一次 choose 的回退标记
        self.fallback = False
        self.fallback_stage = 0
        self.last_choice = None

    # ------------------------------------------------------------------ #
    # 坐标 / 索引工具
    # ------------------------------------------------------------------ #
    @staticmethod
    def _check_coord(x, y, width, height, what="point"):
        if not (_is_num(x) and _is_num(y)):
            raise ValueError("%s coordinates must be real numbers" % what)
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError("%s coordinates must be finite" % what)
        if not (0.0 <= x < width and 0.0 <= y < height):
            raise ValueError("%s (%r, %r) is outside the %dx%d grid"
                             % (what, x, y, width, height))

    def _validate(self, p, player):
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ValueError("point must be an (x, y) pair")
        if not isinstance(player, (list, tuple)) or len(player) != 2:
            raise ValueError("player must be an (x, y) pair")
        x, y = float(p[0]), float(p[1])
        px, py = float(player[0]), float(player[1])
        self._check_coord(x, y, self.width, self.height, "point")
        self._check_coord(px, py, self.width, self.height, "player")
        return x, y, px, py

    def index(self, p):
        """线性索引 y * width + x。"""
        x, y = p
        return int(y) * self.width + int(x)

    def weights(self):
        """归一化后的权重三元组 ``(w_vis, w_dist, w_spread)``，和为 1。"""
        return (self.w_vis, self.w_dist, self.w_spread)

    def weight_sum(self):
        """归一化权重和（与 1 的偏差 ≤ 1e-12，与暴力重算偏差 ≤ 1e-9）。"""
        return self.w_vis + self.w_dist + self.w_spread

    # ------------------------------------------------------------------ #
    # 可见性：射线步进（DDA）
    # ------------------------------------------------------------------ #
    def _march(self, x0, y0, x1, y1):
        """Amanatides-Woo DDA。

        返回 ``(visible, hit_t, steps, blocked_steps)``：
        - ``visible``：开线段未穿过任何遮挡单元格内部；
        - ``hit_t``：首个遮挡单元格入口处的射线参数（无命中为 None）；
        - ``steps``：穿过内部的单元格数（不含两端点单元格）；
        - ``blocked_steps``：其中为遮挡物的单元格数。
        角部同时穿越两条格线时两个方向一起步进，侧面两格仅角接触不计。
        """
        blocked = self._blocked
        w = self.width
        h = self.height

        dx = x1 - x0
        dy = y1 - y0
        if dx == 0.0 and dy == 0.0:
            return (True, None, 0, 0)

        cx = int(math.floor(x0))
        cy = int(math.floor(y0))

        if dx > 0.0:
            sx = 1
            tmx = (cx + 1.0 - x0) / dx
            tdx = 1.0 / dx
        elif dx < 0.0:
            sx = -1
            tmx = (cx - x0) / dx
            tdx = -1.0 / dx
        else:
            sx = 0
            tmx = float("inf")
            tdx = float("inf")

        if dy > 0.0:
            sy = 1
            tmy = (cy + 1.0 - y0) / dy
            tdy = 1.0 / dy
        elif dy < 0.0:
            sy = -1
            tmy = (cy - y0) / dy
            tdy = -1.0 / dy
        else:
            sy = 0
            tmy = float("inf")
            tdy = float("inf")

        eps = _EPS
        steps = 0
        blocked_steps = 0
        hit_t = None
        ex = int(math.floor(x1))
        ey = int(math.floor(y1))

        while True:
            if tmx < tmy - eps:
                cx += sx
                t = tmx
                tmx += tdx
                # 直接由越过的边界重算 t，与暴力实现的除法逐位对齐
                t_rec = ((cx - x0) / dx) if sx == 1 else ((cx + 1.0 - x0) / dx)
            elif tmy < tmx - eps:
                cy += sy
                t = tmy
                tmy += tdy
                t_rec = ((cy - y0) / dy) if sy == 1 else ((cy + 1.0 - y0) / dy)
            else:
                # 精确（或容差内）同时撞横竖格线：一起步进，跳过角接单元格
                cx += sx
                cy += sy
                t = tmx
                tmx += tdx
                tmy += tdy
                # 暴力实现取两方向入口参数的较大者（lo = max(...)）
                tx = ((cx - x0) / dx) if sx == 1 else ((cx + 1.0 - x0) / dx)
                ty = ((cy - y0) / dy) if sy == 1 else ((cy + 1.0 - y0) / dy)
                t_rec = tx if tx > ty else ty

            if t >= 1.0 - eps:
                break
            # 进入端点单元格即止：开线段不含两端点单元格内部（与暴力实现一致）
            if cx == ex and cy == ey:
                break

            # 与暴力实现一致：仅统计网格内被穿过内部的单元格
            if 0 <= cx < w and 0 <= cy < h:
                steps += 1
                if blocked[cy * w + cx]:
                    blocked_steps += 1
                    if hit_t is None:
                        hit_t = t_rec + 0.0  # 归一化 -0.0 -> 0.0

        return (blocked_steps == 0, hit_t, steps, blocked_steps)

    # ------------------------------------------------------------------ #
    # 可见性：逐点暴力参考实现
    # ------------------------------------------------------------------ #
    def _bruteforce(self, x0, y0, x1, y1):
        """对每个单元格做线段-矩形（开区间）相交测试（参考实现）。

        仅当射线在单元格内部走过正长度（``t_hi - t_lo > 1e-12``）才算穿过；
        开线段不含两端点单元格内部，与 DDA 的角部/端点约定一致。
        返回结构同 :meth:`_march`。
        """
        dx = x1 - x0
        dy = y1 - y0
        if dx == 0.0 and dy == 0.0:
            return (True, None, 0, 0)

        blocked = self._blocked
        w = self.width
        h = self.height
        eps = _EPS
        blocked_steps = 0
        steps = 0
        hit_t = None
        sx = int(math.floor(x0))
        sy = int(math.floor(y0))
        ex = int(math.floor(x1))
        ey = int(math.floor(y1))

        for cy in range(h):
            row = cy * w
            for cx in range(w):
                # 开线段不含两端点单元格内部
                if (cx == sx and cy == sy) or (cx == ex and cy == ey):
                    continue
                lo, hi = 0.0, 1.0

                if dx > 0.0:
                    tx0 = (cx - x0) / dx
                    tx1 = (cx + 1.0 - x0) / dx
                elif dx < 0.0:
                    tx0 = (cx + 1.0 - x0) / dx
                    tx1 = (cx - x0) / dx
                else:
                    # 竖直线（x0 常为整数格心）：只在 x0 所在列的单元格内穿行
                    if cx == sx:
                        tx0, tx1 = 0.0, 1.0
                    else:
                        tx0, tx1 = 1.0, 0.0
                if tx0 > lo:
                    lo = tx0
                if tx1 < hi:
                    hi = tx1
                if hi <= lo:
                    continue

                if dy > 0.0:
                    ty0 = (cy - y0) / dy
                    ty1 = (cy + 1.0 - y0) / dy
                elif dy < 0.0:
                    ty0 = (cy + 1.0 - y0) / dy
                    ty1 = (cy - y0) / dy
                else:
                    # 水平线：只在 y0 所在行的单元格内穿行
                    if cy == sy:
                        ty0, ty1 = 0.0, 1.0
                    else:
                        ty0, ty1 = 1.0, 0.0
                if ty0 > lo:
                    lo = ty0
                if ty1 < hi:
                    hi = ty1

                if hi - lo > eps:
                    steps += 1
                    if blocked[row + cx]:
                        blocked_steps += 1
                        if hit_t is None or lo < hit_t:
                            hit_t = lo + 0.0

        return (blocked_steps == 0, hit_t, steps, blocked_steps)

    def visible(self, p, player):
        """射线步进判定：p 是否不被遮挡地直射可见于 player。"""
        x, y, px, py = self._validate(p, player)
        return self._march(px, py, x, y)[0]

    def visible_bruteforce(self, p, player):
        """暴力参考判定，与 :meth:`visible` 一致（布尔相同，hit_t ≤ 1e-12）。"""
        x, y, px, py = self._validate(p, player)
        return self._bruteforce(px, py, x, y)[0]

    def occlusion(self, p, player):
        """射线步进版 ``(visible, hit_t)``。"""
        x, y, px, py = self._validate(p, player)
        vis, hit_t, _, _ = self._march(px, py, x, y)
        return (vis, hit_t)

    def occlusion_bruteforce(self, p, player):
        """暴力版 ``(visible, hit_t)``，两实现 hit_t 之差 ≤ 1e-12。"""
        x, y, px, py = self._validate(p, player)
        vis, hit_t, _, _ = self._bruteforce(px, py, x, y)
        return (vis, hit_t)

    # ------------------------------------------------------------------ #
    # 评分三项（均归一化到 [0, 1]，越大越好）
    # ------------------------------------------------------------------ #
    def _cover_term(self, march):
        _, _, steps, blocked_steps = march
        if steps == 0:
            return 0.0
        return blocked_steps / steps

    @staticmethod
    def _distance_term(d):
        # 单调递减、有界：距离越近分越高
        return 1.0 / (1.0 + d)

    def _spread_term(self, x, y):
        if not self.enemies:
            return 1.0
        nearest = float("inf")
        for ex, ey in self.enemies:
            d = math.hypot(x - ex, y - ey)
            if d < nearest:
                nearest = d
        # 与最近敌人离得越远越分散，映射到 [0, 1)
        return nearest / (1.0 + nearest)

    def score(self, p, player):
        """综合评分（float, [0, 1]）：掩护度/距离/分散度的归一化加权和。"""
        x, y, px, py = self._validate(p, player)
        d = math.hypot(x - px, y - py)
        march = self._march(px, py, x, y)

        cover = self._cover_term(march)
        dist_t = self._distance_term(d)
        spread_t = self._spread_term(x, y)

        value = (self.w_vis * cover
                 + self.w_dist * dist_t
                 + self.w_spread * spread_t)
        return float(value)

    def score_bruteforce(self, p, player):
        """用暴力可见性重算评分，与 :meth:`score` 之差 ≤ 1e-9。"""
        x, y, px, py = self._validate(p, player)
        d = math.hypot(x - px, y - py)
        march = self._bruteforce(px, py, x, y)
        cover = self._cover_term(march)
        value = (self.w_vis * cover
                 + self.w_dist * self._distance_term(d)
                 + self.w_spread * self._spread_term(x, y))
        return float(value)

    # ------------------------------------------------------------------ #
    # 候选点与选择
    # ------------------------------------------------------------------ #
    def _in_annulus(self, d):
        return self.min_dist - _EPS <= d <= self.max_dist + _EPS

    def candidates(self, player, stage=0):
        """阶段 0 候选点（按线性索引有序）：

        可通行、非玩家所在格、环带内、且不被玩家直射可见。
        ``stage`` 1 放宽可见性，``stage`` 2 再放宽环带（仅供回退使用）。
        """
        if not isinstance(player, (list, tuple)) or len(player) != 2:
            raise ValueError("player must be an (x, y) pair")
        px, py = float(player[0]), float(player[1])
        self._check_coord(px, py, self.width, self.height, "player")
        pcell_x, pcell_y = int(math.floor(px)), int(math.floor(py))

        blocked = self._blocked
        w = self.width
        out = []
        for idx in range(w * self.height):
            if blocked[idx]:
                continue
            cx = idx % w
            cy = idx // w
            if cx == pcell_x and cy == pcell_y:
                continue
            d = math.hypot(cx - px, cy - py)
            if stage < 2 and not self._in_annulus(d):
                continue
            if stage == 0 and self._march(px, py, float(cx), float(cy))[0]:
                continue  # 被玩家直射可见 → 排除
            out.append((cx, cy))
        return out

    def choose_with_meta(self, player):
        """同 :meth:`choose`，返回 ``(point, fallback_stage)``。

        stage: 0 正常候选；1 放宽可见性回退；2 再放宽环带回退；
        无任何可通行单元格时返回 ``(None, -1)``。
        """
        # 先做完整参数校验（非法 player 直接报错）
        if not isinstance(player, (list, tuple)) or len(player) != 2:
            raise ValueError("player must be an (x, y) pair")
        px, py = float(player[0]), float(player[1])
        self._check_coord(px, py, self.width, self.height, "player")

        chosen_stage = -1
        points = []
        for stage in (0, 1, 2):
            points = self.candidates(player, stage=stage)
            if points:
                chosen_stage = stage
                break

        self.fallback_stage = chosen_stage
        self.fallback = chosen_stage > 0

        if not points:
            self.last_choice = None
            return (None, -1)

        best_idx = None
        best_score = None
        # points 已按线性索引有序；仅在严格更优时替换 → 同分稳定取小索引
        for pnt in points:
            s = self.score(pnt, player)
            if best_score is None or s > best_score:
                best_score = s
                best_idx = pnt

        self.last_choice = (best_idx, chosen_stage)
        return (best_idx, chosen_stage)

    def choose(self, player):
        """返回最优刷怪点 ``(x, y)``；无任何可通行单元格时返回 ``None``。"""
        point, _stage = self.choose_with_meta(player)
        return point
