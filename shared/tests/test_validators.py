from werp_shared.validators.gstin import validate_gstin
from werp_shared.validators.invoice_math import verify_total_math


def test_valid_gstin_passes():
    assert validate_gstin("24AGCPD5109M1ZN") is True


def test_invalid_gstin_wrong_length_fails():
    assert validate_gstin("24AGCPD5109M1Z") is False


def test_invalid_gstin_wrong_format_fails():
    assert validate_gstin("INVALID123") is False


def test_total_math_passes_within_tolerance():
    assert verify_total_math(
        subtotal=71752.50, cgst=6457.73, sgst=6457.73,
        igst=0, cess=0, round_off=0.04, total=84668.00
    ) is True


def test_total_math_fails_when_off_by_more_than_one():
    assert verify_total_math(
        subtotal=71752.50, cgst=6457.73, sgst=6457.73,
        igst=0, cess=0, round_off=0, total=99999.00
    ) is False
