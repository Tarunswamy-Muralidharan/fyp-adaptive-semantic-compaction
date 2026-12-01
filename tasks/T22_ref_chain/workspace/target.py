"""Target: RATES must list the authoritative RATE_Rnn from refs/r01..r08, in order."""
RATES = [0, 0, 0, 0, 0, 0, 0, 0]


def compute():
    return sum(RATES)
