"""spawnpoint 核心 API（初始未实现，仅标准库）。"""


class SpawnPoint:
    def __init__(self, grid, w_vis, w_dist):
        """构造"""
        raise NotImplementedError

    def score(self, p, player):
        """打分"""
        raise NotImplementedError

    def choose(self, player):
        """选择"""
        raise NotImplementedError
