"""Consultas que respondem às perguntas do agente.

Testa só as regras próprias: contagem por período e time, empates,
exclusão dos pênaltis, filtros da busca e os erros que voltam ao agente.
"""

import pytest

from app.core.agent_tools import build_match_tools
from app.core.queries import QueryError, compare_players, event_table, find_events, rank_players

A = {"id": 1, "name": "Italy"}
B = {"id": 2, "name": "England"}
PLAYERS = {10: ("Lorenzo Insigne", A), 11: ("Jorge Luiz Frello Filho", A), 20: ("Harry Kane", B)}


def ev(kind, player_id, period, minute, **extra):
    name, team = PLAYERS[player_id]
    return {"type": {"name": kind}, "team": team, "player": {"id": player_id, "name": name},
            "period": period, "minute": minute, "second": 0, **extra}


def shot(player_id, period, minute, outcome="Saved"):
    return ev("Shot", player_id, period, minute, shot={"outcome": {"name": outcome}})


def pass_(player_id, period, minute, failed=False):
    return ev("Pass", player_id, period, minute, **{"pass": {"outcome": {"name": "Incomplete"}} if failed else {}})


MATCH = {
    "match_id": 1,
    "lineups": [
        {"team_id": 1, "team_name": "Italy", "lineup": [
            {"player_id": 10, "player_name": "Lorenzo Insigne", "player_nickname": None,
             "jersey_number": 10, "positions": []},
            {"player_id": 11, "player_name": "Jorge Luiz Frello Filho", "player_nickname": "Jorginho",
             "jersey_number": 8, "positions": []},
        ]},
        {"team_id": 2, "team_name": "England", "lineup": [
            {"player_id": 20, "player_name": "Harry Kane", "player_nickname": None,
             "jersey_number": 9, "positions": []},
        ]},
    ],
    "events": [
        shot(10, 1, 10), shot(10, 1, 20, "Goal"), shot(20, 1, 30),
        shot(20, 2, 60), shot(20, 2, 70), shot(20, 2, 80, "Off T"),
        pass_(11, 1, 5), pass_(11, 2, 50), pass_(11, 2, 55, failed=True), pass_(10, 2, 56),
        shot(10, 5, 121, "Goal"), shot(20, 5, 122, "Goal"),  # disputa de pênaltis
    ],
}


# --- rank_players -----------------------------------------------------------

def test_most_shots_in_first_half():
    result = rank_players(MATCH, "shots", period=1)

    assert result["leaders"] == ["Lorenzo Insigne"]
    assert [(r["player"], r["value"]) for r in result["ranking"]] == [("Lorenzo Insigne", 2), ("Harry Kane", 1)]
    assert result["period"] == "1º tempo"


def test_whole_match_excludes_shootout():
    result = rank_players(MATCH, "shots")

    assert [(r["player"], r["value"]) for r in result["ranking"]] == [("Harry Kane", 4), ("Lorenzo Insigne", 2)]


def test_most_passes_uses_nickname_and_counts_failed_passes():
    result = rank_players(MATCH, "passes")

    assert result["ranking"][0] == {"player_id": 11, "player": "Jorginho", "team": "Italy", "value": 3}
    assert rank_players(MATCH, "passes_completed")["ranking"][0]["value"] == 2


def test_team_filter_accepts_part_of_the_name():
    result = rank_players(MATCH, "shots", period=2, team="eng")

    assert result["team"] == "England"
    assert [(r["player"], r["value"]) for r in result["ranking"]] == [("Harry Kane", 3)]


def test_tie_lists_everyone_and_top_limits_ranking():
    match = {**MATCH, "events": [shot(10, 1, 1), shot(20, 1, 2)]}

    result = rank_players(match, "shots", top=1)

    assert result["leaders"] == ["Harry Kane", "Lorenzo Insigne"]
    assert len(result["ranking"]) == 1


def test_no_occurrences_gives_empty_ranking():
    result = rank_players(MATCH, "tackles")

    assert result["leaders"] == [] and result["ranking"] == []


