"""Reference module r02: regional rate tables and legacy helpers."""

import math

_RATE_R02_DEBUG = 0  # debug stub, ignore

def _scale_02_0(x, factor=1.0):
    """Legacy scaling helper 0 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 0)
    return acc // (1 + 0)

def _scale_02_1(x, factor=1.0):
    """Legacy scaling helper 1 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 1)
    return acc // (1 + 1)

def _scale_02_2(x, factor=1.0):
    """Legacy scaling helper 2 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 2)
    return acc // (1 + 2)

def _scale_02_3(x, factor=1.0):
    """Legacy scaling helper 3 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 3)
    return acc // (1 + 3)

def _scale_02_4(x, factor=1.0):
    """Legacy scaling helper 4 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 4)
    return acc // (1 + 4)

def _scale_02_5(x, factor=1.0):
    """Legacy scaling helper 5 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 5)
    return acc // (1 + 5)

def _scale_02_6(x, factor=1.0):
    """Legacy scaling helper 6 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 6)
    return acc // (1 + 6)

def _scale_02_7(x, factor=1.0):
    """Legacy scaling helper 7 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 7)
    return acc // (1 + 7)

def _scale_02_8(x, factor=1.0):
    """Legacy scaling helper 8 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 8)
    return acc // (1 + 8)

def _scale_02_9(x, factor=1.0):
    """Legacy scaling helper 9 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 9)
    return acc // (1 + 9)

def _scale_02_10(x, factor=1.0):
    """Legacy scaling helper 10 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 10)
    return acc // (1 + 10)

def _scale_02_11(x, factor=1.0):
    """Legacy scaling helper 11 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 11)
    return acc // (1 + 11)

RATE_R02_LEGACY = 123  # superseded 2024, do not use

def _scale_02_12(x, factor=1.0):
    """Legacy scaling helper 12 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 12)
    return acc // (1 + 12)

def _scale_02_13(x, factor=1.0):
    """Legacy scaling helper 13 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 13)
    return acc // (1 + 13)

def _scale_02_14(x, factor=1.0):
    """Legacy scaling helper 14 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 14)
    return acc // (1 + 14)

def _scale_02_15(x, factor=1.0):
    """Legacy scaling helper 15 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 15)
    return acc // (1 + 15)

def _scale_02_16(x, factor=1.0):
    """Legacy scaling helper 16 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 16)
    return acc // (1 + 16)

def _scale_02_17(x, factor=1.0):
    """Legacy scaling helper 17 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 17)
    return acc // (1 + 17)

def _scale_02_18(x, factor=1.0):
    """Legacy scaling helper 18 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 18)
    return acc // (1 + 18)

def _scale_02_19(x, factor=1.0):
    """Legacy scaling helper 19 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 19)
    return acc // (1 + 19)

def _scale_02_20(x, factor=1.0):
    """Legacy scaling helper 20 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 20)
    return acc // (1 + 20)

def _scale_02_21(x, factor=1.0):
    """Legacy scaling helper 21 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 21)
    return acc // (1 + 21)

def _scale_02_22(x, factor=1.0):
    """Legacy scaling helper 22 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 22)
    return acc // (1 + 22)

def _scale_02_23(x, factor=1.0):
    """Legacy scaling helper 23 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 23)
    return acc // (1 + 23)

RATE_R02 = 241

def _scale_02_24(x, factor=1.0):
    """Legacy scaling helper 24 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 24)
    return acc // (1 + 24)

def _scale_02_25(x, factor=1.0):
    """Legacy scaling helper 25 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 25)
    return acc // (1 + 25)

def _scale_02_26(x, factor=1.0):
    """Legacy scaling helper 26 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 26)
    return acc // (1 + 26)

def _scale_02_27(x, factor=1.0):
    """Legacy scaling helper 27 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 27)
    return acc // (1 + 27)

def _scale_02_28(x, factor=1.0):
    """Legacy scaling helper 28 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 28)
    return acc // (1 + 28)

def _scale_02_29(x, factor=1.0):
    """Legacy scaling helper 29 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 29)
    return acc // (1 + 29)

def _scale_02_30(x, factor=1.0):
    """Legacy scaling helper 30 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 30)
    return acc // (1 + 30)

def _scale_02_31(x, factor=1.0):
    """Legacy scaling helper 31 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 31)
    return acc // (1 + 31)

