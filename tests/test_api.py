"""Testes da API sem rede: StatsBomb e OpenAI são substituídos por dados fixos."""

import httpx
import openai
import pytest
import requests
from fastapi.testclient import TestClient
from langchain_core.language_models import FakeListChatModel

from app.api import main
from app.api.main import app, get_llm_factory, get_summary_llm
from app.core.data import MatchNotFoundError
from app.core.llm import LLMNotConfiguredError

client = TestClient(app)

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


@pytest.fixture(autouse=True)
def fake_dependencies(monkeypatch):
    monkeypatch.setattr(main, "get_match_data", lambda match_id: {**MATCH, "match_id": match_id})
    app.dependency_overrides[get_summary_llm] = lambda: FakeListChatModel(
        responses=["O Time A venceu o Time B por 1 a 0."]
    )
    yield
    app.dependency_overrides.clear()


def raise_error(error):
    def _raise(*args, **kwargs):
        raise error
    return _raise


def openai_error(cls, status_code):
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    return cls("erro", response=httpx.Response(status_code, request=request), body=None)


# --- /health ----------------------------------------------------------------

def test_health():
    assert client.get("/health").json() == {"status": "ok"}


# --- /match_summary ---------------------------------------------------------

def test_match_summary_returns_summary_and_key_events():
    response = client.post("/match_summary", json={"match_id": 7})

    assert response.status_code == 200
    body = response.json()
    assert body["match_id"] == 7
    assert body["score"] == "Time A 1 x 0 Time B"
    assert body["summary"] == "O Time A venceu o Time B por 1 a 0."
    assert body["key_events"]["goals"] == [{
        "period": 1, "minute": 11, "clock": "11'", "team": "Time A", "player": "João",
        "assist": "Ana Costa", "kind": "jogada", "body_part": "Head",
    }]
    assert body["key_events"]["cards"][0]["card"] == "amarelo"
    assert body["key_events"]["penalty_shootout"] is None


@pytest.mark.parametrize("payload", [{}, {"match_id": 0}, {"match_id": -1}, {"match_id": "abc"}])
def test_match_summary_validates_match_id(payload):
    assert client.post("/match_summary", json=payload).status_code == 422


def test_match_summary_unknown_match_is_404(monkeypatch):
    monkeypatch.setattr(main, "get_match_data", raise_error(MatchNotFoundError("Partida 1 não encontrada")))

    response = client.post("/match_summary", json={"match_id": 1})

    assert response.status_code == 404
    assert response.json()["detail"] == "Partida 1 não encontrada"


def test_statsbomb_failure_is_502(monkeypatch):
    monkeypatch.setattr(main, "get_match_data", raise_error(requests.ConnectionError()))

    assert client.post("/match_summary", json={"match_id": 1}).status_code == 502


def test_missing_openai_key_is_503():
    def no_key():
        raise LLMNotConfiguredError("sem chave")

    app.dependency_overrides[get_summary_llm] = no_key

    response = client.post("/match_summary", json={"match_id": 7})

    assert response.status_code == 503
    assert response.json()["detail"] == "sem chave"


@pytest.mark.parametrize("error, status", [
    (openai_error(openai.RateLimitError, 429), 429),
    (openai_error(openai.AuthenticationError, 401), 502),
    (openai_error(openai.InternalServerError, 500), 502),
])
def test_openai_errors_become_http_errors(monkeypatch, error, status):
    monkeypatch.setattr(main, "summarize_match", raise_error(error))

    assert client.post("/match_summary", json={"match_id": 7}).status_code == status


# --- /narration -------------------------------------------------------------

def use_fake_factory(temperatures):
    """Troca a fábrica de LLM por uma falsa que anota a temperatura pedida."""
    def factory(temperature):
        temperatures.append(temperature)
        return FakeListChatModel(responses=["Narração de teste."])
    app.dependency_overrides[get_llm_factory] = lambda: factory


@pytest.mark.parametrize("style, temperature", [
    ("formal", 0.3), ("humoristico", 0.8), ("tecnico", 0.3),
])
def test_narration_uses_style_temperature(style, temperature):
    temperatures = []
    use_fake_factory(temperatures)

    response = client.post("/narration", json={"match_id": 7, "style": style})

    assert response.status_code == 200
    assert response.json() == {"match_id": 7, "style": style, "score": "Time A 1 x 0 Time B",
                               "narration": "Narração de teste."}
    assert temperatures == [temperature]


def test_narration_defaults_to_formal():
    use_fake_factory([])

    assert client.post("/narration", json={"match_id": 7}).json()["style"] == "formal"


@pytest.mark.parametrize("payload", [
    {"match_id": 7, "style": "poetico"},
    {"match_id": 7, "style": "humorístico"},
    {"style": "formal"},
])
def test_narration_validates_input(payload):
    use_fake_factory([])

    assert client.post("/narration", json=payload).status_code == 422


def test_narration_without_openai_key_is_503():
    def factory(temperature):
        raise LLMNotConfiguredError("sem chave")
    app.dependency_overrides[get_llm_factory] = lambda: factory

    assert client.post("/narration", json={"match_id": 7}).status_code == 503


# --- /player_profile --------------------------------------------------------

def test_player_profile_by_name():
    response = client.post("/player_profile", json={"match_id": 7, "player_name": "joao"})

    assert response.status_code == 200
    body = response.json()
    assert (body["match_id"], body["player_id"], body["name"], body["team"]) == (7, 10, "João", "Time A")
    assert body["shots"] == {"total": 1, "on_target": 1, "goals": 1}
    assert body["started"] is True


def test_player_profile_by_id():
    response = client.post("/player_profile", json={"match_id": 7, "player_id": 11})

    assert response.status_code == 200
    assert response.json()["assists"] == 1


@pytest.mark.parametrize("payload", [
    {"match_id": 7},
    {"match_id": 7, "player_name": "   "},
    {"match_id": 7, "player_id": 10, "player_name": "João"},
    {"match_id": 7, "player_id": 0},
])
def test_player_profile_requires_exactly_one_player_field(payload):
    assert client.post("/player_profile", json=payload).status_code == 422


def test_player_profile_unknown_player_is_404():
    assert client.post("/player_profile", json={"match_id": 7, "player_name": "Pelé"}).status_code == 404


def test_player_profile_ambiguous_name_is_409_with_candidates():
    response = client.post("/player_profile", json={"match_id": 7, "player_name": "Ana"})

    assert response.status_code == 409
    assert response.json()["candidates"] == ["Ana Costa", "Ana Lima"]
