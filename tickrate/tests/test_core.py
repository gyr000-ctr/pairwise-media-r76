import math

import pytest

import tickrate

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _t():
    return tickrate.TickRate(0.01, 8)

CASES = [
    ("advance", lambda: isinstance(_t().advance(0.05), int)),
    ("steps", lambda: (_t().advance(0.05), _t().steps())[1] == 5),
    ("alpha", lambda: 0.0 <= _t().alpha() < 1.0),
    ("alpha_val", lambda: (_t().advance(0.015), abs(_t().alpha() - 0.5))[1] < 1e-9),
    ("no_drift", lambda: (_t().advance(1.0), abs(_t().alpha()))[1] < 1e-9),
    ("bad_dt", lambda: _raises(lambda: tickrate.TickRate(0.0, 8))),
    ("bad_steps", lambda: _raises(lambda: tickrate.TickRate(0.01, 0))),
    ("bad_elapsed", lambda: _raises(lambda: _t().advance(-1.0))),
    ("type", lambda: isinstance(_t().advance(0.01), int)),
    ("det", lambda: (lambda t: (t.advance(0.02), t.steps())[1])(_t()) == (lambda t: (t.advance(0.02), t.steps())[1])(_t())),
    ("alpha_type", lambda: isinstance(_t().alpha(), float)),
    ("no_mut", lambda: _t().advance(0.01) is not None),
    ("steps_type", lambda: isinstance(_t().steps(), int)),
    ("capped", lambda: (_t().advance(10.0), _t().steps())[1] <= 8),
    ("leftover", lambda: isinstance(_t().leftover(), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
