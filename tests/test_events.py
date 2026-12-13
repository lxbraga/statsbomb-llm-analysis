import pytest

from app.core.events import extract_key_events, format_clock

HOME = {"id": 1, "name": "Time A"}
AWAY = {"id": 2, "name": "Time B"}

LINEUPS = [
    {"team_id": 2, "team_name": "Time B", "lineup": [
        {"player_id": 20, "player_name": "Bruno Silva", "player_nickname": None},
        {"player_id": 21, "player_name": "Carlos Souza", "player_nickname": None},
        {"player_id": 22, "player_name": "Diego Lima", "player_nickname": None},
    ]},
    {"team_id": 1, "team_name": "Time A", "lineup": [
        {"player_id": 10, "player_name": "João Pereira", "player_nickname": "João"},
        {"player_id": 11, "player_name": "Ana Costa", "player_nickname": None},
        {"player_id": 12, "player_name": "Lucas Alves", "player_nickname": None},
    ]},
]


class Builder:
    """Monta eventos no formato da StatsBomb com o mínimo de campos."""

    def __init__(self):
        self.events = []

    def add(self, kind, team, period=1, minute=0, player=None, **extra):
        event = {
            "id": f"e{len(self.events)}",
            "index": len(self.events) + 1,
            "period": period,
            "minute": minute,
            "type": {"name": kind},
            "team": team,
            **extra,
        }
        if player is not None:
            event["player"] = {"id": player[0], "name": player[1]}
        self.events.append(event)
        return event["id"]

    def match(self):
        return {"match_id": 42, "events": self.events, "lineups": LINEUPS}


def shot(outcome="Goal", shot_type="Open Play", key_pass_id=None):
    data = {"outcome": {"name": outcome}, "type": {"name": shot_type},
            "body_part": {"name": "Right Foot"}}
    if key_pass_id:
        data["key_pass_id"] = key_pass_id
    return data


@pytest.fixture
def builder():
    b = Builder()
    b.add("Starting XI", HOME)
    b.add("Starting XI", AWAY)
    return b


def test_teams_follow_starting_xi_order(builder):
    result = extract_key_events(builder.match())

    assert [t["name"] for t in result["teams"]] == ["Time A", "Time B"]
    assert [t["goals"] for t in result["teams"]] == [0, 0]
    assert result["penalty_shootout"] is None


def test_goal_with_assist_uses_nickname(builder):
    pass_id = builder.add("Pass", HOME, minute=10, player=(11, "Ana Costa"),
                          **{"pass": {"goal_assist": True}})
    builder.add("Shot", HOME, minute=10, player=(10, "João Pereira"),
                shot=shot(key_pass_id=pass_id))

    goal = extract_key_events(builder.match())["goals"][0]

    assert goal == {"period": 1, "minute": 10, "clock": "10'", "team": "Time A",
                    "player": "João", "assist": "Ana Costa", "kind": "jogada",
                    "body_part": "Right Foot"}


def test_key_pass_without_goal_assist_is_not_an_assist(builder):
    pass_id = builder.add("Pass", HOME, minute=10, player=(11, "Ana Costa"),
                          **{"pass": {"shot_assist": True}})
    builder.add("Shot", HOME, minute=10, player=(10, "João Pereira"),
                shot=shot(key_pass_id=pass_id))

    assert extract_key_events(builder.match())["goals"][0]["assist"] is None


def test_missed_shots_are_ignored(builder):
    builder.add("Shot", HOME, minute=5, player=(10, "João Pereira"), shot=shot(outcome="Saved"))

    result = extract_key_events(builder.match())

    assert result["goals"] == []
    assert result["teams"][0]["goals"] == 0


