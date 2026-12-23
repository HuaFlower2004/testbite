"""Prices for a small shop."""


def shipping(weight, express=False):
    """Up to 2 kg cost 5, everything above costs 5 plus 2 per started extra kg. Express doubles."""
    if weight <= 0:
        raise ValueError("weight has to be positive")
    cost = 5
    if weight > 2:
        extra = weight - 2
        cost += 2 * (int(extra) + (extra % 1 > 0))
    return cost * 2 if express else cost
