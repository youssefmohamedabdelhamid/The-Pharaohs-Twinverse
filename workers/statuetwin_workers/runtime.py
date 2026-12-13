"""Worker runtime: Redis Streams consumer (consumer group "workers"), heartbeats every 5 s,
checkpoints, simulated latency and result/failure reporting through the internal API.

Delivery is at-least-once. Safety comes from the core: attempts are numbered, the first
result wins, and a stale attempt (superseded after the Job Reaper detected a dead worker)
gets 409 and is dropped here."""
from __future__ import annotations

import json
from pathlib import Path
import logging
import signal
import threading
import time
import traceback

import redis

from . import config
from .client import Conflict, CoreClient
from .handlers import HANDLERS
from .providers import ProviderError
from .storage import Store

log = logging.getLogger("statuetwin.worker")


class Context:
    def __init__(self, client: CoreClient, store: Store, job: dict, checkpoint: dict | None):
        self.client, self.store, self.job = client, store, job
        self.cp = checkpoint or {}
        self.stage, self.percent = "started", 0
        self.lost = threading.Event()

    def progress(self, stage: str, percent: int) -> None:
        self.stage, self.percent = stage, percent
        try:
            self.client.heartbeat(self.job["id"], self.job["attempt"], stage, percent)
        except Conflict:
            self.lost.set()
            raise

    def checkpoint(self, stage: str, data: dict) -> None:
        self.client.checkpoint(self.job["id"], self.job["attempt"], stage, data)
        self.cp[stage] = data

    def checkpointed(self, stage: str) -> bool:
        return stage in self.cp

    def simulate(self, start: int = 10, end: int = 90, stage: str | None = None) -> None:
        """SIMULATED processing time (fixture providers are instant). Reports progress in steps."""
        total = config.SIM_LATENCY.get(self.job["type"], 0)
        steps = max(1, int(total / 0.5))
        for i in range(steps):
            if self.lost.is_set():
                raise Conflict("attempt superseded")
            time.sleep(total / steps)
            self.progress(stage or self.stage, int(start + (end - start) * (i + 1) / steps))


class Worker:
    def __init__(self):
        self.r = redis.Redis.from_url(config.REDIS_URL, decode_responses=True)
        self.client = CoreClient()
        self.store = Store()
        self.running = True
        for s in config.STREAMS:
            try:
                self.r.xgroup_create(s, config.GROUP, id="0", mkstream=True)
            except redis.ResponseError as e:
                if "BUSYGROUP" not in str(e):
                    raise

    def stop(self, *_):
        self.running = False

    def _beat(self, ctx: Context, done: threading.Event) -> None:
        while not done.wait(config.HEARTBEAT_SECONDS):
            try:
                self.client.heartbeat(ctx.job["id"], ctx.job["attempt"], ctx.stage, ctx.percent)
            except Conflict:
                ctx.lost.set()
                return
            except Exception as exc:  # core briefly unreachable: keep trying
                log.warning("heartbeat failed: %s", exc)

    def handle(self, stream: str, mid: str, fields: dict) -> None:
        msg = json.loads(fields["payload"])
        job_id, attempt = msg["job_id"], msg["attempt"]
        try:
            started = self.client.start(job_id, attempt)
        except Conflict as c:
            log.info("skip %s attempt %s: %s", job_id, attempt, c)
            self.r.xack(stream, config.GROUP, mid)
            return
        job = started["job"]
        ctx = Context(self.client, self.store, job, started.get("checkpoint"))
        done = threading.Event()
        beat = threading.Thread(target=self._beat, args=(ctx, done), daemon=True)
        beat.start()
        fn = HANDLERS[job["type"]]
        log.info("run %s %s attempt %s", job["type"], job_id, attempt)
        try:
            outputs = fn(started["payload"], ctx)
            done.set()
            self.client.result(job_id, attempt, outputs)
            log.info("done %s", job_id)
        except Conflict as c:
            log.info("attempt %s of %s superseded: %s", attempt, job_id, c)
        except ProviderError as e:
            done.set()
            self._fail(job_id, attempt, str(e), e.retryable)
        except Exception as e:  # unexpected: retry within the bounded attempt budget
            done.set()
            log.error("job %s failed: %s", job_id, traceback.format_exc())
            retryable = not (hasattr(e, "response") and getattr(e.response, "status_code", 500) == 422)
            detail = getattr(getattr(e, "response", None), "text", "") or str(e)
            self._fail(job_id, attempt, f"{e.__class__.__name__}: {detail[:400]}", retryable)
        finally:
            done.set()
            self.r.xack(stream, config.GROUP, mid)

    def _fail(self, job_id, attempt, error, retryable):
        try:
            self.client.failure(job_id, attempt, error, retryable)
        except Conflict:
            pass

    def run(self) -> None:
        signal.signal(signal.SIGTERM, self.stop)
        log.info("worker %s consuming %s", config.WORKER_ID, config.STREAMS)
        while self.running:
            Path("/tmp/worker_alive").touch()
            try:
                resp = self.r.xreadgroup(config.GROUP, config.WORKER_ID, {s: ">" for s in config.STREAMS},
                                         count=1, block=2000)
            except redis.ConnectionError as exc:
                log.warning("queue unavailable: %s", exc)
                time.sleep(2)
                continue
            for stream, msgs in resp or []:
                for mid, fields in msgs:
                    self.handle(stream, mid, fields)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    while True:
        try:
            Worker().run()
            return
        except redis.ConnectionError:
            time.sleep(2)


if __name__ == "__main__":
    main()
