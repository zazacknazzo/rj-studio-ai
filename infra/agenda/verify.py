"""Release checks for the staff host. Never import or execute env files."""

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path


class Invalid(Exception):
    """Only static, non-sensitive messages are safe for the operator."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def private(path):
    meta = path.lstat()
    require(
        stat.S_ISREG(meta.st_mode)
        and meta.st_uid == os.getuid()
        and meta.st_nlink == 1
        and stat.S_IMODE(meta.st_mode) == 0o600
        and 0 < meta.st_size <= 65536,
        "Use um arquivo privado, exclusivo, do operador, com modo 0600.",
    )
    return path.read_text(encoding="utf-8")


def unique(entries):
    result = dict(entries)
    require(len(result) == len(entries), "Campo duplicado na configuração.")
    return result


def configuration(path, domain):
    data = json.loads(private(path), object_pairs_hook=unique)
    require(
        isinstance(data, dict) and data.get("origin") == f"https://{domain}",
        "Origem da Agenda diferente de DOMAIN.",
    )


def runtime(path, stream):
    # This is the installed copy, owned by the container uid, not the operator.
    meta = path.lstat()
    require(
        stat.S_ISREG(meta.st_mode)
        and meta.st_nlink == 1
        and stat.S_IMODE(meta.st_mode) == 0o600
        and 0 < meta.st_size <= 65536,
        "Revise a configuração instalada.",
    )
    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(
        isinstance(config, dict) and config.get("origin") == "https://" + os.environ["DOMAIN"],
        "Origem instalada diferente de DOMAIN.",
    )
    expected = dict(mode="team", online=True, team=True, inbox=None, capture=False, recovery="mail")
    if config.get("google_client_id"):
        expected["google"] = True
    context = json.loads(stream.read(8193), object_pairs_hook=unique)
    # JSON booleans must not compare equal to Python integers here.
    require(
        isinstance(context, dict)
        and context.keys() == expected.keys()
        and all(type(context[k]) is type(v) and context[k] == v for k, v in expected.items()),
        "Modo da Agenda ou login diferente da instalação.",
    )


def environment(path, site, extra):
    entries = []
    for line in private(path).splitlines():
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        # A deliberately small common subset of systemd EnvironmentFile and shell assignment.
        require(
            re.fullmatch(r"[A-Za-z0-9_:/=+.,@%-]+", value),
            "Use uma atribuição simples por linha nos arquivos do plantão.",
        )
        entries.append((key, value))
    result = unique(entries)
    require(result.keys() == site.keys() | extra, "Revise os campos do plantão e separe as chaves.")
    require(site.items() <= result.items(), "O plantão aponta para outra instalação.")
    return result


def services(directory, site):
    monitor = environment(directory / "monitor.env", site, {"PING"})
    require(
        re.fullmatch(r"https://hc-ping[.]com/[A-Za-z0-9_-]+", monitor["PING"]),
        "Endereço de monitoramento inválido.",
    )
    backup = environment(
        directory / "backup.env",
        site,
        {
            "RESTIC_REPOSITORY",
            "RESTIC_PASSWORD_FILE",
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
            "AWS_DEFAULT_REGION",
        },
    )
    require(
        re.fullmatch(
            r"s3:https://[a-z0-9.-]+[.][a-z]+/[a-z0-9.-]+(?:/[a-zA-Z0-9_-]+)+",
            backup["RESTIC_REPOSITORY"],
        ),
        "Use o endereço HTTPS do cofre com bucket e prefixo exclusivo.",
    )
    password = Path(backup["RESTIC_PASSWORD_FILE"])
    require(password.is_absolute(), "Use um caminho absoluto para a senha do cofre.")
    key = private(password).removesuffix("\n")
    require(key.strip() and len(key.splitlines()) == 1, "Revise o arquivo da senha do cofre.")


def recent(directory, now):
    timestamp = private(directory / "last-copy").strip()
    snapshot = private(directory / "snapshot").strip()
    require(re.fullmatch(r"[a-f0-9]{64}", snapshot), "Identificador de cópia inválido.")
    require(
        re.fullmatch(r"[1-9][0-9]{8,10}", timestamp) and 0 <= now - int(timestamp) < 900,
        "Cópia fora do intervalo de 15 minutos. Verifique também o relógio.",
    )


def public(domain):
    # Ignore curlrc and redirects. Discard the response body, including on a mistaken 200.
    for endpoint, expected in (("health", b"200"), ("api/agenda", b"401")):
        result = subprocess.run(
            [
                "curl",
                "-qs",
                "--max-time",
                "8",
                "-o",
                os.devnull,
                "-w",
                "%{http_code}",
                f"https://{domain}/{endpoint}",
            ],
            capture_output=True,
        )
        require(
            result.returncode == 0 and result.stdout == expected,
            f"Falha de verificação pública em /{endpoint}.",
        )


def seal(directory):
    # No file names or content on stdout. A live journal change requires
    # another snapshot, never a partial backup marked as current.
    require(directory.is_dir() and not directory.is_symlink(), "Diretório inválido.")
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        meta = path.lstat()
        if stat.S_ISDIR(meta.st_mode):
            continue
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "Arquivo privado inválido.")
        name = os.fsencode(path.relative_to(directory))
        digest.update(len(name).to_bytes(8, "big"))
        digest.update(name)
        with path.open("rb") as stream:
            content = hashlib.sha256()
            while block := stream.read(1024 * 1024):
                content.update(block)
            digest.update(content.digest())
    print(digest.hexdigest())


def main():
    action, path = sys.argv[1:]
    if action == "seal":
        seal(Path(path))
    elif action == "public":
        public(path)
    elif action == "recent":
        recent(Path(path), int(time.time()))
    elif action == "config":
        configuration(Path(path), os.environ["DOMAIN"])
    elif action == "runtime":
        runtime(Path(path), sys.stdin)
    elif action == "services":
        services(Path(path), {name: os.environ[name] for name in ("DOMAIN", "STATE", "SITE")})
    else:
        raise Invalid("Verificação desconhecida.")


if __name__ == "__main__":
    try:
        main()
    except Invalid as error:
        sys.exit(str(error))
    except (KeyError, ValueError, OSError, RecursionError):
        sys.exit("Não foi possível ler a configuração ou a cópia de segurança.")
