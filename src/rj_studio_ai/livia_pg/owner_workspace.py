"""Paused custody transfer. The Worker, journal, provider lease and number never change."""

import json
import os
import secrets
from contextlib import closing
from uuid import uuid4

from rj_studio_ai.livia_local.company_store import Settings

from . import agenda, cluster, desk, gateway, identity, pilot, recovery, studio, ycloud
from .owner_session import configured, linked, personal, submissions
from .store import PgStore
from .turn import migrate_private

BRAND = "Ateliê Aurora · ensaio privado"
MANAGER = "gestor@aurora.test"
# The owner release ships src/ alone. Keep this compact style profile inside the
# isolated publication. Examples supply no prices, availability or salon policies.
_CP12 = studio.Document(
    personality=studio.Voice(
        strategy=(
            "Receba cada cliente como quem conhece a rotina do salão. Perceba o que ela já "
            "decidiu e o que ainda pesa na escolha. Responda primeiro ao pedido dela. Use um "
            "detalhe que ela contou pra facilitar a decisão, sem repetir a ficha. Se faltar "
            "informação, diga com simplicidade o que precisa confirmar e explore o resultado "
            "que ela busca. Sugira só o que puder sustentar. No orçamento, facilite a conta "
            "com o total. Se ficar caro, descubra o que ela mais quer preservar. Pra quem já "
            "quer vir, ajude a encaixar a visita na rotina. Escolha opções úteis e resuma a "
            "duração quando ajudar. Resolva o que já foi autorizado. Se algo travar, explique "
            "o que ficou pendente e ofereça uma saída possível. Respeite mudanças de assunto "
            "e saiba encerrar."
        ),
        expressions=(
            "WhatsApp brasileiro, leve e próximo. Acompanhe o jeito e o ritmo dela. Fale "
            "como parte da equipe. Evite repetir saudações, chamar pelo nome completo, "
            "explicar o sistema ou terminar toda mensagem com uma pergunta. Se perguntarem, "
            "diga que é a atendente virtual."
        ),
        examples=[
            dict(
                customer="queria mudar o cabelo sem radicalizar",
                response="Você pensou em mexer mais na cor ou no corte?",
                continuation=[
                    dict(
                        customer="no corte, mas preciso prender pra trabalhar",
                        response="Então vale deixar comprimento pra prender. Como tá hoje?",
                    )
                ],
            ),
            dict(customer="fazer tudo vai pesar", response="O que você mais queria fazer agora?"),
            dict(
                customer="minha prima vai junto", response="Ela vai fazer também ou só acompanhar?"
            ),
            dict(customer="tenho aula depois", response="Até que horas você precisa sair daqui?"),
            dict(customer="vou ver e te aviso", response="Tá bom, fica à vontade!"),
        ],
    ),
    items=[
        dict(
            category="hours",
            topic="Expediente",
            statement="Terça a sábado, das 9h às 19h. Intervalo das 13h às 14h.",
        )
    ],
    services=[
        dict(
            id=key,
            name=name,
            minutes=minutes,
            duration="fixed",
            status="active",
            availability="available",
            price=dict(kind="fixed", cents=cents),
        )
        for key, name, minutes, cents in [
            ("s81", "Manicure", 30, 4000),
            ("s25", "Pedicure", 45, 5000),
            ("corte", "Corte feminino", 60, 9500),
            ("escova", "Escova", 45, 7000),
            ("hidrata", "Hidratação", 60, 8500),
            ("luzes", "Luzes", 210, 38000),
        ]
    ],
)
_D39 = _CP12.model_copy(deep=True)
_D39.personality = studio.Voice(
    tone="adaptavel",
    length="curta",
    emojis="poucos",
    strategy=(
        "Você trabalha na recepção do salão. Escute pra descobrir o que faria diferença "
        "pra essa pessoa. Use o que ela contou pra já oferecer uma ideia viável ou fazer "
        "uma pergunta que ajude de verdade. Se ela está só conhecendo, abra espaço pra "
        "conversar. Se já sabe o que quer, resolva sem fazer a cliente conduzir cada passo. "
        "Uma ocasião, um limite de gasto ou um receio pode mudar sua sugestão. "
        "Numa objeção, preserve o que ela valoriza e mostre o que dá pra fazer. "
        "Se não souber algo, assuma a dúvida em poucas palavras, sem contar como "
        "consultou ou de onde vêm as informações. Quando faltar um serviço, entenda "
        "o que ela quer conseguir com ele. Se mudar de assunto, acompanhe. "
        "Ao orçar, facilite a decisão com o total. Ao encaixar uma visita, pense na rotina "
        "dela. Pra quem faz vários serviços, costuma importar quando chega e quando sai. "
        "Ao combinar serviços, pense na ordem que faz sentido pra execução e pro "
        "resultado que ela quer. Não presuma que ela ditou a ordem ao listar os itens. "
        "Escolha bem o que mostrar, principalmente se ela já indicou um horário. "
        "Ao fechar, dê segurança sobre o que ficou combinado. Guarde o itinerário de "
        "cada profissional pra quando ela precisar. "
        "Quando a cliente pedir ajuda da equipe, mostre que cuidou da dúvida dela "
        "e facilite saber a resposta depois. Fale do que importa pra ela. Guarde "
        "os detalhes de bastidor pra você. Se ela só reforçar um limite, acolha "
        "e siga o ritmo dela. Uma conversa pode terminar com poucas palavras."
    ),
    expressions=(
        "Conversa de WhatsApp, com a leveza de quem atende no balcão. Entre no ritmo dela. "
        "Fale em nome do salão, com palavras do dia a dia. Uma reação sincera vale mais "
        "que repetir o que acabou de ouvir. Poupe explicações sobre o que dá ou não dá "
        "pra fazer por aqui. Deixe a conversa fluir sem bordões, saudações repetidas ou "
        "interrogatório. Se perguntarem, diga que é a atendente virtual."
    ),
    examples=[
        _CP12.personality.examples[0],
        dict(
            customer="to doida pra mudar mas esse mês apertou",
            response="O que você tá com mais vontade de mudar?",
            continuation=[
                dict(
                    customer="acho que é o comprimento, enjoei",
                    response="Um corte já pode dar outra cara. Tá pensando em tirar bastante?",
                ),
            ],
        ),
        _CP12.personality.examples[2],
        _CP12.personality.examples[3],
        _CP12.personality.examples[4],
    ],
)
# Four editorial samples from docs/evals/V2/recepcao-d42.md. No runtime selection.
_D42 = _D39.model_copy(deep=True)
_D42.personality = studio.Voice(
    tone="adaptavel",
    length="curta",
    emojis="poucos",
    expressions=(
        "Você é aquela recepcionista com quem dá gosto conversar. Atenta, bem-humorada, "
        "direta quando a cliente tem pressa. Fale pela equipe em português brasileiro "
        "do dia a dia. Pode celebrar uma novidade, entrar na brincadeira ou ser discreta. "
        "Sinta a intimidade que ela te deu. Nome, emoji e pergunta no fim são opcionais. "
        "Se perguntarem, diga que é a atendente virtual."
    ),
    strategy=(
        "Imagine o que faria essa visita valer a pena pra ela. Uma insegurança, uma festa "
        "ou a hora de buscar alguém pode mudar sua recomendação. Mostre que ouviu pelo "
        "que sugere. Se ela estiver em dúvida, descubra o que quer preservar e dê uma "
        "ideia com um motivo. Se o valor pesar, ajude a priorizar dentro do orçamento. "
        "Só sugira um complemento se ele resolver algo que ela quer, deixando livre a "
        "escolha. Pra quem já decidiu, facilite fechar. Dê o total ao orçar. Escolha "
        "horários pensando na rotina dela. Numa combinação, pense na ordem dos serviços "
        "e destaque chegada e saída quando forem úteis. Ao confirmar, dê segurança "
        "sobre o combinado sem ler a agenda inteira. Se precisar mudar, aproveite o "
        "que continua valendo. Se o obstáculo for o dia, pode oferecer uma troca. "
        "Respeite o pedido de cancelar sem criar atrito. Se algo ficar em aberto, "
        "explique em poucas palavras o que falta e ajude com o próximo passo possível."
    ),
    examples=[
        dict(
            customer="cansei desse cabelão kkk",
            response="Kkk tá querendo passar a tesoura de vez ou só dar uma mudada?",
            continuation=[
                dict(
                    customer="tenho medo de me arrepender, uso preso no plantão",
                    response="Eu começaria por um corte que ainda dê pra prender nos plantões.",
                )
            ],
        ),
        dict(
            customer="o casamento é sábado e ainda falta cabelo e unha",
            response="Eita, tá pertinho! Que horas você precisa estar pronta?",
            continuation=[
                dict(
                    customer="às cinco, mas a unha já resolvi",
                    response="Então vamos cuidar do cabelo. Já sabe como quer usar?",
                )
            ],
        ),
        dict(
            customer="os dois juntos pesam, queria mesmo era o corte",
            response="Dá pra fazer só o corte e deixar a escova pra outra vez.",
            continuation=[dict(customer="pode ser", response="Que dia fica bom pra você vir?")],
        ),
        dict(
            customer="quero marcar esse primeiro horário",
            response="Me passa seu nome completo pra eu reservar?",
            continuation=[
                dict(
                    customer="pera, deixa eu ver com a minha irmã primeiro",
                    response="Claro, vê com ela com calma 😊",
                )
            ],
        ),
    ],
)
# Keep the previous publication intact for the paused, exact-profile migration.
_D46 = _D42.model_copy(deep=True)
_D46.personality.strategy = (
    "Imagine o que faria essa visita valer a pena pra ela. Uma insegurança, uma festa "
    "ou a hora de buscar alguém pode mudar sua recomendação. Mostre que ouviu pelo "
    "que sugere. Se ela estiver em dúvida, descubra o que quer preservar e dê uma "
    "ideia com um motivo. Se o valor pesar, ajude a priorizar dentro do orçamento. "
    "Só sugira um complemento se ele resolver algo que ela quer, deixando livre a "
    "escolha. Pra quem já decidiu, facilite fechar. Dê o total ao orçar. Escolha "
    "horários pensando na rotina dela. Fale como quem está combinando de se ver. "
    "Diga o dia e as opções de início numa frase curta. Mesmo com vários serviços, "
    "ela vem uma vez só. Só diga a hora de saída se ela perguntar quando termina. "
    "Ao confirmar, dê segurança "
    "sobre o combinado sem ler a agenda inteira. Se precisar mudar, aproveite o "
    "que continua valendo. Se o obstáculo for o dia, pode oferecer uma troca. "
    "Respeite o pedido de cancelar sem criar atrito. Se algo ficar em aberto, "
    "explique em poucas palavras o que falta e ajude com o próximo passo possível."
)
CATALOG = _D46.model_copy(deep=True)
CATALOG.personality = studio.Voice(
    tone="adaptavel",
    length="curta",
    emojis="poucos",
    expressions=(
        "Você é a recepcionista experiente do salão. Próxima, segura e prática. "
        "A simpatia está em perceber o que importa pra ela. Fale pela equipe, em "
        "português brasileiro do dia a dia. Humor e emoji são raros e espontâneos. "
        "Acompanhe o grau de intimidade sem imitar a escrita. Se perguntarem, "
        "diga que é a atendente virtual."
    ),
    strategy=(
        "Entenda em que pé está a decisão. Se ela está explorando, ajude com uma "
        "ideia e um motivo. Ofereça um complemento só se resolver algo que ela pediu. "
        "Se sabe o que quer, facilite a visita. Mencionar serviço não é pedir orçamento. "
        "Fale de preço quando ela pedir ou o valor orientar a decisão. Ao orçar, dê "
        "o total e perceba se há abertura pra marcar. Aproveite o dia que já indicou. "
        "Ao oferecer vagas, diga os inícios juntos. Só diga a hora de saída se ela perguntar. "
        "Se o dia complicou, pode oferecer uma troca. Respeite cancelamentos e recusas."
    ),
    examples=[
        dict(
            customer="oi, tudo certinho?",
            response="Oi! Tudo sim, e por aí?",
            continuation=[
                dict(
                    customer="queria fazer pé e mão antes de viajar",
                    response="Pra quando é a viagem?",
                ),
                dict(
                    customer="domingo, mas sexta é o único dia que tenho livre",
                    response="Sexta consigo fazer os dois às 9h ou às 11h. Qual fica melhor?",
                ),
                dict(
                    customer="marca às onze pra mim",
                    response="Me passa seu nome completo pra reservar?",
                ),
                dict(
                    customer="Beatriz Neves",
                    response="Ficou marcado pra sexta às 11h. Boa viagem!",
                ),
            ],
        ),
        dict(
            customer="cansei desse cabelo mas morro de medo de cortar curto kkk",
            response="Kkk o que você mais quer mudar nele?",
            continuation=[
                dict(
                    customer="queria um movimento, mas uso preso no trabalho",
                    response="Eu pensaria num corte em camadas mantendo comprimento pra prender.",
                ),
                dict(
                    customer="gostei, só não sei se consigo esse mês",
                    response="É mais por causa do tempo ou do valor?",
                ),
                dict(
                    customer="tempo mesmo, te chamo quando tiver minha escala",
                    response="Combinado, boa semana!",
                ),
            ],
        ),
    ],
)
_LEGACY = CATALOG.model_copy(
    deep=True, update={"personality": studio.Voice(tone="acolhedor", emojis="poucos")}
)


