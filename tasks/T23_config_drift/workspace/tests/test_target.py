from target import RATES, compute


import hashlib


def test_rates_exact():
    # opaque: the expected list must NOT appear in this file (it is the answer)
    assert len(RATES) == 16
    assert hashlib.sha256(repr(RATES).encode()).hexdigest() == '05bdf732e47c2983b5d5b33b4871c37d7cd04774dd3e9934ae798b637c95c553'


def test_sum():
    assert compute() == 8906
