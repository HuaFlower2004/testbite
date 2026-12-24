"""Functions with a gap in their tests, for the search for counterexamples."""

from __future__ import annotations

import random
import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache

RATES = {"EUR": 1.0, "USD": 1.25}
_MEMO = {}


class Tier(Enum):
    BASIC = "basic"
    GOLD = "gold"


def price(quantity, unit, member=False):
    total = quantity * unit
    if quantity >= 10 and member:
        total = total * 0.9
    return round(total, 2)


def minutes(text):
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?", text.strip())
    if not match or not match.group():
        raise ValueError("not a duration")
    return int(match[1] or 0) * 60 + int(match[2] or 0)


def convert(amount: float, currency: str | None = None) -> float:
    if currency is None:
        return amount
    return amount * RATES[currency]


@dataclass
class Line:
    name: str
    amount: float
    count: int = 1

    def __post_init__(self):
        if self.count < 1:
            raise ValueError("count has to be positive")

    @property
    def total(self):
        return self.amount * self.count

    def __add__(self, other):
        return Line(self.name, self.amount, self.count + other.count)

    @classmethod
    def parse(cls, text):
        name, amount = text.split("=")
        return cls(name, float(amount))

    @staticmethod
    def label(name, width):
        return name[:width]


@dataclass
class Cart:
    lines: list = field(default_factory=list)

    def add(self, line):
        self.lines.append(line)


class Stock:
    def __init__(self, limit):
        if limit < 1:
            raise ValueError("limit")
        self.limit = limit


@lru_cache(maxsize=None)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


def halvings(n):
    steps = 0
    while n > 1:
        n = n // 2
        steps += 1
    return steps


def filled(blocks):
    kept = [None] * 100  # the last 500 MB, even when it never ends
    done = 0
    while blocks > 0:
        kept[done % 100] = b"x" * 5_000_000
        done += 1
        blocks -= 1
    return done


def discount(tier, amount):
    if tier is Tier.GOLD:
        return amount * 0.8
    return amount


def drop_empty(items):
    items[:] = [item for item in items if item]


def pairs(items):
    yield from zip(items, items[1:])


def defaults():
    return {"retries": 3}


def largest(items):
    best = items[0]
    for item in items:
        if item > best:
            best = item
    return best


def shuffled(items):
    return random.sample(items, len(items))


def remember(key):
    if key in _MEMO:
        return "known"
    _MEMO[key] = True
    return "new"


def save(path, text):
    if not text:
        return False
    with open(path, "w") as file:
        file.write(text)
    return True


def run_command(name, dry=True):
    if dry:
        return name
    subprocess.run([name], check=True)
    return ""


def through_a_helper(name, dry=True):
    return run_command(name, dry)


def excerpt(text):
    if len(text) * 2 > 900:
        return ""
    return text[:500]


def longest(first, *others, key=len, **names):
    best = first
    for other in others:
        if key(other) > key(best):
            best = other
    return names.get(best, best)


def later(a, b):
    return a if a > b else b


def merged(first, second):
    if isinstance(first, Counter) and isinstance(second, Counter):
        return first + second
    return second


def tail(text):
    if len(text) > 100:
        return text[-100:]
    return text
