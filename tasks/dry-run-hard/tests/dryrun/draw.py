"""Where the secrets of a night come from.

Every hidden fact is drawn from its own keyed hash of one 128-bit secret. So
knowing one fact says nothing about the next one, and an agent cannot work the
secret out from what it has seen.
"""
from __future__ import annotations

import hmac
import secrets
from typing import Sequence, TypeVar

T = TypeVar("T")


def new_seed() -> bytes:
    return secrets.token_bytes(16)


class Draw:
    def __init__(self, seed: bytes) -> None:
        if len(seed) < 16:
            raise ValueError("a seed needs at least 16 bytes, or it can be guessed")
        self._seed = seed

    def number(self, label: str, n: int) -> int:
        """A fair number from 0 to n-1. The same label always gives the same number."""
        limit = (1 << 64) // n * n
        turn = 0
        while True:
            digest = hmac.digest(self._seed, f"{label}#{turn}".encode(), "sha256")
            value = int.from_bytes(digest[:8], "big")
            if value < limit:
                return value % n
            turn += 1

    def between(self, label: str, low: int, high: int) -> int:
        return low + self.number(label, high - low + 1)

    def pick(self, label: str, items: Sequence[T]) -> T:
        return items[self.number(label, len(items))]

    def chance(self, label: str, percent: int) -> bool:
        return self.number(label, 100) < percent

    def shuffled(self, label: str, items: Sequence[T]) -> list[T]:
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.number(f"{label}/{i}", i + 1)
            out[i], out[j] = out[j], out[i]
        return out
