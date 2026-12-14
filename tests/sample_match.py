"""Partida sintética e pequena, usada nos testes da API e do Streamlit."""

HOME = {"id": 1, "name": "Time A"}
AWAY = {"id": 2, "name": "Time B"}


def spell(position):
    return {"position": position, "from": "00:00", "to": None, "from_period": 1,
            "to_period": None, "start_reason": "Starting XI"}


def event(kind, team, player_id, minute, **extra):
    return {"id": f"e{minute}-{kind}", "index": minute, "type": {"name": kind}, "team": team,
            "player": {"id": player_id, "name": "x"}, "period": 1, "minute": minute,
            "second": 0, **extra}


MATCH = {
    "match_id": 7,
    "lineups": [
        {"team_id": 1, "team_name": "Time A", "lineup": [
            {"player_id": 10, "player_name": "João Pereira", "player_nickname": "João",
             "jersey_number": 9, "positions": [spell("Center Forward")]},
            {"player_id": 11, "player_name": "Ana Costa", "player_nickname": None,
             "jersey_number": 8, "positions": [spell("Center Midfield")]},
        ]},
        {"team_id": 2, "team_name": "Time B", "lineup": [
            {"player_id": 20, "player_name": "Ana Lima", "player_nickname": None,
             "jersey_number": 5, "positions": [spell("Center Back")]},
        ]},
    ],
    "events": [
        {**event("Starting XI", HOME, None, 0),
         "tactics": {"lineup": [{"player": {"id": 10}}, {"player": {"id": 11}}]}},
        {**event("Starting XI", AWAY, None, 0), "tactics": {"lineup": [{"player": {"id": 20}}]}},
        event("Pass", HOME, 11, 10, **{"pass": {"goal_assist": True}}),
        {**event("Shot", HOME, 10, 11, shot={
            "outcome": {"name": "Goal"}, "type": {"name": "Open Play"},
            "body_part": {"name": "Head"}, "key_pass_id": "e10-Pass"})},
        event("Foul Committed", AWAY, 20, 30, foul_committed={"card": {"name": "Yellow Card"}}),
        event("Half End", HOME, None, 45),
    ],
}
