"""inputremap 核心 API（初始未实现，仅标准库）。"""


class InputRemap:
    def __init__(self, binds, order_sensitive):
        """构造"""
        raise NotImplementedError

    def map(self, keys):
        """映射"""
        raise NotImplementedError

    def conflicts(self):
        """冲突图"""
        raise NotImplementedError
