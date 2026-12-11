"""Composition root: binds ports to concrete adapters. Only this file (and tests)
may import ``statuetwin.adapters``. Tests replace providers with fakes through
``override``."""
from __future__ import annotations

from functools import lru_cache

from .ports import IEventBus, IInputRecognizer, IJobQueue, IObjectStore, ISigner

_overrides: dict[str, object] = {}


def override(name: str, impl: object) -> None:
    _overrides[name] = impl


@lru_cache
def _store() -> IObjectStore:
    from .adapters.s3_store import S3ObjectStore
    s = S3ObjectStore()
    return s


@lru_cache
def _queue() -> IJobQueue:
    from .adapters.redis_bus import RedisJobQueue
    return RedisJobQueue()


@lru_cache
def _bus() -> IEventBus:
    from .adapters.redis_bus import RedisEventBus
    return RedisEventBus()


@lru_cache
def _recognizer() -> IInputRecognizer:
    from .adapters.fixture_registry import FixtureRegistry
    return FixtureRegistry()


@lru_cache
def _signer() -> ISigner:
    from .adapters.signer import Ed25519Signer
    return Ed25519Signer()


def object_store() -> IObjectStore:
    return _overrides.get("store") or _store()


def job_queue() -> IJobQueue:
    return _overrides.get("queue") or _queue()


def event_bus() -> IEventBus:
    return _overrides.get("bus") or _bus()


def recognizer() -> IInputRecognizer:
    return _overrides.get("recognizer") or _recognizer()


def signer() -> ISigner:
    return _overrides.get("signer") or _signer()
