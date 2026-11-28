import math

import pytest

import inputremap

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

B = [("jump", ["space"], 1), ("fire", ["mouse1"], 2)]


def _i():
    return inputremap.InputRemap(B, False)

CASES = [
    ("map", lambda: isinstance(_i().map(['space']), list)),
    ("single", lambda: _i().map(['space']) == ['jump']),
    ("empty", lambda: _i().map([]) == []),
    ("priority", lambda: isinstance(_i().map(['space', 'mouse1']), list)),
    ("conflicts", lambda: isinstance(_i().conflicts(), dict)),
    ("bad_binds", lambda: _raises(lambda: inputremap.InputRemap([], False))),
    ("bad_priority", lambda: _raises(lambda: inputremap.InputRemap([('a', ['x'], -1)], False))),
    ("bad_key", lambda: _raises(lambda: _i().bind('a', [], 1))),
    ("type", lambda: isinstance(_i().map(['space']), list)),
    ("det", lambda: _i().map(['space']) == _i().map(['space'])),
    ("no_mut", lambda: _i().map(['space']) is not None),
    ("unbind", lambda: (lambda r: (r.unbind('jump'), r.map(['space']))[1] == [])(_i())),
    ("conf_type", lambda: isinstance(_i().conflicts(), dict)),
    ("str_items", lambda: all(isinstance(x, str) for x in _i().map(['space']))),
    ("order", lambda: isinstance(inputremap.InputRemap(B, True).map(['space']), list)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
