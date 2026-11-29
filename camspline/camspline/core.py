"""camspline 核心 API：位置样条 + 四元数球面插值 + 时间-弧长映射。

仅使用 Python 标准库。

设计说明
--------
* 位置：以控制点索引为样条节点的自然三次样条（C2 连续）。样条由分段
  三次多项式精确表达，因此在节点处严格通过控制点；C2 连续性保证速度
  （位置对时间的导数）连续。
* 朝向：在相邻控制点的单位四元数之间做最短路径球面插值（slerp），
  输出再做一次单位化，保证 ``|q| - 1 <= 1e-9``。
* 时间参数：``t ∈ [0, 1]`` 线性映射到样条参数 ``u = t * (n - 1)``，
  因而 ``at(i / (n - 1))`` 恰好落在第 ``i`` 个控制点上。
* 时间-弧长映射：``arc_length(t)`` 为速度 ``|dP/dt|`` 在 ``[0, t]`` 上的
  积分，采用 16 点 Gauss-Legendre 求积逐段累加。对直线段速度恒定，
  求积是精确的（与解析式误差为 0）；对一般曲线误差远小于 1e-9。
  速度非负，故该映射单调不减；无零速段时严格递增。

四元数用 4 元组表示，分量顺序不影响 slerp 结果。
"""

import math
from numbers import Real

__all__ = [
    "CamSpline",
    "CamSplineError",
    "InvalidControlPointError",
    "InvalidOrientationError",
    "InvalidParameterError",
]


class CamSplineError(ValueError):
    """camspline 所有输入错误的基类（ValueError 的子类，便于区分）。"""


class InvalidControlPointError(CamSplineError):
    """控制点非法：数量不足、维度错误、坐标非有限等。"""


class InvalidOrientationError(CamSplineError):
    """朝向非法：数量不匹配、维度错误、零范数或非有限分量。"""


class InvalidParameterError(CamSplineError):
    """采样参数非法：非实数、NaN/Inf 或超出 [0, 1]。"""


def _gauss_legendre(n):
    """在 [-1, 1] 上生成 n 点 Gauss-Legendre 节点与权重。"""
    nodes = []
    weights = []
    for i in range(1, n + 1):
        # 初始猜测：Chebyshev 近似。
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        derivative = 0.0
        for _ in range(100):
            p_prev, p_curr = 1.0, x  # P_0, P_1
            for k in range(2, n + 1):
                p_prev, p_curr = p_curr, (
                    (2 * k - 1) * x * p_curr - (k - 1) * p_prev
                ) / k
            # P_n'(x) = n * (x * P_n(x) - P_{n-1}(x)) / (x^2 - 1)
            derivative = n * (x * p_curr - p_prev) / (x * x - 1.0)
            dx = p_curr / derivative
            x -= dx
            if abs(dx) <= 1e-16:
                break
        nodes.append(x)
        weights.append(2.0 / ((1.0 - x * x) * derivative * derivative))
    return tuple(nodes), tuple(weights)


_GL_NODES, _GL_WEIGHTS = _gauss_legendre(16)


def _as_sequence(value, index, kind):
    """把控制点/朝向统一转成 tuple；维度/类型错误给出可区分的异常。"""
    if isinstance(value, (str, bytes)):
        raise index(f"{kind} {index}必须是数字序列，而不是字符串")
    try:
        items = tuple(value)
    except TypeError:
        raise index(f"{kind} {index}必须是可迭代的数字序列") from None
    return items


def _parse_points(points):
    if isinstance(points, (str, bytes)):
        raise InvalidControlPointError("points 必须是三维坐标序列")
    try:
        raw = list(points)
    except TypeError:
        raise InvalidControlPointError("points 必须是可迭代的三维坐标序列") from None
    if not raw:
        raise InvalidControlPointError("points 不能为空，至少需要 2 个控制点")

    parsed = []
    for i, point in enumerate(raw):
        coords = _as_sequence(point, i, "控制点")
        if len(coords) != 3:
            raise InvalidControlPointError(
                f"控制点 {i} 必须是三维坐标，实际维度为 {len(coords)}"
            )
        values = []
        for axis, value in enumerate(coords):
            if isinstance(value, bool) or not isinstance(value, Real):
                raise InvalidControlPointError(
                    f"控制点 {i} 的第 {axis} 个坐标不是实数: {value!r}"
                )
            number = float(value)
            if not math.isfinite(number):
                raise InvalidControlPointError(
                    f"控制点 {i} 的第 {axis} 个坐标不是有限值: {value!r}"
                )
            values.append(number)
        parsed.append(tuple(values))
    return tuple(parsed)


