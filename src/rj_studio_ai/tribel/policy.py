"""Segment policy is defined server-side. A setting can only remove permissions."""

MODULES = frozenset(
    {"agenda", "crm", "inbox", "pipeline", "tasks", "reports", "projects", "intake"}
)
BASE = {"crm", "inbox", "pipeline", "tasks", "reports"}
VERTICALS = {
    "beleza": (
        "Salão e beleza",
        {"agenda"},
        "Consulte os serviços e a agenda. Confirme a composição da visita antes de reservar.",
        [],
    ),
    "clinica": (
        "Clínica estética",
        {"agenda", "intake"},
        "Agende uma avaliação. Dúvidas sobre saúde, riscos e indicação são da equipe clínica.",
        ["clinical"],
    ),
    "escritorio": (
        "Escritório de advocacia",
        {"agenda", "intake"},
        "Colete o assunto geral e a preferência de contato. Encaminhe prazos, peças e pareceres.",
        ["legal"],
    ),
    "agencia": (
        "Agência",
        {"projects", "intake"},
        "Identifique o projeto e organize o briefing. A equipe aprova escopo, valores e entregas.",
        ["project"],
    ),
}


def seed(db):
    for code, (name, additional, guidance, limits) in VERTICALS.items():
        db.execute(
            """INSERT INTO verticals(code,name,modules,guidance,safeguards,enabled)
            VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (code, name, sorted(BASE | additional), guidance, limits, code == "beleza"),
        )
    db.execute(
        """INSERT INTO plans(code,name,monthly_cents,cap_microbrl,modules,enabled)
            VALUES ('sandbox','Demonstração',NULL,0,%s,true) ON CONFLICT DO NOTHING""",
        (sorted(MODULES),),
    )
