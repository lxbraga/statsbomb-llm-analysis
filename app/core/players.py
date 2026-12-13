"""Perfil de jogador: estatísticas individuais numa partida (sem LLM)."""

import unicodedata
from typing import Any, Dict, List, Optional, Union

from app.core.events import CARD_KINDS, SHOOTOUT_PERIOD, format_clock

# Relógio (em segundos) em que cada período começa nos dados da StatsBomb.
PERIOD_START_SECONDS = {1: 0, 2: 45 * 60, 3: 90 * 60, 4: 105 * 60}

SHOT_ON_TARGET = {"Goal", "Saved", "Saved to Post"}
TACKLE_WON = {"Won", "Success In Play", "Success Out"}
DRIBBLE_COMPLETED = {"Complete"}


class PlayerNotFoundError(Exception):
    """Nenhum jogador da partida corresponde à busca."""


class AmbiguousPlayerError(Exception):
    """Mais de um jogador corresponde à busca."""

    def __init__(self, query: str, candidates: List[str]):
        self.candidates = candidates
        super().__init__(
            f"'{query}' corresponde a mais de um jogador: {', '.join(candidates)}"
        )


def _normalize(text: str) -> str:
    """Minúsculas e sem acentos, para buscar "Dervisoglu" e achar "Dervişoğlu"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _display_name(player: Dict[str, Any]) -> str:
    return player.get("player_nickname") or player["player_name"]


def list_players(match_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Todos os jogadores relacionados, com time, número e se entraram em campo."""
    players = []
    for team in match_data["lineups"]:
        for player in team["lineup"]:
            players.append({
                "player_id": player["player_id"],
                "name": _display_name(player),
                "team": team["team_name"],
                "jersey_number": player.get("jersey_number"),
                "played": bool(player.get("positions")),
            })
    return players


def find_player(match_data: Dict[str, Any], query: Union[int, str]) -> Dict[str, Any]:
    """Acha um jogador pelo ID ou pelo nome (apelido, nome completo ou parte dele).

    A busca por nome ignora maiúsculas e acentos. Um nome exato tem
    prioridade; senão, aceita um trecho que identifique um só jogador.
    """
    entries = [
        (team["team_name"], player)
        for team in match_data["lineups"]
        for player in team["lineup"]
    ]

    if isinstance(query, int) and not isinstance(query, bool):
        for team_name, player in entries:
            if player["player_id"] == query:
                return {"team": team_name, **player}
        raise PlayerNotFoundError(f"Jogador com ID {query} não está nesta partida")

    wanted = _normalize(str(query).strip())
    if not wanted:
        raise PlayerNotFoundError("Informe o nome ou o ID do jogador")

    def names(player):
        return {_normalize(player["player_name"]), _normalize(_display_name(player))}

    exact = [(t, p) for t, p in entries if wanted in names(p)]
    partial = [(t, p) for t, p in entries if any(wanted in n for n in names(p))]
    matches = exact or partial

    if not matches:
        raise PlayerNotFoundError(f"Nenhum jogador desta partida corresponde a '{query}'")
    if len(matches) > 1:
        raise AmbiguousPlayerError(str(query), [_display_name(p) for _, p in matches])
    team_name, player = matches[0]
    return {"team": team_name, **player}


def _clock_to_seconds(clock: str) -> int:
    minutes, seconds = clock.split(":")
    return int(minutes) * 60 + int(seconds)