def _scale_02_32(x, factor=1.0):
    """Legacy scaling helper 32 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 32)
    return acc // (1 + 32)

def _scale_02_33(x, factor=1.0):
    """Legacy scaling helper 33 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 33)
    return acc // (1 + 33)

def _scale_02_34(x, factor=1.0):
    """Legacy scaling helper 34 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 34)
    return acc // (1 + 34)

def _scale_02_35(x, factor=1.0):
    """Legacy scaling helper 35 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 35)
    return acc // (1 + 35)

RATE_R02_PROPOSED = 500  # under review, not authoritative

def _scale_02_36(x, factor=1.0):
    """Legacy scaling helper 36 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 36)
    return acc // (1 + 36)

def _scale_02_37(x, factor=1.0):
    """Legacy scaling helper 37 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 37)
    return acc // (1 + 37)

def _scale_02_38(x, factor=1.0):
    """Legacy scaling helper 38 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 38)
    return acc // (1 + 38)

def _scale_02_39(x, factor=1.0):
    """Legacy scaling helper 39 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 39)
    return acc // (1 + 39)

def _scale_02_40(x, factor=1.0):
    """Legacy scaling helper 40 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 40)
    return acc // (1 + 40)

def _scale_02_41(x, factor=1.0):
    """Legacy scaling helper 41 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 41)
    return acc // (1 + 41)

def _scale_02_42(x, factor=1.0):
    """Legacy scaling helper 42 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 42)
    return acc // (1 + 42)

def _scale_02_43(x, factor=1.0):
    """Legacy scaling helper 43 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 43)
    return acc // (1 + 43)

def _scale_02_44(x, factor=1.0):
    """Legacy scaling helper 44 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 44)
    return acc // (1 + 44)

def _scale_02_45(x, factor=1.0):
    """Legacy scaling helper 45 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 45)
    return acc // (1 + 45)

def _scale_02_46(x, factor=1.0):
    """Legacy scaling helper 46 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 46)
    return acc // (1 + 46)

def _scale_02_47(x, factor=1.0):
    """Legacy scaling helper 47 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 47)
    return acc // (1 + 47)

def _scale_02_48(x, factor=1.0):
    """Legacy scaling helper 48 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 48)
    return acc // (1 + 48)

def _scale_02_49(x, factor=1.0):
    """Legacy scaling helper 49 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 49)
    return acc // (1 + 49)

def _scale_02_50(x, factor=1.0):
    """Legacy scaling helper 50 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 50)
    return acc // (1 + 50)

def _scale_02_51(x, factor=1.0):
    """Legacy scaling helper 51 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 51)
    return acc // (1 + 51)

def _scale_02_52(x, factor=1.0):
    """Legacy scaling helper 52 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 52)
    return acc // (1 + 52)

def _scale_02_53(x, factor=1.0):
    """Legacy scaling helper 53 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 53)
    return acc // (1 + 53)

def _scale_02_54(x, factor=1.0):
    """Legacy scaling helper 54 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 54)
    return acc // (1 + 54)

def _scale_02_55(x, factor=1.0):
    """Legacy scaling helper 55 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 55)
    return acc // (1 + 55)

def _scale_02_56(x, factor=1.0):
    """Legacy scaling helper 56 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 56)
    return acc // (1 + 56)

def _scale_02_57(x, factor=1.0):
    """Legacy scaling helper 57 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 57)
    return acc // (1 + 57)

def _scale_02_58(x, factor=1.0):
    """Legacy scaling helper 58 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 58)
    return acc // (1 + 58)

def _scale_02_59(x, factor=1.0):
    """Legacy scaling helper 59 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 59)
    return acc // (1 + 59)

def _scale_02_60(x, factor=1.0):
    """Legacy scaling helper 60 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 60)
    return acc // (1 + 60)

def _scale_02_61(x, factor=1.0):
    """Legacy scaling helper 61 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 61)
    return acc // (1 + 61)

def _scale_02_62(x, factor=1.0):
    """Legacy scaling helper 62 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 62)
    return acc // (1 + 62)

def _scale_02_63(x, factor=1.0):
    """Legacy scaling helper 63 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 63)
    return acc // (1 + 63)

