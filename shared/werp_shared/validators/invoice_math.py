

def verify_total_math(
    subtotal: float,
    cgst: float,
    sgst: float,
    igst: float,
    cess: float,
    round_off: float,
    total: float,
    tolerance: float = 1.0,
) -> bool:
    expected = subtotal + cgst + sgst + igst + cess + round_off
    return abs(expected - total) <= tolerance


def verify_line_math(quantity: float, rate: float, amount: float, tolerance: float = 1.0) -> bool:
    return abs(quantity * rate - amount) <= tolerance
