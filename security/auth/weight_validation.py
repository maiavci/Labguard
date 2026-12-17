
import math


def is_valid_number(value):

    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def calculate_tolerance(expected_weight):

    # Ekipman agirliginin yuzde 10'u.
    # Maksimum tolerans 20 gram.
    return min(expected_weight * 0.10, 20.0)


def validate_weight(
    action,
    expected_weight,
    weight_before,
    weight_after,
    *,
    stable
):

    # 1. Islem tipi kontrolu.
    if action not in ("BORROW", "RETURN"):
        return "INVALID_ACTION"

    # 2. Beklenen ekipman agirligi kontrolu.
    if not is_valid_number(expected_weight):
        return "INVALID_EXPECTED_WEIGHT"

    if expected_weight <= 0:
        return "INVALID_EXPECTED_WEIGHT"

    # 3. Sensor verilerinin kontrolu.
    if not is_valid_number(weight_before):
        return "INVALID_WEIGHT_READING"

    if not is_valid_number(weight_after):
        return "INVALID_WEIGHT_READING"

    if weight_before < 0 or weight_after < 0:
        return "INVALID_WEIGHT_READING"

    # 4. Olcumlerin kararli olmasi gerekir.
    if stable is not True:
        return "UNSTABLE_WEIGHT"

    # 5. Islem tipine gore agirlik farki.
    if action == "BORROW":
        weight_change = weight_before - weight_after
    else:
        weight_change = weight_after - weight_before

    # 6. Fiziksel degisim kontrolu.
    if weight_change == 0:
        return "NO_WEIGHT_CHANGE"

    if weight_change < 0:
        return "WRONG_WEIGHT_DIRECTION"

    # 7. Tolerans ve hata hesabi.
    tolerance = calculate_tolerance(expected_weight)

    error = abs(weight_change - expected_weight)

    if error > tolerance:
        return "WEIGHT_MISMATCH"

    return "WEIGHT_VERIFIED"
