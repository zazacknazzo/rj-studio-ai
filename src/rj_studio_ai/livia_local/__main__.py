import os
from pathlib import Path

import uvicorn

from . import ORIGIN, ROOT, create_app


def main():
    os.umask(0o077)
    directory = ROOT / ".local/s2"
    if directory.parent.is_symlink():
        raise ValueError("Diretório local inválido")
    app = create_app(directory)
    entry = directory / "Entrar.html"
    temporary = directory / "entry.tmp"
    temporary.unlink(missing_ok=True)
    temporary.write_text(
        '<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
        f'<a href="{ORIGIN}/#operador={app.state.ticket}">Entrar na Lívia local</a>'
    )
    temporary.replace(entry)
    print(f"Abra {Path(entry).as_uri()} no navegador. Encerre com Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=4183, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
