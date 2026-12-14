from app.streamlit_app import formatting as fmt

KEY_EVENTS = {
    "match_id": 1,
    "teams": [{"id": 1, "name": "Italy", "goals": 1}, {"id": 2, "name": "England", "goals": 1}],
    "goals": [
        {"period": 1, "minute": 1, "clock": "1'", "team": "England", "player": "Shaw",
         "assist": "Trippier", "kind": "jogada", "body_part": "Left Foot"},
        {"period": 2, "minute": 66, "clock": "66'", "team": "Italy", "player": "Bonucci",
         "assist": None, "kind": "escanteio", "body_part": "Right Foot"},
    ],
    "cards": [
        {"period": 2, "minute": 95, "clock": "90+5'", "team": "Italy", "player": "Chiellini",
         "card": "amarelo"},
        {"period": 4, "minute": 112, "clock": "112'", "team": "Italy", "player": "Jorginho",
         "card": "segundo amarelo"},
    ],
    "substitutions": [
        {"period": 3, "minute": 99, "clock": "99'", "team": "England", "player_out": "Rice",
         "player_in": "Henderson", "reason": "tática"},
    ],
    "extra_time": True,
    "penalty_shootout": {
        "score": {"Italy": 3, "England": 2},
        "kicks": [{"team": "Italy", "player": "Berardi", "scored": True},
                  {"team": "England", "player": "Kane", "scored": False}],
    },
}

PROFILE = {
    "player_id": 19, "name": "Bonucci", "full_name": "Leonardo Bonucci", "team": "Italy",
    "jersey_number": 19, "positions": ["Left Center Back"], "started": True, "minutes_played": 136,
    "passes": {"total": 80, "completed": 72, "accuracy": 90.0},
    "shots": {"total": 2, "on_target": 1, "goals": 1}, "tackles": {"total": 3, "won": 2},
    "assists": 0, "key_passes": 1, "interceptions": 4, "dribbles": {"total": 1, "completed": 1},
    "fouls_committed": 2, "fouls_won": 1, "cards": [{"clock": "54'", "card": "amarelo"}],
}


def test_score_line_and_notes():
    assert fmt.score_line(KEY_EVENTS) == "Italy 1 x 1 England"
    assert fmt.match_notes(KEY_EVENTS) == ["Jogo com prorrogação", "Pênaltis: Italy 3 x 2 England"]


def test_notes_empty_for_regular_match():
    assert fmt.match_notes({**KEY_EVENTS, "extra_time": False, "penalty_shootout": None}) == []


def test_goals_table_translates_and_fills_blanks():
    table = fmt.goals_table(KEY_EVENTS)

    assert list(table.columns) == fmt.GOAL_COLUMNS
    assert table.iloc[0].tolist() == ["1'", "1º tempo", "England", "Shaw", "Trippier", "jogada", "pé esquerdo"]
    assert table.iloc[1]["Assistência"] == "—"


def test_cards_and_substitutions_tables_show_period():
    cards = fmt.cards_table(KEY_EVENTS)
    subs = fmt.substitutions_table(KEY_EVENTS)

    assert cards["Período"].tolist() == ["2º tempo", "2º tempo da prorrogação"]
    assert subs.iloc[0].tolist() == ["99'", "1º tempo da prorrogação", "England", "Rice", "Henderson", "tática"]


def test_empty_tables_keep_columns():
    empty = {**KEY_EVENTS, "goals": [], "cards": [], "substitutions": []}

    assert fmt.goals_table(empty).empty and list(fmt.goals_table(empty).columns) == fmt.GOAL_COLUMNS
    assert fmt.cards_table(empty).empty
    assert fmt.substitutions_table(empty).empty


def test_shootout_table():
    table = fmt.shootout_table(KEY_EVENTS)

    assert table.values.tolist() == [[1, "Italy", "Berardi", "convertido"], [2, "England", "Kane", "perdido"]]
    assert fmt.shootout_table({**KEY_EVENTS, "penalty_shootout": None}) is None


def test_team_stats_table_and_chart():
    stats = [
        {"team": "Italy", "shots": 19, "shots_on_target": 6, "passes": 820, "passes_completed": 730,
         "pass_accuracy": 89.0, "possession": 65.0, "corners": 7, "fouls": 21, "offsides": 1},
        {"team": "England", "shots": 6, "shots_on_target": 2, "passes": 440, "passes_completed": 350,
         "pass_accuracy": None, "possession": 35.0, "corners": 3, "fouls": 15, "offsides": 3},
    ]

    table = fmt.team_stats_table(stats)
    assert list(table.columns) == ["Italy", "England"]
    assert table.loc["Finalizações", "Italy"] == "19"
    assert table.loc["Posse estimada (%)", "Italy"] == "65.0"
    assert table.loc["Acerto de passe (%)", "England"] == "—"

    chart = fmt.team_stats_chart(stats)
    assert [trace.name for trace in chart.data] == ["Italy", "England"]
    assert list(chart.data[0].y) == [19, 6, 7, 21, 1]


def test_timeline_groups_events_by_kind():
    chart = fmt.timeline_chart(KEY_EVENTS)
    traces = {trace.name: trace for trace in chart.data}

    assert set(traces) == {"Gol", "Cartão amarelo", "Cartão vermelho", "Substituição"}
    assert list(traces["Gol"].x) == [1, 66]
    assert list(traces["Gol"].y) == ["England", "Italy"]
    assert "Shaw (assist.: Trippier)" in traces["Gol"].text[0]
    assert list(traces["Cartão vermelho"].x) == [112]  # segundo amarelo vira vermelho
    assert chart.layout.xaxis.range == (0, 125)


def test_timeline_without_extra_time_ends_at_95():
    chart = fmt.timeline_chart({**KEY_EVENTS, "extra_time": False, "cards": [], "substitutions": []})

    assert chart.layout.xaxis.range == (0, 95)
    assert [trace.name for trace in chart.data] == ["Gol"]


def test_player_labels_and_summary():
    assert fmt.player_option_label({"name": "Bonucci", "jersey_number": 19, "played": True}) == "Bonucci (#19)"
    assert fmt.player_option_label({"name": "Meret", "jersey_number": 1, "played": False}) == \
        "Meret (#1) — não entrou"
    assert fmt.player_summary_line(PROFILE) == "Italy · Left Center Back · titular · 136 min"


def test_player_metrics():
    metrics = {m["label"]: m for m in fmt.player_metrics(PROFILE)}

    assert metrics["Passes (certos/total)"]["value"] == "72/80"
    assert metrics["Passes (certos/total)"]["help"] == "90.0% de acerto"
    assert metrics["Finalizações (no alvo)"]["value"] == "2 (1)"
    assert metrics["Desarmes (ganhos)"]["value"] == "3 (2)"
    assert metrics["Faltas cometidas / sofridas"]["value"] == "2 / 1"
