"""Parse NOAA damage strings such as '10.00K', '1.5M', '0', '' into US dollars."""
import math

MULTIPLIER = {"": 1, "H": 1e2, "K": 1e3, "M": 1e6, "B": 1e9}


def parse_damage(value) -> float:
    """Return dollars as a float, or NaN when the field is missing or unreadable.

    Missing (NaN) is kept separate from zero on purpose: the proposal compares
    'missing dropped' against 'missing treated as zero'.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return math.nan
    s = str(value).strip().upper()
    if s == "":
        return math.nan
    suffix = s[-1] if s[-1].isalpha() else ""
    number = s[:-1] if suffix else s
    if suffix not in MULTIPLIER:
        return math.nan
    if number == "":
        return math.nan  # bare suffix like 'K': ambiguous, flag as missing
    try:
        return float(number) * MULTIPLIER[suffix]
    except ValueError:
        return math.nan
