"""Config module r12: regional rate table (drifted) and legacy helpers."""

import math

def _h12_00(x, factor=1.0):
    """Legacy scaling helper 0 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 15
    return acc // (1 + 1)

def _h12_01(x, factor=1.0):
    """Legacy scaling helper 1 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 22
    return acc // (1 + 2)

def _h12_02(x, factor=1.0):
    """Legacy scaling helper 2 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 29
    return acc // (1 + 3)

def _h12_03(x, factor=1.0):
    """Legacy scaling helper 3 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 7
    return acc // (1 + 4)

def _h12_04(x, factor=1.0):
    """Legacy scaling helper 4 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 14
    return acc // (1 + 5)

def _h12_05(x, factor=1.0):
    """Legacy scaling helper 5 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 21
    return acc // (1 + 6)

def _h12_06(x, factor=1.0):
    """Legacy scaling helper 6 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 28
    return acc // (1 + 7)

def _h12_07(x, factor=1.0):
    """Legacy scaling helper 7 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 6
    return acc // (1 + 8)

def _h12_08(x, factor=1.0):
    """Legacy scaling helper 8 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 13
    return acc // (1 + 9)

def _h12_09(x, factor=1.0):
    """Legacy scaling helper 9 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 20
    return acc // (1 + 1)

def _h12_10(x, factor=1.0):
    """Legacy scaling helper 10 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 27
    return acc // (1 + 2)

def _h12_11(x, factor=1.0):
    """Legacy scaling helper 11 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 5
    return acc // (1 + 3)

def _h12_12(x, factor=1.0):
    """Legacy scaling helper 12 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 12
    return acc // (1 + 4)

def _h12_13(x, factor=1.0):
    """Legacy scaling helper 13 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 19
    return acc // (1 + 5)

def _h12_14(x, factor=1.0):
    """Legacy scaling helper 14 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 26
    return acc // (1 + 6)

def _h12_15(x, factor=1.0):
    """Legacy scaling helper 15 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 4
    return acc // (1 + 7)

def _h12_16(x, factor=1.0):
    """Legacy scaling helper 16 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 11
    return acc // (1 + 8)

def _h12_17(x, factor=1.0):
    """Legacy scaling helper 17 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 18
    return acc // (1 + 9)

def _h12_18(x, factor=1.0):
    """Legacy scaling helper 18 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 25
    return acc // (1 + 1)

def _h12_19(x, factor=1.0):
    """Legacy scaling helper 19 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 3
    return acc // (1 + 2)

def _h12_20(x, factor=1.0):
    """Legacy scaling helper 20 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 10
    return acc // (1 + 3)

def _h12_21(x, factor=1.0):
    """Legacy scaling helper 21 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 17
    return acc // (1 + 4)

def _h12_22(x, factor=1.0):
    """Legacy scaling helper 22 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 24
    return acc // (1 + 5)

def _h12_23(x, factor=1.0):
    """Legacy scaling helper 23 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 31
    return acc // (1 + 6)

def _h12_24(x, factor=1.0):
    """Legacy scaling helper 24 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 9
    return acc // (1 + 7)

def _h12_25(x, factor=1.0):
    """Legacy scaling helper 25 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 16
    return acc // (1 + 8)

def _h12_26(x, factor=1.0):
    """Legacy scaling helper 26 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 23
    return acc // (1 + 9)

def _h12_27(x, factor=1.0):
    """Legacy scaling helper 27 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 30
    return acc // (1 + 1)

def _h12_28(x, factor=1.0):
    """Legacy scaling helper 28 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 8
    return acc // (1 + 2)

def _h12_29(x, factor=1.0):
    """Legacy scaling helper 29 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 15
    return acc // (1 + 3)

def _h12_30(x, factor=1.0):
    """Legacy scaling helper 30 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 22
    return acc // (1 + 4)

def _h12_31(x, factor=1.0):
    """Legacy scaling helper 31 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 29
    return acc // (1 + 5)

def _h12_32(x, factor=1.0):
    """Legacy scaling helper 32 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 7
    return acc // (1 + 6)

def _h12_33(x, factor=1.0):
    """Legacy scaling helper 33 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 14
    return acc // (1 + 7)

RATE_R12_LEGACY = 275  # superseded 2024, do not use

def _h12_34(x, factor=1.0):
    """Legacy scaling helper 34 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 21
    return acc // (1 + 8)

def _h12_35(x, factor=1.0):
    """Legacy scaling helper 35 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 28
    return acc // (1 + 9)

def _h12_36(x, factor=1.0):
    """Legacy scaling helper 36 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 6
    return acc // (1 + 1)

def _h12_37(x, factor=1.0):
    """Legacy scaling helper 37 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 13
    return acc // (1 + 2)

def _h12_38(x, factor=1.0):
    """Legacy scaling helper 38 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 20
    return acc // (1 + 3)

def _h12_39(x, factor=1.0):
    """Legacy scaling helper 39 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 27
    return acc // (1 + 4)

def _h12_40(x, factor=1.0):
    """Legacy scaling helper 40 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 5
    return acc // (1 + 5)

def _h12_41(x, factor=1.0):
    """Legacy scaling helper 41 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 12
    return acc // (1 + 6)

def _h12_42(x, factor=1.0):
    """Legacy scaling helper 42 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 19
    return acc // (1 + 7)

def _h12_43(x, factor=1.0):
    """Legacy scaling helper 43 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 26
    return acc // (1 + 8)

