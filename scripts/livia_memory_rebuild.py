"""Recompute only the isolated, stopped V2 demo's derived vector index."""

from pathlib import Path

from rj_studio_ai.livia_pg import app, cluster, embeddings, memory


def main():
    root = Path(__file__).resolve().parents[1] / ".local" / "crm47"
    if (
        cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] not in (56448, 56449)
        or root.is_symlink()
        or not (root / "complete").is_file()
        or not embeddings.available()
    ):
        raise SystemExit("Confira a cópia de homologação e o modelo local.")
    # create_app acquires the same non-blocking exclusive lease as the panel.
    # No lifespan, no worker thread and no HTTP server in this process.
    demo = app.create_app(root, agenda_demo=True)
    (pump,) = demo.state.pumps.values()
    store = pump.store
    try:
        with store._connect() as db:
            if not memory._vectors(db):
                raise SystemExit("Instale o pgvector antes de reconstruir.")
            db.execute("DELETE FROM memory_embeddings")
        total = 0
        while count := memory.rebuild(store):
            total += count
        with store._connect() as db:
            incomplete = db.execute(
                f"""SELECT 1 FROM care_memory m LEFT JOIN memory_embeddings e USING(id)
                {memory._VERIFIED} WHERE {memory._ALLOWED} AND e.id IS NULL LIMIT 1"""
            ).fetchone()
        if incomplete:
            raise SystemExit("Reconstrução incompleta. Confira o modelo e execute novamente.")
        print("Memórias indexadas", total)
    finally:
        store.close()


if __name__ == "__main__":
    main()
