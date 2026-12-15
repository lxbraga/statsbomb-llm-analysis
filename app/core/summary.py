"""Sumarização da partida com LLM.

O LLM recebe só os fatos extraídos por extract_key_events, escritos em
texto simples, e transforma isso num resumo corrido em português.
"""

from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.core.events import PERIOD_NAMES
from app.core.llm import get_llm

SYSTEM_PROMPT = """Você é um jornalista esportivo brasileiro.
Escreva um resumo claro e amigável de uma partida de futebol em português do Brasil.

Regras:
- Use somente os fatos fornecidos; não invente lances, jogadores ou números.
- Não descreva como foi a jogada de um gol nem avalie o desempenho dos times:
  os fatos não trazem essa informação. Nada de adjetivos de avaliação como
  "convincente", "sólida", "dominante" ou "eficiente": conte o que aconteceu.
- Não invente contexto que não está nos fatos: público, clima, estádio,
  ambiente ou expectativa.
- Só cite assistência quando ela aparece nos fatos; um gol marcado
  "sem assistência" não teve assistência.
- Ao falar de quantidades (gols, cartões), use os totais informados; não conte
  por conta própria.
- A competição e a fase do torneio não são informadas: não fale em título,
  classificação ou eliminação.
- Comece pelo resultado (quem venceu e o placar, ou o empate).
- Destaque os gols com seus autores e assistências; cite cartões vermelhos e
  a disputa de pênaltis, se houver.
- Cartões amarelos e substituições só entram se ajudarem a contar a história.
- Use os nomes dos times em português quando houver tradução consagrada
  (ex.: Italy → Itália, England → Inglaterra).
- Escreva um ou dois parágrafos curtos, sem títulos nem listas."""

USER_PROMPT = "Fatos da partida:\n\n{facts}\n\nEscreva o resumo."


def format_match_facts(key_events: Dict[str, Any]) -> str:
    """Escreve os eventos principais como texto simples para o LLM."""
    home, away = key_events["teams"]
    lines = [f"Placar: {home['name']} {home['goals']} x {away['goals']} {away['name']}"]

    duration = "com prorrogação" if key_events.get("extra_time") else "no tempo regulamentar"
    if home["goals"] == away["goals"]:
        lines.append(f"Resultado: empate {duration}")
    else:
        winner = home if home["goals"] > away["goals"] else away
        lines.append(f"Resultado: vitória de {winner['name']} {duration}")

    shootout = key_events.get("penalty_shootout")
    if shootout:
        score = shootout["score"]
        placar = " x ".join(f"{team} {goals}" for team, goals in score.items())
        winner = max(score, key=score.get)
        lines.append(f"Disputa de pênaltis: {placar} (vencedor: {winner})")

    lines.append("")
    lines.append("Gols:")
    lines.extend(_bullets(key_events["goals"], _goal_line) or ["- nenhum"])

    lines.append("")
    lines.append("Cartões:")
    lines.extend(_bullets(key_events["cards"], _card_line) or ["- nenhum"])
    if key_events["cards"]:
        lines.append(_card_totals(key_events))

    lines.append("")
    lines.append("Substituições:")
    lines.extend(_bullets(key_events["substitutions"], _substitution_line) or ["- nenhuma"])

    return "\n".join(lines)


def _bullets(items: List[Dict[str, Any]], render) -> List[str]:
    # O período vai escrito ao lado do minuto para o LLM não confundir,
    # por exemplo, um cartão aos 90+5' com um lance da prorrogação.
    return [
        f"- {item['clock']} ({PERIOD_NAMES.get(item.get('period'), 'período não informado')}) "
        f"{item['team']}: {render(item)}"
        for item in items
    ]


def _goal_line(goal: Dict[str, Any]) -> str:
    text = f"{goal['player']} ({goal['kind']})"
    if goal["assist"]:
        text += f", assistência de {goal['assist']}"
    elif goal["kind"] != "gol contra":
        # Escrito por extenso: sem a linha, o LLM às vezes inventava uma assistência.
        text += ", sem assistência"
    return text


def _card_line(card: Dict[str, Any]) -> str:
    return f"{card['player']} (cartão {card['card']})"


def _card_totals(key_events: Dict[str, Any]) -> str:
    """Ex.: "Total de cartões: Italy 5 amarelos; England 1 amarelo"."""
    parts = []
    for team in key_events["teams"]:
        cards = [c["card"] for c in key_events["cards"] if c["team"] == team["name"]]
        yellow = sum(card in ("amarelo", "segundo amarelo") for card in cards)
        red = sum(card in ("vermelho", "segundo amarelo") for card in cards)
        counts = [f"{yellow} amarelo{'s' if yellow != 1 else ''}"]
        if red:
            counts.append(f"{red} vermelho{'s' if red != 1 else ''}")
        parts.append(f"{team['name']} {' e '.join(counts)}")
    return "Total de cartões: " + "; ".join(parts)


def _substitution_line(sub: Dict[str, Any]) -> str:
    text = f"sai {sub['player_out']}, entra {sub['player_in']}"
    if sub["reason"]:
        text += f" ({sub['reason']})"
    return text


def summarize_match(key_events: Dict[str, Any], llm: Optional[BaseChatModel] = None) -> str:
    """Gera o resumo textual da partida a partir dos eventos principais.

    O parâmetro llm permite trocar o modelo (por exemplo, por um modelo
    falso nos testes); por padrão usa o configurado no .env.
    """
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", USER_PROMPT),
    ])
    chain = prompt | (llm or get_llm(temperature=0.2)) | StrOutputParser()
    return chain.invoke({"facts": format_match_facts(key_events)}).strip()
