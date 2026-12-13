import json

import pytest
import requests

from app.core import data
from app.core.config import Settings
from app.core.data import MatchNotFoundError, clear_cache, get_match_data


def _http_error(status_code):
    response = requests.Response()
    response.status_code = status_code
    return requests.HTTPError(response=response)


def _use_cache_dir(monkeypatch, cache_dir):
    settings = Settings(_env_file=None, match_cache_dir=str(cache_dir))
    monkeypatch.setattr(data, "get_settings", lambda: settings)


@pytest.fixture(autouse=True)
def isolated_cache(monkeypatch, tmp_path):
    """Cada teste começa com o cache vazio e grava numa pasta temporária."""
    cache_dir = tmp_path / "cache"
    _use_cache_dir(monkeypatch, cache_dir)
    clear_cache()
    yield cache_dir
    clear_cache()


@pytest.fixture
def fake_sb(monkeypatch):
    """Substitui o StatsBombPy por dados fixos, sem acessar a rede.

    Devolve um contador de chamadas a sb.events, para os testes de cache.
    """
    calls = []
    events = {
        "b": {"id": "b", "index": 2, "type": {"name": "Pass"}},
        "a": {"id": "a", "index": 1, "type": {"name": "Starting XI"}},
    }
    lineups = {
        10: {"team_id": 10, "team_name": "Time A", "lineup": []},
        20: {"team_id": 20, "team_name": "Time B", "lineup": []},
    }

    def fake_events(match_id, fmt):
        calls.append(match_id)
        return events

    monkeypatch.setattr(data.sb, "events", fake_events)
    monkeypatch.setattr(data.sb, "lineups", lambda match_id, fmt: lineups)
    return calls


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


# --- cache ---


def test_second_call_uses_memory_cache(fake_sb):
    first = get_match_data(123)
    second = get_match_data(123)

    assert fake_sb == [123]
    assert second is first


def test_different_matches_are_cached_separately(fake_sb):
    get_match_data(123)
    get_match_data(456)
    get_match_data(123)

    assert fake_sb == [123, 456]


def test_writes_json_to_disk(fake_sb, isolated_cache):
    result = get_match_data(123)

    path = isolated_cache / "match_123.json"
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == result
    assert not list(isolated_cache.glob("*.tmp"))


def test_disk_cache_survives_memory_clear(fake_sb):
    first = get_match_data(123)
    clear_cache()  # simula um reinício do processo

    second = get_match_data(123)

    assert fake_sb == [123]
    assert second == first


def test_corrupt_cache_file_is_refetched(fake_sb, isolated_cache):
    isolated_cache.mkdir(parents=True)
    path = isolated_cache / "match_123.json"
    path.write_text("{não é json", encoding="utf-8")

    result = get_match_data(123)

    assert fake_sb == [123]
    assert json.loads(path.read_text(encoding="utf-8")) == result


def test_cache_file_with_wrong_shape_is_refetched(fake_sb, isolated_cache):
    isolated_cache.mkdir(parents=True)
    (isolated_cache / "match_123.json").write_text("[]", encoding="utf-8")

    get_match_data(123)

    assert fake_sb == [123]


def test_empty_cache_dir_disables_disk_cache(fake_sb, monkeypatch, tmp_path):
    _use_cache_dir(monkeypatch, "")

    get_match_data(123)
    clear_cache()
    get_match_data(123)

    assert fake_sb == [123, 123]
    assert not list(tmp_path.rglob("*.json"))


def test_unwritable_cache_dir_still_returns_data(fake_sb, monkeypatch, tmp_path):
    blocker = tmp_path / "arquivo"
    blocker.write_text("", encoding="utf-8")
    _use_cache_dir(monkeypatch, blocker / "cache")  # pasta dentro de um arquivo

    result = get_match_data(123)

    assert result["match_id"] == 123


def test_errors_are_not_cached(monkeypatch, fake_sb):
    working_events = data.sb.events
    attempts = []

    def flaky(match_id, fmt):
        attempts.append(match_id)
        if len(attempts) == 1:  # só a primeira tentativa falha
            raise _http_error(500)
        return working_events(match_id, fmt)

    monkeypatch.setattr(data.sb, "events", flaky)

    with pytest.raises(requests.HTTPError):
        get_match_data(123)
    assert get_match_data(123)["match_id"] == 123
