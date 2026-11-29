"""Explicit low-level HTTP transport. Does not authorize or activate Telnyx egress.

Never attach to the offline ASGI factory. An operational caller must first obtain
current external authority and commit the exact store authorization. No runtime
factory selects this module, and no credential is read from the environment.
"""

import asyncio
import math
import re
from dataclasses import dataclass, field
from typing import Literal

import httpx

from rj_studio_ai.providers.telnyx_sender import TelnyxHttpResponse, TelnyxOutcomeUnknown
from rj_studio_ai.telnyx_request import InvalidTelnyxRequest, TelnyxRequest, TelnyxRequestSigner

_URL = "https://api.telnyx.com/v2/messages/whatsapp"
_MAX_BYTES = 1_048_576


@dataclass(frozen=True, slots=True, repr=False)
class TelnyxLiveExchange:
    """One exchange of exact signed bytes; identity/MAC validation is not a permit.

    The existing sender classifies every inconclusive result as unknown. There
    is deliberately no retry, provider fallback, configurable URL or release API.
    ``transport`` permits in-process test interception, never runtime selection.
    """

    api_key: str = field(repr=False)
    signer: TelnyxRequestSigner
    transport: httpx.AsyncBaseTransport | None = field(default=None, repr=False)

    def __post_init__(self):
        if not isinstance(self.api_key, str) or not re.fullmatch(
            r"[\x21-\x7e]{1,4096}", self.api_key
        ):
            raise ValueError("telnyx_credential_invalid")

    def __call__(
        self,
        request: TelnyxRequest,
        *,
        connect_timeout_seconds: float,
        read_timeout_seconds: float,
        retries: Literal[0],
        follow_redirects: Literal[False],
    ) -> TelnyxHttpResponse:
        if not isinstance(request, TelnyxRequest) or not self.signer.verify(request):
            raise InvalidTelnyxRequest("telnyx_request_invalid")
        budgets = (connect_timeout_seconds, read_timeout_seconds)
        if (
            retries != 0
            or follow_redirects is not False
            or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in budgets)
            or sum(budgets) >= 30
        ):
            raise ValueError("telnyx_transport_policy_invalid")
        try:
            return asyncio.run(self._exchange(request, *budgets))
        except Exception:
            # Never copy exceptions that may contain headers, bytes or remote text.
            raise TelnyxOutcomeUnknown("telnyx_transport_unknown") from None

    async def _exchange(self, request, connect_timeout, read_timeout):
        async with asyncio.timeout(connect_timeout + read_timeout):
            transport = self.transport or httpx.AsyncHTTPTransport(
                retries=0, trust_env=False, verify=True
            )
            async with (
                httpx.AsyncClient(
                    transport=transport,
                    trust_env=False,
                    follow_redirects=False,
                    timeout=httpx.Timeout(
                        read_timeout,
                        connect=connect_timeout,
                        write=read_timeout,
                        pool=connect_timeout,
                    ),
                ) as client,
                client.stream(
                    "POST",
                    _URL,
                    content=request.content,
                    headers={**dict(request.headers), "Authorization": "Bearer " + self.api_key},
                ) as response,
            ):
                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=16_384):
                    content.extend(chunk)
                    if len(content) > _MAX_BYTES:
                        raise ValueError("telnyx_response_limit")
                return TelnyxHttpResponse(
                    response.status_code,
                    bytes(content),
                    response.headers.get("Content-Type", ""),
                )