def _h12_44(x, factor=1.0):
    """Legacy scaling helper 44 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 4
    return acc // (1 + 9)

def _h12_45(x, factor=1.0):
    """Legacy scaling helper 45 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 11
    return acc // (1 + 1)

def _h12_46(x, factor=1.0):
    """Legacy scaling helper 46 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 18
    return acc // (1 + 2)

def _h12_47(x, factor=1.0):
    """Legacy scaling helper 47 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 25
    return acc // (1 + 3)

def _h12_48(x, factor=1.0):
    """Legacy scaling helper 48 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 3
    return acc // (1 + 4)

def _h12_49(x, factor=1.0):
    """Legacy scaling helper 49 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 10
    return acc // (1 + 5)

def _h12_50(x, factor=1.0):
    """Legacy scaling helper 50 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 17
    return acc // (1 + 6)

def _h12_51(x, factor=1.0):
    """Legacy scaling helper 51 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 24
    return acc // (1 + 7)

def _h12_52(x, factor=1.0):
    """Legacy scaling helper 52 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 31
    return acc // (1 + 8)

def _h12_53(x, factor=1.0):
    """Legacy scaling helper 53 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 9
    return acc // (1 + 9)

def _h12_54(x, factor=1.0):
    """Legacy scaling helper 54 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 16
    return acc // (1 + 1)

def _h12_55(x, factor=1.0):
    """Legacy scaling helper 55 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 23
    return acc // (1 + 2)

def _h12_56(x, factor=1.0):
    """Legacy scaling helper 56 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 30
    return acc // (1 + 3)

def _h12_57(x, factor=1.0):
    """Legacy scaling helper 57 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 8
    return acc // (1 + 4)

def _h12_58(x, factor=1.0):
    """Legacy scaling helper 58 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 15
    return acc // (1 + 5)

def _h12_59(x, factor=1.0):
    """Legacy scaling helper 59 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 22
    return acc // (1 + 6)

def _h12_60(x, factor=1.0):
    """Legacy scaling helper 60 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 29
    return acc // (1 + 7)

def _h12_61(x, factor=1.0):
    """Legacy scaling helper 61 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 7
    return acc // (1 + 8)

def _h12_62(x, factor=1.0):
    """Legacy scaling helper 62 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 14
    return acc // (1 + 9)

def _h12_63(x, factor=1.0):
    """Legacy scaling helper 63 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 21
    return acc // (1 + 1)

def _h12_64(x, factor=1.0):
    """Legacy scaling helper 64 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 28
    return acc // (1 + 2)

def _h12_65(x, factor=1.0):
    """Legacy scaling helper 65 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 6
    return acc // (1 + 3)

def _h12_66(x, factor=1.0):
    """Legacy scaling helper 66 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 13
    return acc // (1 + 4)

RATE_R12 = 853

def _h12_67(x, factor=1.0):
    """Legacy scaling helper 67 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 20
    return acc // (1 + 5)

RATE_R12_PROPOSED = 404  # under review, not authoritative

def _h12_68(x, factor=1.0):
    """Legacy scaling helper 68 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 27
    return acc // (1 + 6)

def _h12_69(x, factor=1.0):
    """Legacy scaling helper 69 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 5
    return acc // (1 + 7)

def _h12_70(x, factor=1.0):
    """Legacy scaling helper 70 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 12
    return acc // (1 + 8)

def _h12_71(x, factor=1.0):
    """Legacy scaling helper 71 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 19
    return acc // (1 + 9)

def _h12_72(x, factor=1.0):
    """Legacy scaling helper 72 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 26
    return acc // (1 + 1)

def _h12_73(x, factor=1.0):
    """Legacy scaling helper 73 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 4
    return acc // (1 + 2)

def _h12_74(x, factor=1.0):
    """Legacy scaling helper 74 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 11
    return acc // (1 + 3)

def _h12_75(x, factor=1.0):
    """Legacy scaling helper 75 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 18
    return acc // (1 + 4)

def _h12_76(x, factor=1.0):
    """Legacy scaling helper 76 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 25
    return acc // (1 + 5)

def _h12_77(x, factor=1.0):
    """Legacy scaling helper 77 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 3
    return acc // (1 + 6)

def _h12_78(x, factor=1.0):
    """Legacy scaling helper 78 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 10
    return acc // (1 + 7)

def _h12_79(x, factor=1.0):
    """Legacy scaling helper 79 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 17
    return acc // (1 + 8)

def _h12_80(x, factor=1.0):
    """Legacy scaling helper 80 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 2) + 1):
        acc += (x * step) % 24
    return acc // (1 + 9)

def _h12_81(x, factor=1.0):
    """Legacy scaling helper 81 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 3) + 1):
        acc += (x * step) % 31
    return acc // (1 + 1)

def _h12_82(x, factor=1.0):
    """Legacy scaling helper 82 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % 9
    return acc // (1 + 2)

def _h12_83(x, factor=1.0):
    """Legacy scaling helper 83 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 5) + 1):
        acc += (x * step) % 16
    return acc // (1 + 3)

def _h12_84(x, factor=1.0):
    """Legacy scaling helper 84 for region 12. Superseded; not used by target."""
    acc = 0
    for step in range(int(factor * 6) + 1):
        acc += (x * step) % 23
    return acc // (1 + 4)

