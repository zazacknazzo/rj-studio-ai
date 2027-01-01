"""The only dependency injection accepted by the dispatch lab is an in-memory HTTP handler."""

import httpx

from rj_studio_ai.providers.openai import OpenAIReplyGenerator


def check(transport):
    if type(transport) is not httpx.MockTransport:
        raise ValueError("O ensaio exige transporte HTTP fictício.")
    return transport


def accounts(transport):
    if transport is None:
        return None
    return httpx.Client(transport=check(transport), trust_env=False)


def readings(transport):
    check(transport)
    return OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=transport, trust_env=False),
    )
