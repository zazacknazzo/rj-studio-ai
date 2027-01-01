"""Two-reader turn, revalidation, transactional commit, then one guarded delivery."""

import logging
import threading

from fastapi import HTTPException

from rj_studio_ai.providers.openai import OpenAIReplyGenerator

from . import activation, authority, costs, delivery, effects, language, observe, queue
from .activation import Blocked, require


class Dispatcher:
    def __init__(self, run, *, api_key=None, fixture=None):
        require(type(run) is activation.Run)
        if run.lab:
            require(type(fixture) is OpenAIReplyGenerator and api_key is None)
            provider = fixture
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
        if not queue.prepare(run, task, frame, choice, turn, body):
            return "draft"
        return delivery.submit(run, task)

    def process(self, key):
        with self.guard:
            if key in self.active:
                return "busy"
            self.active.add(key)
        task = None
        try:
            self.run.mirror_stops(key)
            task = queue.choose(self.run, key)
            if task is None:
                return "idle"
            return self.work(task)
        except Exception as exc:
            return self.handle(key, task, exc)
        finally:
            with self.guard:
                self.active.remove(key)

    def handle(self, key, task, exc):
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
        if halt or code in {"model.review", "job.review", "model.interrupted"}:
            with self.run.store.control() as db:
                if halt:
                    activation.pause(db, key, code, task.epoch if task else None)
                observe.signal(db, code, tenant=key, level="critical" if halt else "warning")
        return "paused" if halt else "review"
