import pytest
import requests

from app.core import data
from app.core.data import MatchNotFoundError, get_match_data


def _http_error(status_code):
    response = requests.Response()
    response.status_code = status_code
    return requests.HTTPError(response=response)


@pytest.fixture
def fake_sb(monkeypatch):
    """Substitui o StatsBombPy por dados fixos, sem acessar a rede."""
    events = {
        "b": {"id": "b", "index": 2, "type": {"name": "Pass"}},
        "a": {"id": "a", "index": 1, "type": {"name": "Starting XI"}},
    }
    lineups = {
        10: {"team_id": 10, "team_name": "Time A", "lineup": []},
        20: {"team_id": 20, "team_name": "Time B", "lineup": []},
    }
    monkeypatch.setattr(data.sb, "events", lambda match_id, fmt: events)
    monkeypatch.setattr(data.sb, "lineups", lambda match_id, fmt: lineups)


def test_returns_raw_events_in_order_and_lineups(fake_sb):
    result = get_match_data(123)

    assert result["match_id"] == 123
    assert [e["id"] for e in result["events"]] == ["a", "b"]
    assert [t["team_name"] for t in result["lineups"]] == ["Time A", "Time B"]


@pytest.mark.parametrize("bad_id", [0, -5, "3788741", 3.5, None, True])
def test_rejects_invalid_ids(bad_id):
    with pytest.raises(ValueError):
        get_match_data(bad_id)


def test_unknown_match_raises_match_not_found(monkeypatch):
    def raise_404(match_id, fmt):
        raise _http_error(404)

    monkeypatch.setattr(data.sb, "events", raise_404)

    with pytest.raises(MatchNotFoundError):
        get_match_data(999)


def test_other_http_errors_propagate(monkeypatch):
    def raise_500(match_id, fmt):
        raise _http_error(500)

    monkeypatch.setattr(data.sb, "events", raise_500)

    with pytest.raises(requests.HTTPError):
        get_match_data(999)
