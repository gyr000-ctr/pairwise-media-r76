"""inputremap 核心 API（仅标准库）。

输入重映射：组合键 + 冲突消解。

- 同一输入（同一组合键）可映射到多个动作，按优先级择一，其余被吞掉；
- 组合键需全部按下；order_sensitive=True 时还要求按绑定顺序按下；
- 冲突图（动作间的优先级压制关系）必须无环，成环时报错并给出环；
- 解绑后动作不再触发；
- 非法键 / 非法优先级 / 空绑定分别给出可区分的 ValueError。
"""

__all__ = ["InputRemap"]


def _validate_key(key):
    """非法键可区分报错。"""
    if not isinstance(key, str) or not key:
        raise ValueError("invalid key: %r" % (key,))
    return key


def _validate_bind(item):
    try:
        action, keys, priority = item
    except (TypeError, ValueError):
        raise ValueError(
            "bind must be a (action, keys, priority) triple, got %r" % (item,))
    if not isinstance(action, str) or not action:
        raise ValueError("invalid action: %r" % (action,))
    if isinstance(keys, (str, bytes)) or not keys:
        raise ValueError("empty key combination for action %r" % (action,))
    combo = tuple(_validate_key(k) for k in keys)
    if isinstance(priority, bool) or not isinstance(priority, (int, float)):
        raise ValueError("invalid priority: %r" % (priority,))
    if priority < 0:
        raise ValueError("negative priority: %r" % (priority,))
    return action, combo, priority


def _is_subsequence(needle, haystack):
    it = iter(haystack)
    return all(any(x == y for y in it) for x in needle)


def _find_cycle(adj):
    """在有向图中找一个环，返回节点序列（首尾相同）；无环返回 None。"""
    color = {}
    stack = []

    def dfs(u):
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, ()):
            c = color.get(v, 0)
            if c == 0:
                r = dfs(v)
                if r is not None:
                    return r
            elif c == 1:
                i = stack.index(v)
                return stack[i:] + [v]
        stack.pop()
        color[u] = 2
        return None

    for node in adj:
        if color.get(node, 0) == 0:
            r = dfs(node)
            if r is not None:
                return r
    return None


class InputRemap:
    def __init__(self, binds, order_sensitive):
        """构造。binds 为 (action, keys, priority) 三元组的非空序列。"""
        self._order = bool(order_sensitive)
        if isinstance(binds, (str, bytes)) or not binds:
            raise ValueError("binds must be a non-empty sequence of "
                             "(action, keys, priority) triples")
        self._binds = [_validate_bind(b) for b in binds]
        self._rebuild()

    # -- 内部 -------------------------------------------------------------

    def _rebuild(self):
        """根据当前绑定重建：每个组合键的胜出动作 + 冲突图（并校验无环）。"""
        groups = {}
        for action, combo, priority in self._binds:
            key = combo if self._order else frozenset(combo)
            groups.setdefault(key, []).append((action, priority))

        adj = {}
        combos = []
        for key, entries in groups.items():
            best = max(p for _, p in entries)
            winners = sorted({a for a, p in entries if p == best})
            if len(winners) > 1:
                # 同组合同优先级：互相压制，构成 2-环，按冲突处理
                for a in winners:
                    adj.setdefault(a, set()).update(w for w in winners if w != a)
            combos.append((key, winners[0], best))
            for a, p in entries:
                if p < best:
                    for w in winners:
                        if w != a:
                            adj.setdefault(w, set()).add(a)
                        adj.setdefault(a, set())

        cycle = _find_cycle(adj)
        if cycle is not None:
            raise ValueError("conflict cycle detected: " + " -> ".join(cycle))

        self._combos = combos
        self._conflicts = {a: sorted(targets) for a, targets in adj.items()}
        for action, _, _ in self._binds:
            self._conflicts.setdefault(action, [])

    # -- API --------------------------------------------------------------

    def map(self, keys):
        """把当前按下的键映射为触发的动作列表（确定顺序）。"""
        if keys is None:
            raise ValueError("keys must be a sequence of key names")
        pressed = [_validate_key(k) for k in keys]
        pressed_set = frozenset(pressed)

        fired = {}
        for key, action, priority in self._combos:
            if self._order:
                matched = _is_subsequence(key, pressed)
            else:
                matched = key <= pressed_set
            if matched and action not in fired:
                fired[action] = priority

        return [a for a, _ in sorted(fired.items(),
                                     key=lambda ap: (-ap[1], ap[0]))]

    def conflicts(self):
        """冲突图：{动作: [被它压制的动作, ...]}，保证无环。"""
        return {a: list(targets) for a, targets in self._conflicts.items()}

    def bind(self, action, keys, priority):
        """新增绑定；若引入冲突环则报错并回滚。"""
        entry = _validate_bind((action, keys, priority))
        self._binds.append(entry)
        try:
            self._rebuild()
        except ValueError:
            self._binds.pop()
            self._rebuild()
            raise

    def unbind(self, action):
        """解绑：移除该动作的全部绑定，之后它不再触发。"""
        self._binds = [b for b in self._binds if b[0] != action]
        self._rebuild()
