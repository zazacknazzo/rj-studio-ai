"""Two-reader turn, revalidation, transactional commit, then one guarded delivery."""

import logging
import threading

from fastapi import HTTPException

from rj_studio_ai.providers.openai import OpenAIReplyGenerator

from . import activation, authority, costs, delivery, effects, lab, language, observe, queue
from .activation import Blocked, require


class Dispatcher:
    def __init__(self, run, *, api_key=None, fixture=None):
        require(type(run) is activation.Run)
        if run.lab:
            require(api_key is None)
            provider = lab.readings(fixture)
        else:
            require(fixture is None and isinstance(api_key, str) and api_key.strip())
            provider = OpenAIReplyGenerator(api_key=api_key)
        self.run, self.provider = run, provider
        self.guard = threading.Lock()
        self.active = set()

    def work(self, task):
        run = self.run
        key = task.tenant
        if task.source == "team":
            return delivery.submit(run, task)

        def call(phase, wire):
            return effects.model(run, task, self.provider, phase, wire)

        with queue.scope(run, key, task) as s:
            frame, confirmation = queue.scene(s)
        choice = None if confirmation else language.choose(frame, call)
        with queue.scope(run, key, task) as s:
            turn = queue.preview(s, choice, frame.content["messages"])
            if turn.route == "handoff":
                queue.finish_review(s.db, task, turn.reason or "review")
                return "review"
        body = language.compose(frame, choice, turn, call)
        prepared = queue.prepare(run, task, frame, choice, turn, body)
        if not prepared:
            return "draft"
        return delivery.submit(run, task, prepared)

    def process(self, key, *, epoch=None):
        with self.guard:
            if key in self.active:
                return "busy"
            self.active.add(key)
        task = None
        try:
            with self.run.store.effect_fence(key):
                try:
                    if not epoch:
                        with self.run.store.control() as db:
                            previous = db.execute(
                                """SELECT epoch FROM channels WHERE tenant=%s
                                  AND position=1 AND state='active'""",
                                (key,),
                            ).fetchone()
                        if not previous:
                            return "idle"
                        epoch = previous["epoch"]
                    self.run.mirror_stops(key)
                    task = queue.choose(self.run, key, epoch=epoch)
                    if task is None:
                        return "idle"
                    result = self.work(task)
                    if result == "accepted":
                        self.received(task)
                    return result
                except Exception as exc:
                    return self.handle(key, task, exc, epoch)
        except BlockingIOError:
            return "busy"
        finally:
            with self.guard:
                self.active.remove(key)

    def received(self, task):
        # A subsequent successful provider operation is evidence that the condition cleared.
        cleared = ["delivery.rejected", "delivery.reconcile"]
        if task.source == "assistant":
            cleared.extend(
                [
                    "model.budget",
                    "model.used",
                    "model.not_authorized",
                    "model.clock",
                    "model.review",
                    "model.context",
                    "model.interrupted",
                    "model.configuration",
                ]
            )
        with self.run.store.control() as db:
            db.execute(
                """UPDATE incidents SET resolved_at=clock_timestamp()
                        WHERE tenant=%s AND code=ANY(%s) AND resolved_at IS NULL""",
                (task.tenant, cleared),
            )

    def handle(self, key, task, exc, epoch=None):
        halt = False
        if isinstance(exc, (costs.Closed, authority.Unavailable)):
            code = "authority.unavailable" if isinstance(exc, authority.Unavailable) else str(exc)
            halt = True
        elif isinstance(exc, Blocked):
            code = str(exc)
            halt = code.startswith(("authority.", "channel.", "effect.")) or code in {
                "delivery.rejected",
                "delivery.reconcile",
            }
        elif isinstance(exc, (ValueError, KeyError, TypeError, HTTPException)):
            code = "job.review"
        else:
            code = "worker.failure"
            halt = True
        logging.getLogger("tribel").warning(
            "dispatch.hold code=%s type=%s", code, type(exc).__name__
        )
        if task:
            try:
                queue.abort(self.run, task, code)
            except Exception:
                halt = True
                code = "worker.failure"
        if halt or code in {"model.review", "job.review", "model.interrupted", "model.context"}:
            with self.run.store.control() as db:
                if halt:
                    if not (task or epoch):
                        raise exc
                    done = activation.pause(db, key, code, task.epoch if task else epoch)
                    if not done and not task and epoch:
                        return "obsolete"
                    if (
                        not done
                        and task
                        and db.execute(
                            """SELECT 1 FROM channels WHERE tenant=%s AND state='paused'
                            AND epoch=%s""",
                            (key, task.epoch),
                        ).fetchone()
                    ):
                        # A parallel owner pause may have won the race. The
                        # in-flight effect on this same epoch still matters.
                        observe.signal(db, code, tenant=key)
                else:
                    observe.signal(db, code, tenant=key, level="warning")
        return "paused" if halt else "review"