def _card_details(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    details = event.get("foul_committed") or event.get("bad_behaviour") or {}
    return details.get("card")


def _started(player_id: int, events: List[Dict[str, Any]]) -> bool:
    """Se o jogador está na escalação inicial (eventos "Starting XI")."""
    return any(
        entry["player"]["id"] == player_id
        for e in events if e["type"]["name"] == "Starting XI"
        for entry in e.get("tactics", {}).get("lineup", [])
    )


def _minutes_played(player_id: int, events: List[Dict[str, Any]]) -> int:
    """Minutos em campo, contando os acréscimos de cada período.

    Usa os eventos (escalação inicial, substituições e expulsões), e não as
    posições da escalação, que às vezes vêm com períodos trocados quando o
    jogador sai rapidamente para atendimento.

    O minuto da StatsBomb recomeça em 45 no segundo tempo mesmo que o
    primeiro tenha ido até 49:09; por isso cada momento é convertido em
    tempo decorrido de jogo, usando o fim real de cada período (o último
    evento dele).
    """
    period_end: Dict[int, int] = {}
    for event in events:
        period = event["period"]
        if period in PERIOD_START_SECONDS:
            moment = event["minute"] * 60 + event["second"]
            period_end[period] = max(period_end.get(period, 0), moment)
    if not period_end:
        return 0

    offsets, match_end = {}, 0
    for period in sorted(period_end):
        offsets[period] = match_end
        match_end += period_end[period] - PERIOD_START_SECONDS[period]

    def elapsed(event: Dict[str, Any]) -> int:
        period = event["period"]
        return offsets[period] + event["minute"] * 60 + event["second"] - PERIOD_START_SECONDS[period]

    in_play = [e for e in events if e["period"] in offsets]
    came_on = [
        e for e in in_play
        if e["type"]["name"] == "Substitution" and e["substitution"]["replacement"]["id"] == player_id
    ]
    left = [
        e for e in in_play
        if e.get("player", {}).get("id") == player_id and (
            e["type"]["name"] == "Substitution"
            or (_card_details(e) or {}).get("name") in ("Red Card", "Second Yellow")
        )
    ]

    if _started(player_id, events):
        start = 0
    elif came_on:
        start = elapsed(came_on[0])
    else:
        return 0
    end = min((elapsed(e) for e in left), default=match_end)
    return round(max(0, end - start) / 60)


def player_profile(match_data: Dict[str, Any], query: Union[int, str]) -> Dict[str, Any]:
    """Perfil do jogador na partida: dados básicos e estatísticas.

    Os lances da disputa de pênaltis não entram nas estatísticas.
    """
    player = find_player(match_data, query)
    player_id = player["player_id"]
    events = match_data["events"]
    own = [
        e for e in events
        if e.get("player", {}).get("id") == player_id and e["period"] != SHOOTOUT_PERIOD
    ]

    def of_type(name: str) -> List[Dict[str, Any]]:
        return [e for e in own if e["type"]["name"] == name]

    passes = of_type("Pass")
    completed = [p for p in passes if "outcome" not in p["pass"]]
    shots = of_type("Shot")
    tackles = [d for d in of_type("Duel") if d["duel"].get("type", {}).get("name") == "Tackle"]
    dribbles = of_type("Dribble")

    positions_in_order: List[str] = []
    for spell in sorted(player["positions"], key=lambda s: (s["from_period"], _clock_to_seconds(s["from"]))):
        if spell["position"] not in positions_in_order:
            positions_in_order.append(spell["position"])

    return {
        "player_id": player_id,
        "name": _display_name(player),
        "full_name": player["player_name"],
        "team": player["team"],
        "jersey_number": player.get("jersey_number"),
        "positions": positions_in_order,
        "started": _started(player_id, events),
        "minutes_played": _minutes_played(player_id, events),
        "passes": {
            "total": len(passes),
            "completed": len(completed),
            "accuracy": round(100 * len(completed) / len(passes), 1) if passes else None,
        },
        "shots": {
            "total": len(shots),
            "on_target": sum(s["shot"]["outcome"]["name"] in SHOT_ON_TARGET for s in shots),
            "goals": sum(s["shot"]["outcome"]["name"] == "Goal" for s in shots),
        },
        "tackles": {
            "total": len(tackles),
            "won": sum(t["duel"].get("outcome", {}).get("name") in TACKLE_WON for t in tackles),
        },
        "assists": sum(bool(p["pass"].get("goal_assist")) for p in passes),
        "key_passes": sum(bool(p["pass"].get("goal_assist") or p["pass"].get("shot_assist")) for p in passes),
        "interceptions": len(of_type("Interception")),
        "dribbles": {
            "total": len(dribbles),
            "completed": sum(d["dribble"].get("outcome", {}).get("name") in DRIBBLE_COMPLETED for d in dribbles),
        },
        "fouls_committed": len(of_type("Foul Committed")),
        "fouls_won": len(of_type("Foul Won")),
        "cards": [
            {
                "clock": format_clock(e["period"], e["minute"]),
                "card": CARD_KINDS.get(_card_details(e)["name"], _card_details(e)["name"]),
            }
            for e in own if _card_details(e)
        ],
    }
