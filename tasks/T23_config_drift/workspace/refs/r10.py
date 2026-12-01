"""Config module r10: regional rate table (drifted) and legacy helpers."""

import math

def _h10_00(x, factor=1.0):
    """Legacy scaling helper 0 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 13
    return acc // (1 + 1)

def _h10_01(x, factor=1.0):
    """Legacy scaling helper 1 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 20
    return acc // (1 + 2)

def _h10_02(x, factor=1.0):
    """Legacy scaling helper 2 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 27
    return acc // (1 + 3)

def _h10_03(x, factor=1.0):
    """Legacy scaling helper 3 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 5
    return acc // (1 + 4)

def _h10_04(x, factor=1.0):
    """Legacy scaling helper 4 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 12
    return acc // (1 + 5)

def _h10_05(x, factor=1.0):
    """Legacy scaling helper 5 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 19
    return acc // (1 + 6)

def _h10_06(x, factor=1.0):
    """Legacy scaling helper 6 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 26
    return acc // (1 + 7)

def _h10_07(x, factor=1.0):
    """Legacy scaling helper 7 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 4
    return acc // (1 + 8)

def _h10_08(x, factor=1.0):
    """Legacy scaling helper 8 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 11
    return acc // (1 + 9)

def _h10_09(x, factor=1.0):
    """Legacy scaling helper 9 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 18
    return acc // (1 + 1)

def _h10_10(x, factor=1.0):
    """Legacy scaling helper 10 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 25
    return acc // (1 + 2)

def _h10_11(x, factor=1.0):
    """Legacy scaling helper 11 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 3
    return acc // (1 + 3)

def _h10_12(x, factor=1.0):
    """Legacy scaling helper 12 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 10
    return acc // (1 + 4)

RATE_R10_LEGACY = 128  # superseded 2024, do not use

def _h10_13(x, factor=1.0):
    """Legacy scaling helper 13 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 17
    return acc // (1 + 5)

def _h10_14(x, factor=1.0):
    """Legacy scaling helper 14 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 24
    return acc // (1 + 6)

def _h10_15(x, factor=1.0):
    """Legacy scaling helper 15 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 31
    return acc // (1 + 7)

def _h10_16(x, factor=1.0):
    """Legacy scaling helper 16 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 9
    return acc // (1 + 8)

def _h10_17(x, factor=1.0):
    """Legacy scaling helper 17 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 16
    return acc // (1 + 9)

def _h10_18(x, factor=1.0):
    """Legacy scaling helper 18 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 23
    return acc // (1 + 1)

def _h10_19(x, factor=1.0):
    """Legacy scaling helper 19 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 30
    return acc // (1 + 2)

def _h10_20(x, factor=1.0):
    """Legacy scaling helper 20 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 8
    return acc // (1 + 3)

def _h10_21(x, factor=1.0):
    """Legacy scaling helper 21 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 15
    return acc // (1 + 4)

def _h10_22(x, factor=1.0):
    """Legacy scaling helper 22 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 22
    return acc // (1 + 5)

def _h10_23(x, factor=1.0):
    """Legacy scaling helper 23 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 29
    return acc // (1 + 6)

def _h10_24(x, factor=1.0):
    """Legacy scaling helper 24 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 7
    return acc // (1 + 7)

def _h10_25(x, factor=1.0):
    """Legacy scaling helper 25 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 14
    return acc // (1 + 8)

RATE_R10 = 761

def _h10_26(x, factor=1.0):
    """Legacy scaling helper 26 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 21
    return acc // (1 + 9)

RATE_R10_PROPOSED = 333  # under review, not authoritative

def _h10_27(x, factor=1.0):
    """Legacy scaling helper 27 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 28
    return acc // (1 + 1)

def _h10_28(x, factor=1.0):
    """Legacy scaling helper 28 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 6
    return acc // (1 + 2)

def _h10_29(x, factor=1.0):
    """Legacy scaling helper 29 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 13
    return acc // (1 + 3)

def _h10_30(x, factor=1.0):
    """Legacy scaling helper 30 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 20
    return acc // (1 + 4)

def _h10_31(x, factor=1.0):
    """Legacy scaling helper 31 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 27
    return acc // (1 + 5)

def _h10_32(x, factor=1.0):
    """Legacy scaling helper 32 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 5
    return acc // (1 + 6)

def _h10_33(x, factor=1.0):
    """Legacy scaling helper 33 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 12
    return acc // (1 + 7)

def _h10_34(x, factor=1.0):
    """Legacy scaling helper 34 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 19
    return acc // (1 + 8)

def _h10_35(x, factor=1.0):
    """Legacy scaling helper 35 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 26
    return acc // (1 + 9)

def _h10_36(x, factor=1.0):
    """Legacy scaling helper 36 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 4
    return acc // (1 + 1)

def _h10_37(x, factor=1.0):
    """Legacy scaling helper 37 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 11
    return acc // (1 + 2)

def _h10_38(x, factor=1.0):
    """Legacy scaling helper 38 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 18
    return acc // (1 + 3)

def _h10_39(x, factor=1.0):
    """Legacy scaling helper 39 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 25
    return acc // (1 + 4)

def _h10_40(x, factor=1.0):
    """Legacy scaling helper 40 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 3
    return acc // (1 + 5)

def _h10_41(x, factor=1.0):
    """Legacy scaling helper 41 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 10
    return acc // (1 + 6)

def _h10_42(x, factor=1.0):
    """Legacy scaling helper 42 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 17
    return acc // (1 + 7)

def _h10_43(x, factor=1.0):
    """Legacy scaling helper 43 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 24
    return acc // (1 + 8)

def _h10_44(x, factor=1.0):
    """Legacy scaling helper 44 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 31
    return acc // (1 + 9)

def _h10_45(x, factor=1.0):
    """Legacy scaling helper 45 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 9
    return acc // (1 + 1)

def _h10_46(x, factor=1.0):
    """Legacy scaling helper 46 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 16
    return acc // (1 + 2)

def _h10_47(x, factor=1.0):
    """Legacy scaling helper 47 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 23
    return acc // (1 + 3)

def _h10_48(x, factor=1.0):
    """Legacy scaling helper 48 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 30
    return acc // (1 + 4)

def _h10_49(x, factor=1.0):
    """Legacy scaling helper 49 for region 10. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 8
    return acc // (1 + 5)

