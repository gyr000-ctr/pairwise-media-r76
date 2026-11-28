"""tickrate 核心 API（初始未实现，仅标准库）。"""


class TickRate:
    def __init__(self, dt, max_steps):
        """构造"""
        raise NotImplementedError

    def advance(self, elapsed):
        """推进"""
        raise NotImplementedError

    def alpha(self):
        """插值因子"""
        raise NotImplementedError

    def steps(self):
        """总步数"""
        raise NotImplementedError
