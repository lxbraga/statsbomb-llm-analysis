"""Narração personalizada da partida com LLM, em estilos diferentes."""

from enum import Enum
from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.core.events import extract_key_events
from app.core.llm import get_llm
from app.core.stats import team_stats
from app.core.summary import format_match_facts


class NarrationStyle(str, Enum):
    FORMAL = "formal"
    HUMORISTICO = "humoristico"
    TECNICO = "tecnico"


# Instruções específicas de cada estilo e a temperatura usada no LLM
# (mais alta no humorístico, para dar espaço à criatividade).
STYLES = {
    NarrationStyle.FORMAL: {
        "temperature": 0.3,
        "instructions": """Estilo FORMAL: tom de reportagem esportiva séria, técnico e objetivo.
Linguagem culta, frases diretas, sem gírias nem exclamações.
Siga a ordem cronológica: início, gols, momentos decisivos e desfecho.""",
    },
    NarrationStyle.HUMORISTICO: {
        "temperature": 0.8,
        "instructions": """Estilo HUMORÍSTICO: descontraído e criativo, como um narrador
bem-humorado de resenha com os amigos. Use trocadilhos, comparações
engraçadas e exageros cômicos sobre os fatos, sem ofender ninguém.
O humor está na forma de contar; os fatos continuam exatamente os fornecidos.""",
    },
    NarrationStyle.TECNICO: {
        "temperature": 0.3,
        "instructions": """Estilo TÉCNICO: análise detalhada, como um analista de desempenho.
Use as estatísticas dos times (finalizações, acerto de passes, posse
estimada, escanteios, faltas) para explicar o jogo e relacione os
números com o placar. Cite quando ocorreram as substituições e os
cartões, sem afirmar efeitos que os dados não mostram. Pode usar
listas curtas quando ajudar.""",
    },
}

SYSTEM_PROMPT = """Você é um narrador esportivo brasileiro e escreve em português do Brasil.
Narre a partida a partir dos fatos e estatísticas fornecidos.

Regras para todos os estilos:
- Use somente os fatos e números fornecidos; não invente lances, jogadores,
  números ou detalhes de jogadas que não estejam nos dados.
- Sobre cada gol, os dados trazem só minuto, autor, tipo e assistência: não
  descreva como a jogada foi construída nem como foi a finalização
  (nada de "jogada bem trabalhada", "chute de longe", "driblou a defesa").
- Só cite assistência quando ela aparece nos fatos; um gol marcado
  "sem assistência" não teve assistência.
- Use cada número exatamente como informado e com o mesmo significado:
  passes tentados não são passes certos, faltas não são cartões. O estilo
  muda a forma de contar, nunca os números.
- Não invente contexto (público, clima, estádio, ambiente, expectativa) nem
  emoções, nervosismo ou intenções dos jogadores, e não afirme que um lance
  causou outro: os dados não mostram isso.
- A competição e a fase do torneio não são informadas: não fale em título,
  classificação ou eliminação.
- Use os nomes dos times em português quando houver tradução consagrada
  (ex.: Italy → Itália, England → Inglaterra).
- Escreva entre três e cinco parágrafos.

{style_instructions}"""

USER_PROMPT = """Fatos da partida:

{facts}

Estatísticas dos times:

{stats}

Escreva a narração."""


def format_team_stats(stats: List[Dict[str, Any]]) -> str:
    """Escreve as estatísticas dos times como texto simples para o LLM."""
    lines = []
    for row in stats:
        accuracy = f"{row['pass_accuracy']}%" if row["pass_accuracy"] is not None else "-"
        possession = f"{row['possession']}%" if row["possession"] is not None else "-"
        lines.append(
            f"- {row['team']}: {row['shots']} finalizações ({row['shots_on_target']} no alvo), "
            f"{row['passes']} passes tentados, dos quais {row['passes_completed']} certos "
            f"({accuracy} de acerto), posse estimada {possession}, "
            f"{row['corners']} escanteios, {row['fouls']} faltas cometidas, "
            f"{row['offsides']} impedimentos"
        )
    return "\n".join(lines)


def build_narration_prompt(style: NarrationStyle) -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", USER_PROMPT),
    ]).partial(style_instructions=STYLES[style]["instructions"])


def narrate_match(
    match_data: Dict[str, Any],
    style: NarrationStyle = NarrationStyle.FORMAL,
    llm: Optional[BaseChatModel] = None,
) -> str:
    """Gera a narração da partida no estilo escolhido.

    style aceita NarrationStyle ou o texto equivalente ("formal",
    "humoristico", "tecnico"); outro valor levanta ValueError.
    """
    style = NarrationStyle(style)
    chain = (
        build_narration_prompt(style)
        | (llm or get_llm(temperature=STYLES[style]["temperature"]))
        | StrOutputParser()
    )
    return chain.invoke({
        "facts": format_match_facts(extract_key_events(match_data)),
        "stats": format_team_stats(team_stats(match_data)),
    }).strip()
