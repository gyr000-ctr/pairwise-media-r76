import math

import pytest

import lootseed

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _l():
    return lootseed.LootSeed(12345)

CASES = [
    ("derive", lambda: isinstance(_l().derive(0), int)),
    ("det", lambda: _l().derive(7) == _l().derive(7)),
    ("diff", lambda: _l().derive(1) != _l().derive(2)),
    ("parent", lambda: _l().derive(0) != lootseed.LootSeed(54321).derive(0)),
    ("uniform", lambda: 0 <= _l().uniform(0, 10) < 10),
    ("bad_seed", lambda: _raises(lambda: lootseed.LootSeed(-1))),
    ("bad_index", lambda: _raises(lambda: _l().derive(-1))),
    ("bad_n", lambda: _raises(lambda: _l().uniform(0, 0))),
    ("type", lambda: isinstance(_l().derive(0), int)),
    ("uniform_type", lambda: isinstance(_l().uniform(1, 5), int)),
    ("no_mut", lambda: _l().derive(3) is not None),
    ("range", lambda: 0 <= _l().derive(0) < 2 ** 32),
    ("many", lambda: len({_l().derive(i) for i in range(8)}) == 8),
    ("big_n", lambda: 0 <= _l().uniform(2, 1000000) < 1000000),
    ("int_out", lambda: isinstance(_l().uniform(3, 7), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
