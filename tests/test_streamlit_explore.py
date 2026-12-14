"""Regras dos gráficos de exploração: espelhamento no campo e divisão da comparação."""

import pandas as pd

from app.streamlit_app.explore import comparison_shares, pitch_coordinates


def test_pitch_mirrors_away_team_and_drops_events_without_position():
    frame = pd.DataFrame([
        {"team": "Italy", "x": 100.0, "y": 20.0},
        {"team": "England", "x": 100.0, "y": 20.0},
        {"team": "England", "x": None, "y": None},
    ])

    placed = pitch_coordinates(frame, home_team="Italy")

    assert placed[["team", "x", "y"]].values.tolist() == [["Italy", 100.0, 20.0],
                                                          ["England", 20.0, 60.0]]


def test_comparison_shares():
    assert comparison_shares(3, 1) == (0.75, 0.25)
    assert comparison_shares(0, 0) == (0.0, 0.0)
    assert comparison_shares(90.0, None) == (0.0, 0.0)