def _parse_orientations(orientations):
    if isinstance(orientations, (str, bytes)):
        raise InvalidOrientationError("orientations 必须是四元数序列")
    try:
        raw = list(orientations)
    except TypeError:
        raise InvalidOrientationError("orientations 必须是可迭代的四元数序列") from None

    parsed = []
    for i, quaternion in enumerate(raw):
        coords = _as_sequence(quaternion, i, "四元数")
        if len(coords) != 4:
            raise InvalidOrientationError(
                f"四元数 {i} 必须是 4 个分量，实际为 {len(coords)} 个"
            )
        values = []
        for axis, value in enumerate(coords):
            if isinstance(value, bool) or not isinstance(value, Real):
                raise InvalidOrientationError(
                    f"四元数 {i} 的第 {axis} 个分量不是实数: {value!r}"
                )
            number = float(value)
            if not math.isfinite(number):
                raise InvalidOrientationError(
                    f"四元数 {i} 的第 {axis} 个分量不是有限值: {value!r}"
                )
            values.append(number)
        norm = math.hypot(*values)
        if norm == 0.0 or not math.isfinite(norm):
            raise InvalidOrientationError(f"四元数 {i} 的范数为 0，无法单位化")
        parsed.append(tuple(value / norm for value in values))
    return tuple(parsed)


def _natural_second_derivatives(values):
    """等距节点的自然三次样条：返回各节点的二阶导数。

    节点间距取 1；边界条件为两端二阶导数为 0（自然边界）。
    三对角方程组用 Thomas 算法求解。
    """
    n = len(values)
    if n <= 2:
        return [0.0] * n

    rhs = [0.0] * n
    for i in range(1, n - 1):
        rhs[i] = 6.0 * (values[i + 1] - 2.0 * values[i] + values[i - 1])

    c_prime = [0.0] * n
    d_prime = [0.0] * n
    for i in range(1, n - 1):
        if i == 1:
            c_prime[i] = 1.0 / 4.0
            d_prime[i] = rhs[i] / 4.0
        else:
            denominator = 4.0 - c_prime[i - 1]
            c_prime[i] = 1.0 / denominator
            d_prime[i] = (rhs[i] - d_prime[i - 1]) / denominator

    second = [0.0] * n
    second[n - 2] = d_prime[n - 2]
    for i in range(n - 3, 0, -1):
        second[i] = d_prime[i] - c_prime[i] * second[i + 1]
    return second


def _slerp(q0, q1, fraction):
    """最短路径球面插值，返回单位四元数。"""
    dot = (q0[0] * q1[0] + q0[1] * q1[1] + q0[2] * q1[2] + q0[3] * q1[3])
    target = q1
    if dot < 0.0:  # 走短弧
        dot = -dot
        target = (-q1[0], -q1[1], -q1[2], -q1[3])

    if dot > 1.0:
        dot = 1.0

    if fraction <= 0.0:
        return q0
    if fraction >= 1.0:
        return target

    if dot > 0.9995:
        # 夹角极小：线性插值后单位化，数值更稳定。
        blended = tuple(
            (1.0 - fraction) * q0[k] + fraction * target[k] for k in range(4)
        )
        norm = math.hypot(*blended)
        return tuple(component / norm for component in blended)

    theta = math.acos(dot)
    sin_theta = math.sin(theta)
    w0 = math.sin((1.0 - fraction) * theta) / sin_theta
    w1 = math.sin(fraction * theta) / sin_theta
    return tuple(w0 * q0[k] + w1 * target[k] for k in range(4))