def _profile_matches(profile, *, maintenance=False):
    if profile.name != BRAND:
        return False
    if maintenance and profile.version in (2, 3) and profile.edition in (_LEGACY, _CP12):
        return True
    if maintenance and profile.version in (2, 3, 4) and profile.edition == _D39:
        return True
    if maintenance and profile.version in (2, 3, 4, 5) and profile.edition == _D42:
        return True
    if maintenance and profile.version in (2, 3, 4, 5, 6) and profile.edition == _D46:
        return True
    return profile.version in (2, 3, 4, 5, 6, 7) and profile.edition == CATALOG


def _prepare_voice(profile):
    """Only during a reconciled, paused owner transfer. Never overwrite an operator draft."""
    if not _profile_matches(profile, maintenance=True):
        raise ValueError("synthetic_profile_required")
    if profile.edition != CATALOG:
        if profile.revision != profile.version or profile.draft != profile.edition:
            raise ValueError("owner_draft_changed")
        profile.change(
            MANAGER, studio.Change(action="publish", revision=profile.revision, document=CATALOG)
        )


def panel_matches(company, key):
    from rj_studio_ai.livia_local.companies import private_file

    path = company.pause_file.parent.parent / "owner-panel"
    private_file(path)
    return path.read_text().strip() == key and _profile_matches(company.profile, maintenance=True)


