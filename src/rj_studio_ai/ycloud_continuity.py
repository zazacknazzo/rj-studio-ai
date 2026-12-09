"""Opt-in recovery of local boot pause; never creates external send authority."""

from threading import Event, Thread


class YCloudContinuity:
    def __init__(
        self, journal, *, observe, probe_account, resume_local, terminate, maintenance=None
    ):
        self.journal = journal
        self.observe = observe
        self.probe_account = probe_account
        self.resume_local = resume_local
        self.terminate = terminate
        self.maintenance = maintenance or (lambda: None)
        self.last_error = None
        self._stop = Event()
        self._thread = None

    def tick(self):
        self.maintenance()
        journal = self.journal
        with journal.lock:
            journal.refresh()
            if not journal.continuity_enabled or not journal.continuity_desired:
                return
            revision = journal.control_revision
            if journal.policy_revoked:
                self.last_error = "continuity_requires_operational_review"
                return
            paused = journal.paused
            unresolved = journal.unresolved
        try:
            observation = self.observe()
            if unresolved:
                self.last_error = (
                    None
                    if observation.get("generation_in_progress")
                    else "continuity_requires_operational_review"
                )
                return
            if observation.get("executor_failure"):
                # Restart=on-failure handles a failed worker that otherwise leaves
                # Uvicorn deceptively alive. No healthy process is restarted.
                with journal.lock:
                    if journal.control_revision != revision or not journal.continuity_desired:
                        return
                    journal.change("pause")
                self.last_error = "executor_failure_restart_required"
                self.terminate()
                return
            if not paused:
                self.last_error = None
                return
            if (
                not observation.get("continuous_policy_ready")
                or not observation.get("runtime_ready")
                or observation.get("uncertain_deliveries")
                or not (observation.get("monthly_ai_budget") or {}).get("available")
                or not observation.get("external_authorization_current")
            ):
                self.last_error = "continuity_gates_not_ready"
                return
            self.probe_account()
            with journal.lock:
                if (
                    self._stop.is_set()
                    or journal.control_revision != revision
                    or not journal.continuity_enabled
                    or not journal.continuity_desired
                    or journal.policy_revoked
                    or journal.unresolved
                ):
                    return
                self.resume_local()
                self.last_error = None
        except Exception:
            # No secrets/provider response text in diagnostics. A transient
            # outage is checked again without activating the external witness.
            self.last_error = "continuity_dependency_unavailable"

    def start(self):
        if self._thread is not None:
            raise RuntimeError("Continuity supervisor already started")
        self._thread = Thread(target=self._run, name="ycloud-continuity", daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                self.last_error = "continuity_journal_unavailable"
            self._stop.wait(15)

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
