"""Client of the independent V7 grant ledger. No automatic retries or secret in a URL."""

import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass

import httpx
from nacl.signing import SigningKey, VerifyKey
from pydantic import Field, SecretStr

from rj_studio_ai.livia_pg.identity import Form


class AuthoritySettings(Form):
    endpoint: str = Field(pattern=r"^https://[a-z0-9][a-z0-9.-]+\.[a-z]{2,}/v7$", max_length=260)
    public: str = Field(pattern=r"^[a-f0-9]{64}$")
    runtime: SecretStr
    global_microbrl: int = Field(ge=1, le=10_000_000_000_000)


class Unavailable(RuntimeError):
    pass


class Denied(Unavailable):
    pass


def canonical(data):
    return json.dumps(
        data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    )


@dataclass(frozen=True)
class Grant:
    tenant: str
    channel: str
    epoch: str
    policy: str
    expires_ms: int
    cap: int
    sends: int
    calls: int

    def binding(self):
        return dict(channel=self.channel, epoch=self.epoch, policy=self.policy)


@dataclass(frozen=True)
class Claim:
    kind: str
    identity: str
    participant: str
    wire: str
    cost: int
    month: str

    def args(self):
        return dict(
            kind=self.kind,
            id=self.identity,
            participant=self.participant,
            wire=self.wire,
            cost=self.cost,
            month=self.month,
        )


class SignedEndpoint:
    def __init__(self, instance, endpoint, public, *, transport=None):
        if not re.fullmatch("[a-f0-9]{64}", instance) or not re.fullmatch(
            r"https://[a-z0-9][a-z0-9.-]+\.[a-z]{2,}/v7", endpoint
        ):
            raise ValueError("Endereço ou instalação inválida.")
        if (transport is not None) != endpoint.endswith(".test/v7"):
            raise ValueError("Separe ensaio local de produção.")
        if transport is not None and type(transport) is not httpx.MockTransport:
            raise ValueError("Use transporte fictício.")
        self.instance = instance
        self.url = endpoint
        self.public = VerifyKey(bytes.fromhex(public))
        self._client = httpx.Client(
            transport=transport, timeout=6, follow_redirects=False, trust_env=False
        )

    def close(self):
        self._client.close()

    def _command(self, role, sign, tenant, action, **args):
        nonce = secrets.token_hex(16)
        start = time.monotonic()
        raw = canonical(
            dict(
                v=7,
                installation=self.instance,
                role=role,
                nonce=nonce,
                at=time.time_ns() // 1_000_000,
                action=action,
                tenant=tenant,
                args=args,
            )
        ).encode()
        try:
            with self._client.stream(
                "POST",
                self.url,
                headers={
                    "content-type": "application/json",
                    "x-tribel-signature": sign(raw),
                    "cookie": "",
                },
                content=raw,
            ) as response:
                if response.status_code != 200:
                    raise Unavailable()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 8192:
                        raise Unavailable()
            reply = json.loads(body)
            p = reply["payload"]
            self.public.verify(canonical(p).encode(), bytes.fromhex(reply["signature"]))
            if (
                p["nonce"] != nonce
                or p["action"] != action
                or p["tenant"] != tenant
                or p["v"] != 7
                or p["installation"] != self.instance
                or type(p["at"]) is not int
                or abs(time.time_ns() // 1_000_000 - p["at"]) > 15000
                or time.monotonic() - start > 8
            ):
                raise Unavailable()
            if p["ok"] is not True:
                raise Denied("A autoridade não concedeu a operação.")
            if not isinstance(p["state"], dict):
                raise Unavailable()
            return p["state"]
        except Denied:
            raise
        except Exception:
            raise Unavailable("Não foi possível conferir a autorização.") from None


class Runtime(SignedEndpoint):
    def __init__(self, instance, settings, *, transport=None):
        secret = settings.runtime.get_secret_value()
        if not re.fullmatch("[a-f0-9]{64}", secret) or secret == settings.public:
            raise ValueError("Chave de execução inválida.")
        super().__init__(instance, settings.endpoint, settings.public, transport=transport)
        self._secret = secret.encode()
        self.global_limit = settings.global_microbrl

    def command(self, tenant, action, **args):
        return self._command(
            "runtime",
            lambda b: hmac.digest(self._secret, b, "sha256").hex(),
            tenant,
            action,
            **args,
        )

    def consume(self, grant, claim):
        state = self.command(grant.tenant, "consume", **grant.binding(), **claim.args())
        if state != dict(id=claim.identity, wire=claim.wire, epoch=grant.epoch):
            raise Unavailable()

    def settle(self, grant, claim, receipt, cost):
        self.command(
            grant.tenant,
            "settle",
            id=claim.identity,
            kind=claim.kind,
            wire=claim.wire,
            receipt=receipt,
            cost=cost,
        )


class Operator(SignedEndpoint):
    """Only an operator workstation needs the approval key, never the runtime."""

    def __init__(self, instance, endpoint, public, seed, *, transport=None):
        super().__init__(instance, endpoint, public, transport=transport)
        self._key = SigningKey(seed)
        if self._key.verify_key == self.public:
            raise ValueError("Aprovação e confirmação requerem chaves distintas.")

    def command(self, tenant, action, **args):
        return self._command(
            "operator", lambda b: self._key.sign(b).signature.hex(), tenant, action, **args
        )

    def approve(self, grant, revision):
        return self.command(
            grant.tenant,
            "approve",
            **grant.binding(),
            until=grant.expires_ms,
            revision=revision,
            cap=grant.cap,
            calls=grant.calls,
            sends=grant.sends,
        )
