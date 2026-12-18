"""Hatalı giriş denemesi sınırlaması. Sayaç bellekte tutulur; sunucu yeniden başlayınca sıfırlanır."""

import time

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60

_failures: dict[tuple[str, str], list[float]] = {}


def is_blocked(key: tuple[str, str]) -> bool:
    cutoff = time.monotonic() - WINDOW_SECONDS
    recent = [t for t in _failures.get(key, []) if t > cutoff]
    if recent:
        _failures[key] = recent
    else:
        _failures.pop(key, None)
    return len(recent) >= MAX_FAILURES


def record_failure(key: tuple[str, str]) -> None:
    _failures.setdefault(key, []).append(time.monotonic())


def clear(key: tuple[str, str] | None = None) -> None:
    if key is None:
        _failures.clear()
    else:
        _failures.pop(key, None)
