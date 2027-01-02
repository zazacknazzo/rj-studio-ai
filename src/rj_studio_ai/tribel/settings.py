"""Service settings. Private platform key is distinct from access to a business."""

import re
import smtplib
import ssl
from email.message import EmailMessage
from typing import Literal

from pydantic import Field, SecretStr, model_validator

from rj_studio_ai.livia_pg.identity import Email, Form, Mail, validate_origin

from .storage import private


class SMTP(Form):
    host: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$", max_length=250)
    port: Literal[465, 587, 2525]
    username: SecretStr
    password: SecretStr
    sender: Email

    @model_validator(mode="after")
    def check(self):
        Mail(email=self.sender)
        if not self.username.get_secret_value() or not self.password.get_secret_value():
            raise ValueError("Transporte incompleto")
        return self

    def deliver(self, email, code):
        self.send(
            email,
            "Seu código de acesso à Lívia",
            f"Seu código é {code}. Ele vale por 10 minutos.\n\n"
            "Digite-o apenas na aba em que pediu o acesso. Não o compartilhe.\n"
            "Se você não fez o pedido, ignore esta mensagem.",
        )

    def send(self, email, subject, body):
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = Mail(email=email).email
        message["Subject"] = subject
        message.set_content(body)
        context = ssl.create_default_context()
        if self.port == 465:
            client = smtplib.SMTP_SSL(self.host, self.port, timeout=8, context=context)
        else:
            client = smtplib.SMTP(self.host, self.port, timeout=8)
        with client:
            if self.port != 465:
                client.starttls(context=context)
            client.login(self.username.get_secret_value(), self.password.get_secret_value())
            if client.send_message(message):
                raise OSError("Falha de entrega")


class FirstAccess(Form):
    account_cents: int = Field(strict=True, ge=3, le=100000)
    monthly_cents: int = Field(strict=True, ge=3, le=1000000)

    @model_validator(mode="after")
    def check(self):
        if self.account_cents > self.monthly_cents:
            raise ValueError("Confira os limites do primeiro acesso.")
        return self


class Settings(Form):
    hook_origin: str | None = Field(
        default=None, max_length=255, pattern=r"^https://[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$"
    )
    verify_accounts: bool = False
    origin: str
    admin: Email
    admin_key: SecretStr
    google_client_id: str | None = Field(
        default=None, max_length=220, pattern=r"^[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com$"
    )
    smtp: SMTP | None = None
    mail_per_day: int = Field(default=80, ge=1, le=10000)
    max_companies: int = Field(default=100, ge=1, le=10000)
    registrations: bool = False
    first_access: FirstAccess | None = None

    @model_validator(mode="after")
    def check(self):
        validate_origin(self.origin)
        if self.first_access and not (
            self.registrations
            and self.origin.startswith("https:")
            and (self.google_client_id or self.smtp)
        ):
            raise ValueError("O primeiro acesso exige cadastro, HTTPS e login configurado.")
        if self.hook_origin and self.hook_origin == self.origin:
            raise ValueError("Separe o endereço de webhook do aplicativo.")
        if self.verify_accounts and not self.hook_origin:
            raise ValueError("Configure o endereço de webhook.")
        Mail(email=self.admin)
        if not re.fullmatch(r"[a-zA-Z0-9_-]{43}", self.admin_key.get_secret_value()):
            raise ValueError("Chave da administração incompleta.")
        if self.origin.startswith("http:") and (self.smtp or self.google_client_id):
            raise ValueError("Cadastro local exige uma caixa de ensaio.")
        return self

    @classmethod
    def read(cls, path):
        obj = cls.model_validate_json(private(path))
        if not obj.origin.startswith("https:") or not (obj.smtp or obj.google_client_id):
            raise ValueError("Em produção, configure HTTPS e um provedor de acesso.")
        return obj
