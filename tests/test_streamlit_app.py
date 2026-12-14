"""Roda o app Streamlit de verdade (AppTest), com StatsBomb substituída por dados fixos."""

from pathlib import Path

import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

from app.core import catalog, data
from app.core.data import MatchNotFoundError
from tests.sample_match import MATCH

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app" / "main.py")


def _raise(error):
    def fail(*args, **kwargs):
        raise error
    return fail


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(data, "get_match_data", lambda match_id: {**MATCH, "match_id": match_id})
    monkeypatch.setattr(catalog, "list_competitions", lambda: [{
        "competition_id": 55, "season_id": 43, "competition_name": "UEFA Euro",
        "season_name": "2020", "country_name": "Europe", "gender": "male",
    }])
    monkeypatch.setattr(catalog, "list_matches", lambda cid, sid: [{
        "match_id": 7, "date": "2021-06-11", "home_team": "Time A", "away_team": "Time B",
        "home_score": 1, "away_score": 0, "stage": "Group Stage",
    }])
    st.cache_data.clear()
    st.cache_resource.clear()
    yield
    st.cache_data.clear()
    st.cache_resource.clear()


def run_app():
    app = AppTest.from_file(APP, default_timeout=30)
    app.run()
    assert not app.exception, app.exception
    return app


def test_shows_selected_match_from_catalog():
    app = run_app()

    assert app.title[0].value == "Time A 1 x 0 Time B"
    assert app.sidebar.caption[0].value == "ID selecionado: 7"
    assert [tab.label for tab in app.tabs] == [
        "Eventos-chave", "Explorar eventos", "Estatísticas dos times", "Jogador",
        "Comparar jogadores", "Resumo e narração", "Perguntar ao agente",
    ]
    goals = app.dataframe[0].value
    assert goals.iloc[0]["Jogador"] == "João"
    assert goals.iloc[0]["Assistência"] == "Ana Costa"


def test_player_tab_shows_profile():
    app = run_app()

    assert app.radio(key="player_team").options == ["Time A", "Time B"]
    assert "João" in [s.value for s in app.subheader]
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Gols"] == "1"

    app.selectbox(key="player").select_index(1).run()
    assert "Ana Costa" in [s.value for s in app.subheader]
    assert {m.label: m.value for m in app.metric}["Assistências"] == "1"


def test_pick_by_id():
    app = run_app()

    app.sidebar.radio[0].set_value("ID").run()
    app.sidebar.number_input[0].set_value(123).run()

    assert app.sidebar.caption[0].value == "ID selecionado: 123"
    assert app.title[0].value == "Time A 1 x 0 Time B"


def test_unknown_match_shows_error(monkeypatch):
    monkeypatch.setattr(data, "get_match_data", _raise(MatchNotFoundError("não existe")))

    app = run_app()

    assert "não existe nos dados abertos" in app.error[0].value
    assert not app.title


def test_catalog_failure_falls_back_to_id(monkeypatch):
    monkeypatch.setattr(catalog, "list_competitions", _raise(requests.ConnectionError()))

    app = run_app()

    assert "Use a busca por ID" in app.sidebar.warning[0].value
    assert app.sidebar.number_input[0].value == 3795506
