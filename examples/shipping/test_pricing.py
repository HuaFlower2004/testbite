import pytest

from pricing import shipping


def test_shipping_base_and_extra_kg():
    assert shipping(1) == 5
    assert shipping(2) == 5
    assert shipping(3) == 7  # one extra kg
    assert shipping(2.5) == 7  # partial extra kg counts as started


def test_express_doubles_cost():
    assert shipping(1, express=True) == 10
    assert shipping(3, express=True) == 14


def test_non_positive_weight_raises():
    with pytest.raises(ValueError):
        shipping(0)
