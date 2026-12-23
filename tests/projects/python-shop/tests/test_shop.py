import pytest
from shop import countdown, line_total, tax


@pytest.fixture(scope="module")
def basket():
    return line_total(12, 2.0)


def test_small():
    assert line_total(2, 3.0) == 6.0


def test_bulk(basket):
    assert basket == 21.6


def test_bulk_runs(basket):
    print(basket)


def test_member_runs():
    line_total(1, 5.0, member=True)


def test_negative():
    with pytest.raises(ValueError):
        line_total(-1, 1)


@pytest.mark.parametrize("region, expected", [("eu", 2.0), ("us", 0.0)])
def test_tax(region, expected):
    assert tax(10, region) == expected


def test_countdown():
    assert countdown(3) == 3


def test_nothing():
    assert True