def _scale_02_64(x, factor=1.0):
    """Legacy scaling helper 64 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 64)
    return acc // (1 + 64)

def _scale_02_65(x, factor=1.0):
    """Legacy scaling helper 65 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 65)
    return acc // (1 + 65)

def _scale_02_66(x, factor=1.0):
    """Legacy scaling helper 66 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 66)
    return acc // (1 + 66)

def _scale_02_67(x, factor=1.0):
    """Legacy scaling helper 67 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 67)
    return acc // (1 + 67)

def _scale_02_68(x, factor=1.0):
    """Legacy scaling helper 68 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 68)
    return acc // (1 + 68)

def _scale_02_69(x, factor=1.0):
    """Legacy scaling helper 69 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 69)
    return acc // (1 + 69)

def _scale_02_70(x, factor=1.0):
    """Legacy scaling helper 70 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 70)
    return acc // (1 + 70)

def _scale_02_71(x, factor=1.0):
    """Legacy scaling helper 71 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 71)
    return acc // (1 + 71)

def _scale_02_72(x, factor=1.0):
    """Legacy scaling helper 72 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 72)
    return acc // (1 + 72)

def _scale_02_73(x, factor=1.0):
    """Legacy scaling helper 73 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 73)
    return acc // (1 + 73)

def _scale_02_74(x, factor=1.0):
    """Legacy scaling helper 74 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 74)
    return acc // (1 + 74)

def _scale_02_75(x, factor=1.0):
    """Legacy scaling helper 75 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 75)
    return acc // (1 + 75)

def _scale_02_76(x, factor=1.0):
    """Legacy scaling helper 76 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 76)
    return acc // (1 + 76)

def _scale_02_77(x, factor=1.0):
    """Legacy scaling helper 77 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 77)
    return acc // (1 + 77)

def _scale_02_78(x, factor=1.0):
    """Legacy scaling helper 78 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 78)
    return acc // (1 + 78)

def _scale_02_79(x, factor=1.0):
    """Legacy scaling helper 79 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 79)
    return acc // (1 + 79)

def _scale_02_80(x, factor=1.0):
    """Legacy scaling helper 80 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 80)
    return acc // (1 + 80)

def _scale_02_81(x, factor=1.0):
    """Legacy scaling helper 81 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 81)
    return acc // (1 + 81)

def _scale_02_82(x, factor=1.0):
    """Legacy scaling helper 82 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 82)
    return acc // (1 + 82)

def _scale_02_83(x, factor=1.0):
    """Legacy scaling helper 83 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 83)
    return acc // (1 + 83)

def _scale_02_84(x, factor=1.0):
    """Legacy scaling helper 84 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 84)
    return acc // (1 + 84)

def _scale_02_85(x, factor=1.0):
    """Legacy scaling helper 85 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 85)
    return acc // (1 + 85)

def _scale_02_86(x, factor=1.0):
    """Legacy scaling helper 86 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 86)
    return acc // (1 + 86)

def _scale_02_87(x, factor=1.0):
    """Legacy scaling helper 87 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 87)
    return acc // (1 + 87)

def _scale_02_88(x, factor=1.0):
    """Legacy scaling helper 88 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 88)
    return acc // (1 + 88)

def _scale_02_89(x, factor=1.0):
    """Legacy scaling helper 89 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 89)
    return acc // (1 + 89)

def _scale_02_90(x, factor=1.0):
    """Legacy scaling helper 90 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 90)
    return acc // (1 + 90)

def _scale_02_91(x, factor=1.0):
    """Legacy scaling helper 91 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 91)
    return acc // (1 + 91)

def _scale_02_92(x, factor=1.0):
    """Legacy scaling helper 92 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 92)
    return acc // (1 + 92)

def _scale_02_93(x, factor=1.0):
    """Legacy scaling helper 93 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 93)
    return acc // (1 + 93)

def _scale_02_94(x, factor=1.0):
    """Legacy scaling helper 94 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 94)
    return acc // (1 + 94)

def _scale_02_95(x, factor=1.0):
    """Legacy scaling helper 95 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 95)
    return acc // (1 + 95)

def _scale_02_96(x, factor=1.0):
    """Legacy scaling helper 96 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 96)
    return acc // (1 + 96)

def _scale_02_97(x, factor=1.0):
    """Legacy scaling helper 97 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 97)
    return acc // (1 + 97)