def test_own_goal_counts_for_the_other_team(builder):
    builder.add("Own Goal Against", AWAY, period=2, minute=52, player=(20, "Bruno Silva"))
    builder.add("Own Goal For", HOME, period=2, minute=52)

    result = extract_key_events(builder.match())

    assert [t["goals"] for t in result["teams"]] == [1, 0]
    goal = result["goals"][0]
    assert (goal["team"], goal["player"], goal["kind"]) == ("Time A", "Bruno Silva", "gol contra")


def test_penalty_goal_kind(builder):
    builder.add("Shot", AWAY, minute=30, player=(21, "Carlos Souza"),
                shot=shot(shot_type="Penalty"))

    goal = extract_key_events(builder.match())["goals"][0]

    assert goal["kind"] == "pênalti"


def test_cards_from_fouls_and_bad_behaviour(builder):
    builder.add("Foul Committed", AWAY, minute=20, player=(22, "Diego Lima"),
                foul_committed={"card": {"name": "Yellow Card"}})
    builder.add("Foul Committed", AWAY, minute=25, player=(21, "Carlos Souza"),
                foul_committed={})
    builder.add("Bad Behaviour", HOME, period=2, minute=95, player=(12, "Lucas Alves"),
                bad_behaviour={"card": {"name": "Red Card"}})

    cards = extract_key_events(builder.match())["cards"]

    assert [(c["player"], c["card"], c["clock"]) for c in cards] == [
        ("Diego Lima", "amarelo", "20'"),
        ("Lucas Alves", "vermelho", "90+5'"),
    ]


def test_substitution(builder):
    builder.add("Substitution", HOME, period=2, minute=60, player=(10, "João Pereira"),
                substitution={"replacement": {"id": 99, "name": "Reserva Qualquer"},
                              "outcome": {"name": "Injury"}})

    sub = extract_key_events(builder.match())["substitutions"][0]

    assert (sub["player_out"], sub["player_in"], sub["reason"]) == ("João", "Reserva Qualquer", "lesão")


def test_timeline_is_sorted_by_clock(builder):
    builder.add("Foul Committed", HOME, period=2, minute=95, player=(12, "Lucas Alves"),
                foul_committed={"card": {"name": "Yellow Card"}})
    builder.add("Foul Committed", AWAY, period=2, minute=90, player=(22, "Diego Lima"),
                foul_committed={"card": {"name": "Yellow Card"}})

    cards = extract_key_events(builder.match())["cards"]

    assert [c["minute"] for c in cards] == [90, 95]


def test_penalty_shootout_does_not_change_score(builder):
    builder.add("Shot", HOME, minute=50, player=(10, "João Pereira"), shot=shot())
    builder.add("Shot", AWAY, minute=70, player=(20, "Bruno Silva"), shot=shot())
    builder.add("Shot", HOME, period=5, minute=120, player=(11, "Ana Costa"),
                shot=shot(shot_type="Penalty"))
    builder.add("Shot", AWAY, period=5, minute=121, player=(21, "Carlos Souza"),
                shot=shot(outcome="Saved", shot_type="Penalty"))

    result = extract_key_events(builder.match())

    assert [t["goals"] for t in result["teams"]] == [1, 1]
    assert len(result["goals"]) == 2
    assert result["extra_time"] is False
    assert result["penalty_shootout"] == {
        "score": {"Time A": 1, "Time B": 0},
        "kicks": [
            {"team": "Time A", "player": "Ana Costa", "scored": True},
            {"team": "Time B", "player": "Carlos Souza", "scored": False},
        ],
    }


def test_extra_time_detected_from_periods(builder):
    builder.add("Half Start", HOME, period=3, minute=90)

    assert extract_key_events(builder.match())["extra_time"] is True


@pytest.mark.parametrize("period, minute, expected", [
    (1, 23, "23'"), (1, 45, "45'"), (1, 47, "45+2'"),
    (2, 90, "90'"), (2, 95, "90+5'"), (3, 100, "100'"), (4, 122, "120+2'"),
    (5, 125, "125'"),
])
def test_format_clock(period, minute, expected):
    assert format_clock(period, minute) == expected
