import pytest
from langchain_core.language_models import FakeListChatModel

from app.core.narration import (
    NarrationStyle,
    build_narration_prompt,
    format_team_stats,
    narrate_match,
)
from app.core.stats import team_stats

HOME = {"id": 1, "name": "Time A"}
AWAY = {"id": 2, "name": "Time B"}

LINEUPS = [
    {"team_id": 1, "team_name": "Time A", "lineup": [
        {"player_id": 10, "player_name": "João", "player_nickname": None}]},
    {"team_id": 2, "team_name": "Time B", "lineup": [
        {"player_id": 20, "player_name": "Bruno", "player_nickname": None}]},
]


def event(kind, team, period=1, **extra):
    player = {"id": 10, "name": "João"} if team is HOME else {"id": 20, "name": "Bruno"}
    return {"id": f"{kind}-{id(extra)}", "type": {"name": kind}, "team": team, "player": player,
            "period": period, "minute": 10, "second": 0, **extra}


def match():
    events = [
        event("Starting XI", HOME), event("Starting XI", AWAY),
        event("Pass", HOME, **{"pass": {}}),
        event("Pass", HOME, **{"pass": {}}),
        event("Pass", HOME, **{"pass": {"type": {"name": "Corner"}}}),
        event("Pass", AWAY, **{"pass": {"outcome": {"name": "Incomplete"}}}),
        event("Shot", HOME, shot={"outcome": {"name": "Goal"}, "type": {"name": "Open Play"}}),
        event("Shot", HOME, shot={"outcome": {"name": "Off T"}, "type": {"name": "Open Play"}}),
        event("Foul Committed", AWAY, foul_committed={}),
        event("Offside", AWAY),
        # Disputa de pênaltis não entra nas estatísticas.
        event("Shot", AWAY, period=5, shot={"outcome": {"name": "Goal"}, "type": {"name": "Penalty"}}),
    ]
    return {"match_id": 1, "events": events, "lineups": LINEUPS}


def test_team_stats():
    home, away = team_stats(match())

    assert home == {"team": "Time A", "shots": 2, "shots_on_target": 1, "passes": 3,
                    "passes_completed": 3, "corners": 1, "fouls": 0, "offsides": 0,
                    "pass_accuracy": 100.0, "possession": 75.0}
    assert away == {"team": "Time B", "shots": 0, "shots_on_target": 0, "passes": 1,
                    "passes_completed": 0, "corners": 0, "fouls": 1, "offsides": 1,
                    "pass_accuracy": 0.0, "possession": 25.0}


def test_format_team_stats():
    text = format_team_stats(team_stats(match()))

    assert text.splitlines()[0] == (
        "- Time A: 2 finalizações (1 no alvo), 3 passes tentados, dos quais 3 certos "
        "(100.0% de acerto), posse estimada 75.0%, 1 escanteios, 0 faltas cometidas, "
        "0 impedimentos"
    )


@pytest.mark.parametrize("style, marker", [
    (NarrationStyle.FORMAL, "Estilo FORMAL"),
    (NarrationStyle.HUMORISTICO, "Estilo HUMORÍSTICO"),
    (NarrationStyle.TECNICO, "Estilo TÉCNICO"),
])
def test_prompt_contains_style_instructions(style, marker):
    messages = build_narration_prompt(style).format_messages(facts="F", stats="S")

    assert marker in messages[0].content
    other_markers = {"Estilo FORMAL", "Estilo HUMORÍSTICO", "Estilo TÉCNICO"} - {marker}
    assert not any(m in messages[0].content for m in other_markers)
    assert "F" in messages[1].content and "S" in messages[1].content


def test_narrate_match_accepts_style_as_text():
    llm = FakeListChatModel(responses=[" Narração pronta. "])

    assert narrate_match(match(), "humoristico", llm=llm) == "Narração pronta."


def test_narrate_match_rejects_unknown_style():
    with pytest.raises(ValueError):
        narrate_match(match(), "poetico", llm=FakeListChatModel(responses=["x"]))