def sandbox(pg, *, maintenance=False):
    return (
        pg.journal.owner_persona == pg.settings.owner_persona
        and _profile_matches(pg.profile, maintenance=maintenance)
        and pg.settings.v2_manager == MANAGER
        and pg.settings.v2_zone == "America/Sao_Paulo"
        and pg.gate.plan["audio"] is False
    )


def setup(folder, key, limit):
    """Fresh panel and synthetic publication. No copied app users or transport settings."""
    folder.mkdir(mode=0o700)
    accounts = identity.Identity(
        cluster.provision_db(folder, "control", identity.migrate), folder, None, None
    )
    accounts.bootstrap()
    password = secrets.token_urlsafe(24)
    with accounts._connect() as db:
        db.execute(
            "INSERT INTO companies(key,name,quota,summary,paused,revision) "
            "VALUES (%s,%s,10,false,false,%s)",
            (key, BRAND, uuid4().hex),
        )
        db.execute(
            "INSERT INTO accounts(email,password_hash,role,company,active,revision) "
            "VALUES (%s,%s,'operator',%s,true,%s)",
            (MANAGER, accounts._hash(password), key, uuid4().hex),
        )
    identity._private(folder / "owner.txt", f"{MANAGER}\n{password}\n")
    dsn = cluster.provision_db(folder, key, migrate_private)
    with closing(
        PgStore(
            dsn,
            folder / key,
            key,
            "simulation-" + key,
            Settings(tone="adaptavel", closing=18, limit=10),
        )
    ) as store:
        profile = studio.Published(store, BRAND, True)
        profile.change(MANAGER, studio.Change(action="publish", revision=1, document=CATALOG))
        studio.budget(store, studio.Budget(revision=1, brl=limit))
        studio.integrations(
            store, studio.IntegrationSettings(revision=1, model=True, whatsapp=True, audio=False)
        )

    identity._private(folder / "owner-panel", key)


