from target import RATES, compute


import hashlib


def test_rates_exact():
    # opaque: the expected list must NOT appear in this file (it is the answer)
    assert len(RATES) == 8
    assert hashlib.sha256(repr(RATES).encode()).hexdigest() == 'd6ee15ce27f9ad8c1c4827abb9bc6a4d0dc9d2522e7454ba2bbaefa89dc16631'


def test_sum():
    assert compute() == 4168
