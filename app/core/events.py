"""Extração dos eventos principais de uma partida (sem LLM).

Recebe o dicionário de get_match_data e devolve só o que importa para
contar a história do jogo: placar, gols (com assistência), cartões,
substituições e, se houver, a disputa de pênaltis.
"""

from typing import Any, Dict, List, Optional

# Disputa de pênaltis na StatsBomb é o período 5; não conta no placar.
SHOOTOUT_PERIOD = 5

# Minuto em que cada período termina no tempo regulamentar, para mostrar
# acréscimos como "45+2'" ou "90+5'".
PERIOD_END_MINUTE = {1: 45, 2: 90, 3: 105, 4: 120}

PERIOD_NAMES = {
    1: "1º tempo",
    2: "2º tempo",
    3: "1º tempo da prorrogação",
    4: "2º tempo da prorrogação",
    5: "disputa de pênaltis",
}

GOAL_KINDS = {
    "Open Play": "jogada",
    "Penalty": "pênalti",
    "Free Kick": "falta",
    "Corner": "escanteio",
    "Kick Off": "saída de bola",
}

CARD_KINDS = {
    "Yellow Card": "amarelo",
    "Second Yellow": "segundo amarelo",
    "Red Card": "vermelho",
}

SUBSTITUTION_REASONS = {
    "Tactical": "tática",
    "Injury": "lesão",
}


def format_clock(period: int, minute: int) -> str:
    """Minuto como aparece numa transmissão: "23'", "45+2'", "90+5'"."""
    end = PERIOD_END_MINUTE.get(period)
    if end is not None and minute >= end:
        extra = minute - end
        return f"{end}+{extra}'" if extra else f"{end}'"
    return f"{minute}'"


def _player_names(lineups: List[Dict[str, Any]]) -> Dict[int, str]:
    """Nome mais conhecido de cada jogador (apelido, quando existe)."""
    names = {}
    for team in lineups:
        for player in team["lineup"]:
            names[player["player_id"]] = player.get("player_nickname") or player["player_name"]
    return names


def teams_in_order(events: List[Dict[str, Any]], lineups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Os dois times, na ordem em que aparecem os eventos de escalação."""
    order = []
    for event in events:
        if event["type"]["name"] == "Starting XI" and event["team"]["id"] not in order:
            order.append(event["team"]["id"])
    for team in lineups:
        if team["team_id"] not in order:
            order.append(team["team_id"])
    names = {team["team_id"]: team["team_name"] for team in lineups}
    return [{"id": team_id, "name": names[team_id]} for team_id in order]


def extract_key_events(match_data: Dict[str, Any]) -> Dict[str, Any]:
    """Resume os eventos principais da partida em um dicionário serializável.

    Formato de saída:
      {
        "match_id": int,
        "teams": [{"id", "name", "goals"}, {"id", "name", "goals"}],
        "goals": [{"period", "minute", "clock", "team", "player",
                   "assist", "kind", "body_part"}],
        "cards": [{"period", "minute", "clock", "team", "player", "card"}],
        "substitutions": [{"period", "minute", "clock", "team",
                           "player_out", "player_in", "reason"}],
        "extra_time": bool (se houve prorrogação),
        "penalty_shootout": None ou {"score": {time: gols},
                                    "kicks": [{"team", "player", "scored"}]},
      }
    """
    events = match_data["events"]
    lineups = match_data["lineups"]
    names = _player_names(lineups)
    teams = teams_in_order(events, lineups)
    by_id = {event["id"]: event for event in events}

    def player_name(event: Dict[str, Any]) -> Optional[str]:
        player = event.get("player")
        if not player:
            return None
        return names.get(player["id"], player["name"])

    def moment(event: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "period": event["period"],
            "minute": event["minute"],
            "clock": format_clock(event["period"], event["minute"]),
            "team": event["team"]["name"],
        }

    def other_team(team_id: int) -> Dict[str, Any]:
        return next(team for team in teams if team["id"] != team_id)

    goals: List[Dict[str, Any]] = []
    cards: List[Dict[str, Any]] = []
    substitutions: List[Dict[str, Any]] = []
    kicks: List[Dict[str, Any]] = []
    score = {team["id"]: 0 for team in teams}

    for event in events:
        kind = event["type"]["name"]

        if kind == "Shot" and event["period"] == SHOOTOUT_PERIOD:
            kicks.append({
                "team": event["team"]["name"],
                "player": player_name(event),
                "scored": event["shot"]["outcome"]["name"] == "Goal",
            })

        elif kind == "Shot" and event["shot"]["outcome"]["name"] == "Goal":
            shot = event["shot"]
            key_pass = by_id.get(shot.get("key_pass_id"))
            assist = None
            if key_pass and key_pass.get("pass", {}).get("goal_assist"):
                assist = player_name(key_pass)
            goals.append({
                **moment(event),
                "player": player_name(event),
                "assist": assist,
                "kind": GOAL_KINDS.get(shot["type"]["name"], shot["type"]["name"]),
                "body_part": shot.get("body_part", {}).get("name"),
            })
            score[event["team"]["id"]] += 1

        elif kind == "Own Goal Against":
            # O evento é do time que sofreu o gol; quem marca é o adversário.
            beneficiary = other_team(event["team"]["id"])
            goals.append({
                **moment(event),
                "team": beneficiary["name"],
                "player": player_name(event),
                "assist": None,
                "kind": "gol contra",
                "body_part": None,
            })
            score[beneficiary["id"]] += 1

        elif kind in ("Foul Committed", "Bad Behaviour"):
            details = event.get("foul_committed") or event.get("bad_behaviour") or {}
            card = details.get("card")
            if card:
                cards.append({
                    **moment(event),
                    "player": player_name(event),
                    "card": CARD_KINDS.get(card["name"], card["name"]),
                })

        elif kind == "Substitution":
            substitution = event["substitution"]
            replacement = substitution["replacement"]
            reason = substitution.get("outcome", {}).get("name")
            substitutions.append({
                **moment(event),
                "player_out": player_name(event),
                "player_in": names.get(replacement["id"], replacement["name"]),
                "reason": SUBSTITUTION_REASONS.get(reason, reason),
            })

    penalty_shootout = None
    if kicks:
        shootout_score = {team["name"]: 0 for team in teams}
        for kick in kicks:
            shootout_score[kick["team"]] += kick["scored"]
        penalty_shootout = {"score": shootout_score, "kicks": kicks}

    # A ordem do "index" da StatsBomb às vezes coloca um evento de um minuto
    # depois de outro de minuto maior; ordenar pelo relógio deixa a linha do
    # tempo legível (a ordenação é estável, então empates mantêm o index).
    def by_clock(item: Dict[str, Any]):
        return (item["period"], item["minute"])

    return {
        "match_id": match_data["match_id"],
        "teams": [{**team, "goals": score[team["id"]]} for team in teams],
        "goals": sorted(goals, key=by_clock),
        "cards": sorted(cards, key=by_clock),
        "substitutions": sorted(substitutions, key=by_clock),
        "extra_time": any(event["period"] in (3, 4) for event in events),
        "penalty_shootout": penalty_shootout,
    }
