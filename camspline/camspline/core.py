"""camspline 核心 API（初始未实现，仅标准库）。"""


class CamSpline:
    def __init__(self, points, orientations):
        """构造"""
        raise NotImplementedError

    def at(self, t):
        """采样"""
        raise NotImplementedError

    def speed(self, t):
        """速度"""
        raise NotImplementedError
