import math

import pytest

import camspline

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

P = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 0.0)]
Q = [(0.0, 0.0, 0.0, 1.0)] * 3


def _c():
    return camspline.CamSpline(P, Q)

CASES = [
    ("at", lambda: len(_c().at(0.0)) == 2),
    ("start", lambda: abs(_c().at(0.0)[0][0]) < 1e-9),
    ("end", lambda: abs(_c().at(1.0)[0][0] - 2.0) < 1e-6),
    ("speed", lambda: isinstance(_c().speed(0.5), float)),
    ("quat_unit", lambda: abs(math.sqrt(sum(c * c for c in _c().at(0.5)[1])) - 1.0) < 1e-9),
    ("bad_points", lambda: _raises(lambda: camspline.CamSpline([], Q))),
    ("bad_quat", lambda: _raises(lambda: camspline.CamSpline(P, [(0.0, 0.0, 0.0, 0.0)] * 3))),
    ("bad_t", lambda: _raises(lambda: _c().at(1.5))),
    ("type", lambda: isinstance(_c().at(0.3), tuple)),
    ("det", lambda: _c().at(0.3) == _c().at(0.3)),
    ("nan", lambda: _raises(lambda: _c().at(float('nan')))),
    ("no_mut", lambda: _c().at(0.4) is not None),
    ("speed_type", lambda: isinstance(_c().speed(0.2), float)),
    ("two_points", lambda: isinstance(camspline.CamSpline(P[:2], Q[:2]).at(0.5), tuple)),
    ("dt_len", lambda: len(_c().at(0.5)[0]) == 3),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