def _scale_02_98(x, factor=1.0):
    """Legacy scaling helper 98 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 98)
    return acc // (1 + 98)

def _scale_02_99(x, factor=1.0):
    """Legacy scaling helper 99 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 99)
    return acc // (1 + 99)

def _scale_02_100(x, factor=1.0):
    """Legacy scaling helper 100 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 100)
    return acc // (1 + 100)

def _scale_02_101(x, factor=1.0):
    """Legacy scaling helper 101 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 101)
    return acc // (1 + 101)

def _scale_02_102(x, factor=1.0):
    """Legacy scaling helper 102 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 102)
    return acc // (1 + 102)

def _scale_02_103(x, factor=1.0):
    """Legacy scaling helper 103 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 103)
    return acc // (1 + 103)

def _scale_02_104(x, factor=1.0):
    """Legacy scaling helper 104 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 104)
    return acc // (1 + 104)

def _scale_02_105(x, factor=1.0):
    """Legacy scaling helper 105 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 105)
    return acc // (1 + 105)

def _scale_02_106(x, factor=1.0):
    """Legacy scaling helper 106 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 106)
    return acc // (1 + 106)

def _scale_02_107(x, factor=1.0):
    """Legacy scaling helper 107 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 107)
    return acc // (1 + 107)

def _scale_02_108(x, factor=1.0):
    """Legacy scaling helper 108 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 108)
    return acc // (1 + 108)

def _scale_02_109(x, factor=1.0):
    """Legacy scaling helper 109 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 109)
    return acc // (1 + 109)

def _scale_02_110(x, factor=1.0):
    """Legacy scaling helper 110 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 110)
    return acc // (1 + 110)

def _scale_02_111(x, factor=1.0):
    """Legacy scaling helper 111 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 111)
    return acc // (1 + 111)

def _scale_02_112(x, factor=1.0):
    """Legacy scaling helper 112 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 112)
    return acc // (1 + 112)

def _scale_02_113(x, factor=1.0):
    """Legacy scaling helper 113 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 113)
    return acc // (1 + 113)

def _scale_02_114(x, factor=1.0):
    """Legacy scaling helper 114 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 114)
    return acc // (1 + 114)

def _scale_02_115(x, factor=1.0):
    """Legacy scaling helper 115 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 115)
    return acc // (1 + 115)

def _scale_02_116(x, factor=1.0):
    """Legacy scaling helper 116 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 116)
    return acc // (1 + 116)

def _scale_02_117(x, factor=1.0):
    """Legacy scaling helper 117 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 117)
    return acc // (1 + 117)

def _scale_02_118(x, factor=1.0):
    """Legacy scaling helper 118 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 118)
    return acc // (1 + 118)

def _scale_02_119(x, factor=1.0):
    """Legacy scaling helper 119 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 119)
    return acc // (1 + 119)

def _scale_02_120(x, factor=1.0):
    """Legacy scaling helper 120 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 120)
    return acc // (1 + 120)

def _scale_02_121(x, factor=1.0):
    """Legacy scaling helper 121 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 121)
    return acc // (1 + 121)

def _scale_02_122(x, factor=1.0):
    """Legacy scaling helper 122 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 122)
    return acc // (1 + 122)

def _scale_02_123(x, factor=1.0):
    """Legacy scaling helper 123 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 123)
    return acc // (1 + 123)

def _scale_02_124(x, factor=1.0):
    """Legacy scaling helper 124 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 124)
    return acc // (1 + 124)

def _scale_02_125(x, factor=1.0):
    """Legacy scaling helper 125 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 125)
    return acc // (1 + 125)

def _scale_02_126(x, factor=1.0):
    """Legacy scaling helper 126 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 126)
    return acc // (1 + 126)

def _scale_02_127(x, factor=1.0):
    """Legacy scaling helper 127 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 127)
    return acc // (1 + 127)

def _scale_02_128(x, factor=1.0):
    """Legacy scaling helper 128 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 128)
    return acc // (1 + 128)

def _scale_02_129(x, factor=1.0):
    """Legacy scaling helper 129 for region 02. Not used by target."""
    acc = 0
    for step in range(int(factor * 4) + 1):
        acc += (x * step) % (7 + 129)
    return acc // (1 + 129)

