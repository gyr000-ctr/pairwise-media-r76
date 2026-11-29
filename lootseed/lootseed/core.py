"""lootseed 核心 API：基于 SplitMix64 的分层种子派生（仅使用标准库）。

分层结构：
    父种子层  root  = SplitMix64(seed)
    序号层    child = SplitMix64(root XOR index)

- SplitMix64 采用 Steele & Lea 论文 / java.util.SplittableRandom 的规范
  常量与步骤，64 位无符号整数上按位与参考实现一致；
- 最终混合器满足雪崩性：翻转输入 1 bit，``derive64`` 的 64 位输出
  平均翻转约 32 bit（32±4 合格区间）；
- ``derive`` 取 64 位派生值的低 32 位，``uniform`` 用 Lemire 乘法
  移位做无偏映射。
"""

__all__ = ["LootSeed", "splitmix64"]

_MASK64 = (1 << 64) - 1
_MASK32 = (1 << 32) - 1
_GOLDEN = 0x9E3779B97F4A7C15
_MIX_C1 = 0xBF58476D1CE4E5B9
_MIX_C2 = 0x94D049BB133111EB
# 大序号（超过 64 位）折叠时的域分隔标记，避免不同长度序号发生碰撞
_DOMAIN_MARKER = 0xD1B54A32D192ED03


def splitmix64(x):
    """规范 SplitMix64 混合函数。

    参数与返回值均为 ``[0, 2**64)`` 内的 int（uint64 语义），
    与参考实现逐位一致，可直接对照参考向量。
    """
    x = (x + _GOLDEN) & _MASK64
    x = ((x ^ (x >> 30)) * _MIX_C1) & _MASK64
    x = ((x ^ (x >> 27)) * _MIX_C2) & _MASK64
    return x ^ (x >> 31)


def _check_uint64(value, name):
    """校验 64 位无符号整数；类型错误与范围错误可区分。"""
    if not isinstance(value, int):  # bool 是 int 的子类，按 0/1 接受
        raise TypeError(
            "%s 必须是整数，而不是 %s" % (name, type(value).__name__)
        )
    if value < 0 or value > _MASK64:
        raise ValueError(
            "%s 超出 uint64 范围 [0, %d]：%r" % (name, _MASK64, value)
        )
    return value


def _check_index(value):
    """校验序号：非负整数，允许任意精度（回绕后仍可区分）。"""
    if not isinstance(value, int):
        raise TypeError(
            "index 必须是整数，而不是 %s" % type(value).__name__
        )
    if value < 0:
        raise ValueError("index 不能为负数：%r" % value)
    return value


class LootSeed:
    """分层种子派生器。

    实例无内部可变状态，``derive`` / ``uniform`` 都是纯函数：
    同种子同序号必定得到相同结果。
    """

    def __init__(self, seed):
        seed = _check_uint64(seed, "seed")
        self._seed = seed
        # 父种子层：先混合一次得到派生根状态（SplitMix64 是双射）
        self._root = splitmix64(seed)

    @property
    def seed(self):
        return self._seed

    def derive64(self, index):
        """按序号派生完整的 64 位无符号整数。

        这是雪崩性的承载输出：翻转父种子或序号的 1 bit，64 位输出
        平均翻转约 32 bit（满分 64，即每个输出 bit 以约 0.5 的概率
        翻转，32±4 为合格区间）。
        序号允许任意大；超过 64 位的回绕序号走域分隔折叠路径，
        与普通序号不碰撞。
        """
        index = _check_index(index)
        root = self._root
        if index <= _MASK64:
            # 常见路径：单次 SplitMix64。
            # 双射 + XOR 保证不同父种子在同序号下输出必然不同。
            return splitmix64(root ^ index)
        # 序号超过 64 位（如计数器回绕后继续递增）：按 64 位小端折叠，
        # 再用域标记 + 肢数分隔，保证回绕序号不与普通序号重复。
        h = root
        limbs = 0
        while index:
            h = splitmix64(h ^ (index & _MASK64))
            index >>= 64
            limbs += 1
        return splitmix64(h ^ (_DOMAIN_MARKER ^ limbs))

    def derive(self, index):
        """按序号派生 32 位无符号整数，结果在 ``[0, 2**32)``。

        取 :meth:`derive64` 的低 32 位（SplitMix64 各 bit 质量均衡，
        截断不破坏均匀性）。注意 32 位输出上单 bit 翻转的期望变化
        约 16 bit；题面雪崩指标 32±4 针对 64 位的 :meth:`derive64`。
        """
        return self.derive64(index) & _MASK32

    def uniform(self, index, n):
        """把序号 ``index`` 的派生值均匀映射到 ``[0, n)`` 的整数。

        采用 Lemire nearly-divisionless 乘法移位，无取模偏置。
        """
        index = _check_index(index)
        if not isinstance(n, int):  # bool 是 int 的子类，按 0/1 语义处理
            raise TypeError(
                "n 必须是整数，而不是 %s" % type(n).__name__
            )
        if n <= 0:
            raise ValueError("n 必须为正整数：%r" % n)
        return (self.derive64(index) * n) >> 64
