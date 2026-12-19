"""Opt-in composition for synthetic PostgreSQL only. No route, credentials or network."""

import json
from dataclasses import dataclass

import httpx

from rj_studio_ai.livia_local.company_store import CompanyCapture
from rj_studio_ai.livia_local.pipeline import Pump, ResponsesDouble

from .memory import install_memory
from .segments import install_segments
from .store import PgStore
from .studio import Published, migrate_studio


def migrate_lab(db):
    with db.transaction():
        migrate_studio(db)
        install_segments(db)
        install_memory(db)


@dataclass(frozen=True)
class Pilot:
    commercial: bool = False
    segment_limit: int = 1

    def __post_init__(self):
        if type(self.commercial) is not bool or type(self.segment_limit) is not int:
            raise ValueError("Invalid pilot policy")
        if not 1 <= self.segment_limit <= (3 if self.commercial else 1):
            raise ValueError("Invalid pilot limit")


class LabProfile(Published):
    def snapshot(self):
        return super().snapshot(allow_native=self.store.commercial)


class ProposalReplay(ResponsesDouble):
    """Only the Responses HTTP exchange is replaced. Usage fields are placeholders."""

    def __init__(self, store, propose):
        self.store = store
        self.propose = propose

    def exchange(self, request):
        self.store.reserve()
        data = self.last_request = json.loads(request.content)
        proposal = self.propose(data)
        return httpx.Response(
            200,
            json=dict(
                status="completed",
                model=data["model"],
                service_tier="default",
                usage=dict(
                    input_tokens=1,
                    output_tokens=1,
                    total_tokens=2,
                    input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                    output_tokens_details=dict(reasoning_tokens=0),
                ),
                output=[
                    dict(
                        type="message",
                        content=[dict(type="output_text", text=json.dumps(proposal))],
                    )
                ],
            ),
        )


def lab_pump(store, name, *, create, policy, propose):
    if (
        type(store) is not PgStore
        or not store._plans_installed
        or store.batching_provider != "synthetic"
        or store.running
        or type(policy) is not Pilot
    ):
        raise ValueError("Idle synthetic laboratory required")
    store.profile = LabProfile(store, name, create)
    store.commercial = policy.commercial
    store.segment_limit = policy.segment_limit
    return Pump(store, model=ProposalReplay(store, propose), sender=CompanyCapture(store))
