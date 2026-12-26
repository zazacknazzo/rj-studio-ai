"""An isolated SMTP sink and password-protected inbox for fictitious staff. No relay."""

import hmac
import re
import ssl
import time
from collections import deque
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from urllib.parse import parse_qs

from aiosmtpd.controller import Controller

HOST = "127.0.0.1"
_PAGE = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Caixa de teste · Lívia</title>
<style>
body{background:#f7f5ef;color:#1b3a31;font:17px/1.5 system-ui;margin:0}
main{max-width:26rem;margin:6vh auto;padding:2rem}
h1{font:2.1rem Georgia,serif;letter-spacing:-.03em}
input,button{font:inherit;box-sizing:border-box;display:block;margin:.3rem 0 1rem;
 width:100%;padding:.75rem;border:1px solid #a6b4ab;border-radius:.65rem;background:white}
button{background:#164638;color:white;cursor:pointer}
code{display:block;overflow-wrap:anywhere;user-select:all;font-size:1.15rem;
 border:1px solid #adc5b8;padding:1rem;border-radius:.6rem;background:#fff}
small{color:#40635a}
</style><main><small>LÍVIA &nbsp; / &nbsp; HOMOLOGAÇÃO</small><h1>Caixa de teste</h1>
{message}
<form method="post" action="/">
<label>E-mail de trabalho<input type="email" name="email" maxlength="200" required
 autocomplete="username"></label>
<label>Senha da caixa<input type="password" name="password" required
 maxlength="128" autocomplete="current-password"></label>
<button>Ver último código</button></form>
<small>Use a senha individual desta caixa de teste. Ela continua igual quando você troca
a senha da Agenda. Somente mensagens fictícias chegam aqui.</small></main></html>"""


class Sink:
    def __init__(self, passwords):
        if not passwords or any(len(p) < 12 for p in passwords.values()):
            raise ValueError("Defina uma senha privada por caixa.")
        self.passwords = dict(passwords)
        self.entries = {}
        self.lock = Lock()
        self.attempts = deque()

    async def handle_DATA(self, server, session, envelope):
        if (
            envelope.mail_from != "acesso@livia.test"
            or len(envelope.rcpt_tos) != 1
            or envelope.rcpt_tos[0] not in self.passwords
        ):
            return "550 Unknown mailbox"
        message = BytesParser(policy=policy.default).parsebytes(envelope.content)
        if message.get_content_type() != "text/plain":
            return "550 Invalid format"
        code = message.get_content().partition("\n")[0].strip()
        if not re.fullmatch(r"[a-zA-Z0-9_-]{32}", code):
            return "550 Invalid code"
        with self.lock:
            self.entries[envelope.rcpt_tos[0]] = (time.monotonic(), code)
        return "250 OK"

    def read(self, email, password):
        now = time.monotonic()
        with self.lock:
            while self.attempts and self.attempts[0] < now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 25:
                return 429, "Aguarde um minuto antes de tentar novamente."
            self.attempts.append(now)
            if not password or not hmac.compare_digest(
                self.passwords.get(email, "").encode(), password.encode()
            ):
                return 401, "Confira o e-mail e a senha da caixa."
            at, code = self.entries.get(email, (0, None))
            if not code or now - at >= 900:
                return 200, "Sem códigos recentes. Solicite a recuperação na Agenda."
            return 200, (
                f"<p>Último código recebido</p><code>{code}</code>"
                "<p>Vale uma vez por 15 minutos a partir do pedido. "
                "Copie o código para a Agenda e feche esta aba.</p>"
            )


@contextmanager
def mailbox(passwords, *, smtp_port=4553, port=4583, certfile=None, keyfile=None):
    """Serve a separate, memory-only inbox on loopback, independently of panel sessions."""
    sink = Sink(passwords)
    smtp = Controller(sink, hostname=HOST, port=smtp_port, data_size_limit=4096)
    origin = ("https" if certfile else "http") + f"://{HOST}:{port}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def render(self, status, message):
            body = _PAGE.replace("{message}", message).encode()
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
                "form-action 'self'",
            )
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def valid(self):
            return self.path == "/" and self.headers.get_all("Host") == [f"{HOST}:{port}"]

        def do_GET(self):
            if not self.valid():
                return self.render(403, "")
            self.render(200, "")

        def do_POST(self):
            size = self.headers.get("Content-Length", "")
            if (
                not self.valid()
                or self.headers.get_all("Origin") != [origin]
                or self.headers.get_content_type() != "application/x-www-form-urlencoded"
                or "Transfer-Encoding" in self.headers
                or len(self.headers.get_all("Content-Length", [])) != 1
                or not size.isdecimal()
                or len(size) > 4
                or int(size) > 2048
            ):
                return self.render(403, "")
            try:
                fields = parse_qs(self.rfile.read(int(size)).decode(), max_num_fields=2)
                email = fields["email"][0].strip().lower()
                password = fields["password"][0]
            except (KeyError, ValueError):
                return self.render(400, "Preencha os dois campos.")
            self.render(*sink.read(email, password))

    with ThreadingHTTPServer((HOST, port), Handler) as server:
        if certfile:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certfile, keyfile)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        worker = Thread(target=server.serve_forever, daemon=True)
        smtp.start()
        try:
            worker.start()
            yield origin
        finally:
            smtp.stop()
            server.shutdown()
            worker.join()
