"""One-time fetch of public ONNX weights for the isolated V2 evaluation."""

from pathlib import Path

import requests

from rj_studio_ai.livia_pg.embeddings import DIRECTORY, FILES, REVISION, encode, valid

BASE = "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/"


def main():
    DIRECTORY.mkdir(mode=0o700, exist_ok=True, parents=True)
    for resource, digest in FILES.items():
        destination = DIRECTORY / Path(resource).name
        if destination.exists() and valid(destination, digest):
            continue
        part = destination.with_suffix(".part")
        with requests.Session() as session:
            session.trust_env = False
            with session.get(BASE + REVISION + "/" + resource, stream=True, timeout=90) as data:
                data.raise_for_status()
                with part.open("wb") as target:
                    for chunk in data.iter_content(1024 * 1024):
                        target.write(chunk)
        if not valid(part, digest):
            raise ValueError("Arquivo divergente")
        part.replace(destination)
    if not encode("teste de disponibilidade"):
        raise RuntimeError("Não foi possível carregar o modelo local")
    print("MiniLM local verificado", REVISION)


if __name__ == "__main__":
    main()
