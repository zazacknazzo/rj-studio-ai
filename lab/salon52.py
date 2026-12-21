"""Public synthetic fixture. No contact, calendar or identifying salon record."""

TABLES = {
    "corte cortar feminino masculino": "Corte feminino: R$ 105,00. Corte masculino: R$ 65,00.",
    "escova cabelo tamanho": "Escova: cabelo curto, R$ 55,00; médio, R$ "
    "68,00; longo, R$ 79,00; extra longo, R$ 95,00.",
    "escova progressiva alisar": "Escova progressiva: curto, R$ 185,00; "
    "médio, R$ 215,00; longo, R$ 245,00; extra longo, R$ 280,00.",
    "luzes mechas reflexo iluminar": "Luzes, mechas ou reflexo a partir "
    "de R$ 480,00. Varia conforme comprimento, volume, quantidade de mechas, cor e técnica.",
    "coloração raiz pintar tintura": "Coloração de raiz: R$ 145,00. Coloração completa: R$ 175,00.",
    "banho de brilho": "Banho de brilho: R$ 155,00.",
    "botox capilar": "Botox capilar: R$ 195,00.",
    "tonalização tonalizar": "Tonalização: R$ 165,00.",
    "reconstrução": "Reconstrução: R$ 225,00.",
    "hidratação": "Hidratação: R$ 125,00.",
    "limpeza de cor": "Limpeza de cor a partir de R$ 310,00. Depende da avaliação.",
    "mega hair alongamento": "Mega hair a partir de R$ 450,00. Varia com a quantidade.",
    "unha unhas manicure pedicure": "Manicure: R$ 43,00. Pedicure: R$ 49,00. "
    "Esmaltação em gel: R$ 77,00.",
    "design de sobrancelha henna": "Design de sobrancelha: R$ 52,00. Design com henna: R$ 82,00.",
    "penteado noiva social": "Penteado social: R$ 210,00. Penteado de noiva: R$ 360,00.",
    "maquiagem noiva social": "Maquiagem social: R$ 205,00. Maquiagem de noiva: R$ 355,00.",
    "depilação buço axila": "Depilação: buço, R$ 37,00; axila, R$ 47,00.",
}


def publication():
    items = [
        dict(
            category="other",
            topic="endereço localização",
            statement="Rua da Imaginação, 12, Vila Fictícia.",
        ),
        dict(
            category="hours",
            topic="funcionamento",
            statement="Terça a sábado, das 9h às 18h. A agenda é separada.",
        ),
        dict(
            category="policy",
            topic="agendamento",
            statement="Só a equipe confirma disponibilidade e reservas.",
        ),
        dict(
            category="policy",
            topic="avaliação química",
            statement="Clareamento requer avaliação profissional antes do procedimento.",
        ),
        dict(category="policy", topic="pagamento", statement="Aceitamos Pix e débito."),
    ]
    items.extend(dict(category="price", topic=k, statement=v) for k, v in TABLES.items())
    services = (
        "corte feminino",
        "corte masculino",
        "escova",
        "progressiva",
        "mechas e luzes",
        "coloração",
        "banho de brilho",
        "botox capilar",
        "tonalização",
        "reconstrução",
        "hidratação",
        "limpeza de cor",
        "mega hair",
        "manicure e pedicure",
        "design de sobrancelha",
        "penteado",
        "maquiagem",
        "depilação",
    )
    items.extend(
        dict(category="service", topic=k, statement="Oferecemos " + k + ".") for k in services
    )
    return dict(
        version=5201,
        at="2026-12-20",
        document=dict(
            personality=dict(response_mode="llm", price_style="conversational"), items=items
        ),
    )
