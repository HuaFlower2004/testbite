"""A small module whose exact survivors are written down in tests/test_python_projects.py."""

from functools import lru_cache

BULK_FROM = 10


@lru_cache
def rates():
    return {"eu": 0.2, "us": 0.0}


def line_total(qty, unit, member=False):
    if qty < 0:
        raise ValueError("negative quantity")
    total = qty * unit
    if qty >= BULK_FROM:
        total = total * 0.9
    if member:
        total -= 1
    return round(total, 2)


def tax(amount, region):
    return amount * rates()[region]


def never_called(x):
    return x + 1


def countdown(n):
    steps = 0
    while n > 0:
        n -= 1
        steps += 1
    return steps