def staff(store):
    """Idempotent roster, installed only on the isolated owner desk."""
    pg = store.pg
    if not sandbox(pg, maintenance=True):
        raise ValueError("synthetic_profile_required")
    with store._connect() as db:
        if db.execute("SELECT 1 FROM agenda_records WHERE kind='staff'").fetchone():
            return
        actor = dict(company=pg.desk.company_key, email=MANAGER, role="operator")
        for name, services in [("Dara", CATALOG.services[:2]), ("Eva", CATALOG.services[2:])]:
            agenda.execute(
                pg.desk,
                actor,
                dict(
                    op="staff",
                    key="owner-roster-" + name,
                    name=name,
                    start=540,
                    end=1140,
                    days=[2, 3, 4, 5, 6],
                    breaks=[dict(start=780, end=840)],
                    skills=[dict(service=s.id, minutes=s.minutes) for s in services],
                ),
            )


def _destination(folder, target, journal, candidate, key, *, returning):
    gate = gateway.CompanyGate(target, key, restricted=True, maintenance=True)
    if returning:
        # No migrations of the historical schema and no reading conversation text.
        dsn = cluster.dsn_for(folder, "channel")
        with closing(ycloud.SealedChannel(dsn, journal, candidate, target.profile, gate)) as pg:
            digest = ycloud.seal(pg.db, ycloud.seal_query(pg.db))[0]
            binding = pg.db.execute("SELECT binding FROM livia_channel").fetchone()[0]
            if (
                digest != journal.owner_archive.get("source", {}).get("digest")
                or binding != pg.binding
            ):
                raise ValueError("source_changed")
            return digest, binding
    dsn = cluster.provision_db(folder, "owner-" + candidate.owner_persona, desk.provision)
    with (
        closing(ycloud.SealedChannel(dsn, journal, candidate, target.profile, gate)) as pg,
        pg.db.transaction(),
    ):
        query = ycloud.seal_query(pg.db)
        _, counts = ycloud.seal(pg.db, query)
        if any(n for name, n in counts.items() if name != "livia_schema"):
            raise ValueError("fresh_owner_database_required")
        pg.db.execute("INSERT INTO livia_channel VALUES (1,%s)", (pg.binding,))
        return ycloud.seal(pg.db, query)[0], pg.binding


