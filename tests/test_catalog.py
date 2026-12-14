from app.core import catalog
from app.core.catalog import list_competitions, list_matches, match_label


def competition(cid, sid, name, season, gender="male"):
    return {"competition_id": cid, "season_id": sid, "competition_name": name,
            "season_name": season, "country_name": "Europe", "competition_gender": gender}


def test_competitions_sorted_by_name_then_newest_season(monkeypatch):
    raw = [
        competition(55, 43, "UEFA Euro", "2020"),
        competition(43, 3, "FIFA World Cup", "2018"),
        competition(55, 282, "UEFA Euro", "2024"),
        competition(43, 106, "FIFA World Cup", "2022"),
    ]
    monkeypatch.setattr(catalog.sb, "competitions", lambda fmt: dict(enumerate(raw)))

    result = list_competitions()

    assert [(c["competition_name"], c["season_name"]) for c in result] == [
        ("FIFA World Cup", "2022"), ("FIFA World Cup", "2018"),
        ("UEFA Euro", "2024"), ("UEFA Euro", "2020"),
    ]
    assert result[0] == {"competition_id": 43, "season_id": 106, "competition_name": "FIFA World Cup",
                         "season_name": "2022", "country_name": "Europe", "gender": "male"}


def test_matches_sorted_by_date(monkeypatch):
    def match(mid, date, home, away, hs, as_, stage):
        return {"match_id": mid, "match_date": date, "home_score": hs, "away_score": as_,
                "home_team": {"home_team_name": home}, "away_team": {"away_team_name": away},
                "competition_stage": {"name": stage}}

    raw = {
        2: match(2, "2021-07-11", "Italy", "England", 1, 1, "Final"),
        1: match(1, "2021-06-11", "Turkey", "Italy", 0, 3, "Group Stage"),
    }
    calls = []

    def fake_matches(competition_id, season_id, fmt):
        calls.append((competition_id, season_id))
        return raw

    monkeypatch.setattr(catalog.sb, "matches", fake_matches)

    result = list_matches(55, 43)

    assert calls == [(55, 43)]
    assert [m["match_id"] for m in result] == [1, 2]
    assert result[1] == {"match_id": 2, "date": "2021-07-11", "home_team": "Italy",
                         "away_team": "England", "home_score": 1, "away_score": 1, "stage": "Final"}


def test_match_label():
    match = {"match_id": 2, "date": "2021-07-11", "home_team": "Italy", "away_team": "England",
             "home_score": 1, "away_score": 1, "stage": "Final"}

    assert match_label(match) == "2021-07-11 · Italy 1 x 1 England (Final)"
    assert match_label({**match, "date": None, "stage": None}) == "Italy 1 x 1 England"
