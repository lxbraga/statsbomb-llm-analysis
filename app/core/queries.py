"""Consultas sobre os eventos da partida (sem LLM).

Respondem perguntas como "quem deu mais passes?", "qual jogador teve mais
finalizações no primeiro tempo?" ou "quais foram as faltas do Jorginho?".
São usadas pelas ferramentas do agente e pela interface.
"""

from typing import Any, Callable, Dict, List, Optional

from app.core.events import CARD_KINDS, PERIOD_NAMES, SHOOTOUT_PERIOD, format_clock
from app.core.players import (
    DRIBBLE_COMPLETED,
    SHOT_ON_TARGET,
    TACKLE_WON,
    _normalize,
    find_player,
    player_profile,
)

Event = Dict[str, Any]


def _type(event: Event) -> str:
    return event["type"]["name"]


def _is_tackle(event: Event) -> bool:
    return _type(event) == "Duel" and event["duel"].get("type", {}).get("name") == "Tackle"


# Mesmas definições do perfil do jogador (players.player_profile).
STATS: Dict[str, Dict[str, Any]] = {
    "passes": {"label": "passes", "count": lambda e: _type(e) == "Pass"},
    "passes_completed": {
        "label": "passes certos",
        "count": lambda e: _type(e) == "Pass" and "outcome" not in e["pass"],
    },
    "shots": {"label": "finalizações", "count": lambda e: _type(e) == "Shot"},
    "shots_on_target": {
        "label": "finalizações no alvo",
        "count": lambda e: _type(e) == "Shot" and e["shot"]["outcome"]["name"] in SHOT_ON_TARGET,
    },
    "goals": {
        "label": "gols",
        "count": lambda e: _type(e) == "Shot" and e["shot"]["outcome"]["name"] == "Goal",
    },
    "assists": {
        "label": "assistências",
        "count": lambda e: _type(e) == "Pass" and bool(e["pass"].get("goal_assist")),
    },
    "key_passes": {
        "label": "passes decisivos",
        "count": lambda e: _type(e) == "Pass"
        and bool(e["pass"].get("goal_assist") or e["pass"].get("shot_assist")),
    },
    "tackles": {"label": "desarmes", "count": _is_tackle},
    "tackles_won": {
        "label": "desarmes ganhos",
        "count": lambda e: _is_tackle(e) and e["duel"].get("outcome", {}).get("name") in TACKLE_WON,
    },
    "interceptions": {"label": "interceptações", "count": lambda e: _type(e) == "Interception"},
    "dribbles": {"label": "dribles", "count": lambda e: _type(e) == "Dribble"},
    "dribbles_completed": {
        "label": "dribles certos",
        "count": lambda e: _type(e) == "Dribble"
        and e["dribble"].get("outcome", {}).get("name") in DRIBBLE_COMPLETED,
    },
    "fouls_committed": {"label": "faltas cometidas", "count": lambda e: _type(e) == "Foul Committed"},
    "fouls_won": {"label": "faltas sofridas", "count": lambda e: _type(e) == "Foul Won"},
    "ball_recoveries": {"label": "recuperações de bola", "count": lambda e: _type(e) == "Ball Recovery"},
}

SHOT_OUTCOMES = {
    "Goal": "gol",
    "Saved": "defendida",
    "Saved to Post": "defendida na trave",
    "Post": "na trave",
    "Off T": "para fora",
    "Wayward": "sem direção",
    "Blocked": "bloqueada",
    "Saved Off Target": "defendida (fora do alvo)",
}


class QueryError(ValueError):
    """Parâmetro de consulta inválido (estatística, time, período ou tipo de evento)."""


# --- filtros comuns ---------------------------------------------------------

def _team_names(match_data: Dict[str, Any]) -> List[str]:
    return [team["team_name"] for team in match_data["lineups"]]


def _resolve_team(match_data: Dict[str, Any], team: Optional[str]) -> Optional[str]:
    """Nome oficial do time a partir de um trecho ("ital" → "Italy")."""
    if not team:
        return None
    names = _team_names(match_data)
    matches = [name for name in names if _normalize(team) in _normalize(name)]
    if len(matches) != 1:
        raise QueryError(f"Time '{team}' não encontrado. Times da partida: {', '.join(names)}.")
    return matches[0]


def _check_period(period: Optional[int]) -> None:
    if period is not None and (period not in PERIOD_NAMES or period == SHOOTOUT_PERIOD):
        valid = ", ".join(f"{n} = {name}" for n, name in PERIOD_NAMES.items() if n != SHOOTOUT_PERIOD)
        raise QueryError(f"Período inválido: {period}. Use {valid}.")