class CamSpline:
    """通过控制点的相机样条。

    参数
    ----
    points : 长度 n >= 2 的三维坐标序列
    orientations : 与 points 等长的四元数序列（非零范数）
    """

    def __init__(self, points, orientations):
        parsed_points = _parse_points(points)
        parsed_orientations = _parse_orientations(orientations)

        if len(parsed_points) != len(parsed_orientations):
            raise InvalidControlPointError(
                "points 与 orientations 数量必须一致: "
                f"{len(parsed_points)} != {len(parsed_orientations)}"
            )
        if len(parsed_points) < 2:
            raise InvalidControlPointError("至少需要 2 个控制点")

        self._points = parsed_points
        self._orientations = parsed_orientations
        self._n = len(parsed_points)
        self._span = float(self._n - 1)

        # 每个坐标轴独立求解自然三次样条的二阶导数。
        self._second = tuple(
            tuple(_natural_second_derivatives([p[axis] for p in self._points]))
            for axis in range(3)
        )

        # 预先计算各节点处的累积弧长（u 空间，u = t * (n - 1)）。
        cumulative = [0.0]
        for segment in range(self._n - 1):
            cumulative.append(
                cumulative[-1] + self._integral_u(segment, 0.0, 1.0)
            )
        self._cumulative = tuple(cumulative)
        self._total_u = cumulative[-1]

    # ------------------------------------------------------------------
    # 内部求值
    # ------------------------------------------------------------------
    def _locate(self, t):
        """校验时间参数并返回 (段索引, 段内参数 u ∈ [0, 1])。"""
        if isinstance(t, bool) or not isinstance(t, Real):
            raise InvalidParameterError(f"t 必须是实数，实际为 {type(t).__name__}")
        value = float(t)
        if not math.isfinite(value):
            raise InvalidParameterError(f"t 必须是有限值，实际为 {t!r}")
        if value < 0.0 or value > 1.0:
            raise InvalidParameterError(f"t 必须位于 [0, 1] 内，实际为 {t!r}")

        u = value * self._span
        nearest = round(u)
        # 将浮点误差吸附到节点，保证 at(i/(n-1)) 精确落在控制点上。
        if abs(u - nearest) <= 1e-12 * max(1.0, abs(u)):
            u = float(nearest)

        if u <= 0.0:
            return 0, 0.0
        if u >= self._span:
            return self._n - 2, 1.0
        segment = int(u)
        return segment, u - segment

    def _coord(self, axis, segment, u):
        p0 = self._points[segment][axis]
        p1 = self._points[segment + 1][axis]
        m0 = self._second[axis][segment]
        m1 = self._second[axis][segment + 1]
        blend = (2.0 - u) * m0 + (1.0 + u) * m1
        return (1.0 - u) * p0 + u * p1 - (u - u * u) * blend / 6.0

    def _coord_derivative(self, axis, segment, u):
        p0 = self._points[segment][axis]
        p1 = self._points[segment + 1][axis]
        m0 = self._second[axis][segment]
        m1 = self._second[axis][segment + 1]
        blend = (2.0 - u) * m0 + (1.0 + u) * m1
        return (p1 - p0) - ((1.0 - 2.0 * u) * blend + (u - u * u) * (m1 - m0)) / 6.0

    def _speed_u(self, segment, u):
        dx = self._coord_derivative(0, segment, u)
        dy = self._coord_derivative(1, segment, u)
        dz = self._coord_derivative(2, segment, u)
        return math.hypot(dx, dy, dz)

    def _integral_u(self, segment, lower, upper):
        """在 u 空间对 |dP/du| 在 [lower, upper] 上做 Gauss-Legendre 积分。"""
        if upper <= lower:
            return 0.0
        half = 0.5 * (upper - lower)
        middle = 0.5 * (upper + lower)
        total = 0.0
        for node, weight in zip(_GL_NODES, _GL_WEIGHTS):
            total += weight * self._speed_u(segment, middle + half * node)
        return total * half

    # ------------------------------------------------------------------
    # 公开 API
    # ------------------------------------------------------------------
    def at(self, t):
        """在归一化时间 t ∈ [0, 1] 处采样相机状态。

        返回 ``((x, y, z), (q0, q1, q2, q3))``：位置三元组与单位四元数。
        """
        segment, u = self._locate(t)
        position = (
            self._coord(0, segment, u),
            self._coord(1, segment, u),
            self._coord(2, segment, u),
        )
        orientation = _slerp(
            self._orientations[segment], self._orientations[segment + 1], u
        )
        return position, orientation

    def speed(self, t):
        """返回 t 处的空间速度大小 ``|dP/dt|``（世界单位 / 单位时间）。"""
        segment, u = self._locate(t)
        return self._span * self._speed_u(segment, u)

    def arc_length(self, t):
        """返回从起点到时间 t 的弧长（世界单位），关于 t 单调不减。

        由于 ``u = span * t``，有 ``arc(t) = ∫₀^{u} |dP/du| du``，即直接对
        u 空间速度积分，不再额外乘 span。
        """
        segment, u = self._locate(t)
        return self._cumulative[segment] + self._integral_u(segment, 0.0, u)

    def total_length(self):
        """整条样条的弧长。"""
        return self._total_u

    @property
    def length(self):
        """整条样条的弧长（``total_length()`` 的属性别名）。"""
        return self.total_length()

    @property
    def points(self):
        """控制点（只读副本）。"""
        return self._points

    @property
    def orientations(self):
        """单位化后的控制朝向（只读副本）。"""
        return self._orientations

    def __len__(self):
        return self._n

    def __repr__(self):
        return f"CamSpline(n={self._n})"