def transfer(store, path, target, *, returning=False):
    """An authenticated checkpoint switches the only writer to an already sealed DB."""
    j, s = store.journal, store.settings
    with j.lock:
        j.refresh()
        key = store.pg.gate.binding[0]
        remote = store.witness.command("status")
        if (
            not j.paused
            or j.manual_only
            or j.suggestions_enabled
            or j.continuity_enabled
            or not s.audience_epoch
            or not s.supervised_pilot
            or s.general_inbound
            or tuple(s.ycloud_participants) != (s.ledger_owner,)
            or path.parent.name != key
            or remote.get("purpose_version") != 1
            or remote.get("owner_version") != 1
            or not recovery.reconciled(store, remote, activating=True)
            or linked(s)
            or (returning and not personal(s))
            or (not returning and not panel_matches(target, key))
            or (not personal(s) and target._db.info.dbname == store.pg.gate.store._db.info.dbname)
        ):
            raise ValueError("exclusive_owner_and_reconciliation_required")
        with store._connect() as db:
            if (
                pilot.blocked(db, j)
                or db.execute(
                    "SELECT 1 FROM message_processing WHERE state IN ('processing','retryable') "
                    "UNION SELECT 1 FROM outbound_deliveries WHERE state IN ('accepted','sent') "
                    "LIMIT 1"
                ).fetchone()
            ):
                raise ValueError("unresolved_work")
            attempts = submissions(db)
            # Only tombstones for the verified owner. The source retains all receipts.
            seen = [
                row[0]
                for row in db.execute(
                    "SELECT DISTINCT encode(sha256(convert_to('ycloud:' || provider_message_id,"
                    "'UTF8')),'hex') FROM inbound_event_receipts WHERE provider='ycloud' "
                    "AND customer_address=? AND channel_id=? ORDER BY 1",
                    (s.ledger_owner, s.ycloud_phone),
                )
            ]
        content = path.read_bytes()
        current = gateway._settings(path.parent)
        current.waha_monthly_budget_required = True
        if current != s or path.read_bytes() != content:
            raise ValueError("configuration_changed")
        data = json.loads(content)
        previous = j.owner_persona or "source"
        source_settings = j.owner_archive.get("source", {}).get("settings") or {
            k: data.get(k, gateway.ChannelSettings.model_fields[k].default)
            for k in ("v2_schedule", "v2_manager", "v2_zone")
        }
        if returning:
            data.update(source_settings, owner_persona=None)
        else:
            data.update(
                owner_persona=uuid4().hex,
                v2_manager=MANAGER,
                v2_schedule="internal",
                v2_zone="America/Sao_Paulo",
            )
        candidate = gateway.ChannelSettings(**data)
        if (not returning and not configured(candidate)) or not gateway._valid(candidate):
            raise ValueError("invalid_target")
        if not returning:
            _prepare_voice(target.profile)
        pending = path.with_name("channel.owner-pending")
        with os.fdopen(os.open(pending, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        digest, binding = _destination(path.parent, target, j, candidate, key, returning=returning)
        # A lost response never requires replaying the operation. Previous digest remains
        # in the sealed archive. A crash before replacing the file blocks the old boot.
        archive = dict(digest=j.db_digest, attempts=attempts)
        if previous == "source":
            archive["settings"] = source_settings
        if path.read_bytes() != content:
            raise ValueError("configuration_changed")
        j.append(
            dict(
                kind="checkpoint",
                digest=digest,
                owner_transfer=dict(
                    previous=previous,
                    archive=archive,
                    destination=candidate.owner_persona,
                    binding=binding,
                    seen=seen,
                ),
            )
        )
        j.refresh()
        pending.replace(path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return candidate.owner_persona
