"""Config module r16: regional rate table (drifted) and legacy helpers."""

import math

def _h16_00(x, factor=1.0):
    """Legacy scaling helper 0 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 19
    return acc // (1 + 1)

def _h16_01(x, factor=1.0):
    """Legacy scaling helper 1 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 26
    return acc // (1 + 2)

def _h16_02(x, factor=1.0):
    """Legacy scaling helper 2 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 4
    return acc // (1 + 3)

def _h16_03(x, factor=1.0):
    """Legacy scaling helper 3 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 11
    return acc // (1 + 4)

def _h16_04(x, factor=1.0):
    """Legacy scaling helper 4 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 18
    return acc // (1 + 5)

def _h16_05(x, factor=1.0):
    """Legacy scaling helper 5 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 25
    return acc // (1 + 6)

def _h16_06(x, factor=1.0):
    """Legacy scaling helper 6 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 3
    return acc // (1 + 7)

def _h16_07(x, factor=1.0):
    """Legacy scaling helper 7 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 10
    return acc // (1 + 8)

def _h16_08(x, factor=1.0):
    """Legacy scaling helper 8 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 17
    return acc // (1 + 9)

def _h16_09(x, factor=1.0):
    """Legacy scaling helper 9 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 24
    return acc // (1 + 1)

def _h16_10(x, factor=1.0):
    """Legacy scaling helper 10 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 31
    return acc // (1 + 2)

RATE_R16_LEGACY = 260  # superseded 2024, do not use

def _h16_11(x, factor=1.0):
    """Legacy scaling helper 11 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 9
    return acc // (1 + 3)

def _h16_12(x, factor=1.0):
    """Legacy scaling helper 12 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 16
    return acc // (1 + 4)

def _h16_13(x, factor=1.0):
    """Legacy scaling helper 13 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 23
    return acc // (1 + 5)

def _h16_14(x, factor=1.0):
    """Legacy scaling helper 14 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 30
    return acc // (1 + 6)

def _h16_15(x, factor=1.0):
    """Legacy scaling helper 15 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 8
    return acc // (1 + 7)

def _h16_16(x, factor=1.0):
    """Legacy scaling helper 16 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 15
    return acc // (1 + 8)

def _h16_17(x, factor=1.0):
    """Legacy scaling helper 17 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 22
    return acc // (1 + 9)

def _h16_18(x, factor=1.0):
    """Legacy scaling helper 18 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 29
    return acc // (1 + 1)

def _h16_19(x, factor=1.0):
    """Legacy scaling helper 19 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 7
    return acc // (1 + 2)

def _h16_20(x, factor=1.0):
    """Legacy scaling helper 20 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 14
    return acc // (1 + 3)

def _h16_21(x, factor=1.0):
    """Legacy scaling helper 21 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 21
    return acc // (1 + 4)

def _h16_22(x, factor=1.0):
    """Legacy scaling helper 22 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 28
    return acc // (1 + 5)

RATE_R16 = 347

RATE_R16_PROPOSED = 999  # under review, not authoritative

def _h16_23(x, factor=1.0):
    """Legacy scaling helper 23 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 6
    return acc // (1 + 6)

def _h16_24(x, factor=1.0):
    """Legacy scaling helper 24 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 13
    return acc // (1 + 7)

def _h16_25(x, factor=1.0):
    """Legacy scaling helper 25 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 20
    return acc // (1 + 8)

def _h16_26(x, factor=1.0):
    """Legacy scaling helper 26 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 27
    return acc // (1 + 9)

def _h16_27(x, factor=1.0):
    """Legacy scaling helper 27 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 5
    return acc // (1 + 1)

def _h16_28(x, factor=1.0):
    """Legacy scaling helper 28 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 12
    return acc // (1 + 2)

def _h16_29(x, factor=1.0):
    """Legacy scaling helper 29 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 19
    return acc // (1 + 3)

def _h16_30(x, factor=1.0):
    """Legacy scaling helper 30 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 26
    return acc // (1 + 4)

def _h16_31(x, factor=1.0):
    """Legacy scaling helper 31 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 4
    return acc // (1 + 5)

def _h16_32(x, factor=1.0):
    """Legacy scaling helper 32 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 11
    return acc // (1 + 6)

def _h16_33(x, factor=1.0):
    """Legacy scaling helper 33 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 18
    return acc // (1 + 7)

def _h16_34(x, factor=1.0):
    """Legacy scaling helper 34 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 25
    return acc // (1 + 8)

def _h16_35(x, factor=1.0):
    """Legacy scaling helper 35 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 3
    return acc // (1 + 9)

def _h16_36(x, factor=1.0):
    """Legacy scaling helper 36 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 10
    return acc // (1 + 1)

def _h16_37(x, factor=1.0):
    """Legacy scaling helper 37 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 17
    return acc // (1 + 2)

def _h16_38(x, factor=1.0):
    """Legacy scaling helper 38 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 24
    return acc // (1 + 3)

def _h16_39(x, factor=1.0):
    """Legacy scaling helper 39 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 31
    return acc // (1 + 4)

def _h16_40(x, factor=1.0):
    """Legacy scaling helper 40 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 9
    return acc // (1 + 5)

def _h16_41(x, factor=1.0):
    """Legacy scaling helper 41 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 16
    return acc // (1 + 6)

def _h16_42(x, factor=1.0):
    """Legacy scaling helper 42 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 23
    return acc // (1 + 7)

def _h16_43(x, factor=1.0):
    """Legacy scaling helper 43 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 30
    return acc // (1 + 8)

def _h16_44(x, factor=1.0):
    """Legacy scaling helper 44 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 8
    return acc // (1 + 9)

def _h16_45(x, factor=1.0):
    """Legacy scaling helper 45 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 15
    return acc // (1 + 1)

def _h16_46(x, factor=1.0):
    """Legacy scaling helper 46 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 22
    return acc // (1 + 2)

def _h16_47(x, factor=1.0):
    """Legacy scaling helper 47 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 29
    return acc // (1 + 3)

def _h16_48(x, factor=1.0):
    """Legacy scaling helper 48 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 7
    return acc // (1 + 4)

def _h16_49(x, factor=1.0):
    """Legacy scaling helper 49 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 14
    return acc // (1 + 5)

def _h16_50(x, factor=1.0):
    """Legacy scaling helper 50 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 21
    return acc // (1 + 6)

def _h16_51(x, factor=1.0):
    """Legacy scaling helper 51 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 28
    return acc // (1 + 7)

def _h16_52(x, factor=1.0):
    """Legacy scaling helper 52 for region 16. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 6
    return acc // (1 + 8)

