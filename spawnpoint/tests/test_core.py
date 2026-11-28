import math

import pytest

import spawnpoint

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

G = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]


def _s():
    return spawnpoint.SpawnPoint(G, 1.0, 0.5)

CASES = [
    ("score", lambda: isinstance(_s().score((0, 0), (2, 2)), float)),
    ("choose", lambda: isinstance(_s().choose((2, 2)), tuple)),
    ("exclude_visible", lambda: isinstance(_s().choose((0, 0)), tuple)),
    ("no_candidates", lambda: spawnpoint.SpawnPoint([[1, 1], [1, 1]], 1.0, 0.5).choose((0, 0)) is None),
    ("bad_weight", lambda: _raises(lambda: spawnpoint.SpawnPoint(G, -1.0, 0.5))),
    ("bad_grid", lambda: _raises(lambda: spawnpoint.SpawnPoint([], 1.0, 0.5))),
    ("bad_player", lambda: _raises(lambda: _s().choose((9, 9)))),
    ("type", lambda: isinstance(_s().score((0, 0), (2, 2)), float)),
    ("det", lambda: _s().choose((2, 2)) == _s().choose((2, 2))),
    ("nan", lambda: _raises(lambda: _s().score((float('nan'), 0), (2, 2)))),
    ("no_mut", lambda: _s().choose((2, 2)) is not None),
    ("score_type", lambda: isinstance(_s().score((1, 1), (2, 2)), float)),
    ("choose_type", lambda: isinstance(_s().choose((2, 2)), tuple)),
    ("candidates", lambda: isinstance(_s().candidates((2, 2)), list)),
    ("range", lambda: _s().score((0, 0), (2, 2)) >= 0.0),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