def _match_events(match_data: Dict[str, Any], period: Optional[int]) -> List[Event]:
    """Eventos de jogo (sem a disputa de pênaltis), opcionalmente de um período."""
    _check_period(period)
    return [
        e for e in match_data["events"]
        if e["period"] != SHOOTOUT_PERIOD and (period is None or e["period"] == period)
    ]


# --- ranking ----------------------------------------------------------------

def rank_players(
    match_data: Dict[str, Any],
    stat: str,
    period: Optional[int] = None,
    team: Optional[str] = None,
    top: int = 5,
    players: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Jogadores com mais ocorrências de uma estatística.

    "leaders" traz todos os empatados no primeiro lugar, para a resposta
    não esconder um empate. Sem "players", jogadores com zero ficam de fora.

    players: restringe o ranking a estes jogadores (nome ou parte dele),
    para perguntas como "qual dos dois desarmou mais no 2º tempo?". Todos
    eles aparecem no resultado, inclusive com zero.
    """
    if stat not in STATS:
        raise QueryError(f"Estatística inválida: '{stat}'. Opções: {', '.join(STATS)}.")
    team_name = _resolve_team(match_data, team)
    count: Callable[[Event], bool] = STATS[stat]["count"]
    events = _match_events(match_data, period)

    totals: Dict[int, Dict[str, Any]] = {}
    for found in (find_player(match_data, name) for name in players or []):
        totals[found["player_id"]] = {"player_id": found["player_id"], "player": found["player_name"],
                                      "team": found["team"], "value": 0}
    only = set(totals) if players else None

    for event in events:
        player = event.get("player")
        if not player or (team_name and event["team"]["name"] != team_name) or not count(event):
            continue
        if only is not None and player["id"] not in only:
            continue
        row = totals.setdefault(player["id"], {"player_id": player["id"], "player": player["name"],
                                               "team": event["team"]["name"], "value": 0})
        row["value"] += 1

    names = _display_names(match_data)
    for row in totals.values():
        row["player"] = names.get(row["player_id"], row["player"])
    ranking = sorted(totals.values(), key=lambda r: (-r["value"], r["player"]))
    best = ranking[0]["value"] if ranking else 0
    return {
        "stat": stat,
        "label": STATS[stat]["label"],
        "period": PERIOD_NAMES.get(period, "partida inteira"),
        "team": team_name or "os dois times",
        "leaders": [r["player"] for r in ranking if r["value"] == best and best > 0],
        "ranking": ranking if players else ranking[:max(1, top)],
    }


def _display_names(match_data: Dict[str, Any]) -> Dict[int, str]:
    """Apelido da escalação (quando há) no lugar do nome completo dos eventos."""
    return {
        p["player_id"]: p.get("player_nickname") or p["player_name"]
        for team in match_data["lineups"] for p in team["lineup"]
    }


# --- busca de eventos -------------------------------------------------------

def _describe(event: Event) -> str:
    """Detalhe curto do evento, conforme o tipo."""
    kind = _type(event)
    if kind == "Pass":
        recipient = event["pass"].get("recipient", {}).get("name")
        text = f"para {recipient}" if recipient else "sem destinatário"
        outcome = event["pass"].get("outcome", {}).get("name")
        return f"{text} ({'errado: ' + outcome if outcome else 'certo'})"
    if kind == "Shot":
        outcome = event["shot"]["outcome"]["name"]
        return f"finalização {SHOT_OUTCOMES.get(outcome, outcome)}"
    card = (event.get("foul_committed") or event.get("bad_behaviour") or {}).get("card")
    if card:
        return card["name"]
    if kind == "Substitution":
        return f"entra {event['substitution']['replacement']['name']}"
    if kind == "Duel":
        outcome = event["duel"].get("outcome", {}).get("name")
        return f"{event['duel'].get('type', {}).get('name', 'duelo')}" + (f" ({outcome})" if outcome else "")
    return ""


def find_events(
    match_data: Dict[str, Any],
    event_type: Optional[str] = None,
    team: Optional[str] = None,
    player: Optional[str] = None,
    period: Optional[int] = None,
    minute_from: Optional[int] = None,
    minute_to: Optional[int] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """Eventos que atendem aos filtros, em ordem cronológica.

    "total" é o número de eventos encontrados; "events" traz no máximo
    "limit" deles, para não estourar o contexto do LLM.
    """
    events = _match_events(match_data, period)
    if event_type:
        available = sorted({_type(e) for e in events})
        wanted = next((t for t in available if t.casefold() == event_type.casefold()), None)
        if wanted is None:
            raise QueryError(
                f"Tipo de evento '{event_type}' não aparece nesta partida. "
                f"Tipos disponíveis: {', '.join(available)}."
            )
        events = [e for e in events if _type(e) == wanted]
    team_name = _resolve_team(match_data, team)
    if team_name:
        events = [e for e in events if e["team"]["name"] == team_name]
    if player:
        player_id = find_player(match_data, player)["player_id"]
        events = [e for e in events if e.get("player", {}).get("id") == player_id]
    if minute_from is not None:
        events = [e for e in events if e["minute"] >= minute_from]
    if minute_to is not None:
        events = [e for e in events if e["minute"] <= minute_to]

    names = _display_names(match_data)
    return {
        "total": len(events),
        "events": [_event_row(e, names) for e in events[:max(0, limit)]],
    }


def _event_row(event: Event, names: Dict[int, str]) -> Dict[str, Any]:
    player = event.get("player")
    return {
        "clock": format_clock(event["period"], event["minute"]),
        "period": PERIOD_NAMES[event["period"]],
        "type": _type(event),
        "team": event["team"]["name"],
        "player": names.get(player["id"], player["name"]) if player else None,
        "detail": _describe(event),
    }


def _is_goal(event: Event) -> bool:
    if _type(event) == "Own Goal Against":
        return True
    return _type(event) == "Shot" and event["shot"]["outcome"]["name"] == "Goal"


def _card(event: Event) -> Optional[str]:
    card = (event.get("foul_committed") or event.get("bad_behaviour") or {}).get("card")
    return CARD_KINDS.get(card["name"], card["name"]) if card else None


def event_table(match_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Todos os eventos de jogo, um por linha, para filtros e gráficos da interface.

    Além das colunas de find_events, traz o minuto como número, o período
    como número, o ID do jogador, a posição no campo (x, y), quando há, e
    marca gols ("goal", inclusive gols contra) e cartões ("card": amarelo,
    segundo amarelo ou vermelho), que nos dados ficam dentro de outros
    eventos (finalização, falta, indisciplina).
    As coordenadas são as da StatsBomb: campo de 120 x 80, com cada time
    atacando da esquerda para a direita.
    """
    names = _display_names(match_data)
    rows = []
    for event in _match_events(match_data, None):
        location = event.get("location") or [None, None]
        rows.append({
            **_event_row(event, names),
            "minute": event["minute"],
            "period_number": event["period"],
            "player_id": (event.get("player") or {}).get("id"),
            "x": location[0],
            "y": location[1],
            "goal": _is_goal(event),
            "card": _card(event),
        })
    return rows


# --- comparação -------------------------------------------------------------

def flat_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Perfil do jogador em um nível só, com as mesmas chaves de STATS."""
    return {
        "player_id": profile["player_id"],
        "name": profile["name"],
        "team": profile["team"],
        "positions": profile["positions"],
        "started": profile["started"],
        "minutes_played": profile["minutes_played"],
        "passes": profile["passes"]["total"],
        "passes_completed": profile["passes"]["completed"],
        "pass_accuracy": profile["passes"]["accuracy"],
        "shots": profile["shots"]["total"],
        "shots_on_target": profile["shots"]["on_target"],
        "goals": profile["shots"]["goals"],
        "assists": profile["assists"],
        "key_passes": profile["key_passes"],
        "tackles": profile["tackles"]["total"],
        "tackles_won": profile["tackles"]["won"],
        "interceptions": profile["interceptions"],
        "dribbles": profile["dribbles"]["total"],
        "dribbles_completed": profile["dribbles"]["completed"],
        "fouls_committed": profile["fouls_committed"],
        "fouls_won": profile["fouls_won"],
        "cards": [f"{c['card']} ({c['clock']})" for c in profile["cards"]],
    }


COMPARED_STATS = [
    "minutes_played", "passes", "passes_completed", "pass_accuracy", "shots", "shots_on_target",
    "goals", "assists", "key_passes", "tackles", "tackles_won", "interceptions", "dribbles",
    "dribbles_completed", "fouls_won",
]


def compare_players(match_data: Dict[str, Any], player_a: str, player_b: str) -> Dict[str, Any]:
    """Os dois perfis lado a lado e quem tem mais em cada estatística.

    Faltas cometidas e cartões ficam fora de "advantage", porque ter mais
    não é vantagem.
    """
    a = flat_profile(player_profile(match_data, player_a))
    b = flat_profile(player_profile(match_data, player_b))
    if a["player_id"] == b["player_id"]:
        raise QueryError(f"'{player_a}' e '{player_b}' são o mesmo jogador ({a['name']}).")

    advantage = {}
    for stat in COMPARED_STATS:
        value_a, value_b = a[stat], b[stat]
        if value_a is None or value_b is None or value_a == value_b:
            advantage[stat] = "empate" if value_a == value_b else "sem dado"
        else:
            advantage[stat] = a["name"] if value_a > value_b else b["name"]
    return {"players": [a, b], "advantage": advantage}
