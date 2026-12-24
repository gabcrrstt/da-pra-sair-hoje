"""Classificação do PM2,5 (média de 24 h) pela Resolução CONAMA 506/2024 e pela OMS 2021.

A Resolução CONAMA 506/2024 (que revogou a 491/2018) fixa, para o MP2,5 em 24 h, os
padrões PI-1 60, PI-2 50, PI-3 37, PI-4 25 e PF 15 µg/m³. O PI-2 vale desde 1/1/2025 e o PF
coincide com a diretriz da OMS 2021 (AQG, 15 µg/m³). Os cinco níveis abaixo são uma
leitura própria, simples, dessas faixas: não são o IQAr oficial.
"""

from dataclasses import dataclass

# (limite superior inclusivo em µg/m³, código)
CONAMA_BANDS = [(15, 0), (25, 1), (37, 2), (50, 3)]
LAST_LEVEL = 4

# Metas da OMS 2021 para PM2,5 em 24 h (µg/m³)
WHO_AQG = 15
WHO_INTERIM = [(75, "IT-1"), (50, "IT-2"), (37.5, "IT-3"), (25, "IT-4")]


@dataclass(frozen=True)
class Level:
    code: int
    key: str
    name: str
    color: str
    answer: str  # resposta curta para "Dá pra sair hoje?"
    everyone: str
    sensitive: str


LEVELS = [
    Level(
        0,
        "boa",
        "Boa",
        "#2dd4bf",
        "Dá, pode sair!",
        "Ar dentro da diretriz da OMS. Atividades ao ar livre sem restrição.",
        "Sem restrições. Mantenha o uso normal de medicação prescrita.",
    ),
    Level(
        1,
        "moderada",
        "Moderada",
        "#f5c069",
        "Dá, com atenção.",
        "Pode sair e se exercitar. Se notar tosse ou irritação nos olhos, reduza o esforço.",
        "Asma, crianças, idosos e gestantes: prefira esforço leve e fique atento a sintomas. "
        "Tenha a bombinha de resgate à mão.",
    ),
    Level(
        2,
        "ruim",
        "Ruim",
        "#fb8c7a",
        "Dá, mas evite esforço.",
        "Reduza exercício intenso ao ar livre. Prefira horários com ar melhor e hidrate-se.",
        "Evite esforço ao ar livre. Mantenha janelas fechadas nos horários piores e siga o "
        "plano de ação da asma.",
    ),
    Level(
        3,
        "muito_ruim",
        "Muito ruim",
        "#ef4444",
        "Melhor ficar em casa.",
        "Evite atividade física ao ar livre. Se precisar sair, use máscara PFF2/N95 bem ajustada.",
        "Fique em ambiente fechado e limpo. Procure atendimento se houver falta de ar, chiado, "
        "dor no peito ou tontura.",
    ),
    Level(
        4,
        "pessima",
        "Péssima",
        "#a855f7",
        "Não dá, evite sair.",
        "Evite sair e abrir janelas. Se for indispensável, use PFF2/N95 e reduza o tempo fora.",
        "Permaneça em casa, em ambiente fechado. Procure atendimento ao primeiro sinal de "
        "falta de ar, chiado ou mal-estar.",
    ),
]


def level_for(pm25: float) -> Level:
    """Nível CONAMA 506/2024 para uma média de 24 h de PM2,5 (µg/m³)."""
    for limit, code in CONAMA_BANDS:
        if pm25 <= limit:
            return LEVELS[code]
    return LEVELS[LAST_LEVEL]


def who_status(pm25: float) -> str:
    """Posição frente às metas da OMS 2021 (24 h)."""
    if pm25 <= WHO_AQG:
        return "dentro da diretriz (≤ 15 µg/m³)"
    for limit, name in reversed(WHO_INTERIM):
        if pm25 <= limit:
            return f"acima da diretriz, dentro da meta {name} (≤ {limit:g} µg/m³)"
    return "acima de todas as metas intermediárias (> 75 µg/m³)"


def levels_payload() -> list[dict]:
    """Tabela de níveis publicada em latest.json para o site usar sem duplicar regras."""
    out = []
    for lv in LEVELS:
        upper = next((u for u, c in CONAMA_BANDS if c == lv.code), None)
        out.append(
            {
                "code": lv.code,
                "key": lv.key,
                "name": lv.name,
                "color": lv.color,
                "answer": lv.answer,
                "everyone": lv.everyone,
                "sensitive": lv.sensitive,
                "max": upper,
            }
        )
    return out