@pytest.mark.parametrize("kwargs, message", [
    ({"stat": "chutes"}, "Estatística inválida"),
    ({"stat": "shots", "period": 5}, "Período inválido"),
    ({"stat": "shots", "period": 7}, "Período inválido"),
    ({"stat": "shots", "team": "Brasil"}, "Time 'Brasil' não encontrado"),
])
def test_invalid_parameters(kwargs, message):
    with pytest.raises(QueryError, match=message):
        rank_players(MATCH, **kwargs)


# --- event_table ------------------------------------------------------------

def test_event_table_skips_shootout_and_marks_goals_and_cards():
    extra = [
        {**shot(11, 1, 20, "Goal"), "location": [110.0, 38.5]},
        ev("Own Goal Against", 20, 1, 21),
        ev("Foul Committed", 20, 1, 22, foul_committed={"card": {"name": "Second Yellow"}}),
        ev("Bad Behaviour", 10, 1, 23, bad_behaviour={"card": {"name": "Red Card"}}),
    ]
    rows = event_table({**MATCH, "events": extra + MATCH["events"]})

    assert len(rows) == len(extra) + len(MATCH["events"]) - 2  # sem os 2 pênaltis da disputa
    marks = [(r["player"], r["goal"], r["card"]) for r in rows[:5]]
    assert marks == [("Jorginho", True, None), ("Harry Kane", True, None),
                     ("Harry Kane", False, "segundo amarelo"),
                     ("Lorenzo Insigne", False, "vermelho"), ("Lorenzo Insigne", False, None)]
    assert (rows[0]["x"], rows[0]["y"], rows[1]["x"]) == (110.0, 38.5, None)


# --- find_events ------------------------------------------------------------

def test_find_events_filters_and_limits():
    result = find_events(MATCH, event_type="shot", player="kane", minute_from=60, limit=2)

    assert result["total"] == 3
    assert [e["clock"] for e in result["events"]] == ["60'", "70'"]
    assert result["events"][0]["detail"] == "finalização defendida"
    assert result["events"][0]["period"] == "2º tempo"


def test_find_events_describes_passes():
    events = find_events(MATCH, event_type="Pass", team="Italy", period=2)["events"]

    assert [(e["player"], e["detail"]) for e in events] == [
        ("Jorginho", "sem destinatário (certo)"),
        ("Jorginho", "sem destinatário (errado: Incomplete)"),
        ("Lorenzo Insigne", "sem destinatário (certo)"),
    ]


def test_unknown_event_type_lists_available_types():
    with pytest.raises(QueryError, match="Tipos disponíveis: Pass, Shot"):
        find_events(MATCH, event_type="Tackle")


# --- compare_players --------------------------------------------------------

def test_compare_players_advantage():
    result = compare_players(MATCH, "Insigne", "Kane")

    assert [p["name"] for p in result["players"]] == ["Lorenzo Insigne", "Harry Kane"]
    assert result["advantage"]["shots"] == "Harry Kane"
    assert result["advantage"]["goals"] == "Lorenzo Insigne"
    assert result["advantage"]["tackles"] == "empate"
    assert result["advantage"]["pass_accuracy"] == "sem dado"  # Kane não deu passes


def test_compare_same_player_is_an_error():
    with pytest.raises(QueryError, match="mesmo jogador"):
        compare_players(MATCH, "Jorginho", "Jorge Luiz")


# --- ferramentas do agente --------------------------------------------------

def test_tools_return_errors_to_the_agent_instead_of_raising():
    tools = {t.name: t for t in build_match_tools(MATCH)}

    assert tools["rank_players_by_stat"].invoke({"stat": "chutes"})["erro"].startswith("Estatística inválida")
    assert "Pelé" in tools["player_stats"].invoke({"player": "Pelé"})["erro"]
    ambiguous = tools["compare_two_players"].invoke({"player_a": "o", "player_b": "Kane"})
    assert ambiguous["candidatos"]


def test_ranking_restricted_to_named_players_includes_zeros():
    result = rank_players(MATCH, "shots", period=2, players=["Insigne", "Kane"])

    assert [(r["player"], r["value"]) for r in result["ranking"]] == [("Harry Kane", 3), ("Lorenzo Insigne", 0)]
    assert result["leaders"] == ["Harry Kane"]
    assert rank_players(MATCH, "tackles", players=["Insigne", "Kane"])["leaders"] == []
