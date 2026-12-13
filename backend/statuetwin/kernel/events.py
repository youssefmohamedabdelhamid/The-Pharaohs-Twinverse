"""In-process domain events. Modules publish facts ("mask_set_validated") and other
modules subscribe, so dependencies point one way and no import cycle appears.
Handlers run synchronously inside the publisher's database transaction."""
from __future__ import annotations

from collections import defaultdict
from typing import Callable

_subs: dict[str, list[Callable]] = defaultdict(list)


def subscribe(name: str):
    def deco(fn):
        _subs[name].append(fn)
        return fn
    return deco


def publish(db, name: str, **kw) -> list:
    return [fn(db, **kw) for fn in list(_subs.get(name, []))]
