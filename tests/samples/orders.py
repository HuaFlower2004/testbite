"""Sample input for the mutator tests. Never executed."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

FREE_SHIPPING_FROM = 50
RATES = {"eu": 0.2, "us": 0.0}


@dataclass
class Order:
    lines: list[tuple[str, int, float]] = field(default_factory=list)
    region: str = "eu"
    paid: bool = False

    def add(self, name: str, qty: int, price: float) -> Order:
        if qty <= 0 or price < 0:
            raise ValueError(f"bad line: {name} x{qty + 0}")
        self.lines.append((name.strip().lower(), qty, price))
        self.paid = False
        return self

    @property
    def net(self) -> float:
        return sum(qty * price for _, qty, price in self.lines if qty)

    def total(self, *, coupon: str | None = None, round_to: int = 2) -> float:
        net = self.net
        shipping = 0.0 if net >= FREE_SHIPPING_FROM else 4.9
        if coupon == "HALF" and not self.paid:
            net = net / 2
        elif coupon is not None and coupon.startswith("MINUS"):
            net -= int(coupon[5:])
        else:
            log.debug("no coupon for %s", self.region)
        try:
            tax = net * RATES[self.region]
        except KeyError:
            log.warning("unknown region %s", self.region)
            tax = 0.0
        return round(net + tax + shipping, round_to)

    def __repr__(self) -> str:
        return f"Order({len(self.lines) + 1})"


def cheapest(prices: list[float], limit: int = 3) -> list[float]:
    found: list[float] = []
    for price in sorted(prices):
        if price <= 0:
            continue
        if len(found) == limit:
            break
        found.append(price)
    return found


def clamp(value: int, low: int, high: int) -> int:
    if value < low:
        return low
    return high if value > high else value


async def publish(order: Order, bus, retries: int = 3) -> bool:
    for attempt in range(retries):
        try:
            await bus.connect()
            await bus.send(order.region, order)
            return True
        except (ConnectionError, TimeoutError) as error:
            if attempt == retries - 1:
                raise
            bus.reset(error)
    return False


def label(names: list[str], *flags: int, sep: str = ", ") -> str:
    mask = flags[0] | 4 if flags else -1
    head = "many" if len(names) > 3 else "few"
    width = max(len(n) for n in names) if any(names) else abs(mask) // 2**1
    return head + ": " + sep.join(n for n in names if n) + " " * (width % 7)


def drop(table: dict[str, int], key: str) -> None:
    if key in table:
        del table[key]
    move(table, key)


def pick(first, second, *, strict=True):
    return first and second or (lambda x: x + 1)(first is second)
