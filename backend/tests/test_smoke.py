import pytest

from accounts.phone import InvalidPhone, normalize_tz_phone
from listings.models import Listing


@pytest.mark.parametrize(
    "raw", ["0712345678", "0712 345 678", "+255712345678", "255712345678", "0687 123 456"]
)
def test_normalize_valid(raw):
    assert normalize_tz_phone(raw).startswith("+255")


@pytest.mark.parametrize("raw", ["", "12345", "+254712345678", "0222123456"])
def test_normalize_invalid(raw):
    with pytest.raises(InvalidPhone):
        normalize_tz_phone(raw)


def test_listing_factory_and_approx_location(make_listing):
    listing = make_listing()
    assert listing.status == Listing.Status.VERIFIED
    assert listing.approx_lat == -6.777
    assert listing.approx_lng == 39.225
    assert listing.media.first().thumbnail
