import pytest

from app.core.players import (
    AmbiguousPlayerError,
    PlayerNotFoundError,
    find_player,
    list_players,
    player_profile,
)

TEAM_A = {"id": 1, "name": "Time A"}


def spell(position, start, end, from_period, to_period, start_reason="Starting XI"):
    return {"position": position, "from": start, "to": end, "from_period": from_period,
            "to_period": to_period, "start_reason": start_reason}


LINEUPS = [
    {"team_id": 1, "team_name": "Time A", "lineup": [
        # Titular o jogo todo.
        {"player_id": 10, "player_name": "João Pereira", "player_nickname": "Joãozinho",
         "jersey_number": 10, "cards": [],
         "positions": [spell("Center Forward", "00:00", None, 1, None)]},
        # Titular, substituído aos 60', mudou de posição no caminho.
        {"player_id": 11, "player_name": "Lucas Ávila", "player_nickname": None,
         "jersey_number": 7, "cards": [],
         "positions": [spell("Left Wing", "00:00", "50:00", 1, 2),
                       spell("Right Wing", "50:00", "60:00", 2, 2)]},
        # Entrou aos 60'.
        {"player_id": 12, "player_name": "Lucas Bento", "player_nickname": None,
         "jersey_number": 19, "cards": [],
         "positions": [spell("Right Wing", "60:00", None, 2, None,
                             start_reason="Substitution - On (Tactical)")]},
        # Não entrou.
        {"player_id": 13, "player_name": "Reserva Silva", "player_nickname": None,
         "jersey_number": 23, "cards": [], "positions": []},
    ]},
]


def event(kind, period, minute, second=0, player_id=10, **extra):
    return {"type": {"name": kind}, "period": period, "minute": minute, "second": second,
            "team": TEAM_A, "player": {"id": player_id, "name": "x"}, **extra}


def match(*extra_events):
    # Titulares: 10 e 11. O 12 entra no lugar do 11 aos 60'.
    # Primeiro tempo vai até 47:00 e o segundo até 93:00 (acréscimos).
    events = [
        event("Starting XI", 1, 0, player_id=None,
              tactics={"lineup": [{"player": {"id": 10}}, {"player": {"id": 11}}]}),
        event("Half Start", 1, 0), event("Half End", 1, 47),
        event("Half Start", 2, 45),
        event("Substitution", 2, 60, player_id=11,
              substitution={"replacement": {"id": 12, "name": "Lucas Bento"}}),
        event("Foul Committed", 2, 92, 10, player_id=11,
              foul_committed={"card": {"name": "Yellow Card"}}),
        event("Half End", 2, 93),
        *extra_events,
    ]
    return {"match_id": 1, "events": events, "lineups": LINEUPS}


# --- busca de jogador -------------------------------------------------------

def test_find_player_by_id():
    assert find_player(match(), 12)["player_name"] == "Lucas Bento"


def test_find_player_by_nickname_or_full_name():
    assert find_player(match(), "joãozinho")["player_id"] == 10
    assert find_player(match(), "João Pereira")["player_id"] == 10


def test_find_player_by_partial_name_ignoring_accents():
    assert find_player(match(), "avila")["player_id"] == 11


def test_find_player_ambiguous_lists_candidates():
    with pytest.raises(AmbiguousPlayerError) as error:
        find_player(match(), "Lucas")

    assert error.value.candidates == ["Lucas Ávila", "Lucas Bento"]


@pytest.mark.parametrize("query", ["Pelé", "", 999])
def test_find_player_not_found(query):
    with pytest.raises(PlayerNotFoundError):
        find_player(match(), query)


def test_list_players_marks_who_played():
    players = {p["name"]: p for p in list_players(match())}

    assert players["Joãozinho"]["played"] is True
    assert players["Reserva Silva"]["played"] is False
    assert players["Lucas Bento"]["jersey_number"] == 19


# --- minutos jogados --------------------------------------------------------

@pytest.mark.parametrize("player_id, minutes", [
    (10, 95),  # 47 do primeiro tempo + 48 do segundo
    (11, 62),  # 47 + 15 (saiu aos 60')
    (12, 33),  # 93 - 60
    (13, 0),   # não entrou
])
def test_minutes_played_counts_stoppage_time(player_id, minutes):
    assert player_profile(match(), player_id)["minutes_played"] == minutes


# --- estatísticas -----------------------------------------------------------

def test_red_card_ends_minutes_played():
    sent_off = event("Bad Behaviour", 2, 80, player_id=10, bad_behaviour={"card": {"name": "Red Card"}})

    profile = player_profile(match(sent_off), 10)

    assert profile["minutes_played"] == 82  # 47 + 35
    assert profile["cards"] == [{"clock": "80'", "card": "vermelho"}]


def test_profile_basic_info():
    profile = player_profile(match(), 11)

    assert profile["name"] == "Lucas Ávila"
    assert profile["team"] == "Time A"
    assert profile["positions"] == ["Left Wing", "Right Wing"]
    assert profile["started"] is True
    assert profile["cards"] == [{"clock": "90+2'", "card": "amarelo"}]
    assert player_profile(match(), 12)["started"] is False


def test_profile_counts_passes_shots_tackles_and_more():
    profile = player_profile(match(
        event("Pass", 1, 5, **{"pass": {}}),
        event("Pass", 1, 6, **{"pass": {"shot_assist": True}}),
        event("Pass", 1, 7, **{"pass": {"goal_assist": True}}),
        event("Pass", 1, 8, **{"pass": {"outcome": {"name": "Incomplete"}}}),
        event("Shot", 1, 9, shot={"outcome": {"name": "Goal"}}),
        event("Shot", 1, 10, shot={"outcome": {"name": "Saved"}}),
        event("Shot", 1, 11, shot={"outcome": {"name": "Off T"}}),
        event("Duel", 1, 12, duel={"type": {"name": "Tackle"}, "outcome": {"name": "Won"}}),
        event("Duel", 1, 13, duel={"type": {"name": "Tackle"}, "outcome": {"name": "Lost In Play"}}),
        event("Duel", 1, 14, duel={"type": {"name": "Aerial Lost"}}),
        event("Interception", 1, 15, interception={}),
        event("Dribble", 1, 16, dribble={"outcome": {"name": "Complete"}}),
        event("Dribble", 1, 17, dribble={"outcome": {"name": "Incomplete"}}),
        event("Foul Committed", 1, 18, foul_committed={}),
        event("Foul Won", 1, 19, foul_won={}),
        event("Pass", 1, 20, player_id=11, **{"pass": {}}),  # outro jogador
    ), 10)

    assert profile["passes"] == {"total": 4, "completed": 3, "accuracy": 75.0}
    assert profile["shots"] == {"total": 3, "on_target": 2, "goals": 1}
    assert profile["tackles"] == {"total": 2, "won": 1}
    assert profile["assists"] == 1
    assert profile["key_passes"] == 2
    assert profile["interceptions"] == 1
    assert profile["dribbles"] == {"total": 2, "completed": 1}
    assert profile["fouls_committed"] == 1
    assert profile["fouls_won"] == 1


def test_profile_without_passes_has_no_accuracy():
    assert player_profile(match(), 13)["passes"] == {"total": 0, "completed": 0, "accuracy": None}


def test_penalty_shootout_is_not_counted():
    profile = player_profile(match(
        event("Shot", 5, 120, shot={"outcome": {"name": "Goal"}}),
    ), 10)

    assert profile["shots"]["total"] == 0
    assert profile["minutes_played"] == 95
