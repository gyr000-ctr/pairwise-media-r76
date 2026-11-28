"""lootseed 核心 API（初始未实现，仅标准库）。"""


class LootSeed:
    def __init__(self, seed):
        """构造"""
        raise NotImplementedError

    def derive(self, index):
        """派生"""
        raise NotImplementedError

    def uniform(self, index, n):
        """均匀映射"""
        raise NotImplementedError
