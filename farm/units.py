"""Exact posting and cumulative rounding for conserved allocations."""
from decimal import Decimal, ROUND_HALF_UP


def whole(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"Expected a whole number of at least {minimum}")
    return value


def paise(rupees):
    value = Decimal(str(rupees)) * 100
    if not value.is_finite() or value != int(value):
        raise ValueError("Posted amount must be exact to the paise")
    return int(value)


def rounded(amount):
    return int(Decimal(amount).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def split(amount, weights):
    """Round endpoints instead of each share. Assign an indivisible paise once."""
    total = sum(weights.values())
    if not weights or min(weights.values()) <= 0:
        raise ValueError("Positive weights required")
    previous = cumulative = 0
    shares = {}
    for key, weight in sorted(weights.items()):
        cumulative += weight
        end = rounded(Decimal(amount) * cumulative / total)
        shares[key] = end - previous
        previous = end
    return shares
